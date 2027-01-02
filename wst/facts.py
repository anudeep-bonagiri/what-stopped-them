"""Every number the entry claims, counted from the files the build wrote. Writes docs/facts.json.

Reads web/public/pooled.json and web/public/local/rounds.json (both from `make build`).
The fair maths is wst/fair.py, the same code the page's table comes from. checks/numbers.py recounts
with its own copy, and sql/headline.sql recounts the headline in SQL.

Folds: `tune` is the older rounds, `holdout` the newest. The headline and every flag are chosen on tune only.
Holdout is read once, here, and nothing is picked from it.
Usage: python -m wst.facts
"""
import collections
import csv
import json
import math
import pathlib
import sys

from . import fair, pushcheck, pushes

ROOT = pathlib.Path(__file__).resolve().parent.parent
POOLED = ROOT / "web" / "public" / "pooled.json"
ROUNDS = ROOT / "web" / "public" / "local" / "rounds.json"
PATHS = ROOT / "web" / "public" / "local" / "paths.json"
SCENE = ROOT / "web" / "public" / "scene.json"
PUSH_READ = ROOT / "docs" / "push_read_2027.csv"  # the rule in use
PUSH_READ_OLD = (ROOT / "docs" / "push_read_first.csv", ROOT / "docs" / "push_read.csv")  # the rule before it, planned reading first
PASS_MARK = 16  # of 20, set in docs/PUSH_READ.md before the first answer
OUT = ROOT / "docs" / "facts.json"
PASSES = ("held up", "only cut plants")


def simple(rows, response):
    """The first screen's comparison: plant rate with the response against no response, same attacker buy,
    no matching on anything else. Returns counts, the gap in points and its 95% range."""
    a = [r for r in rows if response in r["responses"]]
    b = [r for r in rows if r["responses"] == ["none"]]
    if not a or not b:
        return {"n_resp": len(a), "n_none": len(b), "plant_gap": 0.0, "plant_range": [0.0, 0.0]}
    p1 = sum(r["outcome"] == "planted" for r in a) / len(a)
    p0 = sum(r["outcome"] == "planted" for r in b) / len(b)
    half = fair.Z * math.sqrt(p1 * (1 - p1) / len(a) + p0 * (1 - p0) / len(b))
    return {"n_resp": len(a), "n_none": len(b), "plant_gap": round(100 * (p1 - p0), 1),
            "plant_range": [round(100 * (p1 - p0 - half), 1), round(100 * (p1 - p0 + half), 1)]}


def simple_flags(s):
    """True when the simple table would tell a coach the plant gap is real."""
    return min(s["n_resp"], s["n_none"]) >= fair.MIN_ROUNDS and (s["plant_range"][1] < 0 or s["plant_range"][0] > 0)


def fold_tables(rows, fold):
    """Per (site, group, response) on one fold, attacker full buys: the simple call and the fair comparison."""
    by_push = collections.defaultdict(list)
    for r in rows:
        if r["fold"] == fold and r["buy"] == "full":
            by_push[(r["site"], r["group"])].append(r)
    simple_t, fair_t = {}, {}
    for push, rs in sorted(by_push.items()):
        fair_rs = [r for r in rs if fair.is_fair(r)]
        for response in sorted({x for r in rs for x in r["responses"] if x != "none"}):
            simple_t[push + (response,)] = simple(rs, response)
            c = fair.compare(fair_rs, response)
            c["verdict"] = fair.verdict(c)
            fair_t[push + (response,)] = c
    return simple_t, fair_t


def short(c):
    return {k: c[k] for k in ("n_resp", "n_none", "win_gap", "win_range", "plant_gap", "plant_range", "verdict")}


def share(a, n):
    """Whole percent, rounded the way the page rounds it (halves go up)."""
    return math.floor(100 * a / n + 0.5) if n else 0


def tally(rs):
    """Plain counts for one side of a comparison, as the page's first screen shows them."""
    c = collections.Counter(r["outcome"] for r in rs)
    won = sum(bool(r["attackers_won"]) for r in rs)
    return {"n": len(rs), "attackers_won": won, "attackers_won_pct": share(won, len(rs)),
            "planted": c["planted"], "held": c["held"], "wiped": c["wiped"], "turned_back": c["turned_back"]}


