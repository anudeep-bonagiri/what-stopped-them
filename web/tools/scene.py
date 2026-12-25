"""Build what the first screen draws. Run from the repo root: .venv/bin/python web/tools/scene.py

Writes three files:
  web/src/haven.json              the walkable floor traced from the valorant-api.com minimap, callout names and
                                  ability key letters. Public facts about the game, no match data.
  web/public/scene.json           pooled counts per judged response (with and without, by outcome) and one mean
                                  centre line per push. Pooled across every team, no single round.
  web/public/local/lanes.json     the single-round paths behind those counts. Stays on this machine (git-ignored).

The first file needs the network once (valorant-api.com, no key). The other two need `make build` to have run here.
"""
import collections
import io
import json
import math
import pathlib
import sys
import urllib.request

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from wst import fair  # noqa: E402

WEB = ROOT / "web"
GRID = 512
MAP = "haven"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "map-fetch"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def rdp(pts, eps):
    if len(pts) < 3:
        return pts
    (ax, ay), (bx, by) = pts[0], pts[-1]
    dx, dy = bx - ax, by - ay
    norm = math.hypot(dx, dy) or 1e-9
    far, at = 0, 0
    for i in range(1, len(pts) - 1):
        d = abs(dy * (pts[i][0] - ax) - dx * (pts[i][1] - ay)) / norm
        if d > far:
            far, at = d, i
    if far <= eps:
        return [pts[0], pts[-1]]
    return rdp(pts[: at + 1], eps)[:-1] + rdp(pts[at:], eps)


def trace(mask):
    """Outline loops of a boolean grid, as lists of grid corner points."""
    n = len(mask)
    on = lambda x, y: 0 <= x < n and 0 <= y < n and mask[y][x]
    nxt = collections.defaultdict(list)
    for y in range(n):
        for x in range(n):
            if not mask[y][x]:
                continue
            if not on(x, y - 1): nxt[(x, y)].append((x + 1, y))
            if not on(x + 1, y): nxt[(x + 1, y)].append((x + 1, y + 1))
            if not on(x, y + 1): nxt[(x + 1, y + 1)].append((x, y + 1))
            if not on(x - 1, y): nxt[(x, y + 1)].append((x, y))
    loops = []
    while nxt:
        start = next(iter(nxt))
        loop, at = [start], start
        while True:
            ends = nxt[at]
            to = ends.pop()
            if not ends:
                del nxt[at]
            if to == start:
                break
            loop.append(to)
            at = to
        loops.append(loop)
    return loops


def floor(icon):
    img = Image.open(io.BytesIO(icon)).convert("RGBA").resize((GRID, GRID), Image.LANCZOS)
    a = img.getchannel("A").load()
    mask = [[a[x, y] > 96 for x in range(GRID)] for y in range(GRID)]
    paths = []
    for loop in trace(mask):
        if len(loop) < 12:
            continue  # specks
        half = len(loop) // 2
        pts = rdp(loop[: half + 1], 1.4)[:-1] + rdp(loop[half:] + [loop[0]], 1.4)[:-1]
        paths.append("M" + "L".join(f"{round(x * 1000 / GRID)} {round(y * 1000 / GRID)}" for x, y in pts) + "Z")
    return " ".join(paths), mask


def game_facts():
    maps = json.loads(get("https://valorant-api.com/v1/maps"))["data"]
    m = next(x for x in maps if x["displayName"].lower() == MAP and x["xMultiplier"])
    callouts = []
    for c in m["callouts"]:
        u = c["location"]["y"] * m["xMultiplier"] + m["xScalarToAdd"]
        v = c["location"]["x"] * m["yMultiplier"] + m["yScalarToAdd"]
        area = c["superRegionName"]
        name = f"{area} {c['regionName']}" if area in "ABC" or area == "Mid" else f"{area.split()[0]} {c['regionName']}"
        callouts.append({"name": name, "at": [round(u, 4), round(v, 4)]})
    agents = json.loads(get("https://valorant-api.com/v1/agents?isPlayableCharacter=true"))["data"]
    letter = {"Ability1": "Q", "Ability2": "E", "Grenade": "C", "Ultimate": "X"}
    keys = {}
    for a in agents:
        for ab in a["abilities"]:
            if ab["slot"] in letter:
                keys[ab["displayName"].strip().lower().replace(" ", "-")] = letter[ab["slot"]]
    path, mask = floor(get(m["displayIcon"]))
    return {"map": MAP, "source": "valorant-api.com/v1/maps and /v1/agents", "floor": path, "callouts": callouts, "keys": keys}, mask


def tail(path, k=10):
    p = path[-k:]
    return [p[0]] * (k - len(p)) + p


