"""core: the fair comparison runs on every real Haven round and at least one response survives it.

Contract (what `make build` must write):
  web/public/local/rounds.json  one row per round with a push, keys in fairmath.ROW_KEYS. Stays on this Mac.
     outcome: planted | turned_back | held (defence won, no plant) | wiped (attackers won with no plant)
     group: the time group of the push, at most 3 per map. fold: "tune" or "holdout" (newest series by date).
  web/public/pooled.json "fair": [{site, group, response, n_resp, n_none, win_gap, win_range:[lo,hi],
     plant_gap, plant_range:[lo,hi], verdict}], one per response per push, all teams, both folds.
Exit 0 only when the rows obey the rules, the page's numbers equal a recount here, and one verdict is
"held up" or "only cut plants". If none survives, the idea changes in docs/DECISIONS.md before more is built.
Run: .venv/bin/python checks/core.py
"""
import sys

import fairmath as fm


def fail(expected, saw):
    print(f"core FAIL: expected {expected}; saw {saw}")
    sys.exit(1)


if not fm.ROUNDS.exists():
    fail("web/public/local/rounds.json from `make build`, one row per push with outcome split into held and wiped",
         "no such file (today's build writes paths.json, where 378 of 1,772 'held' rounds are attacker wins)")
rows = fm.load(fm.ROUNDS)
pooled = fm.load(fm.POOLED)
missing = [k for k in fm.ROW_KEYS if k not in rows[0]]
if missing:
    fail("every row to carry " + ", ".join(fm.ROW_KEYS), "missing " + ", ".join(missing))
if len(rows) != pooled.get("rounds_with_push"):
    fail(f"rounds.json and pooled.json from the same build ({pooled.get('rounds_with_push')} rows)", len(rows))

# the rows come from the real feed: replay three real series through the pipeline and compare
sys.path.insert(0, str(fm.ROOT))
from wst import build, feed  # noqa: E402

by_series = {}
for g in feed.valid_games(pooled["map"]):
    by_series.setdefault(g["series_id"], set()).add(g["game_id"])
index = {(str(r["series"]), str(r["game"]), str(r["round"])): r for r in rows}
replayed = 0
for sid in sorted(by_series)[:3]:
    _, _, fresh, err = build.one_series((sid, by_series[sid], pooled["map"]))
    if err:
        fail(f"series {sid} to read", err)
    for f in fresh:
        old = index.get((str(f["series"]), str(f["game"]), str(f["round"])))
        same = old and all(old[k] == f[k] for k in ("site", "outcome", "att_alive", "def_alive", "def_near", "def_buy"))
        if not same:
            fail(f"round {f['series']}/{f['round']} in rounds.json to equal a fresh read of the feed", old)
        replayed += 1
if not replayed:
    fail("at least one real round replayed from the feed", 0)

bad = [r for r in rows if r["outcome"] not in ("planted", "turned_back", "held", "wiped")]
if bad:
    fail("outcomes planted, turned_back, held or wiped", bad[0]["outcome"])
held_won = sum(r["outcome"] == "held" and r["attackers_won"] for r in rows)
wiped_lost = sum(r["outcome"] == "wiped" and not r["attackers_won"] for r in rows)
if held_won or wiped_lost or not any(r["outcome"] == "wiped" for r in rows):
    fail("0 held rounds won by attackers, 0 wiped rounds lost by them, and some wiped rounds",
         f"{held_won} held and won, {wiped_lost} wiped and lost")
if any(not (0 <= r["def_near"] <= r["def_alive"] <= 5 and 1 <= r["att_alive"] <= 5) for r in rows):
    fail("0 <= def_near <= def_alive <= 5 and 1 <= att_alive <= 5 on every row", "a row outside that")
groups = {r["group"] for r in rows}
if len(groups) > 3:
    fail("at most 3 time groups", sorted(groups))
tune = [r["date"] for r in rows if r["fold"] == "tune"]
hold = [r["date"] for r in rows if r["fold"] == "holdout"]
share = len(hold) / len(rows)
if not tune or not hold or min(hold) < max(tune) or not 0.25 <= share <= 0.5:
    fail("holdout = the newest 25% to 50% of rounds by date, no overlap with tune", f"holdout share {share:.2f}")

fair = [r for r in rows if fm.is_fair(r)]
listed = {(f["site"], f["group"], f["response"]): f for f in pooled.get("fair") or []}
if not listed:
    fail('a "fair" list in pooled.json', "none")
survivors, checked = [], 0
for (site, group), rs in fm.pushes_of(fair).items():
    for resp in fm.all_responses(rs):
        win, plant = fm.matched(rs, resp, "attackers_won"), fm.matched(rs, resp, "planted")
        v = fm.verdict(win, plant)
        f = listed.get((site, group, resp))
        if v == "too few rounds" and not f:
            continue
        if not f:
            fail(f"pooled.json fair to list {site} {group} {resp} ({win[0]} against {win[1]} matched rounds)", "missing")
        saw = (f["n_resp"], f["n_none"], f["win_gap"], *f["win_range"], f["plant_gap"], *f["plant_range"])
        want = (win[0], win[1], win[2], win[3], win[4], plant[2], plant[3], plant[4])
        if any(abs(a - b) > 0.6 for a, b in zip(saw, want)) or f["verdict"] != v:
            fail(f"{site} {group} {resp}: {[round(x, 1) for x in want]} {v}", f"{list(saw)} {f['verdict']}")
        checked += 1
        if v in ("held up", "only cut plants"):
            survivors.append(f"{resp} on {site} {group}: {v}, round win {win[2]:+.0f} pts ({win[3]:+.0f} to {win[4]:+.0f}), "
                             f"plants {plant[2]:+.0f} pts, {win[0]} against {win[1]} rounds")
# what the page says about the older and the newest rounds alone, recounted here
for b in pooled.get("by_fold") or fail('a "by_fold" list in pooled.json', "none"):
    for fold, name in (("tune", "older"), ("holdout", "newest")):
        rs = [r for r in fair if r["fold"] == fold and (r["site"], r["group"]) == (b["site"], b["group"])]
        win, plant = fm.matched(rs, b["response"], "attackers_won"), fm.matched(rs, b["response"], "planted")
        saw = (b[name]["n_resp"], b[name]["n_none"], b[name]["win_gap"], *b[name]["win_range"])
        if any(abs(x - y) > 0.6 for x, y in zip(saw, win)) or b[name]["verdict"] != fm.verdict(win, plant):
            fail(f"{b['response']} on {b['site']} {b['group']}, {name} rounds alone: {[round(x, 1) for x in win]} {fm.verdict(win, plant)}", f"{list(saw)} {b[name]['verdict']}")
if not survivors:
    fail("at least one response whose gap survives the fair test",
         f"0 of {checked}. No gap survives: change the idea in docs/DECISIONS.md before building more")
print(f"core PASS: {len(fair)} fair rounds of {len(rows)}, {replayed} replayed from the feed, {checked} comparisons "
      f"equal the recount, {len(survivors)} survive. First: {survivors[0]}")