def page(rows):
    """The numbers the page leads with, recounted from the rounds: how many answers were tried, how many had enough
    rounds, the verdict counts, and the rows that held up with the plain share of rounds the attackers won
    with and without the response. The page reads these from pooled.json and scene.json. main() stops if they differ."""
    table = fair.table(rows)
    judged = [f for f in table if f["verdict"] != "too few rounds"]
    by_push = collections.defaultdict(list)
    for r in rows:
        if fair.is_fair(r):
            by_push[(r["site"], r["group"])].append(r)
    counts = {}
    for f in judged:
        w, wo = fair.sides(by_push[(f["site"], f["group"])], f["response"])
        counts[f"{f['site']}|{f['group']}|{f['response']}"] = {"with": tally(w), "without": tally(wo)}
    held = sorted((f for f in judged if f["verdict"] == "held up"), key=lambda f: -f["n_resp"])  # the page's order
    held_rows = [{"site": f["site"], "group": f["group"], "response": f["response"], "win_gap": f["win_gap"],
                  "win_range": f["win_range"], **counts[f"{f['site']}|{f['group']}|{f['response']}"]} for f in held]
    verdicts = collections.Counter(f["verdict"] for f in table)
    out = {
        "answers_tried": len(table), "with_enough_rounds": len(judged), "too_few_rounds": len(table) - len(judged),
        "verdicts": {v: verdicts[v] for v in ("held up", "only cut plants", "went worse", "no clear effect", "too few rounds")},
        "pass_by_luck_about": math.floor(len(judged) * 0.025 + 0.5),
        "first_date": min(r["date"] for r in rows) if rows else None, "last_date": max(r["date"] for r in rows) if rows else None,
        "held_up": held_rows,
        "opens_on": held_rows[0] if held_rows else None,
    }
    return out, table, counts


def page_agrees(table, counts, pooled, folds):
    """Compare the recount with the two files the page reads. Returns a list of differences, empty when they agree."""
    bad = []
    if pooled.get("by_fold") != folds:
        bad.append("the older and newest verdicts recounted from rounds.json are not the ones in pooled.json")
    if table != pooled["fair"]:
        bad.append(f"the fair table recounted from rounds.json ({len(table)} rows) is not the one in pooled.json ({len(pooled['fair'])} rows)")
    if not SCENE.exists():
        return bad + ["web/public/scene.json is missing"]
    scene = json.loads(SCENE.read_text())["responses"]
    if set(scene) != set(counts):
        bad.append(f"scene.json has {len(scene)} responses, the recount has {len(counts)}")
    for key, sides in counts.items():
        for side, c in sides.items():
            got = scene.get(key, {}).get(side, {})
            for k in ("n", "attackers_won", "planted", "held", "wiped", "turned_back"):
                if got.get(k) != c[k]:
                    bad.append(f"{key} {side} {k}: scene.json says {got.get(k)}, the rounds say {c[k]}")
    return bad


def marks(path, rows):
    """The answers in one reading of the 20 drawings, as {checked, right}. A round is right only when both readers said so.
    The file holds no match ids: each line is a drawing number with the site and second the rule chose. Those have to be
    what the rule chooses today, or the marks belong to an older rule and none of them count."""
    if not path.exists():
        return {"checked": 0, "right": 0}, f"{path.name} is missing"
    with open(path, newline="", encoding="utf-8") as f:
        read = list(csv.DictReader(f))
    drawn = dict(enumerate(pushcheck.pick(rows), 1))
    old = [m for m in read if int(m["round"]) not in drawn or drawn[int(m["round"])]["site"] != m["site"]
           or abs(drawn[int(m["round"])]["t"] - float(m["second"])) > 0.01]
    if old:
        return {"checked": 0, "right": 0}, (f"{len(old)} of the {len(read)} marks are for another site or second than the rule "
                                            "chooses now. Draw the rounds again with `make pushcheck` and have them read again")
    if len(read) < 20:
        return {"checked": 0, "right": 0}, f"only {len(read)} of 20 rounds are marked"
    return {"checked": len(read), "right": sum(m["reader_a"] == m["reader_b"] == "right" for m in read)}, None


def right_to_both(path):
    with open(path, newline="", encoding="utf-8") as f:
        read = list(csv.DictReader(f))
    return {"checked": len(read), "right": sum(m["reader_a"] == m["reader_b"] == "right" for m in read)}


