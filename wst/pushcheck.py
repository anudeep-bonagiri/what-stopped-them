"""Draw 20 real rounds so a person can mark the push rule right or wrong by eye.

Writes web/public/local/pushcheck/ (git-ignored, single rounds stay on this machine):
  round-01.png ... round-20.png   one drawing per round: the site and second the rule chose, and where players stood
  index.html                      the 20 drawings with Right and Wrong buttons and a Save button
The person saves the marks as docs/pushcheck.json. This script never writes that file: a rule marking itself is no test.
The 20 rounds are the same every run (fixed seed), spread over every site and time group. They come from series with an
even number only, because the arrival rule was chosen on the odd ones, and never from the 20 read on 2026-12-31.
Usage: python -m wst.pushcheck
"""
import collections
import html
import io
import json
import pathlib
import random
import sys
import urllib.request

from . import feed, maps, pushes

ROOT = pathlib.Path(__file__).resolve().parent.parent
ROUNDS = ROOT / "web" / "public" / "local" / "rounds.json"
POOLED = ROOT / "web" / "public" / "pooled.json"
OUT = ROOT / "web" / "public" / "local" / "pushcheck"
SEED = 20270112  # set in docs/PUSH_READ.md before the draw
ALREADY_READ = ROOT / "docs" / "pushcheck_2026-12-31.json"  # match ids, git-ignored
HOW_MANY = 20
BEFORE = 15  # seconds of attacker movement drawn before the arrival
SIZE = 900


def pick(rows, how_many=HOW_MANY, seed=SEED):
    """The same rounds every run: shuffle with a fixed seed, then take turns over the pushes (site plus time group)."""
    by_push = collections.defaultdict(list)
    for r in sorted(rows, key=key):
        by_push[(r["site"], r["group"])].append(r)
    rng = random.Random(seed)
    for rs in by_push.values():
        rng.shuffle(rs)
    out, turn = [], 0
    keys = sorted(by_push)
    while len(out) < how_many and any(by_push.values()):
        rs = by_push[keys[turn % len(keys)]]
        if rs:
            out.append(rs.pop())
        turn += 1
    return out


def key(r):
    return str(r["series"]), str(r["game"]), str(r["round"])


def pool(rows):
    """The rounds a reading may use: none the arrival rule was chosen on, and none that was read before."""
    read = {key(r) for r in json.loads(ALREADY_READ.read_text())}
    return [r for r in rows if int(r["series"]) % 2 == 0 and key(r) not in read]


def px(m, xy):
    u, v = maps.to_minimap(m, xy[0], xy[1])
    return u * SIZE, v * SIZE


BAR = 22  # height of the title strip at the top of each drawing


def label_spot(x, y, radius):
    """Centre of a site's letter box: inside that site's own circle, near its top, and never off the image or under the title strip."""
    lx = min(max(x, 16), SIZE - 16)
    ly = min(max(y - radius + 20, BAR + 18), SIZE - 18)
    return lx, ly


def font(size=22):
    from PIL import ImageFont
    return ImageFont.load_default(size=size)


