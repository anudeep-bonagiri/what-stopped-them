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

// Whole points, the same rounding the check uses. A plain hyphen so the numbers copy cleanly.
export const signed = (x) => {
  const r = Math.round(x) || 0;
  return `${r > 0 ? "+" : ""}${r}`;
};
export const gapText = (g, range) => `${signed(g)} (${signed(range[0])} to ${signed(range[1])})`;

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