def push_rule(rows):
    """Rounds two AI models marked right or wrong by eye (docs/PUSH_READ.md): the reading of the rule in use, on rounds
    nobody had read before, and the two readings of the rule it replaced. Those two are history and prove nothing about this one."""
    old = [right_to_both(p) for p in PUSH_READ_OLD]
    if not pushcheck.ALREADY_READ.exists():
        return {"checked": 0, "right": 0}, old, "not checked: the list of rounds already read is not on this machine"
    now, why = marks(PUSH_READ, pushcheck.pool(rows))
    if why:
        return now, old, f"not checked for this rule: {why}"
    note = (f"two AI models, not a person, read {now['checked']} new rounds once. Both called the rule right on {now['right']} of {now['checked']}. "
            f"The pass mark, set before the draw, is {PASS_MARK}, so it {'passed' if now['right'] >= PASS_MARK else 'did not pass'}. "
            f"The rule before it got {old[0]['right']} of {old[0]['checked']}, then {old[1]['right']} of {old[1]['checked']} on the same rounds "
            "with repaired drawings, and did not pass either time")
    return now, old, note


def main():
    if not ROUNDS.exists() or not POOLED.exists():
        sys.exit("No counts to read. Run `make build` first (it needs the match data on this machine).")
    pooled = json.loads(POOLED.read_text())
    rows = json.loads(ROUNDS.read_text())
    fair_rows = [r for r in rows if fair.is_fair(r)]
    outcomes = collections.Counter(r["outcome"] for r in rows)
    holdout = [r for r in rows if r["fold"] == "holdout"]
    fair_holdout = [r for r in holdout if fair.is_fair(r)]

    simple_tune, fair_tune = fold_tables(rows, "tune")
    _, fair_hold = fold_tables(rows, "holdout")
    flagged = [k for k, s in simple_tune.items() if simple_flags(s)]
    passed = [k for k in flagged if fair_tune[k]["verdict"] in PASSES]
    replicated = [k for k in passed if k in fair_hold and fair_hold[k]["verdict"] == fair_tune[k]["verdict"]]

    empty = {"n_resp": 0, "n_none": 0, "win_gap": 0.0, "win_range": [0.0, 0.0], "plant_gap": 0.0,
             "plant_range": [0.0, 0.0], "verdict": "too few rounds"}
    held_up = sorted((k for k, c in fair_tune.items() if c["verdict"] == "held up"), key=lambda k: (fair_tune[k]["win_gap"], k))
    if held_up:
        best = held_up[0]
        on_hold = fair_hold.get(best, empty)
        headline = {"site": best[0], "group": best[1], "response": best[2], "tune": short(fair_tune[best]),
                    "holdout": short(on_hold), "replicated": on_hold["verdict"] == "held up",  # needs the round floor too
                    "candidates_on_tune": len(held_up)}
    else:
        headline = {"site": None, "group": None, "response": None, "tune": empty, "holdout": empty,
                    "replicated": False, "candidates_on_tune": 0}

    calls = []
    for k in flagged:
        t, h = fair_tune[k], fair_hold.get(k, empty)
        calls.append({"site": k[0], "group": k[1], "response": k[2], "simple_plant_gap": simple_tune[k]["plant_gap"],
                      "simple_plant_range": simple_tune[k]["plant_range"], "fair_tune": t["verdict"],
                      "fair_holdout": h["verdict"], "holdout_n_resp": h["n_resp"], "holdout_n_none": h["n_none"],
                      "replicated": k in replicated})
    lost = collections.Counter("failed the fair test on older rounds" if c["fair_tune"] not in PASSES
                               else "too few new rounds to tell" if c["fair_holdout"] == "too few rounds"
                               else "different verdict on new rounds"
                               for c in calls if not c["replicated"])

    # The same flagged calls judged on the newest rounds alone, so "not supported" is not read as "shown wrong".
    on_new = collections.Counter("passed" if c["fair_holdout"] in PASSES else "too_few" if c["fair_holdout"] == "too few rounds" else "failed"
                                 for c in calls)

    failed_how = collections.Counter(c["fair_holdout"] for c in calls if c["fair_holdout"] not in PASSES + ("too few rounds",))

    on_page, table, counts = page(rows)
    folds = fair.by_fold(rows, table)
    bad = page_agrees(table, counts, pooled, folds)
    if bad:
        sys.exit("The page's files do not match a recount from the rounds, so no facts were written:\n  " + "\n  ".join(bad[:10]))
    on_page["files_checked"] = f"pooled.json fair table ({len(table)} rows) and scene.json ({len(counts)} responses, both sides) equal the recount"
    on_page["held_up_by_fold"] = [f for f in folds if f["all"] == "held up"]

    checked, checked_old, check_note = push_rule(rows)
    facts = {
        "map": pooled["map"], "built": pooled["built"],
        "games": pooled["games"], "rounds": pooled["rounds"],
        "rounds_with_push": len(rows), "fair_rounds": len(fair_rows),
        "outcomes": dict(outcomes), "no_plant_rounds": outcomes["held"] + outcomes["wiped"], "wiped_rounds": outcomes["wiped"],
        "turned_back_rounds": outcomes["turned_back"],
        "full_buy_loadout": pooled["rules"]["full_buy_loadout"],
        "holdout_from": pooled["rules"]["holdout_from"],
        "tune_rounds": len(rows) - len(holdout), "holdout_rounds": len(holdout),
        "fair_tune_rounds": len(fair_rows) - len(fair_holdout), "fair_holdout_rounds": len(fair_holdout),
        "all_rounds_verdicts": dict(collections.Counter(f["verdict"] for f in pooled["fair"])),
        "headline": headline,
        "simple": {"flagged": len(flagged), "compared": sum(min(s["n_resp"], s["n_none"]) >= fair.MIN_ROUNDS for s in simple_tune.values())},
        "fair": {"flagged": len(passed), "replicated": len(replicated)},
        "impact": {"before_wrong": len(flagged) - len(replicated), "of": len(flagged), "why": dict(lost),
                   "on_new_rounds": {k: on_new[k] for k in ("failed", "passed", "too_few")},
                   "failed_on_new_rounds_how": {"went worse": failed_how["went worse"], "no clear effect": failed_how["no clear effect"]}},
        "page": on_page,
        "calls": calls,
        "push_rule": checked, "push_rule_before": checked_old, "push_rule_pass_mark": PASS_MARK, "push_rule_note": check_note,
        "test_size": (f"The held-out test is small: {len(holdout)} pushes on or after {pooled['rules']['holdout_from']}, "
                      f"{len(fair_holdout)} of them fair rounds, on one map ({pooled['map'].capitalize()}). "
                      f"A response needs {fair.MIN_ROUNDS} matched rounds on each side there, so many calls end as too few rounds, not as wrong."),
    }
    if PATHS.exists():
        off = [sum(not (0 <= u <= 1 and 0 <= v <= 1) for u, v in p["path"]) for p in json.loads(PATHS.read_text())]
        facts["path_points_off_image"] = sum(off)
        facts["rounds_with_a_point_off_image"] = sum(1 for n in off if n)
    return facts


