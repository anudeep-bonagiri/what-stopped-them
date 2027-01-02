"""Run the push rules over every valid game on one map.

Writes:
  web/public/pooled.json        counts only, plus "fair": each response against no response in fair rounds
  web/public/teams.json         a small excerpt the public page may draw: each team's newest rounds on its most common push
  web/public/local/rounds.json  one row per round with a push, stays on this machine (git-ignored)
  web/public/local/paths.json   one drawn line per round, stays on this machine (git-ignored)
Usage: python -m wst.build haven
"""
import collections
import datetime
import json
import multiprocessing
import pathlib
import sys

from . import fair, feed, maps, pushes

ROOT = pathlib.Path(__file__).resolve().parent.parent
PATH_SECONDS_AFTER = 30
TEAM_ROUNDS = 8  # how many rounds of one team the public excerpt may hold
ROUND_KEYS = ("series", "game", "round", "date", "fold", "team", "site", "t", "group", "buy", "def_buy",
              "att_alive", "def_alive", "def_near", "responses", "outcome", "attackers_won", "next", "next_planted")


def one_series(args):
    series_id, game_ids, map_name = args
    m = maps.load()[map_name]
    sites = m["sites"]
    rows, n_rounds = [], 0
    try:
        seen = {}
        for rnd in feed.rounds(series_id, game_ids):
            if rnd["map"] != map_name or not rnd["winner"]:
                continue
            seen[(rnd["game"], rnd["round"])] = rnd  # a replayed round replaces the earlier one
        for rnd in seen.values():
            n_rounds += 1
            row = pushes.describe(rnd, sites)
            if row:
                path = pushes.centroid_path(rnd, row["t"] + PATH_SECONDS_AFTER)
                row["path"] = [[round(v, 3) for v in maps.to_minimap(m, x, y)] for x, y in path]
                rows.append(row)
    except Exception as err:
        return series_id, 0, [], repr(err)
    return series_id, n_rounds, rows, None


def unread(n_rounds, failed, n_series):
    """Why these results must not replace the counts already on disk, or None when every series was read."""
    if failed:
        return (f"{len(failed)} of {n_series} series could not be read, first: {failed[0][0]} ({failed[0][1]}). "
                "Nothing was written.")
    if not n_rounds:
        return f"No rounds were read from {n_series} series. Nothing was written."
    return None


def team_rounds(rows, how_many=TEAM_ROUNDS):
    """The excerpt for the public page, rows in date order. Each team's newest rounds on its most common push: how the round
    ended, who won it, the centre of the living attackers every 5 seconds and the defender abilities cast.
    No match, round, date or player is in it, and points outside the map image are left out."""
    by_team = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        by_team[r["team"]][f"{r['site']}|{r['group']}"].append(r)
    out = {}
    for team, by_push in sorted(by_team.items()):
        push, rs = min(by_push.items(), key=lambda kv: (-len(kv[1]), kv[0]))  # the order the page lists them in
        out[team] = {"push": push, "of": len(rs), "rounds": [
            [r["outcome"], int(r["attackers_won"]), [p for p in r["path"] if 0 <= p[0] <= 1 and 0 <= p[1] <= 1],
             [x for x in r["responses"] if x != "none"]] for r in rs[-how_many:]]}
    return out


