"""Run the push rules over every valid game on one map.

Writes:
  web/public/pooled.json       counts only, safe to publish
  web/public/local/paths.json  one line per round, stays on this machine (git-ignored)
Usage: python -m wst.build haven
"""
import collections
import datetime
import json
import multiprocessing
import pathlib
import sys

from . import feed, maps, pushes

ROOT = pathlib.Path(__file__).resolve().parent.parent
PATH_SECONDS_AFTER = 30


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
    cells = pushes.pool(rows)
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
            "response_radius_cm": pushes.RESPONSE_RADIUS, "response_window_s": pushes.RESPONSE_WINDOW,
            "bucket_s": pushes.BUCKET, "full_buy_loadout": pushes.FULL_BUY,
        },
        "minimap": m["displayIcon"],
        "sites": {s: list(maps.to_minimap(m, *xy)) for s, xy in m["sites"].items()},
        "teams": teams,
        "columns": ["team", "site", "bucket", "buy", "response", "n", "planted", "turned_back", "held", "attackers_won"],
        "cells": [list(k) + [c["n"], c["planted"], c["turned_back"], c["held"], c["attackers_won"]]
                  for k, c in sorted(cells.items())],
    }
    out = ROOT / "web" / "public"
    (out / "local").mkdir(parents=True, exist_ok=True)
    (out / "pooled.json").write_text(json.dumps(pooled, separators=(",", ":")) + "\n")
    paths = [{k: r[k] for k in ("team", "site", "bucket", "buy", "responses", "outcome", "attackers_won", "path")}
             for r in rows]
    (out / "local" / "paths.json").write_text(json.dumps(paths, separators=(",", ":")) + "\n")
    print(f"{map_name}: {len(games)} games, {n_rounds} rounds, {len(rows)} with a push, "
          f"{len(failed)} series failed to read")
    for f in failed[:5]:
        print("  failed:", f)
    return rows


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "haven")
