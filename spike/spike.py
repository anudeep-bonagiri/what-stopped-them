"""Spike: read one real GRID VALORANT series and print what the idea rests on.

Run: make spike
Needs the hackathon data cloned next to this project (or STL_DATA_DIR set).
No key is needed for the data or for valorant-api.com.
"""
import io
import pathlib
import statistics
import sys
import time
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from wst import feed, maps  # noqa: E402

MAP = "haven"
OUT = pathlib.Path(__file__).resolve().parent / "out"


def main():
    start = time.time()
    if not (feed.DATA_DIR / "val" / "series.csv").exists():
        print(f"MISSING: hackathon data not found at {feed.DATA_DIR}. Clone "
              "github.com/cloud9esports/stl-hackathon-2026-grid-starter next to this project or set STL_DATA_DIR.")
        return 2
    games = feed.valid_games(MAP)
    g = max(games, key=lambda r: r["started_at"])
    sid = g["series_id"]
    print(f"series {sid}, map {MAP}, started {g['started_at'][:10]}, {g['team1_name']} vs {g['team2_name']}")

    rounds = list(feed.rounds(sid, {g["game_id"]}))
    first_value = time.time() - start
    print(f"rounds read: {len(rounds)} (meta says {int(g['team1_score']) + int(g['team2_score'])}); "
          f"first real value after {first_value:.1f}s")

    # 1. positions: how often does a player's position change during the live round
    counts, gaps = [], []
    for r in rounds:
        seen = {}
        for t, pos in r["samples"]:
            for pid, xy in pos.items():
                lst = seen.setdefault(pid, [])
                if not lst or lst[-1][1] != xy:
                    lst.append((t, xy))
        for lst in seen.values():
            counts.append(len(lst))
            gaps += [b[0] - a[0] for a, b in zip(lst, lst[1:])]
    q = statistics.quantiles(gaps, n=10)
    print(f"1. positions: {statistics.median(counts):.0f} updates per player per round (median). "
          f"Gap between updates: median {statistics.median(gaps):.1f}s, 9 in 10 under {q[8]:.1f}s. "
          "They ride on events (ability, damage, kill), there is no steady movement stream.")

    # 2. ability casts
    casts = [c for r in rounds for c in r["casts"]]
    exact = sum(c["exact"] for c in casts)
    print(f"2. ability casts: {len(casts)} in this map, all with a time and a caster position. "
          f"{exact} use the supplement's position at the cast. One cast: {casts[len(casts) // 2]}")
    print("   landing spot: not in the data. The supplement README says so in its caveats.")

    # 3. round winner
    wins = [(r["winner"], r["win_type"]) for r in rounds]
    print(f"3. round winner: present on {sum(1 for w in wins if w[0])} of {len(rounds)} rounds. Win types seen: "
          f"{sorted({w[1] for w in wins if w[1]})}")

    # 4. map transform: do positions land on the drawn part of the minimap
    m = maps.load()[MAP]
    try:
        from PIL import Image, ImageDraw
        req = urllib.request.Request(m["displayIcon"], headers={"User-Agent": "map-fetch"})
        img = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=30).read())).convert("RGBA")
    except Exception as err:  # network or image trouble is a failed check, not a crash
        print(f"4. map transform: NOT CHECKED, could not load minimap ({err})")
        return 1
    w, h = img.size
    alpha = img.getchannel("A").load()
    on = total = 0
    draw = ImageDraw.Draw(img)
    rd = rounds[min(5, len(rounds) - 1)]
    for r in rounds:
        for t, pos in r["samples"]:
            for pid, (x, y) in pos.items():
                u, v = maps.to_minimap(m, x, y)
                px, py = int(u * w), int(v * h)
                total += 1
                if 0 <= px < w and 0 <= py < h and alpha[px, py] > 40:
                    on += 1
                if r is rd and r["side_of"].get(pid) == "attacker":
                    draw.ellipse((px - 4, py - 4, px + 4, py + 4), fill=(255, 70, 85, 255))
    for c in rd["casts"]:
        u, v = maps.to_minimap(m, c["x"], c["y"])
        px, py = int(u * w), int(v * h)
        draw.rectangle((px - 4, py - 4, px + 4, py + 4), outline=(80, 220, 255, 255), width=2)
    OUT.mkdir(exist_ok=True)
    img.save(OUT / "round.png")
    share = on / total
    print(f"4. map transform: {on} of {total} position samples ({share:.1%}) fall on the drawn part of the "
          f"valorant-api.com minimap. Plot of one round saved to spike/out/round.png")

    # 5. how many rounds exist on this map
    total_rounds = sum(int(x["team1_score"]) + int(x["team2_score"]) for x in games)
    print(f"5. volume: {len(games)} valid finished {MAP} games, {total_rounds} rounds, across all teams.")

    ok = (statistics.median(gaps) <= 3 and len(casts) > 0 and all(w[0] for w in wins) and share >= 0.9)
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