def draw(base, m, rnd, row, number):
    from PIL import ImageDraw
    img = base.copy()
    d = ImageDraw.Draw(img, "RGBA")
    radius = pushes.ARRIVE_RADIUS * abs(m["xMultiplier"]) * SIZE
    t = row["t"]
    labels = []
    for site, centre in m["sites"].items():
        x, y = px(m, centre)
        chosen = site == row["site"]
        d.ellipse([x - radius, y - radius, x + radius, y + radius],
                  outline=(255, 221, 0, 255) if chosen else (200, 200, 200, 140), width=4 if chosen else 1)
        labels.append((site, x, y, chosen))
    side = rnd["side_of"]
    tracks = collections.defaultdict(list)
    at_arrival, last = {}, {}
    for when, pos in rnd["samples"]:
        if when > t:
            break
        last.update(pos)
        if when == t:
            at_arrival = pos
        if t - BEFORE <= when:
            for pid, xy in pos.items():
                if side.get(pid) == "attacker":
                    tracks[pid].append(px(m, xy))
    for pts in tracks.values():
        if len(pts) > 1:
            d.line(pts, fill=(255, 150, 60, 170), width=2)
        for x, y in pts:
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 150, 60, 200))
    _, dead = pushes.alive_at(rnd, t)
    for pid, xy in last.items():
        if side.get(pid) == "defender" and pid not in dead:
            x, y = px(m, xy)
            d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=(70, 150, 255, 255), outline=(255, 255, 255, 255))
    inside = 0
    for pid, xy in last.items():
        if side.get(pid) != "attacker" or pid in dead:
            continue
        x, y = px(m, xy)
        fresh = pid in at_arrival
        here = fresh and pushes.near(xy, m["sites"][row["site"]], pushes.ARRIVE_RADIUS)
        inside += int(here)
        d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(235, 50, 50, 255 if fresh else 110),
                  outline=(255, 255, 255, 255) if here else None, width=2)
    # Nothing from after the arrival is drawn (no plant spot): the reader must judge the arrival, not the ending.
    for site, x, y, chosen in labels:
        lx, ly = label_spot(x, y, radius)
        d.rectangle([lx - 13, ly - 14, lx + 13, ly + 14], fill=(0, 0, 0, 215),
                    outline=(255, 221, 0, 255) if chosen else (200, 200, 200, 255))
        d.text((lx, ly), site, anchor="mm", font=font(), fill=(255, 221, 0, 255) if chosen else (230, 230, 230, 255))
    d.rectangle([0, 0, SIZE, BAR], fill=(0, 0, 0, 200))
    d.text((6, BAR // 2), f"Round {number:02d}: the rule says site {row['site']} at {t:.1f} s, {inside} attackers inside the yellow circle",
           anchor="lm", font=font(15), fill=(255, 255, 255, 255))
    return img, inside


PAGE = """<!doctype html><meta charset="utf-8"><title>Push rule check</title>
<style>body{font:16px/1.5 system-ui;max-width:940px;margin:24px auto;padding:0 12px}img{max-width:100%;border:1px solid #999}
section{margin:32px 0;padding-bottom:24px;border-bottom:1px solid #ccc}label{margin-right:24px;font-size:18px}
button{font-size:18px;padding:10px 18px}input[type=text]{width:60%}</style>
<h1>Push rule check: 20 real rounds</h1>
<p>The rule says a push arrives the first moment 3 living attackers stand within 22 m of a site centre and at least one of them within 13 m.
Each drawing shows one real round at the second the rule chose.</p>
<ul><li>Yellow circle: the site the rule chose, 22 m around its centre. Grey circles: the other sites.</li>
<li>Red dots: living attackers at that second. A white ring means inside the yellow circle. A faint red dot is a last known spot from earlier.</li>
<li>Orange lines: where the attackers were in the 15 seconds before.</li>
<li>Blue dots: living defenders, last known spot.</li>
<li>Each site's letter sits in a box inside its own circle, near the top. Nothing from after that second is drawn.</li></ul>
<p><b>Right</b>: at about that second the attackers really did arrive at that site as a group, and it was the first site they hit.
<b>Wrong</b>: wrong site, clearly too early or too late, or not a push at all (for example players only passing by).</p>
<p>Mark all 20, then press Save and move the file to <code>docs/pushcheck.json</code>.</p>
__ROUNDS__
<p><button id="save">Save pushcheck.json</button> <span id="left"></span></p>
<script>
const rounds = __DATA__;
document.getElementById("save").onclick = () => {
  const out = rounds.map((r, i) => {
    const pick = document.querySelector(`input[name=r${i}]:checked`);
    return {...r, right: pick ? pick.value === "right" : null, note: document.getElementById(`n${i}`).value};
  });
  const open = out.filter((r) => r.right === null).length;
  document.getElementById("left").textContent = open ? `${open} rounds are not marked yet. They will not count.` : "All 20 marked.";
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 1) + "\\n"], {type: "application/json"}));
  a.download = "pushcheck.json";
  a.click();
};
</script>
"""


def main():
    if not ROUNDS.exists():
        sys.exit("No rounds to draw. Run `make build` first (it needs the match data on this machine).")
    from PIL import Image
    rows = json.loads(ROUNDS.read_text())
    map_name = json.loads(POOLED.read_text())["map"]
    m = maps.load()[map_name]
    req = urllib.request.Request(m["displayIcon"], headers={"User-Agent": "map-fetch"})
    base = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=30).read())).convert("RGBA").resize((SIZE, SIZE))
    dark = Image.new("RGBA", base.size, (25, 25, 30, 255))
    dark.alpha_composite(base)
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("round-*.png"):
        old.unlink()
    sections, data = [], []
    for number, row in enumerate(pick(pool(rows)), 1):
        rnd = next((r for r in feed.rounds(row["series"], {row["game"]})
                    if r["game"] == row["game"] and r["round"] == row["round"] and r["winner"]), None)
        if rnd is None:
            sys.exit(f"Round {row['series']} {row['round']} is in rounds.json but not in the match data. Run `make build` again.")
        again = pushes.find_push(rnd, m["sites"])
        if again != (row["site"], row["t"]):
            sys.exit(f"Round {row['series']} {row['round']}: rounds.json says {row['site']} at {row['t']}, the rule now says {again}. Run `make build` again.")
        img, inside = draw(dark, m, rnd, row, number)
        name = f"round-{number:02d}.png"
        img.convert("RGB").save(OUT / name)
        data.append({"series": str(row["series"]), "game": str(row["game"]), "round": str(row["round"]),
                     "site": row["site"], "t": row["t"]})
        sections.append(
            f"<section><h2>Round {number:02d}: site {row['site']} at {row['t']:.1f} s</h2><img src='{name}' alt='round {number}'>"
            f"<p class='small'>{html.escape(str(row['series']))}, {html.escape(str(row['round']))}, {row['date']}.</p>"
            f"<p><label><input type='radio' name='r{number - 1}' value='right'> Right</label>"
            f"<label><input type='radio' name='r{number - 1}' value='wrong'> Wrong</label>"
            f"<input type='text' id='n{number - 1}' placeholder='note (optional)'></p></section>")
        print(f"  {name}: site {row['site']} {row['group']} at {row['t']:.1f} s, {inside} attackers inside")
    (OUT / "index.html").write_text(PAGE.replace("__ROUNDS__", "\n".join(sections)).replace("__DATA__", json.dumps(data)))
    print(f"{len(data)} drawings in {OUT.relative_to(ROOT)}. Open index.html there, mark each round, save the file as docs/pushcheck.json.")


if __name__ == "__main__":
    main()
