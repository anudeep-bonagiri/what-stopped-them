-- Recount of the headline, in SQL. Open in DataGrip with a DuckDB data source, or run with the duckdb shell.
-- It needs a table or view called rounds, one row per push. On a machine that holds the build output:
--   create view rounds as select * from read_json_auto('web/public/local/rounds.json');
-- Steps, the same as wst/facts.py but written apart:
--   1. keep fair rounds: both teams on a full buy and a living defender near the site
--   2. per fold, push and response, compare rounds with the response against rounds with no response,
--      only inside layers with the same living player counts, combined with Cochran-Mantel-Haenszel weights
--   3. pick the headline on the older rounds (fold = 'tune'): the largest drop in attacker round wins
--      whose whole 95% range is below zero, with 20 or more matched rounds on each side
--   4. read that one response on the newest rounds (fold = 'holdout')
-- Returns one row: n_resp, n_none, win_gap, win_lo, win_hi on holdout, then the headline's name and its tune numbers.
with fair as (
  select fold, site, "group" as grp, att_alive, def_alive, responses, cast(attackers_won as integer) as won
  from rounds
  where buy = 'full' and def_buy = 'full' and def_near >= 1
),
with_response as (
  select f.fold, f.site, f.grp, u.response, f.att_alive, f.def_alive, f.won
  from fair f, unnest(f.responses) as u(response)
  where u.response <> 'none'
),
no_response as (
  select fold, site, grp, att_alive, def_alive, count(*) as n0, sum(won) as w0
  from fair
  where len(responses) = 1 and responses[1] = 'none'
  group by all
),
layers as (
  select w.fold, w.site, w.grp, w.response, w.att_alive, w.def_alive,
         count(*) as n1, sum(w.won) as w1, any_value(n.n0) as n0, any_value(n.w0) as w0
  from with_response w
  join no_response n using (fold, site, grp, att_alive, def_alive)
  group by all
),
weighted as (
  select *, n1 * n0 / (n1 + n0) as w, w1 / n1 as p1, w0 / n0 as p0 from layers
),
compared as (
  select fold, site, grp, response,
         cast(sum(n1) as integer) as n_resp, cast(sum(n0) as integer) as n_none,
         100 * sum(w * (p1 - p0)) / sum(w) as win_gap,
         100 * sqrt(sum(w * w * (p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0))) / sum(w) as se
  from weighted
  group by all
),
headline as (
  select site, grp, response, n_resp, n_none, win_gap, se
  from compared
  where fold = 'tune' and n_resp >= 20 and n_none >= 20 and win_gap + 1.96 * se < 0
  order by win_gap, site, grp, response
  limit 1
)
select coalesce(c.n_resp, 0) as n_resp,
       coalesce(c.n_none, 0) as n_none,
       round(c.win_gap, 1) as win_gap,
       round(c.win_gap - 1.96 * c.se, 1) as win_lo,
       round(c.win_gap + 1.96 * c.se, 1) as win_hi,
       h.site, h.grp as "group", h.response,
       h.n_resp as tune_n_resp, h.n_none as tune_n_none,
       round(h.win_gap, 1) as tune_win_gap,
       round(h.win_gap - 1.96 * h.se, 1) as tune_win_lo,
       round(h.win_gap + 1.96 * h.se, 1) as tune_win_hi
from headline h
left join compared c
  on c.fold = 'holdout' and c.site = h.site and c.grp = h.grp and c.response = h.response;
