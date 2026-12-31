// The scene: Haven as flat ink floor in sky blue walls, rounds drawing themselves along it, ticks dropping into bins.
// Plain canvas 2D. Everything on screen is a pure function of the clock, so a hold can interrupt at any frame.
export const SKY = "#2EA9E6";
export const INK = "#0C1520";
const DEEP = "#176A96";
export const WHITE = "#F6F8F9";
export const GREY = "#7E8B96";
export const YELLOW = "#FFE234";

// Six endings in two groups of three: the rounds the attackers won, then the rounds the defenders won.
export const BINS = ["planted+", "wiped+", "turned_back+", "planted-", "held-", "turned_back-"];
export const binOf = (r) => `${r.o}${r.w ? "+" : "-"}`;
const GROUP_GAP = 16; // the same gap the page leaves between the two groups

// Light: sky walls, ink floor, white runs. Dark: ink walls, a deeper blue floor. The runs stay white, because a run can cross a wall.
const THEMES = {
  light: { page: SKY, floor: INK, line: WHITE, text: INK },
  dark: { page: INK, floor: DEEP, line: WHITE, text: WHITE },
};
const PULL_MS = 400;
const FLY_MS = 460;
const REST_MS = 2600;
const PACE = { without: { dur: 1200, gap: 40 }, with: { dur: 600, gap: 15 } };

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const easeOut = (t) => 1 - (1 - t) ** 3;
const easeInOut = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
function bounce(t) {
  const n = 7.5625, d = 2.75;
  if (t < 1 / d) return n * t * t;
  if (t < 2 / d) return n * (t -= 1.5 / d) * t + 0.75;
  if (t < 2.5 / d) return n * (t -= 2.25 / d) * t + 0.9375;
  return n * (t -= 2.625 / d) * t + 0.984375;
}

// One corner-cutting pass, so a line sampled every 5 seconds reads as a run and not a zigzag.
function soften(path) {
  if (path.length < 3) return path;
  const out = [path[0]];
  for (let i = 0; i < path.length - 1; i++) {
    const [ax, ay] = path[i], [bx, by] = path[i + 1];
    out.push([ax * 0.75 + bx * 0.25, ay * 0.75 + by * 0.25], [ax * 0.25 + bx * 0.75, ay * 0.25 + by * 0.75]);
  }
  out.push(path[path.length - 1]);
  return out;
}

// {o: outcome, w: attackers won, t: arrival second, path: [[u, v]...]} -> a round the scene can draw.
export function makeRound(r) {
  const p = soften(r.path);
  const cum = [0];
  for (let i = 1; i < p.length; i++) cum.push(cum[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]));
  return { p, cum, total: cum[cum.length - 1] || 1e-6, o: r.o, w: r.w, t: r.t };
}