def centre_line(paths, k=10):
    """One mean line for a push: the last k samples of every round, averaged, on the route most rounds took."""
    tails = [tail(p, k) for p in paths if p]
    if not tails:
        return []
    mean = lambda ts: [[round(sum(t[i][j] for t in ts) / len(ts), 4) for j in (0, 1)] for i in range(k)]
    dist = lambda a, b: sum((a[i][0] - b[i][0]) ** 2 + (a[i][1] - b[i][1]) ** 2 for i in range(k))
    c = [tails[0], max(tails, key=lambda t: dist(t, tails[0]))]
    groups = [tails, []]
    for _ in range(8):
        groups = [[], []]
        for t in tails:
            groups[dist(t, c[0]) > dist(t, c[1])].append(t)
        c = [mean(g) if g else c[i] for i, g in enumerate(groups)]
    return mean(max(groups, key=len))


def main():
    facts, mask = game_facts()
    (WEB / "src" / "haven.json").write_text(json.dumps(facts, separators=(",", ":")) + "\n")
    print(f"haven.json: floor {len(facts['floor'])} chars, {len(facts['callouts'])} callouts, {len(facts['keys'])} ability keys")

    local = WEB / "public" / "local"
    if not (local / "rounds.json").exists():
        print("No match data here, so scene.json and lanes.json are left as they are.")
        return
    rounds = json.loads((local / "rounds.json").read_text())
    paths = json.loads((local / "paths.json").read_text())
    pooled = json.loads((WEB / "public" / "pooled.json").read_text())
    onmap = lambda pt: 0 <= pt[0] <= 1 and 0 <= pt[1] <= 1
    by_push = collections.defaultdict(list)
    for r, p in zip(rounds, paths):
        if fair.is_fair(r):
            by_push[(r["site"], r["group"])].append((r, [pt for pt in p["path"] if onmap(pt)]))

    days = [r["date"] for r in rounds]
    scene = {"built": pooled["built"], "dates": [min(days), max(days)], "pushes": {}, "responses": {}}
    lanes = {}
    wrong = 0
    for (site, group), rs in sorted(by_push.items()):
        line = centre_line([p for _, p in rs])
        off = sum(1 for u, v in line if not mask[min(GRID - 1, int(v * GRID))][min(GRID - 1, int(u * GRID))])
        scene["pushes"][f"{site}|{group}"] = {"fair_rounds": len(rs), "line": line, "line_points_off_floor": off}
    for f in pooled["fair"]:
        if f["verdict"] == "too few rounds":
            continue
        rs = by_push[(f["site"], f["group"])]
        layers = collections.defaultdict(lambda: {"with": [], "without": []})
        for r, p in rs:
            side = "with" if f["response"] in r["responses"] else "without" if r["responses"] == ["none"] else None
            if side:
                layers[(r["att_alive"], r["def_alive"])][side].append((r, p))
        key = f"{f['site']}|{f['group']}|{f['response']}"
        counts, local_rows = {}, {}
        for side in ("with", "without"):
            got = sorted((x for l in layers.values() if l["with"] and l["without"] for x in l[side]), key=lambda x: x[0]["t"])
            c = collections.Counter()
            for r, _ in got:
                c[r["outcome"]] += 1
                c["attackers_won"] += bool(r["attackers_won"])
            counts[side] = {"n": len(got), **{k: c[k] for k in ("planted", "held", "wiped", "turned_back", "attackers_won")}}
            # how many rounds of each ending the attackers won, so the page can show how 149 plants become 119 wins
            counts[side]["won"] = {k: sum(1 for r, _ in got if r["outcome"] == k and r["attackers_won"]) for k in ("planted", "held", "wiped", "turned_back")}
            local_rows[side] = [{"o": r["outcome"], "w": bool(r["attackers_won"]), "t": r["t"], "path": p} for r, p in got]
        if any(counts[side]["won"]["held"] or counts[side]["wiped"] != counts[side]["won"]["wiped"] for side in counts):
            sys.exit(f"{key}: a held round the attackers won, or a wiped round they lost. The page has no place for it.")
        if counts["with"]["n"] != f["n_resp"] or counts["without"]["n"] != f["n_none"]:
            wrong += 1
            print(f"MISMATCH {key}: {counts['with']['n']}/{counts['without']['n']} here, {f['n_resp']}/{f['n_none']} in pooled.json")
        scene["responses"][key] = counts
        lanes[key] = local_rows
    if wrong:
        sys.exit("Counts do not match pooled.json. Nothing written.")
    (WEB / "public" / "scene.json").write_text(json.dumps(scene, separators=(",", ":")) + "\n")
    (local / "lanes.json").write_text(json.dumps(lanes, separators=(",", ":")) + "\n")
    print(f"scene.json: {len(scene['responses'])} judged responses on {len(scene['pushes'])} pushes, every count equals pooled.json")
    print("centre line points off the floor:", {k: v["line_points_off_floor"] for k, v in scene["pushes"].items()})


if __name__ == "__main__":
    main()
