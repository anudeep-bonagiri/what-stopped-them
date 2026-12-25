// Turn the flat count rows from pooled.json into the views the screen needs.
export const MIN_ROUNDS = 20;

export function toCells(pooled) {
  return pooled.cells.map(([team, site, bucket, buy, response, n, planted, turned_back, held, attackers_won, wiped]) => ({
    team, site, bucket, buy, response, n, planted, turned_back, held, attackers_won, wiped,
  }));
}

const zero = () => ({ n: 0, planted: 0, turned_back: 0, held: 0, wiped: 0, attackers_won: 0 });
const add = (a, c) => {
  for (const k of ["n", "planted", "turned_back", "held", "wiped", "attackers_won"]) a[k] += c[k];
  return a;
};

// A team's pushes, most common first.
export function favouritePushes(cells, team) {
  const by = new Map();
  for (const c of cells) {
    if (c.team !== team || c.response !== "any") continue;
    const key = `${c.site}|${c.bucket}|${c.buy}`;
    by.set(key, add(by.get(key) || { ...zero(), site: c.site, bucket: c.bucket, buy: c.buy, key }, c));
  }
  return [...by.values()].sort((a, b) => b.n - a.n);
}

// For one push: counts per response, pooled over every team, and the same for one team.
export function responsesFor(cells, push, team) {
  const all = new Map();
  const mine = new Map();
  for (const c of cells) {
    if (c.site !== push.site || c.bucket !== push.bucket || c.buy !== push.buy) continue;
    all.set(c.response, add(all.get(c.response) || zero(), c));
    if (c.team === team) mine.set(c.response, add(mine.get(c.response) || zero(), c));
  }
  const rows = [...all.entries()]
    .filter(([r]) => r !== "any")
    .map(([response, a]) => ({ response, all: a, team: mine.get(response) || zero() }))
    .sort((a, b) => (a.response === "none" ? -1 : b.response === "none" ? 1 : b.all.n - a.all.n));
  return { rows, any: { all: all.get("any") || zero(), team: mine.get("any") || zero() } };
}

export const pct = (a, n) => (n ? Math.round((100 * a) / n) : 0);

// Round clock runs down from 1:40. A push that arrives 15 seconds in shows as 1:25.
export function clock(secondsIn) {
  const left = Math.max(0, 100 - secondsIn);
  return `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
}
export const pushLabel = (p, step) =>
  `${p.site} site, ${clock(p.bucket)} to ${clock(p.bucket + step)}, ${p.buy === "full" ? "full buy" : "not a full buy"}`;

// The time group a 10 second step falls in, from the build's own cut points.
export function groupOf(bucket, groups) {
  const g = groups.find(([, lo, hi]) => bucket >= lo && (hi === null || bucket < hi));
  return g ? g[0] : null;
}
const signed = (x) => `${x > 0 ? "+" : ""}${x.toFixed(0)}`;
export const gapText = (gap, range) => `${signed(gap)} (${signed(range[0])} to ${signed(range[1])})`;