export function createScene(canvas, { floor, callouts, sites, reduced, dark, els, onPoured, onLand }) {
  const theme = THEMES[dark ? "dark" : "light"];
  const ctx = canvas.getContext("2d");
  const floorPath = new Path2D(floor);
  const still = document.createElement("canvas"); // walls and floor
  const names = document.createElement("canvas"); // callout names, drawn over the lines on a dark chip
  const nctx = names.getContext("2d");
  const done = document.createElement("canvas"); // every finished line of the current pour
  const sctx = still.getContext("2d");
  const dctx = done.getContext("2d");
  let dpr = 1, W = 0, H = 0;
  let view = { s: 1, ox: 0, oy: 0, cut: null };
  let binsRect = null, spikeRect = null;
  let sets = { without: [], with: [] };
  let glow = false; // the faint rounds of all teams go yellow only under a response that passed the fair test
  let worse = false;
  let mode = "without";
  let showing = "without"; // the set on screen; lags mode by the pull-back
  let t0 = 0; // when the current pour began
  let pull = null; // {from: ms} while lines run back to spawn
  let baked = 0;
  let landed = 0;
  let poured = false;
  let team = null, ghosts = [], route = null, touched = new Map(), most = 1;
  let raf = 0, alive = true, lean = 0, pctShown = null, pctFrom = 0, pctTo = 0, pctAt = 0;

  const X = (u) => view.ox + u * view.s;
  const Y = (v) => view.oy + v * view.s;

  const sched = () => {
    const rs = sets[showing] || [];
    const pace = PACE[showing];
    // Fit long pours into a watchable loop: the gap shrinks before the draw time does.
    const gap = showing === "without" ? Math.min(pace.gap, 6400 / Math.max(1, rs.length)) : pace.gap;
    return { rs, dur: pace.dur, gap, end: (rs.length - 1) * gap + pace.dur + FLY_MS };
  };

  // The biggest tick that still lets the fullest bin fit in the height it has.
  function pitchFor(colW, h) {
    for (let p = Math.min(10, Math.floor(colW / 11)); p > 3; p--) {
      const per = Math.max(1, Math.floor((colW - p) / p));
      if (Math.ceil(most / per) * p <= h) return p;
    }
    return 3;
  }

  function slotOf(bin, k) {
    if (!binsRect) return [0, 0, 3];
    const colW = (binsRect.w - GROUP_GAP) / BINS.length;
    const pitch = pitchFor(colW, binsRect.h);
    const per = Math.max(1, Math.floor((colW - pitch) / pitch));
    const at = Math.max(0, BINS.indexOf(bin));
    const x = binsRect.x + at * colW + (at >= 3 ? GROUP_GAP : 0) + (k % per) * pitch;
    const y = binsRect.y + binsRect.h - pitch - Math.floor(k / per) * pitch;
    return [x, y, pitch - 1];
  }

  function index(rs) {
    const seen = {};
    rs.forEach((r) => { r.bin = binOf(r); r.slot = seen[r.bin] = (seen[r.bin] ?? -1) + 1; });
  }

  const stopped = (r) => glow && showing === "with" && r.o === "held";
  // on the floor. A picked team's own round that the defence held is yellow at all times, as the map key says.
  const colour = (r) => (stopped(r) || (r.own && r.o === "held") ? YELLOW : theme.line);
  const tickColour = (r) => (stopped(r) ? YELLOW : WHITE); // in the bins, on the page

  function strokeRound(g, r, frac, width, alpha) {
    const L = r.total * frac;
    if (L <= 0) return null;
    g.beginPath();
    g.moveTo(X(r.p[0][0]), Y(r.p[0][1]));
    let end = r.p[0];
    for (let i = 1; i < r.p.length; i++) {
      if (r.cum[i] <= L) { g.lineTo(X(r.p[i][0]), Y(r.p[i][1])); end = r.p[i]; continue; }
      const f = (L - r.cum[i - 1]) / (r.cum[i] - r.cum[i - 1] || 1);
      end = [r.p[i - 1][0] + (r.p[i][0] - r.p[i - 1][0]) * f, r.p[i - 1][1] + (r.p[i][1] - r.p[i - 1][1]) * f];
      g.lineTo(X(end[0]), Y(end[1]));
      break;
    }
    g.strokeStyle = colour(r);
    g.globalAlpha = colour(r) === YELLOW ? Math.min(1, alpha * 3) : alpha;
    g.lineWidth = colour(r) === YELLOW ? width * 1.25 : width;
    g.stroke();
    g.globalAlpha = 1;
    return end;
  }

  // Two marks only: a filled square where the Spike went down, a flat bar where it did not.
  function mark(g, r, x, y, size) {
    g.fillStyle = colour(r);
    if (r.o === "planted") g.fillRect(x - size / 2, y - size / 2, size, size);
    else g.fillRect(x - size, y - size / 4, size * 2, size / 2);
  }

  function drawStill() {
    sctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    sctx.fillStyle = theme.page;
    sctx.fillRect(0, 0, W, H);
    sctx.save();
    sctx.translate(view.ox, view.oy);
    sctx.scale(view.s / 1000, view.s / 1000);
    sctx.fillStyle = theme.floor;
    sctx.fill(floorPath, "evenodd");
    sctx.restore();
    sctx.lineCap = sctx.lineJoin = "round";
    for (const g of ghosts) {
      sctx.beginPath();
      g.line.forEach(([u, v], i) => (i ? sctx.lineTo(X(u), Y(v)) : sctx.moveTo(X(u), Y(v))));
      sctx.strokeStyle = theme.line;
      sctx.globalAlpha = 0.55;
      sctx.lineWidth = 1.5;
      sctx.setLineDash([2, 6]);
      sctx.stroke();
      sctx.setLineDash([]);
      sctx.globalAlpha = 1;
    }
  }

  const near = (line, [u, v], r) => line.some(([a, b]) => Math.hypot(a - u, b - v) < r);

  // Names sit on top of the lines on a small dark chip. Only rooms the drawn runs pass through get one.
  function drawNames() {
    nctx.setTransform(1, 0, 0, 1, 0, 0);
    nctx.clearRect(0, 0, names.width, names.height);
    nctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const size = 11;
    nctx.font = `600 ${size}px "Archivo Variable", Archivo, sans-serif`;
    nctx.textAlign = "center";
    nctx.textBaseline = "middle";
    try { nctx.letterSpacing = "0.06em"; } catch { /* older browsers draw it tighter */ }
    // the site squares are buttons over the canvas: 40 px on a phone, 44 on a laptop (.site in app.css)
    const sq = view.wide ? 22 : 20;
    const squares = Object.values(sites).map(([u, v]) => ({ x: X(u), y: Y(v), half: sq, tall: sq }));
    const boxes = [...squares];
    const hits = (b, x, y, half) => Math.abs(b.x - x) < b.half + half + 2 && Math.abs(b.y - y) < b.tall + 10;
    const list = callouts
      .filter((c) => !/ Site$/.test(c.name)) // the site squares carry these
      .map((c) => ({ c, live: touched.get(c.name) || 0, ghost: ghosts.some((g) => near(g.line, c.at, 0.06)) }))
      .filter((x) => x.live >= 0.12 || x.ghost)
      .sort((a, b) => b.live - a.live);
    for (const { c, live } of list) {
      const text = c.name.toUpperCase();
      const half = nctx.measureText(text).width / 2 + 5;
      const inside = (x) => clamp(x, half + 4, W - half - 4);
      let x = inside(X(c.at[0]));
      // a name that would touch a site square slides sideways, just clear of it
      const by = squares.find((b) => hits(b, x, Y(c.at[1]), half));
      if (by) x = inside(by.x + (x < by.x ? -1 : 1) * (by.half + half + 3));
      // a name that would sit on another moves just above or below before it is dropped, so a phone keeps the laptop's set
      const y = [0, -19, 19].map((d) => Y(c.at[1]) + d).find((yy) => yy >= 60 && yy <= H - 12 && !boxes.some((b) => hits(b, x, yy, half)));
      if (y === undefined) continue;
      boxes.push({ x, y, half, tall: 8 });
      nctx.fillStyle = INK;
      nctx.fillRect(Math.round(x - half), Math.round(y - 8), Math.round(half * 2), 16);
      nctx.fillStyle = live >= 0.12 ? WHITE : GREY;
      nctx.fillText(text, x, y + 0.5);
    }
  }

  function clearDone() {
    dctx.setTransform(1, 0, 0, 1, 0, 0);
    dctx.clearRect(0, 0, done.width, done.height);
    dctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    dctx.lineCap = dctx.lineJoin = "round";
    baked = 0;
  }

  const lineW = () => (W < 700 ? 1.1 : 1.25);
  const lineA = () => (team ? 0.12 : dark ? 0.3 : 0.2); // single rounds stay faint so the average route and the names read
  const markSize = () => (W < 700 ? 5 : 6);

  function bake(r) {
    const end = strokeRound(dctx, r, 1, lineW(), lineA());
    if (end) { dctx.globalAlpha = team ? 0.3 : 1; mark(dctx, r, X(end[0]), Y(end[1]), markSize()); dctx.globalAlpha = 1; }
  }

  // The average route of this push: one thick line over the faint single rounds.
  function drawRoute(alpha) {
    if (!route || route.length < 2 || team) return;
    ctx.beginPath();
    route.forEach(([u, v], i) => (i ? ctx.lineTo(X(u), Y(v)) : ctx.moveTo(X(u), Y(v))));
    ctx.strokeStyle = theme.line;
    ctx.globalAlpha = alpha;
    ctx.lineWidth = W < 700 ? 3.5 : 4.5;
    ctx.stroke();
    const [ex, ey] = route[route.length - 1], [px, py] = route[route.length - 2];
    const a = Math.atan2(Y(ey) - Y(py), X(ex) - X(px)), h = W < 700 ? 9 : 11;
    ctx.fillStyle = theme.line;
    ctx.beginPath();
    ctx.moveTo(X(ex) + Math.cos(a) * h, Y(ey) + Math.sin(a) * h);
    ctx.lineTo(X(ex) + Math.cos(a + 2.3) * h, Y(ey) + Math.sin(a + 2.3) * h);
    ctx.lineTo(X(ex) + Math.cos(a - 2.3) * h, Y(ey) + Math.sin(a - 2.3) * h);
    ctx.closePath();
    ctx.fill();
    ctx.globalAlpha = 1;
  }

  function drawSpike(now) {
    if (!spikeRect) return;
    const rs = sets[showing] || [];
    const n = rs.length || 1;
    const held = rs.filter((r) => r.o === "held").length / n;
    const flat = showing === "with" && glow && !pull;
    const target = flat ? clamp(held * 2.6, 0.5, 1) : 0;
    lean += (target - lean) * (reduced ? 1 : 0.09);
    const tall = showing === "with" && worse ? 1.22 : 1;
    const beat = showing === "with" && worse ? 500 : 1000;
    const tick = reduced || lean > 0.5 ? 0 : Math.max(0, 1 - ((now % beat) / 140));
    const h = Math.min(spikeRect.h * 0.86, spikeRect.w * 0.82) * tall, w = h * 0.3;
    ctx.save();
    ctx.translate(spikeRect.x + spikeRect.w * 0.16, spikeRect.y + spikeRect.h - 2);
    ctx.rotate((lean * Math.PI) / 2);
    ctx.scale(1 + tick * 0.05, 1 + tick * 0.05);
    ctx.fillStyle = theme.text;
    ctx.beginPath();
    ctx.moveTo(-w * 0.5, -h); ctx.lineTo(w * 0.5, -h); ctx.lineTo(w * 0.62, -h * 0.72);
    ctx.lineTo(w * 0.22, 0); ctx.lineTo(-w * 0.22, 0); ctx.lineTo(-w * 0.62, -h * 0.72);
    ctx.closePath();
    ctx.fill();
    ctx.fillStyle = tick > 0.2 ? (dark ? YELLOW : WHITE) : theme.page;
    ctx.fillRect(-w * 0.2, -h * 0.9, w * 0.4, h * 0.09);
    ctx.restore();
  }

  function frame(now) {
    raf = 0;
    if (!alive) return;
    let { rs, dur, gap, end } = sched();
    let back = 1;
    if (pull) {
      const k = (now - pull.from) / PULL_MS;
      if (k >= 1 || reduced) {
        pull = null;
        showing = mode;
        t0 = now;
        landed = 0;
        poured = false;
        clearDone();
        index(sets[showing] || []);
        ({ rs, dur, gap, end } = sched());
      } else back = 1 - easeInOut(k);
    }
    const el = reduced ? Infinity : now - t0;

    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.drawImage(still, 0, 0);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.lineCap = ctx.lineJoin = "round";

    if (back < 1) {
      // running back to spawn: every line shortens together
      for (let i = 0; i < rs.length; i++) {
        const f = clamp((pull.el - i * gap) / dur);
        if (f > 0) strokeRound(ctx, rs[i], easeOut(f) * back, lineW(), lineA());
      }
    } else {
      while (baked < rs.length && el >= baked * gap + dur) bake(rs[baked++]);
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.drawImage(done, 0, 0);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      for (let i = baked; i < rs.length; i++) {
        const f = (el - i * gap) / dur;
        if (f <= 0) break;
        const endPt = strokeRound(ctx, rs[i], easeOut(clamp(f)), lineW() * 1.4, 0.7);
        if (endPt) { ctx.fillStyle = colour(rs[i]); ctx.beginPath(); ctx.arc(X(endPt[0]), Y(endPt[1]), 2, 0, 7); ctx.fill(); }
      }
    }

    drawRoute(0.95 * back);
    if (!team) { // with a team picked its thick rounds go over the names instead
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.drawImage(names, 0, 0);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    // ticks: in flight from the end of the line, then stacked in their bin
    let nowLanded = 0;
    for (let i = 0; i < rs.length; i++) {
      const r = rs[i];
      const since = el - (i * gap + dur);
      if (since < 0) break;
      const [sx, sy, sz] = slotOf(r.bin, r.slot);
      const k = clamp(since / FLY_MS);
      ctx.fillStyle = tickColour(r);
      ctx.globalAlpha = back;
      if (k >= 1) {
        nowLanded++;
        ctx.fillRect(sx, sy, sz, r.o === "planted" ? sz : Math.max(2, sz * 0.5));
      } else {
        const last = r.p[r.p.length - 1];
        const fx = X(last[0]), fy = Y(last[1]);
        const x = fx + (sx - fx) * easeOut(k), y = fy + (sy - fy) * bounce(k);
        ctx.fillRect(x, y, sz, sz);
      }
    }
    ctx.globalAlpha = 1;
    if (nowLanded > landed && back === 1) onLand?.(nowLanded - landed);
    landed = nowLanded;

    // the team's own rounds, thick, over the faint pool
    if (team) {
      // held rounds go on last, so a yellow line is never hidden under a white one
      for (const r of [...team].sort((x, y) => (x.o === "held") - (y.o === "held"))) {
        const own = { ...r, own: true };
        const endPt = strokeRound(ctx, own, 1, 2.6, 0.95);
        if (endPt) mark(ctx, own, X(endPt[0]), Y(endPt[1]), markSize() * 1.5);
      }
    }
    drawSpike(now);

    // clock: the arrival second of the round being drawn, counted down from 1:40
    if (els.clock && rs.length) {
      const at = clamp(Math.floor((el === Infinity ? 1e9 : el) / gap), 0, rs.length - 1);
      const left = Math.max(0, 100 - Math.round(rs[at].t ?? 0));
      const text = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
      if (els.clock.textContent !== text) els.clock.textContent = text;
    }
    // the attacker win figure rolls to the new value
    if (els.pct) {
      const k = reduced ? 1 : clamp((now - pctAt) / 700);
      const v = Math.round(pctFrom + (pctTo - pctFrom) * easeOut(k));
      if (v !== pctShown) { pctShown = v; els.pct.textContent = `${v}%`; }
    }

    if (!poured && !pull && el >= end) {
      poured = true;
      onPoured?.(showing);
    }
    if (reduced) return;
    if (showing === "without" && !pull && el >= end + REST_MS && rs.length) startPull(now); // loop
    raf = requestAnimationFrame(frame);
  }

  function startPull(now) {
    pull = { from: now, el: now - t0 };
  }

  function kick() {
    if (!raf && alive) raf = requestAnimationFrame(frame);
  }

  function setPct() {
    const rs = sets[mode] || [];
    pctTo = rs.length ? Math.round((100 * rs.filter((r) => r.w).length) / rs.length) : 0;
    pctFrom = pctShown ?? pctTo; // the first figure is shown at once, later ones roll
    pctAt = performance.now();
  }

  return {
    resize(w, h, nextView, rects) {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      W = w; H = h; view = nextView;
      binsRect = rects.bins; spikeRect = rects.spike;
      for (const c of [canvas, still, done, names]) { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); }
      drawStill();
      drawNames();
      clearDone();
      kick();
    },
    setData(next, opts) {
      sets = next; glow = opts.glow; worse = opts.worse; ghosts = opts.ghosts || []; route = opts.route || null;
      index(sets[showing] || []);
      // a room is touched when the drawn runs pass through it: the share of rounds that come within reach of its name
      const all = [...sets.without, ...sets.with];
      touched = new Map(callouts.map((c) => [c.name, all.length ? all.filter((r) => near(r.p, c.at, 0.045)).length / all.length : 0]));
      most = Math.max(1, ...["without", "with"].flatMap((k) => BINS.map((b) => sets[k].filter((r) => binOf(r) === b).length)));
      t0 = performance.now(); pull = null; landed = 0; poured = false;
      if (W) { drawStill(); drawNames(); clearDone(); }
      setPct();
      kick();
    },
    setMode(next) {
      if (next === mode) return;
      mode = next;
      setPct();
      if (!pull) startPull(performance.now());
      kick();
    },
    setTeam(rounds) {
      team = rounds;
      if (W) { clearDone(); }
      kick();
    },
    destroy() { alive = false; cancelAnimationFrame(raf); },
  };
}