def main(map_name):
    games = feed.valid_games(map_name)
    by_series = collections.defaultdict(set)
    for g in games:
        by_series[g["series_id"]].add(g["game_id"])
    jobs = [(sid, gids, map_name) for sid, gids in sorted(by_series.items())]
    with multiprocessing.Pool() as p:
        results = p.map(one_series, jobs, chunksize=4)
    rows, n_rounds, failed = [], 0, []
    for sid, n, rs, err in results:
        n_rounds += n
        rows += rs
        if err:
            failed.append([sid, err])
    if why := unread(n_rounds, failed, len(jobs)):
        sys.exit(why)
    odd = [r for r in rows if not (0 <= r["def_near"] <= r["def_alive"] <= 5 and 1 <= r["att_alive"] <= 5)]
    if odd:
        sys.exit(f"{len(odd)} rounds have living player counts outside 0 to 5, first: "
                 f"{odd[0]['series']} {odd[0]['round']}. Fix the count before reading any number.")
    rows.sort(key=lambda r: (r["date"], str(r["series"]), str(r["game"]), str(r["round"])))
    cut = fair.split_folds(rows)
    fair_rows = [r for r in rows if fair.is_fair(r)]
    fair_table = fair.table(rows)
    cells = pushes.pool(rows)
    went = pushes.pool_next(rows)
    if sum(c["n"] for c in went.values()) != sum(r["outcome"] == "turned_back" for r in rows):
        sys.exit("The rounds that went to another site do not add up to the rounds that turned back. Nothing was written.")
    teams = {}
    for r in rows:
        t = teams.setdefault(r["team"], {"name": r["team_name"], "newest": r["date"], "pushes": 0})
        t["pushes"] += 1
        if r["date"] >= t["newest"]:
            t["newest"], t["name"] = r["date"], r["team_name"]
    m = maps.load()[map_name]
    pooled = {
        "map": map_name,
        "built": datetime.date.today().isoformat(),
        "games": len(games), "series": len(jobs), "series_failed": len(failed),
        "rounds": n_rounds, "rounds_with_push": len(rows),
        "rules": {
            "arrive_radius_cm": pushes.ARRIVE_RADIUS, "arrive_count": pushes.ARRIVE_COUNT,
            "on_site_radius_cm": pushes.ON_SITE_RADIUS, "on_site_count": pushes.ON_SITE_COUNT,
            "response_radius_cm": pushes.RESPONSE_RADIUS, "response_window_s": pushes.RESPONSE_WINDOW,
            "bucket_s": pushes.BUCKET, "full_buy_loadout": pushes.FULL_BUY,
            "near_radius_cm": pushes.NEAR_RADIUS, "groups": [list(g) for g in pushes.GROUPS],
            "min_rounds": fair.MIN_ROUNDS, "holdout_from": cut,
        },
        "fair_rounds": len(fair_rows),
        "outcomes": dict(collections.Counter(r["outcome"] for r in rows)),
        "fair": fair_table,
        "by_fold": fair.by_fold(rows, fair_table),
        "minimap": m["displayIcon"],
        "sites": {s: list(maps.to_minimap(m, *xy)) for s, xy in m["sites"].items()},
        "teams": teams,
        "columns": ["team", "site", "bucket", "buy", "response", "n", "planted", "turned_back", "held", "attackers_won", "wiped"],
        "cells": [list(k) + [c["n"], c["planted"], c["turned_back"], c["held"], c["attackers_won"], c["wiped"]]
                  for k, c in sorted(cells.items())],
        "next_columns": ["team", "site", "group", "next", "n", "planted"],
        "next": [list(k) + [c["n"], c["planted"]] for k, c in sorted(went.items())],
    }
    out = ROOT / "web" / "public"
    (out / "local").mkdir(parents=True, exist_ok=True)
    (out / "pooled.json").write_text(json.dumps(pooled, separators=(",", ":")) + "\n")
    (out / "teams.json").write_text(json.dumps(team_rounds(rows), separators=(",", ":")) + "\n")
    paths = [{k: r[k] for k in ("team", "site", "bucket", "buy", "responses", "outcome", "attackers_won", "path")}
             for r in rows]
    (out / "local" / "paths.json").write_text(json.dumps(paths, separators=(",", ":")) + "\n")
    rounds = [{k: r[k] for k in ROUND_KEYS} for r in rows]
    (out / "local" / "rounds.json").write_text(json.dumps(rounds, separators=(",", ":")) + "\n")
    print(f"{map_name}: {len(games)} games, {n_rounds} rounds, {len(rows)} with a push, "
          f"{len(failed)} series failed to read")
    for f in failed[:5]:
        print("  failed:", f)
    n = collections.Counter(r["outcome"] for r in rows)
    print(f"what happened next: {n['planted']} planted, {n['turned_back']} turned back, "
          f"{n['held']} defence held, {n['wiped']} attackers wiped the defence with no plant")
    print(f"fair rounds (both teams full buy, a living defender within {pushes.NEAR_RADIUS // 100} m): "
          f"{len(fair_rows)} of {len(rows)}. Newest rounds held out from {cut}: "
          f"{sum(r['fold'] == 'holdout' for r in rows)}")
    print("each response against no response, same living player counts, gap in points with its 95% range")
    print("(negative = attackers did worse). Responses under "
          f"{fair.MIN_ROUNDS} matched rounds on either side are left out here:")
    for line in fair.report(fair_table):
        print(line)
    kept = collections.Counter(f["verdict"] for f in fair_table)
    print("verdicts:", ", ".join(f"{kept[v]} {v}" for v in
                                 ("held up", "only cut plants", "went worse", "no clear effect", "too few rounds")))
    return rows


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "haven")
