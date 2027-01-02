"""The fair comparison: one response against no response, on rounds that can be compared.

Fair rounds: both teams on a full buy and at least one living defender within 40 m of the site at arrival.
A response is compared with no response only among rounds with the same living player counts (say 5 against 4),
and the layers are combined with Cochran-Mantel-Haenszel weights. Gaps are in points, response minus no response.
Negative means the attackers planted less often, or won the round less often.
checks/fairmath.py holds a second copy of this maths, written apart, and the check compares the two.
"""
import collections
import math

MIN_ROUNDS = 20
Z = 1.96


def is_fair(row):
    return row["buy"] == "full" and row["def_buy"] == "full" and row["def_near"] >= 1


def hits(row):
    return {"win": int(bool(row["attackers_won"])), "plant": int(row["outcome"] == "planted")}


def compare(rows, response):
    """rows: fair rounds of one push. Returns counts and the two gaps with their 95% ranges."""
    layers = collections.defaultdict(lambda: {"with": [], "without": []})
    for row in rows:
        if response in row["responses"]:
            side = "with"
        elif row["responses"] == ["none"]:
            side = "without"
        else:
            continue  # another ability was cast: neither this response nor no response
        layers[(row["att_alive"], row["def_alive"])][side].append(hits(row))
    usable = [l for l in layers.values() if l["with"] and l["without"]]
    out = {"n_resp": sum(len(l["with"]) for l in usable), "n_none": sum(len(l["without"]) for l in usable),
           "layers": len(usable)}
    total = sum(len(l["with"]) * len(l["without"]) / (len(l["with"]) + len(l["without"])) for l in usable)
    for what in ("win", "plant"):
        gap = var = 0.0
        for l in usable:
            n1, n0 = len(l["with"]), len(l["without"])
            p1 = sum(h[what] for h in l["with"]) / n1
            p0 = sum(h[what] for h in l["without"]) / n0
            w = n1 * n0 / (n1 + n0) / total
            gap += w * (p1 - p0)
            var += w * w * (p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0)
        half = Z * math.sqrt(var)
        out[what + "_gap"] = round(100 * gap, 1)
        out[what + "_range"] = [round(100 * (gap - half), 1), round(100 * (gap + half), 1)]
    return out


def sides(rows, response):
    """The rounds behind one comparison: (with the response, with no response), fair rounds of one push,
    only from layers of living player counts that have both kinds. Their lengths are compare()'s n_resp and n_none."""
    layers = collections.defaultdict(lambda: {"with": [], "without": []})
    for row in rows:
        if response in row["responses"]:
            layers[(row["att_alive"], row["def_alive"])]["with"].append(row)
        elif row["responses"] == ["none"]:
            layers[(row["att_alive"], row["def_alive"])]["without"].append(row)
    usable = [l for l in layers.values() if l["with"] and l["without"]]
    return [r for l in usable for r in l["with"]], [r for l in usable for r in l["without"]]


def verdict(c):
    """held up: attackers won the round less often and the whole range is below zero.
    only cut plants: fewer plants for sure, but the round win range still crosses zero."""
    if c["n_resp"] < MIN_ROUNDS or c["n_none"] < MIN_ROUNDS:
        return "too few rounds"
    if c["win_range"][1] < 0:
        return "held up"
    if c["win_range"][0] > 0 or c["plant_range"][0] > 0:
        return "went worse"
    if c["plant_range"][1] < 0:
        return "only cut plants"
    return "no clear effect"


def table(rows):
    """Every response on every push (site plus time group), fair rounds only, all teams."""
    by_push = collections.defaultdict(list)
    for row in rows:
        if is_fair(row):
            by_push[(row["site"], row["group"])].append(row)
    out = []
    for (site, group), rs in sorted(by_push.items()):
        for response in sorted({x for r in rs for x in r["responses"] if x != "none"}):
            c = compare(rs, response)
            if not c["n_resp"]:
                continue  # no layer has both kinds of round, so there is nothing to compare
            out.append({"site": site, "group": group, "response": response, **c, "verdict": verdict(c)})
    return out


def by_fold(rows, judged):
    """Every response with enough rounds, compared again on the older rounds alone and on the newest alone.
    Both parts sit inside the whole, so this shows whether a result leans on one of them. It is not a separate test."""
    parts = {fold: {(f["site"], f["group"], f["response"]): f for f in table([r for r in rows if r["fold"] == fold])}
             for fold in ("tune", "holdout")}
    nothing = {"n_resp": 0, "n_none": 0, "win_gap": 0.0, "win_range": [0.0, 0.0], "verdict": "too few rounds"}
    out = []
    for f in judged:
        if f["verdict"] == "too few rounds":
            continue
        key = (f["site"], f["group"], f["response"])
        row = {"site": f["site"], "group": f["group"], "response": f["response"], "all": f["verdict"]}
        for fold, name in (("tune", "older"), ("holdout", "newest")):
            part = parts[fold].get(key, nothing)
            row[name] = {k: part[k] for k in nothing}
        out.append(row)
    return out


def split_folds(rows, target=0.3, lo=0.25, hi=0.5):
    """Mark each row tune or holdout. Holdout is every round on or after one cut date, the newest 25% to 50%."""
    dates = collections.Counter(r["date"] for r in rows)
    best, newer = None, 0
    for d in sorted(dates, reverse=True):
        newer += dates[d]
        share = newer / len(rows)
        if lo <= share <= hi and (best is None or abs(share - target) < abs(best[1] - target)):
            best = (d, share)
    cut = best[0] if best else None
    for r in rows:
        r["fold"] = "holdout" if cut and r["date"] >= cut else "tune"
    return cut


def report(fair_rows):
    order = ["held up", "only cut plants", "went worse", "no clear effect", "too few rounds"]
    lines = []
    for f in sorted(fair_rows, key=lambda f: (order.index(f["verdict"]), f["site"], f["group"], -f["n_resp"])):
        if f["verdict"] == "too few rounds":
            continue
        lines.append(f"  {f['site']} {f['group']:5} {f['response']:22} {f['n_resp']:4} against {f['n_none']:4}  "
                     f"round win {f['win_gap']:+6.1f} ({f['win_range'][0]:+.1f} to {f['win_range'][1]:+.1f})  "
                     f"plants {f['plant_gap']:+6.1f} ({f['plant_range'][0]:+.1f} to {f['plant_range'][1]:+.1f})  {f['verdict']}")
    return lines
