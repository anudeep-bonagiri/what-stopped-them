import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { abilityName } from "./abilities.js";
import haven from "./haven.json";
import { BINS, binOf, createScene, makeRound } from "./scene.js";
import { click, puff, wake } from "./sound.js";
import { MIN_ROUNDS, fairRows, foldOf, gapText, groupOf, groupWords, newestNote, newestSummary, pct, signed, teamLine, nextText, teamPushes, toCells, wentNext } from "./stats.js";

const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const onImage = ([u, v]) => u >= 0 && u <= 1 && v >= 0 && v <= 1;
const NUMBER = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"];
// The six endings, in the two groups the counts are shown in. The group title says who won the round.
const BIN_WORDS = { "planted+": "Spike planted", "wiped+": "Defence wiped out", "turned_back+": "Turned back", "planted-": "Spike planted", "held-": "No plant", "turned_back-": "Turned back" };
const WHEN = { early: "early", mid: "mid", late: "late" };
const shortName = (slug) => abilityName(slug).replace(/ \(.*/, "");
// Rounds per ending and winner, from the pooled counts: {planted: 149, won: {planted: 101}} -> planted+ 101, planted- 48.
const binCount = (c, bin) => { const o = bin.slice(0, -1), won = c.won?.[o] ?? 0; return bin.endsWith("+") ? won : c[o] - won; };
// '2026-03-27' -> '27 Mar 2026'
const day = (d) => new Date(`${d}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const PASSED = ["held up", "only cut plants"];
// 'smoke on late A', for a sentence
const inWords = (f) => `${shortName(f.response)} on ${{ mid: "middle" }[f.group] || f.group} ${f.site}`;
// Single rounds exist only on the machine that holds the licensed match data, so only that machine asks for them.
const HAS_DATA = /^(localhost|127\.|\[::1\])/.test(window.location.hostname);

const VERDICT_WORDS = {
  "held up": ["Held up", "attackers won the round less often"],
  "only cut plants": ["Only cut plants", "fewer plants, round win not clearly changed"],
  "went worse": ["Went worse", "attackers did better against it"],
  "no clear effect": ["No clear effect", "the gap could be chance"],
  "too few rounds": ["Too few rounds", `under ${MIN_ROUNDS} matched rounds on one side`],
};

// Without the match data on this machine there are no single rounds to draw. The same number of lines is then
// drawn along the push's mean centre line, one per counted round, and the screen says "drawn from counts".
function fromCounts(c, line, lo) {
  let seed = 20261225;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const list = BINS.flatMap((b) => Array.from({ length: binCount(c, b) }, () => b));
  for (let i = list.length - 1; i > 0; i--) {
    const j = Math.floor(rnd() * (i + 1));
    [list[i], list[j]] = [list[j], list[i]];
  }
  return list.map((bin, i) => {
    const o = bin.slice(0, -1);
    const a = (rnd() - 0.5) * 0.12, b = rnd() * 6, k = 0.5 + rnd();
    const path = line.map(([u, v], n) => {
      const [pu, pv] = line[Math.max(0, n - 1)], [qu, qv] = line[Math.min(line.length - 1, n + 1)];
      const len = Math.hypot(qu - pu, qv - pv) || 1;
      const off = a * (0.6 + 0.4 * Math.sin(b + n * k));
      return [u - ((qv - pv) / len) * off, v + ((qu - pu) / len) * off];
    });
    return makeRound({ o, w: bin.endsWith("+"), t: lo + (50 * i) / list.length, path });
  });
}

function lineText(l, name, site) {
  if (l.few)
    return `Too few rounds to tell how ${name} differs: ${l.n} full-buy rounds on this push and ${l.siteN} on ${site} site at any time. The floor is ${MIN_ROUNDS}.`;
  const where = l.scope === "push" ? "on this push" : `on ${site} site at any time (too few on this push alone)`;
  const t = l.team;
  const o = l.others;
  const facts = `${name} planted in ${t.planted} of ${t.n} full-buy rounds ${where} (${pct(t.planted, t.n)}%) and won ${t.attackers_won} (${pct(t.attackers_won, t.n)}%). Other teams planted in ${pct(o.planted, o.n)}% and won ${pct(o.attackers_won, o.n)}% of ${o.n.toLocaleString()} rounds.`;
  const clear = (g) => g.lo > 0 || g.hi < 0;
  const say = (g, what) => `${what} ${Math.abs(Math.round(g.gap))} points ${g.gap > 0 ? "more" : "less"} often (99% range ${signed(g.lo)} to ${signed(g.hi)})`;
  const parts = [clear(l.plant) && say(l.plant, "plants"), clear(l.win) && say(l.win, "wins the round")].filter(Boolean);
  return parts.length
    ? `${name} ${parts.join(" and ")} than other teams. ${facts} Not matched for player counts.`
    : `${name} does not clearly differ from other teams here. ${facts} Not matched for player counts.`;
}

function Plan({ pooled, t, push, rows, line, next }) {
  const groups = pooled.rules.groups;
  const call = { "held up": "Use", "only cut plants": "Buys time only", "went worse": "Avoid" };
  const calls = rows.filter((f) => call[f.verdict]);
  const noise = rows.filter((f) => f.verdict === "no clear effect");
  const few = rows.filter((f) => f.verdict === "too few rounds").length;
  const others = groups.map(([g]) => g).filter((g) => g !== push.group);
  const tested = pooled.fair.filter((f) => f.verdict !== "too few rounds").length;
  return (
    <section className="plan" data-plan>
      <h2>Plan {t ? `against ${t.name}` : "for any opponent"}: {push.site} site, {groupWords(push.group, groups)}</h2>
      <p>
        Map: {cap(pooled.map)}. Counts built {pooled.built}.{" "}
        {t && push.n != null
          ? `Newest ${t.name} round: ${t.newest}. ${t.name} made this push in ${push.n} rounds (${push.full} on a full buy), planted in ${push.planted} and won ${push.attackers_won}.`
          : "No opponent picked, so this page has the calls from every team's rounds only."}
      </p>
      {t && <p><b>How they differ.</b> {line}</p>}
      {next && <p><b>Their next move.</b> {next}</p>}
      <h3>What to cast in the {pooled.rules.response_window_s} seconds before they arrive</h3>
      {calls.length === 0 && <p>No response passed the fair test on this push. Nothing here is a call.</p>}
      <ul>
        {calls.map((f) => (
          <li key={f.response} className={f.verdict === "held up" ? "stop" : ""}>
            <b>{call[f.verdict]}: {abilityName(f.response)}.</b> {VERDICT_WORDS[f.verdict][0]}. Attacker round wins {gapText(f.win_gap, f.win_range)} points,
            plants {gapText(f.plant_gap, f.plant_range)} points. From {f.n_resp} rounds with it against {f.n_none} rounds without.
          </li>
        ))}
        {noise.length > 0 && (
          <li>
            <b>No clear effect:</b> {noise.map((f) => `${abilityName(f.response)}, ${f.n_resp} rounds`).join("; ")}.
          </li>
        )}
        {few > 0 && <li>{few} more responses had too few rounds to judge.</li>}
      </ul>
      <h3>Other times on {push.site} site, every team</h3>
      <ul>
        {others.map((g) => {
          const r = fairRows(pooled.fair, push.site, g).filter((f) => call[f.verdict]);
          return (
            <li key={g}>
              <b>{groupWords(g, groups)}:</b>{" "}
              {r.length ? r.map((f) => `${abilityName(f.response)} ${VERDICT_WORDS[f.verdict][0].toLowerCase()} (${f.n_resp} rounds)`).join("; ") : "nothing passed the fair test"}.
            </li>
          );
        })}
      </ul>
      <h3>Limits</h3>
      <p>
        The calls come from every team's rounds{t ? `, not only ${t.name}'s` : ""}. The data gives where the caster stood, so this plan
        does not know where an ability landed. It cannot prove the ability caused the result. It compares only rounds
        where both teams had a full buy, a living defender was within {pooled.rules.near_radius_cm / 100} m, and the same
        number of players were alive on each side. Gaps are in points with the range the true gap sits in 19 times out of
        20. Across the map {tested} responses had enough rounds, so one or two can pass by luck.
        Of the calls that held up: {newestSummary(pooled.by_fold || [], day(pooled.rules.holdout_from), inWords)}
      </p>
      <button className="print" onClick={() => window.print()}>Print this page</button>
    </section>
  );
}

