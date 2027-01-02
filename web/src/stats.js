// Turn the flat count rows from pooled.json into the views the screen needs.
export const MIN_ROUNDS = 20;

export function toCells(pooled) {
  return pooled.cells.map(([team, site, bucket, buy, response, n, planted, turned_back, held, attackers_won, wiped]) => ({
    team, site, bucket, buy, response, n, planted, turned_back, held, attackers_won, wiped,
  }));
}

const KEYS = ["n", "planted", "turned_back", "held", "wiped", "attackers_won"];
const zero = () => ({ n: 0, planted: 0, turned_back: 0, held: 0, wiped: 0, attackers_won: 0 });
const add = (a, c) => {
  for (const k of KEYS) a[k] += c[k];
  return a;
};

// The time group a 10 second step falls in, from the build's own cut points.
export function groupOf(bucket, groups) {
  const g = groups.find(([, lo, hi]) => bucket >= lo && (hi === null || bucket < hi));
  return g ? g[0] : null;
}

// 'mid' -> 'middle, 20 to 40 s in', from the build's own cut points.
export function groupWords(group, groups) {
  const g = groups.find(([name]) => name === group);
  if (!g) return group;
  const [, lo, hi] = g;
  const name = { early: "early", mid: "middle", late: "late" }[group] || group;
  return `${name}, ${lo === 0 ? `first ${hi} s` : hi === null ? `after ${lo} s` : `${lo} to ${hi} s in`}`;
}

// A team's pushes, most common first. A push is a site plus a time group. Counts every buy; `full` counts attacker full buys.
export function teamPushes(cells, team, groups) {
  const by = new Map();
  for (const c of cells) {
    if (c.team !== team || c.response !== "any") continue;
    const group = groupOf(c.bucket, groups);
    const key = `${c.site}|${group}`;
    const p = by.get(key) || { ...zero(), site: c.site, group, key, full: 0 };
    add(p, c);
    if (c.buy === "full") p.full += c.n;
    by.set(key, p);
  }
  return [...by.values()].sort((a, b) => b.n - a.n || (a.key < b.key ? -1 : 1));
}

export const pct = (a, n) => (n ? Math.round((100 * a) / n) : 0);

// Gap between two shares in points, with the range the true gap sits in 99 times out of 100.
// Wider than the usual 95% on purpose: the page makes this comparison for every team and push.
function gap(a, an, b, bn) {
  const p = a / an;
  const q = b / bn;
  const half = 2.576 * Math.sqrt((p * (1 - p)) / an + (q * (1 - q)) / bn);
  return { gap: 100 * (p - q), lo: 100 * (p - q - half), hi: 100 * (p - q + half) };
}

// How one team differs from all other teams on a push, attacker full buys only.
// Under MIN_ROUNDS team rounds on the push it widens to the whole site, and under MIN_ROUNDS there it says too few.
export function teamLine(cells, team, push, groups) {
  const sum = (mine, wholeSite) => {
    const s = zero();
    for (const c of cells) {
      if (c.response !== "any" || c.buy !== "full" || c.site !== push.site) continue;
      if ((c.team === team) !== mine) continue;
      if (!wholeSite && groupOf(c.bucket, groups) !== push.group) continue;
      add(s, c);
    }
    return s;
  };
  let scope = "push";
  let t = sum(true, false);
  if (t.n < MIN_ROUNDS) {
    const wide = sum(true, true);
    if (wide.n < MIN_ROUNDS) return { n: t.n, siteN: wide.n, few: true };
    t = wide;
    scope = "site";
  }
  const o = sum(false, scope === "site");
  if (o.n < MIN_ROUNDS) return { n: t.n, siteN: t.n, few: true };
  return {
    n: t.n, few: false, scope, team: t, others: o,
    plant: gap(t.planted, t.n, o.planted, o.n),
    win: gap(t.attackers_won, t.n, o.attackers_won, o.n),
  };
}

// Where a push went when it did not plant: how many of those rounds reached another site, and which one.
// Every buy counts, like the push list. With no team it is every team's rounds.
export function wentNext(pooled, cells, team, push, groups) {
  const count = (mine) => {
    const o = { missed: 0, moved: 0, planted: 0, to: [] };
    for (const c of cells)
      if (c.response === "any" && c.site === push.site && groupOf(c.bucket, groups) === push.group && mine(c.team)) o.missed += c.n - c.planted;
    const by = {};
    for (const [id, site, group, to, n, planted] of pooled.next || []) {
      if (site !== push.site || group !== push.group || !mine(id)) continue;
      by[to] = (by[to] || 0) + n;
      o.moved += n;
      o.planted += planted;
    }
    o.to = Object.entries(by).sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1));
    return o;
  };
  const all = count(() => true);
  return team ? { ...count((id) => id === team), all } : { ...all, all: null };
}