def say_page(f):
    """The page's own numbers: its headline, the rows under it and the counts beside the map when it opens."""
    p = f["page"]
    v = p["verdicts"]
    lines = [
        "The page, on all rounds (it does not use the split into older and newest):",
        f"  {p['answers_tried']} answers tried, {p['with_enough_rounds']} with {fair.MIN_ROUNDS} matched rounds on each side, {p['too_few_rounds']} with too few.",
        f"  Of the {p['with_enough_rounds']}: {v['held up']} held up, {v['only cut plants']} only cut plants, {v['went worse']} went worse, "
        f"{v['no clear effect']} no clear effect. Luck alone would pass about {p['pass_by_luck_about']}.",
        f"  Matches from {p['first_date']} to {p['last_date']}. A full buy is a team loadout of {f['full_buy_loadout']} or more.",
        "  The rows that held up, most rounds first. Shares are plain shares of rounds the attackers won, the gap is the matched one:",
    ]
    for r in p["held_up"]:
        w, wo = r["with"], r["without"]
        lines.append(f"    {r['response']} on {r['site']} {r['group']}: without it {wo['attackers_won_pct']}% ({wo['attackers_won']} of {wo['n']}), "
                     f"with it {w['attackers_won_pct']}% ({w['attackers_won']} of {w['n']}), "
                     f"gap {r['win_gap']:+.1f} points ({r['win_range'][0]:+.1f} to {r['win_range'][1]:+.1f}).")
    o = p["opens_on"]
    if o:
        for side, words in (("without", "no defender ability"), ("with", "with it")):
            c = o[side]
            lines.append(f"  Opens on {o['response']}, {o['site']} {o['group']}, {words}: {c['n']} rounds, attackers won {c['attackers_won']}. "
                         f"{c['planted']} planted, {c['held']} defence held, {c['wiped']} wiped, {c['turned_back']} turned back.")
    lines.append(f"  Checked against the page's files: {p['files_checked']}.")
    lines.append("  The same rows on the older rounds alone, then on the newest alone:")
    for f in p["held_up_by_fold"]:
        lines.append(f"    {f['response']} on {f['site']} {f['group']}: " + ", then ".join(
            f"{c['win_gap']:+.1f} points ({c['win_range'][0]:+.1f} to {c['win_range'][1]:+.1f}), {c['n_resp']} against {c['n_none']}, {c['verdict']}"
            for c in (f["older"], f["newest"])) + ".")
    return lines


