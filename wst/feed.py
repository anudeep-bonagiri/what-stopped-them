"""Read one GRID VALORANT series feed and yield one plain record per round.

Positions come from the seriesState that rides on every event (ability, damage,
kill, pickup). There is no separate movement stream in the GRID feed, so a
"sample" exists only at moments when something happened.
"""
import csv
import json
import os
import pathlib
import sys
from datetime import datetime

import zstandard

DATA_DIR = pathlib.Path(
    os.environ.get("STL_DATA_DIR", pathlib.Path(__file__).resolve().parent.parent.parent / "stl-hackathon-2026-grid-starter")
)


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def read_jsonl_zst(path):
    with zstandard.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def valid_games(map_name=None):
    """Finished VALORANT games from meta/games.csv whose feed session GRID marks valid."""
    out = []
    games_csv = DATA_DIR / "meta" / "games.csv"
    if not games_csv.exists():
        sys.exit(f"The match data is missing: no {games_csv}. Clone cloud9esports/stl-hackathon-2026-grid-starter "
                 "next to this folder or set STL_DATA_DIR. The tests and the page build work without it.")
    with open(games_csv, newline="", encoding="utf-8") as f:
        for g in csv.DictReader(f):
            if g["title"] != "val" or g["finished"] != "True" or g["session_valid"] != "True":
                continue
            if map_name and g["map"] != map_name:
                continue
            out.append(g)
    return out


def load_supplement(series_id):
    """grid_event_id -> (x, y) caster position at the cast, where the supplement has a usable one."""
    path = DATA_DIR / "val-ability-supplements" / f"{series_id}.jsonl.zst"
    casts = {}
    if not path.exists():
        return casts
    for c in read_jsonl_zst(path):
        if not c.get("in_grid") or not c.get("grid_event_id"):
            continue
        q = c.get("quality")
        src = None
        if q == "ok" or q == "missing_after" or q == "missing_before":
            src = c.get("interpolated")
        elif q == "gap_exceeded":
            fb, fa = c.get("frame_before"), c.get("frame_after")
            src = fb if fb and (not fa or abs(fb["offset_ms"]) <= abs(fa["offset_ms"])) else fa
        if src and src.get("position"):
            casts[c["grid_event_id"]] = (src["position"]["x"], src["position"]["y"])
    return casts


def _game_state(event, game_id):
    for g in (event.get("seriesState") or {}).get("games") or []:
        if g.get("id") == game_id:
            return g
    return None


def rounds(series_id, want_games=None):
    """Yield round records for one series. want_games: set of game ids to keep (None keeps all)."""
    supp = load_supplement(series_id)
    game_id = None
    cur = None  # the round being recorded
    path = DATA_DIR / "val" / f"events_{series_id}_grid.jsonl.zst"
    for env in read_jsonl_zst(path):
        t_abs = ts(env["occurredAt"])
        for e in env["events"]:
            typ = e["type"]
            if typ == "game-started-round":
                game_id = e["actor"]["id"]
                cur = None
                continue
            if game_id is None or (want_games is not None and game_id not in want_games):
                continue
            if typ == "round-ended-freezetime":
                g = _game_state(e, game_id)
                if not g:
                    continue
                teams, side_of = {}, {}
                for tm in g["teams"]:
                    teams[tm["side"]] = {"id": tm["id"], "name": tm["name"], "loadout": tm.get("loadoutValue", 0)}  # both sides
                    for p in tm["players"]:
                        side_of[p["id"]] = tm["side"]
                if "attacker" not in teams or "defender" not in teams:
                    continue
                cur = {
                    "series": series_id, "game": game_id, "round": e["actor"]["id"],
                    "map": g["map"]["name"], "t0": t_abs, "date": env["occurredAt"][:10],
                    "attacker": teams["attacker"], "defender": teams["defender"],
                    "side_of": side_of, "dead": {}, "life": [], "samples": [], "casts": [], "plant": None,
                    "winner": None, "win_type": None,
                }
            if cur is None:
                continue
            t = round(t_abs - cur["t0"], 2)
            if typ in ("player-killed-player", "player-selfkilled-player", "player-teamkilled-player"):
                cur["dead"][e["target"]["id"]] = t
                cur["life"].append((t, e["target"]["id"], False))
            elif typ in ("player-revived-player", "player-selfrevived-player"):
                cur["dead"].pop(e["target"]["id"], None)
                cur["life"].append((t, e["target"]["id"], True))
            g = _game_state(e, game_id)
            if g and g.get("teams"):
                pos = {}
                for tm in g["teams"]:
                    for p in tm.get("players") or []:
                        xy = p.get("position")
                        if xy and p["id"] not in cur["dead"]:
                            pos[p["id"]] = (round(xy["x"]), round(xy["y"]))
                if pos:
                    cur["samples"].append((t, pos))
            if typ == "player-used-ability":
                a = e["actor"]
                xy = supp.get(e["id"])
                exact = xy is not None
                if xy is None:
                    p = (a["state"].get("game") or {}).get("position")
                    xy = (p["x"], p["y"]) if p else None
                if xy:
                    cur["casts"].append({
                        "t": t, "player": a["id"], "side": cur["side_of"].get(a["id"]),
                        "ability": e["target"]["id"], "x": round(xy[0]), "y": round(xy[1]), "exact": exact,
                    })
            elif typ == "player-completed-plantBomb" and cur["plant"] is None:
                p = (e["actor"]["state"].get("game") or {}).get("position")
                if p:
                    cur["plant"] = {"t": t, "x": round(p["x"]), "y": round(p["y"])}
            elif typ == "team-won-round":
                cur["winner"] = e["actor"]["state"].get("side")
                cur["win_type"] = ((e["actor"].get("stateDelta") or {}).get("round") or {}).get("winType")
                done, cur = cur, None
                del done["dead"]
                yield done
