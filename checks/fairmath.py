"""The fair comparison, written a second time for the checks. The app has its own copy; the checks compare the two.

Fair rounds: attackers on a full buy, defenders on a full buy, at least one living defender within 40 m of the site
at arrival. A response is compared with "none" only inside groups with the same living player counts on both sides
(att_alive, def_alive). Groups are combined with Cochran-Mantel-Haenszel weights n1*n0/(n1+n0).
Gaps are in points (response minus no response). Negative means fewer plants, or fewer attacker round wins.
"""
import json
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
ROUNDS = ROOT / "web" / "public" / "local" / "rounds.json"
POOLED = ROOT / "web" / "public" / "pooled.json"
MIN = 20
ROW_KEYS = ["series", "game", "round", "date", "fold", "team", "site", "group", "buy", "def_buy",
            "att_alive", "def_alive", "def_near", "responses", "outcome", "attackers_won"]
VERDICTS = ["held up", "only cut plants", "no clear effect", "went worse", "too few rounds"]


def load(path):
    return json.loads(path.read_text())


def is_fair(r):
    return r["buy"] == "full" and r["def_buy"] == "full" and r["def_near"] >= 1


def matched(rows, response, field):
    """(n_resp, n_none, gap, lo, hi) over groups where both sides have rounds. field: 'planted' or 'attackers_won'."""
    strata = {}
    for r in rows:
        side = 1 if response in r["responses"] else 0 if r["responses"] == ["none"] else None
        if side is None:
            continue
        hit = (r["outcome"] == "planted") if field == "planted" else bool(r["attackers_won"])
        s = strata.setdefault((r["att_alive"], r["def_alive"]), [[0, 0], [0, 0]])
        s[side][0] += 1
        s[side][1] += int(hit)
    n1 = n0 = 0
    wsum = gap = var = 0.0
    for (a0, a1) in strata.values():
        if not a0[0] or not a1[0]:
            continue
        p0, p1 = a0[1] / a0[0], a1[1] / a1[0]
        w = a0[0] * a1[0] / (a0[0] + a1[0])
        n0, n1 = n0 + a0[0], n1 + a1[0]
        wsum += w
        gap += w * (p1 - p0)
        var += w * w * (p1 * (1 - p1) / a1[0] + p0 * (1 - p0) / a0[0])
    if not wsum:
        return 0, 0, 0.0, 0.0, 0.0
    gap, se = 100 * gap / wsum, 100 * math.sqrt(var) / wsum
    return n1, n0, gap, gap - 1.96 * se, gap + 1.96 * se


def verdict(win, plant):
    """win, plant: results of matched()."""
    if win[0] < MIN or win[1] < MIN:
        return "too few rounds"
    if win[4] < 0:
        return "held up"
    if win[3] > 0 or plant[3] > 0:
        return "went worse"
    if plant[4] < 0:
        return "only cut plants"
    return "no clear effect"


def naive(rows, response):
    """What the first screen did: same attacker buy only, plant rate, no matching. (n_resp, n_none, gap, lo, hi)."""
    a = [r for r in rows if response in r["responses"]]
    b = [r for r in rows if r["responses"] == ["none"]]
    if not a or not b:
        return len(a), len(b), 0.0, 0.0, 0.0
    p1 = sum(r["outcome"] == "planted" for r in a) / len(a)
    p0 = sum(r["outcome"] == "planted" for r in b) / len(b)
    se = 100 * math.sqrt(p1 * (1 - p1) / len(a) + p0 * (1 - p0) / len(b))
    g = 100 * (p1 - p0)
    return len(a), len(b), g, g - 1.96 * se, g + 1.96 * se


def pushes_of(rows):
    out = {}
    for r in rows:
        out.setdefault((r["site"], r["group"]), []).append(r)
    return out


def all_responses(rows):
    return sorted({x for r in rows for x in r["responses"] if x != "none"})