function useJson(url, lazy = true) {
  const [state, setState] = useState(undefined); // undefined loading, null not there
  useEffect(() => {
    if (!url) { setState(null); return; }
    if (!lazy) return;
    let live = true;
    fetch(url)
      .then((r) => (r.ok && (r.headers.get("content-type") || "").includes("json") ? r.json() : null))
      .then((d) => live && setState(d))
      .catch(() => live && setState(null));
    return () => { live = false; };
  }, [url, lazy]);
  return state;
}

export default function App() {
  const [pooled, setPooled] = useState(null);
  const [error, setError] = useState(false);
  const [tries, setTries] = useState(0);
  // ?team=ID&push=C|late&response=dark-cover opens the screen on one view, so a link can be shared
  const q = useMemo(() => new URLSearchParams(window.location.search), []);
  const [team, setTeam] = useState(q.get("team") || "");
  const [pushKey, setPushKey] = useState(q.get("push") || "");
  const [response, setResponse] = useState(q.get("response") || "");
  const [lead, setLead] = useState(""); // the response picked from the list under the headline: its key is shown first
  const [held, setHeld] = useState(false); // a finger or a key is down
  const [latched, setLatched] = useState(false); // tapped on, for people who cannot hold
  const [touched, setTouched] = useState(q.has("team") || q.has("push"));
  const [paid, setPaid] = useState(false);
  const [sound, setSound] = useState(false);
  const [showFew, setShowFew] = useState(false);
  const [planOpen, setPlanOpen] = useState(false);
  const reduced = useMemo(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches, []);
  const [dark, setDark] = useState(() => window.matchMedia("(prefers-color-scheme: dark)").matches);
  useEffect(() => {
    const m = window.matchMedia("(prefers-color-scheme: dark)");
    const on = () => setDark(m.matches);
    m.addEventListener("change", on);
    return () => m.removeEventListener("change", on);
  }, []);

  useEffect(() => {
    setError(false);
    fetch("/pooled.json")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error("no pooled.json"))))
      .then(setPooled)
      .catch(() => setError(true));
  }, [tries]);
  const counts = useJson("/scene.json");
  const lanes = useJson(HAS_DATA && "/local/lanes.json");
  const paths = useJson(HAS_DATA && "/local/paths.json", !!team && lanes !== undefined); // heavy, so only once a team is picked
  const excerpt = useJson("/teams.json", !!team); // the small part every link may draw: a team's newest rounds on its top push

  const cells = useMemo(() => (pooled ? toCells(pooled) : []), [pooled]);
  const teams = useMemo(
    () => (pooled ? Object.entries(pooled.teams).map(([id, t]) => ({ id, ...t })).sort((a, b) => b.pushes - a.pushes) : []),
    [pooled]
  );
  const groups = pooled?.rules.groups;
  const judgedAll = useMemo(() => (pooled ? pooled.fair.filter((f) => f.verdict !== "too few rounds") : []), [pooled]);
  // The scene opens on the held-up response with the most rounds behind it.
  const hero = useMemo(() => {
    const best = (list) => [...list].sort((a, b) => b.n_resp - a.n_resp)[0];
    return best(judgedAll.filter((f) => f.verdict === "held up")) || best(judgedAll) || null;
  }, [judgedAll]);

  const t = teams.find((x) => x.id === team);
  const teamList = useMemo(() => (pooled && t ? teamPushes(cells, team, groups) : []), [cells, team, t, pooled, groups]);
  const allPushes = useMemo(() => {
    if (!pooled) return [];
    const by = new Map();
    for (const f of pooled.fair) {
      const key = `${f.site}|${f.group}`;
      const p = by.get(key) || { key, site: f.site, group: f.group, judged: 0 };
      if (f.verdict !== "too few rounds") p.judged++;
      by.set(key, p);
    }
    // The push the page opens on comes first, so clearing the opponent and pressing the first push gives the opening view again.
    const first = hero ? `${hero.site}|${hero.group}` : "";
    return [...by.values()].sort((a, b) => (b.key === first) - (a.key === first) || b.judged - a.judged || (a.key < b.key ? -1 : 1));
  }, [pooled, hero]);
  const known = allPushes.find((p) => p.key === pushKey);
  const key = known ? pushKey : hero ? `${hero.site}|${hero.group}` : "";
  const [site, group] = key.split("|");
  const push = teamList.find((p) => p.key === key) || (key ? { key, site, group } : null);
  const rows = useMemo(() => (pooled && key ? fairRows(pooled.fair, site, group) : []), [pooled, key, site, group]);
  const judged = rows.filter((f) => f.verdict !== "too few rounds");
  const keys = useMemo(() => {
    const first = judged.some((f) => f.response === lead) ? lead : hero && key === `${hero.site}|${hero.group}` ? hero.response : null;
    return [...judged].sort((a, b) => (b.response === first) - (a.response === first));
  }, [judged, hero, key, lead]);
  const active = keys.find((f) => f.response === response) || keys[0] || null;
  const line = useMemo(() => (pooled && t && push?.n ? teamLine(cells, team, push, groups) : null), [cells, team, t, push, pooled, groups]);
  const nextLine = useMemo(() => {
    if (!pooled?.next || !push || (t && !push.n)) return "";
    return nextText(wentNext(pooled, cells, t ? team : "", push, groups), t?.name);
  }, [pooled, cells, team, t, push, groups]);
  const wrongLink = pooled && ((q.get("team") && team === q.get("team") && !t) || (q.get("push") && pushKey === q.get("push") && !known));

  const down = (held || latched) && !!active;
  const sceneKey = active ? `${key}|${active.response}` : "";
  const c = counts?.responses?.[sceneKey];
  const real = !!lanes?.[sceneKey];

  // ---- the scene ----
  const sceneEl = useRef(null), canvasEl = useRef(null), binsEl = useRef(null), spikeEl = useRef(null), mapEl = useRef(null), headEl = useRef(null);
  const clockEl = useRef(null), pctEl = useRef(null);
  const engine = useRef(null);
  const soundOn = useRef(false);
  soundOn.current = sound;
  const [box, setBox] = useState(null);

  const ready = !!pooled;
  useLayoutEffect(() => {
    if (!ready) return;
    const e = createScene(canvasEl.current, {
      floor: haven.floor,
      callouts: haven.callouts,
      sites: pooled.sites,
      reduced,
      dark,
      els: { clock: clockEl.current, pct: pctEl.current },
      onPoured: (which) => which === "with" && setPaid(true),
      onLand: () => soundOn.current && click(),
    });
    engine.current = e;
    document.fonts?.ready.then(() => setBox((b) => (b ? { ...b } : b)));
    return () => e.destroy();
  }, [ready, reduced, dark]);

  const sets = useMemo(() => {
    if (!active || !pooled) return null;
    const laneLine = counts?.pushes?.[key]?.line;
    const lo = groups.find(([g]) => g === group)?.[1] ?? 0;
    if (real) return { without: lanes[sceneKey].without.map(makeRound), with: lanes[sceneKey].with.map(makeRound) };
    if (c && laneLine?.length) return { without: fromCounts(c.without, laneLine, lo), with: fromCounts(c.with, laneLine, lo) };
    return { without: [], with: [] };
  }, [active, pooled, counts, lanes, key, sceneKey, real, c, group, groups]);

  useEffect(() => {
    if (!engine.current || !sets) return;
    const ghosts = Object.entries(counts?.pushes || {})
      .filter(([k]) => k !== key && allPushes.find((p) => p.site === k[0])?.key === k && k[0] !== site)
      .map(([, v]) => v);
    engine.current.setData(sets, {
      glow: PASSED.includes(active.verdict),
      worse: active.verdict === "went worse",
      ghosts,
      route: counts?.pushes?.[key]?.line,
    });
  }, [sets, ready, dark]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { engine.current?.setMode(down ? "with" : "without"); }, [down, sets, dark]);

  // The picked team's rounds on this push. Points outside the map image are left out and counted, never drawn.
  const teamPick = useMemo(() => {
    if (paths === undefined || !t || !key) return null;
    const part = !paths && excerpt?.[team]?.push === key ? excerpt[team] : null;
    if (!paths && !part) return null;
    const all = part
      ? part.rounds.map(([outcome, won, path, responses]) => ({ outcome, attackers_won: !!won, path, responses }))
      : paths.filter((p) => p.team === team && p.site === site && groupOf(p.bucket, groups) === group);
    const mine = all.filter((p) => !down || p.responses.includes(active.response));
    const rounds = mine
      .map((p) => makeRound({ o: p.outcome, w: p.attackers_won, path: p.path.filter(onImage) }))
      .filter((r) => r.p.length > 1);
    return { rounds, leftOut: mine.reduce((n, p) => n + p.path.filter((x) => !onImage(x)).length, 0), cut: mine.length - rounds.length, of: part ? part.of : 0 };
  }, [paths, excerpt, t, team, key, site, group, groups, down, active]);
  const teamRounds = teamPick ? teamPick.rounds : null;
  useEffect(() => { engine.current?.setTeam(teamRounds); }, [teamRounds, ready, dark]);

  // Fit the map: all of Haven, the way the game shows it. A phone fits it to the width between the words and the counts.
  const measure = useCallback(() => {
    const el = sceneEl.current;
    if (!el || !engine.current) return;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) return; // hidden while the plan prints
    const rel = (x) => { const b = x.getBoundingClientRect(); return { x: b.left - r.left, y: b.top - r.top, w: b.width, h: b.height }; };
    const wide = r.width >= 900;
    const bounds = [0.03, 0.075, 0.975, 0.935];
    const area = wide ? { x: r.width * 0.34, y: 60, w: r.width * 0.66 - 24, h: r.height - 60 - 172 } : rel(mapEl.current);
    const s = Math.min(area.w / (bounds[2] - bounds[0]), area.h / (bounds[3] - bounds[1]));
    const ox = area.x + (area.w - s * (bounds[2] - bounds[0])) / 2 - bounds[0] * s;
    const oy = area.y + (area.h - s * (bounds[3] - bounds[1])) / 2 - bounds[1] * s;
    el.style.setProperty("--head-h", `${headEl.current.getBoundingClientRect().height}px`);
    engine.current.resize(r.width, r.height, { s, ox, oy, wide }, { bins: rel(binsEl.current), spike: rel(spikeEl.current) });
    setBox((b) => (b && b.s === s && b.ox === ox && b.oy === oy ? b : { s, ox, oy, wide }));
  }, []);
  useLayoutEffect(() => {
    if (!ready) return;
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(sceneEl.current);
    ro.observe(mapEl.current);
    ro.observe(headEl.current);
    return () => ro.disconnect();
  }, [ready, measure, paid, touched, keys.length, box && 1, dark]);

  // ---- the hold ----
  const downAt = useRef(0);
  const press = (f) => {
    if (sound) { wake(); puff(); }
    downAt.current = performance.now();
    setResponse(f.response);
    setTouched(true);
    setLatched(false);
    setHeld(true);
  };
  const release = (f, wasLatched) => {
    if (!downAt.current) return;
    const quick = performance.now() - downAt.current < 260;
    downAt.current = 0;
    setHeld(false);
    if (quick) setLatched(!(wasLatched && active?.response === f.response)); // a tap toggles
  };
  const latchedRef = useRef(false);
  useEffect(() => {
    const letter = (e) => (e.key || "").toUpperCase();
    const pick = (e) => keys.slice(0, paid ? keys.length : 1).find((f) => haven.keys[f.response] === letter(e));
    const kd = (e) => {
      if (e.repeat || e.metaKey || e.ctrlKey || e.altKey || /^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName)) return;
      const f = pick(e);
      if (f) { latchedRef.current = latched; press(f); }
    };
    const ku = (e) => { const f = pick(e); if (f) release(f, latchedRef.current); };
    window.addEventListener("keydown", kd);
    window.addEventListener("keyup", ku);
    return () => { window.removeEventListener("keydown", kd); window.removeEventListener("keyup", ku); };
  });

  if (error)
    return (
      <main className="wait">
        <h1>What Stopped Them</h1>
        <p role="alert">The round counts could not be loaded. Check the connection.</p>
        <button className="plain" onClick={() => setTries(tries + 1)}>Try again</button>
      </main>
    );
  if (!pooled) return <main className="wait"><h1>What Stopped Them</h1><p>Loading the round counts.</p></main>;

  const mapName = cap(pooled.map);
  const pick = (id, k) => { setLead(""); setTeam(id); setPushKey(k || ""); setResponse(""); setLatched(false); setPlanOpen(false); setTouched(true); };
  // One of the named answers under the headline: move the scene to its push and put its key first.
  const goAnswer = (f) => { setPushKey(`${f.site}|${f.group}`); setLead(f.response); setResponse(f.response); setLatched(false); setPlanOpen(false); setPaid(false); };
  const goPush = (k) => { setLead(""); setPushKey(k); setResponse(""); setLatched(false); setPlanOpen(false); setPaid(false); setTouched(true); };
  const count = (v) => judgedAll.filter((f) => f.verdict === v).length;
  const heldUp = count("held up");
  const few = rows.length - judged.length;
  const shown = showFew ? rows : judged;
  const lineWords = line && t ? lineText(line, t.name, site) : "";
  const side = down ? "with" : "without";
  const drawn = sets?.[side] || [];
  const wins = drawn.filter((r) => r.w).length;
  const inBin = (b) => drawn.filter((r) => binOf(r) === b).length;
  const four = judgedAll.filter((f) => f.verdict === "held up").sort((a, b) => b.n_resp - a.n_resp);
  const luck = Math.round(judgedAll.length * 0.025); // a 95% range sits wholly below zero by luck about 1 time in 40
  const dates = counts?.dates;
  const name = active ? abilityName(active.response) : "";
  const shownKeys = paid || touched && keys.length === 1 ? keys : keys.slice(0, 1);
  // Counted from the points handed to the canvas: the team's rounds and the faint rounds under them.
  const offmap = [...(teamRounds || []), ...drawn].reduce((n, r) => n + r.p.filter((x) => !onImage(x)).length, 0);
  const teamHeld = teamRounds ? teamRounds.filter((r) => r.o === "held").length : 0;
  const hooks = teamRounds ? { "data-team-rounds": teamRounds.length, "data-team-held": teamHeld, "data-offmap": offmap, "data-left-out": teamPick.leftOut } : {};
  const openPlan = () => {
    setPlanOpen(true);
    setTouched(true);
    setTimeout(() => document.querySelector("[data-plan]")?.scrollIntoView({ behavior: reduced ? "auto" : "smooth" }), 60);
  };
  // Where the rounds come from, what a fair round is, and how far the result has been checked.
  // Every screen gets the sample. The rule and the luck sum follow it: beside the headline on a laptop, under the button on a phone.
  const newest = newestSummary(pooled.by_fold || [], day(pooled.rules.holdout_from), inWords);
  const newestHeld = four.filter((f) => foldOf(pooled, f)?.newest.verdict === "held up").length;
  const rule = (
    <>
      Each comparison uses only rounds with a full buy on both teams and matching numbers of players alive. {judgedAll.length} of
      the {pooled.fair.length} had {MIN_ROUNDS} such rounds on each side. Luck alone would pass about {luck} of those {judgedAll.length}, and
      we did not correct for that. {newest}
    </>
  );
  const otherSites = box ? Object.keys(pooled.sites) : [];

  return (
    <main className={planOpen ? "has-plan" : ""}>
      <section className={`scene ${down ? "is-down" : ""} ${paid ? "is-paid" : ""} ${touched ? "is-touched" : ""}`} ref={sceneEl}>
        <canvas ref={canvasEl} {...hooks} aria-label={`Minimap of ${mapName} with attacker runs on ${site} site`} role="img" />
        <div className="top">
          <span className="name">What Stopped Them</span>
          <span className="clockwrap"><small>Round clock</small><span className="clock" ref={clockEl}>1:40</span></span>
          <button className="sound" aria-pressed={sound} onClick={() => { if (!sound) wake(); setSound(!sound); }}>
            Sound {sound ? "on" : "off"}
          </button>
        </div>

        {otherSites.map((s) => {
          const top = allPushes.find((p) => p.site === s);
          if (s === site) return <span key={s} className="site here" style={{ left: box.ox + pooled.sites[s][0] * box.s, top: box.oy + pooled.sites[s][1] * box.s }}>{s}</span>;
          return top && box ? (
            <button key={s} className="site" style={{ left: box.ox + pooled.sites[s][0] * box.s, top: box.oy + pooled.sites[s][1] * box.s }} onClick={() => goPush(top.key)} aria-label={`Show pushes on ${s}`}>
              {s}
            </button>
          ) : null;
        })}

        {paid && active && (
          <div className={`verdict v-${active.verdict.replace(/ /g, "-")}`} data-verdict aria-live="polite">
            <strong>{VERDICT_WORDS[active.verdict][0]}</strong>
            <p>
              {name}: {VERDICT_WORDS[active.verdict][1]}. Round wins {gapText(active.win_gap, active.win_range)} points.{" "}
              {active.n_resp} rounds with, {active.n_none} without.
            </p>
            <p className="note">{newestNote(foldOf(pooled, active), day(pooled.rules.holdout_from))}</p>
          </div>
        )}

        <div className="low">
          <div className="fold">
            <div className="col">
            <div className="head">
              <div className="headtop" ref={headEl}>
                <div className="paint">
                  <h1>
                    {pooled.fair.length} answers <br />tried on {mapName}. <br />{NUMBER[heldUp] || heldUp} held up.
                    <span className="strap">{newestHeld ? `Newest rounds alone: ${(NUMBER[newestHeld] || String(newestHeld)).toLowerCase()} ${newestHeld === 1 ? "holds" : "hold"} up.` : "None confirmed on the newest rounds yet."}</span>
                  </h1>
                </div>
                <p className="sub">
                  {!c
                    ? "The round counts for this scene are not loaded, so nothing is drawn."
                    : <>For VALORANT coaches: <span className="p">see what stopped the opponent's favourite push.</span><span className="d">pick the opponent's favourite push and see what stopped it. An answer is one defender ability cast in the {pooled.rules.response_window_s} seconds before one attack on a bomb site.</span></>}
                  {c && !real && <b> {teamRounds ? "Thin lines" : "Lines"} drawn from counts.</b>}
                </p>
              </div>
              {counts && four.length > 0 && (
                <div className="four" data-four>
                  <p className="fourhead">
                    <span>The {NUMBER[four.length]?.toLowerCase() || four.length} that held up, by defender ability</span><span>Attack</span><span>Attackers won without it</span><span>with it</span><span>Rounds with it</span>
                  </p>
                  {four.map((f) => {
                    const r = counts.responses[`${f.site}|${f.group}|${f.response}`];
                    if (!r) return null;
                    const here = key === `${f.site}|${f.group}` && active?.response === f.response;
                    // A laptop row is a button that moves the scene there. A phone row is too short to tap, so it is plain text.
                    const Row = box?.wide ? "button" : "div";
                    return (
                      <Row key={`${f.site}${f.group}${f.response}`} className={`row ${here ? "on" : ""}`} {...(box?.wide ? { "aria-pressed": here, onClick: () => goAnswer(f) } : {})}>
                        <b>{shortName(f.response)}</b>
                        <span>{f.site}, {WHEN[f.group] || f.group}</span>
                        <span>{pct(r.without.attackers_won, r.without.n)}%</span>
                        <span>{pct(r.with.attackers_won, r.with.n)}%</span>
                        <span>{r.with.n}</span>
                      </Row>
                    );
                  })}
                </div>
              )}
              <p className="fine">
                {pooled.games} pro games{dates ? `, ${day(dates[0])} to ${day(dates[1])}` : ""}. <span className="p">Full-buy rounds.</span>
                <span className="d">{rule}</span>
              </p>
            </div>

            <div className="mapbox" ref={mapEl} />
            <p className="mapkey">
              <span className="lt">Black is floor, blue is wall.</span><span className="dk">Blue is floor, black is wall.</span>{" "}
              <i className="k thin" />{teamRounds ? `one fair round from any team, ${down ? `${shortName(active.response)} cast` : "no ability cast"}${real ? "" : ", not its real path"}` : real ? <>one round<span className="d">, the centre of its attackers</span></> : "one counted round, not its real path"}{" "}
              <i className="k thick" />{teamRounds ? `one ${t.name} round` : "average route"}{" "}
              {teamHeld > 0 && <><i className="k thick held" />a {t.name} round the defence held{" "}</>}
              <i className="k sq" />Spike planted{" "}
              <i className="k bar" />no plant{" "}
              <i className="k dot" />another site.{" "}
              <i className="k wedge" />the Spike (the bomb)<span className="d">, flat when the defence holds</span>.
            </p>

            <div className="tally">
              <p className="win">
                <b ref={pctEl}>0%</b>
                <span>
                  <strong>{down ? `With ${name.replace(/ \(.*/, "")}:` : "No defender ability:"}</strong> attackers won {wins} of {drawn.length} rounds.
                </span>
                <span className="spike" ref={spikeEl} />
              </p>
              <p className="ended">How those {drawn.length} rounds ended</p>
              <div className="groups">
                <p>Attackers won <b>{wins}</b></p>
                <p>Defenders won <b>{drawn.length - wins}</b></p>
              </div>
              <div className="stack">
                <div className="bins" ref={binsEl} />
              </div>
              <div className="groups">
                {[BINS.slice(0, 3), BINS.slice(3)].map((g) => (
                  <ol className="binnames" key={g[0]}>
                    {g.map((b) => (
                      <li key={b}><b>{inBin(b)}</b>{BIN_WORDS[b]}</li>
                    ))}
                  </ol>
                ))}
              </div>
            </div>
            </div>

          <div className="ctl">
          <div className="keys" role="group" aria-label={`Defender responses on ${site} site, ${groupWords(group, groups)}`}>
            {shownKeys.map((f, i) => {
              const on = down && active?.response === f.response;
              return (
                <button
                  key={f.response}
                  className={`key ${on ? "on" : ""} k-${f.verdict.replace(/ /g, "-")}`}
                  {...(i === 0 ? { "data-main": true } : {})}
                  aria-pressed={on}
                  onPointerDown={(e) => { e.currentTarget.setPointerCapture?.(e.pointerId); latchedRef.current = latched; press(f); }}
                  onPointerUp={() => release(f, latchedRef.current)}
                  onPointerCancel={() => { downAt.current = 0; setHeld(false); }}
                  onClick={(e) => { if (e.detail === 0) { setResponse(f.response); setTouched(true); setLatched(!(latched && active?.response === f.response)); } }}
                  onContextMenu={(e) => e.preventDefault()}
                >
                  <small>{paid ? VERDICT_WORDS[f.verdict][0] : <><span className="th">Press and hold</span><span className="kb">Hold {haven.keys[f.response]}, or press here</span></>}</small>
                  <b className="kb">{haven.keys[f.response] || "?"}</b>
                  <b className="th">{shortName(f.response)}</b>
                  <span><span className="th">{paid ? abilityName(f.response).replace(/.*\((.*)\)/, "$1") : "to compare"}</span><span className="kb">{abilityName(f.response)}</span></span>
                </button>
              );
            })}
          </div>

          <div className="acts">
            <label>
              <span className="sr">Opponent</span>
              <select value={t ? team : ""} onChange={(e) => pick(e.target.value, e.target.value ? teamPushes(cells, e.target.value, groups)[0]?.key : "")}>
                <option value="">Pick the opponent</option>
                {teams.map((x) => (
                  <option key={x.id} value={x.id}>{x.name} ({x.pushes} pushes)</option>
                ))}
              </select>
            </label>
            <button onClick={openPlan}>Print the plan</button>
          </div>
          </div>
          </div>
          <p className="fine below">{rule}</p>
        </div>
      </section>

      {(touched || wrongLink) && (
        <section className="more">
          {wrongLink && <p className="notice" role="alert">This link does not match a team or a push on {mapName}. Pick the opponent above.</p>}
          <div className="pick">
            <h2>{t ? `${t.name}: most common pushes` : "Every team: pushes with a verdict"}</h2>
            {t && <p className="small">Newest round on this map: {t.newest}</p>}
            <div className="pushes">
              {(t ? teamList : allPushes).map((p) => (
                <button key={p.key} data-push={p.key} className={p.key === key ? "on" : ""} onClick={() => (t ? pick(team, p.key) : goPush(p.key))}>
                  {p.site} site, {groupWords(p.group, groups)}
                  <b>{t ? `${p.n} rounds` : `${p.judged} judged`}</b>
                </button>
              ))}
            </div>
            <p className="small">A push is 3 attackers at a site, at least one of them on planting ground. The time is counted from the start of the round.</p>
          </div>

          <div className="table">
            <h2>Did it stop them? {site} site, {groupWords(group, groups)}</h2>
            {t && line && <p className="line" data-team-line data-n={line.n}>{lineWords}</p>}
            {teamRounds && (
              <p className="legend">
                <b>Thick: {teamPick.of ? `${teamRounds.length} of ${teamPick.of}` : teamRounds.length} {t.name} rounds</b> on this push{teamPick.of ? ", from the newest" : ""}{down ? ` with ${name} cast` : ""}. A square is a plant, a bar is no
                plant.{" "}
                {teamHeld > 0
                  ? `Yellow: the ${teamHeld} of them the defence held: no plant, and the attackers lost the round.`
                  : "None of them is a round the defence held, so none is yellow."}{" "}
                <b>Faint: {drawn.length} fair rounds from all teams</b> on the same push, only the ones {down ? `where ${name} was cast` : "with no defender ability"}{real ? "" : ", one line each from the counts, not their real paths"}.
                {teamPick.leftOut > 0 && ` ${teamPick.leftOut} ${teamPick.leftOut === 1 ? "point" : "points"} outside the map image ${teamPick.leftOut === 1 ? "is" : "are"} left out${teamPick.cut ? `, and ${teamPick.cut} ${teamPick.cut === 1 ? "round" : "rounds"} with them` : ""}.`}
              </p>
            )}
            {t && lanes === null && !teamRounds && (
              <p className="notice">
                This team's rounds are not connected for this push. The match data is licensed, so this link draws only each
                team's newest rounds on its most common push. The counts are real for every push.
              </p>
            )}
            {nextLine && <p className="line" data-next>{nextLine}</p>}
            {judged.length === 0 && <p className="small">No response has {MIN_ROUNDS} matched rounds on both sides of this push. Too few rounds to tell.</p>}
            {shown.length > 0 && (
              <table>
                <thead>
                  <tr><th>Defender response</th><th>Rounds, with and without</th><th>Attacker round win</th><th>Plant rate</th><th>Verdict</th></tr>
                </thead>
                <tbody>
                  {shown.map((f) => (
                    <tr
                      key={f.response}
                      data-response={f.response}
                      className={`${f.verdict === "no clear effect" ? "noise" : ""} ${f.verdict === "too few rounds" ? "few" : ""} ${f.verdict === "held up" ? "stop" : ""} ${down && f.response === active?.response ? "on" : ""}`}
                      onClick={() => {
                        if (f.verdict === "too few rounds") return;
                        const same = latched && f.response === active?.response;
                        setResponse(f.response); setLatched(!same);
                      }}
                    >
                      <td>{abilityName(f.response)}</td>
                      <td>{f.n_resp} with, {f.n_none} without</td>
                      <td>{f.verdict === "too few rounds" ? "not judged" : gapText(f.win_gap, f.win_range)}</td>
                      <td>{f.verdict === "too few rounds" ? "not judged" : gapText(f.plant_gap, f.plant_range)}</td>
                      <td><b>{VERDICT_WORDS[f.verdict][0]}</b><br /><span className="small">{VERDICT_WORDS[f.verdict][1]}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {few > 0 && (
              <label className="small">
                <input type="checkbox" checked={showFew} onChange={(e) => setShowFew(e.target.checked)} /> Also list the {few} responses
                with too few rounds to judge
              </label>
            )}
            <p className="small">The data gives where the caster stood, not where the ability landed. Click a row to hold that response on the map.</p>
            <details>
              <summary>How to read this</summary>
              <p className="small">
                Every team's rounds, in points, response minus no response. Below zero means the attackers did worse. The
                bracket is the range the true gap sits in 19 times out of 20. Only rounds where both teams had a full buy,
                a living defender was within {pooled.rules.near_radius_cm / 100} m of the site, and the same number of
                players were alive on each side. A response is a defender ability cast near the site in the{" "}
                {pooled.rules.response_window_s} seconds before the push arrives.
              </p>
              <p className="small">
                On the map each line is the centre of the living attackers, one point per 5 seconds, until 30 seconds after
                they reach the site, so a line can cut a corner the players walked around. A square is a plant on this
                site. A bar is no plant. Yellow marks a round the defence held. The picked team's held rounds are always yellow. The
                faint rounds of all teams turn yellow only while a response that passed the fair test is held. The smoke is never drawn at a spot, because the data does not prove where it landed. The large
                figure is the plain share of rounds the attackers won. The verdict uses the matched gap, so the two can
                differ by a few points. The clock shows the second each push arrived.
              </p>
              <p className="small">
                Across {mapName}, {judgedAll.length} responses had enough rounds: {count("held up")} held up, {count("only cut plants")} only
                cut plants, {count("went worse")} went worse and {count("no clear effect")} showed no clear effect.{" "}
                {pooled.fair.length - judgedAll.length} more had too few rounds. With this many comparisons, one or two can
                pass by luck. {newest}
              </p>
              <p className="small">
                The push rule is not exact. Two AI models each looked at 20 drawn rounds it had picked, and both called it right on 14.
                The usual doubt is a group split between two spots or still at the entrance.
              </p>
              <p className="small">
                Map shape, callout names and ability keys: valorant-api.com. Match data: GRID, {pooled.rounds.toLocaleString()} rounds
                from {pooled.games} games, built {pooled.built}. Sounds are made in the page.
              </p>
            </details>
            <button className="plain strong" onClick={() => (planOpen ? setPlanOpen(false) : openPlan())}>{planOpen ? "Hide the one-page plan" : "Open the one-page plan"}</button>
          </div>
        </section>
      )}
      {planOpen && push && <Plan pooled={pooled} t={t} push={push} rows={rows} line={lineWords} next={nextLine} />}
    </main>
  );
}