def say(f):
    h, t, o = f["headline"], f["headline"]["tune"], f["headline"]["holdout"]
    lines = say_page(f) + [
        f"Map {f['map']}, built {f['built']}: {f['games']} games, {f['rounds']} rounds, {f['rounds_with_push']} with a push, {f['fair_rounds']} fair rounds.",
        f"Rules: {pushes.ARRIVE_COUNT} attackers within {pushes.ARRIVE_RADIUS // 100} m of a site, at least {pushes.ON_SITE_COUNT} of them within "
        f"{pushes.ON_SITE_RADIUS // 100} m, is a push. A defender cast within {pushes.RESPONSE_RADIUS // 100} m "
        f"in the {pushes.RESPONSE_WINDOW} seconds before is a response. Time groups cut at {pushes.GROUPS[0][2]} and {pushes.GROUPS[1][2]} seconds. Ranges are 95% ranges.",
        f"No plant in {f['no_plant_rounds']} rounds, and in {f['wiped_rounds']} of those the attackers won anyway. {f['turned_back_rounds']} pushes turned back.",
        f"Older rounds: {f['tune_rounds']} pushes ({f['fair_tune_rounds']} fair). Held out from {f['holdout_from']}: {f['holdout_rounds']} pushes ({f['fair_holdout_rounds']} fair).",
    ]
    if h["site"]:
        lines += [
            f"Headline, picked on older rounds from {h['candidates_on_tune']} that held up: {h['response']} on {h['site']} {h['group']}.",
            f"  older rounds: attacker round wins {t['win_gap']:+.1f} points ({t['win_range'][0]:+.1f} to {t['win_range'][1]:+.1f}), {t['n_resp']} rounds against {t['n_none']}.",
            f"  newest rounds, read once: {o['win_gap']:+.1f} points ({o['win_range'][0]:+.1f} to {o['win_range'][1]:+.1f}), {o['n_resp']} rounds against {o['n_none']}. "
            + ("It held up again." if h["replicated"] else f"Under the floor of {fair.MIN_ROUNDS} rounds on each side, so it is not confirmed and not shown wrong."
               if o["verdict"] == "too few rounds" else "It did not hold up: the range crosses zero."),
        ]
    else:
        lines.append("Headline: no response held up on the older rounds.")
    i = f["impact"]
    lines += [
        f"The simple table (same attacker buy, no matching) calls {f['simple']['flagged']} plant gaps real on older rounds, out of {f['simple']['compared']} it could compare.",
        f"  {f['fair']['flagged']} of them pass the fair test on older rounds, and {f['fair']['replicated']} get the same verdict on the newest rounds.",
        f"  On the newest rounds alone, of those {i['of']} simple calls: {i['on_new_rounds']['failed']} do not pass the fair test "
        f"({i['failed_on_new_rounds_how']['went worse']} went worse, {i['failed_on_new_rounds_how']['no clear effect']} no clear effect, which is unproven and not shown wrong), "
        f"{i['on_new_rounds']['passed']} pass it and {i['on_new_rounds']['too_few']} have too few rounds to tell.",
        f"  {i['before_wrong']} of {i['of']} did not hold both times (" + (", ".join(f"{n} {why}" for why, n in i["why"].items()) or "none")
        + "). Most of that is small sample, not proof the call is wrong.",
        f"  Each of the {i['of']} calls, with its fair verdict on the older rounds, then on the newest:",
        *(f"    {c['response']} on {c['site']} {c['group']}: {c['fair_tune']}, then {c['fair_holdout']} "
          f"({c['holdout_n_resp']} rounds against {c['holdout_n_none']})." for c in f["calls"]),
        f"Push rule: {f['push_rule_note']}.".replace("..", "."),
        f["test_size"],
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    facts = main()
    extra = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
    facts.update(extra)
    OUT.write_text(json.dumps(facts, indent=1) + "\n")
    print(say(facts))
    tl = facts.get("team_lines") or {}
    if tl:
        print(f"Team lines: {tl['team_views']} team and push views over {tl['teams']} teams, {tl['team_views_too_few']} say too few rounds, "
              f"{tl['team_views_clear_gap']} of the other {tl['team_views_compared']} show a clear gap at a 99% range.")
    if "path_points_off_image" in facts:
        print(f"Paths: {facts['path_points_off_image']} points in {facts['rounds_with_a_point_off_image']} rounds sit outside the map image.")