// The other sites a push went to when it did not plant. Counts first, and no habit is claimed under the round floor.
export function nextText(w, name) {
  const s = (n) => (n === 1 ? "round" : "rounds");
  if (!w.missed) return `${name || "Every team"} planted every time on this push, so there is no next move to show.`;
  const to = w.to.map(([site, n]) => `${site} ${n}`).join(", ");
  const rest = w.missed - w.moved;
  const moved = `${w.moved} of ${w.missed} ${s(w.missed)}${to ? ` (${to})` : ""}`;
  const main = `When this push did not plant, ${name || "attackers"} went to another site in ${moved}${w.moved ? ` and planted there in ${w.planted}` : ""}.${rest ? ` In ${w.moved ? `the other ${rest}` : "all of them"}, no group of three arrived at another site.` : ""}`;
  if (!w.all) return main;
  const base = ` Every team: ${w.all.moved} of ${w.all.missed} (${pct(w.all.moved, w.all.missed)}%).`;
  return main + base + (w.missed < MIN_ROUNDS ? " Too few rounds to tell if that is a habit." : "");
}

// Whole points, the same rounding the check uses. A plain hyphen so the numbers copy cleanly.
export const signed = (x) => {
  const r = Math.round(x) || 0;
  return `${r > 0 ? "+" : ""}${r}`;
};
export const gapText = (g, range) => `${signed(g)} (${signed(range[0])} to ${signed(range[1])})`;

// The same answer on the older or the newest rounds alone: {older, newest}, each with its round counts and verdict.
export const foldOf = (pooled, f) => (f && pooled?.by_fold?.find((b) => b.site === f.site && b.group === f.group && b.response === f.response)) || null;

// One answer on the newest rounds alone, in one sentence. No verdict is claimed under the round floor.
export function newestNote(fold, from) {
  if (!fold) return "";
  const n = fold.newest;
  const on = `On the newest rounds alone (from ${from})`;
  if (n.verdict === "too few rounds") return `${on}: too few to judge, ${n.n_resp} with and ${n.n_none} without.`;
  return `${on}: ${n.verdict === fold.all ? `${n.verdict} again` : n.verdict}, ${n.n_resp} with and ${n.n_none} without.`;
}

// The answers that held up on all rounds, looked at on the newest rounds alone. Those rounds are inside the whole,
// so this says how recent a result is. It is not a second test, and the older rounds are named when they say less.
export function newestSummary(folds, from, name) {
  const held = folds.filter((b) => b.all === "held up");
  const again = held.filter((b) => b.newest.verdict === "held up");
  if (!again.length) return `None of them is confirmed on the newest rounds alone (from ${from}).`;
  const rest = held.filter((b) => b.newest.verdict !== "held up");
  const few = rest.filter((b) => b.newest.verdict === "too few rounds").length;
  const weak = again.filter((b) => b.older.verdict !== "held up");
  return [
    `On the newest rounds alone (from ${from}), ${again.map(name).join(" and ")} ${again.length === 1 ? "holds" : "hold"} up too.`,
    weak.length ? `On the older rounds alone ${weak.length === 1 && weak[0].older.verdict === "only cut plants" ? "it only cut plants" : "the round win gap was not clear"}.` : "",
    rest.length ? `The other ${rest.length} ${few === rest.length ? `have under ${MIN_ROUNDS} newest rounds, too few to judge` : "do not"}.` : "",
  ].filter(Boolean).join(" ");
}

const ORDER = ["held up", "only cut plants", "went worse", "no clear effect", "too few rounds"];
// Fair test rows for one push, strongest verdict first.
export function fairRows(fair, site, group) {
  return fair
    .filter((f) => f.site === site && f.group === group)
    .sort((a, b) => ORDER.indexOf(a.verdict) - ORDER.indexOf(b.verdict) || a.win_gap - b.win_gap);
}

// Pick at most `max` items spread evenly through the list, the same ones every time.
export function evenSample(list, max) {
  if (list.length <= max) return list;
  const out = [];
  for (let i = 0; i < max; i++) out.push(list[Math.floor((i * list.length) / max)]);
  return out;
}
