"""numbers: every number the entry claims comes from `sh scripts/facts.sh`, and a recount here agrees.

docs/facts.json must hold:
  games, rounds, rounds_with_push, fair_rounds
  headline: {site, group, response, tune: {n_resp, n_none, win_gap, win_range}, holdout: {same}, replicated}
     chosen on the tune fold only (largest matched round-win gap whose range excludes zero), then read once on holdout
  simple: {flagged}   responses the first screen's comparison calls a real plant gap (same attacker buy, no matching), tune fold
  fair: {flagged, replicated}   of those, how many pass the fair test on tune, and how many also hold on holdout
  impact: {before_wrong, of}    before_wrong = simple.flagged - fair.replicated, of = simple.flagged
  push_rule: {checked, right}   from docs/pushcheck.json, 20 or more rounds. The owner decided on 2026-12-31 that two AI models may mark them, so the README has to say no person did
  test_size: one sentence saying how small the holdout is
sql/headline.sql (the DataGrip file) must return n_resp and n_none for the headline on holdout from a table `rounds`.
Every number of 3 or more digits in README.md must appear in docs/facts.json.
Run: .venv/bin/python checks/claims.py
"""
import json
import re
import subprocess
import sys

import fairmath as fm


def fail(expected, saw):
    print(f"numbers FAIL: expected {expected}; saw {saw}")
    sys.exit(1)


run = subprocess.run(["sh", "scripts/facts.sh"], cwd=fm.ROOT, capture_output=True, text=True, timeout=60)
if run.returncode:
    fail("sh scripts/facts.sh to exit 0", run.stderr.strip()[-200:])
facts = json.loads((fm.ROOT / "docs" / "facts.json").read_text())
need = ["games", "rounds", "rounds_with_push", "fair_rounds", "headline", "simple", "fair", "impact", "push_rule", "test_size"]
missing = [k for k in need if k not in facts]
if missing:
    fail("docs/facts.json to hold " + ", ".join(need), "missing " + ", ".join(missing) + f" (it has {', '.join(facts)})")
if not fm.ROUNDS.exists():
    fail("web/public/local/rounds.json to recount from", "no such file")
rows = fm.load(fm.ROUNDS)
pooled = fm.load(fm.POOLED)
fair_rows = [r for r in rows if fm.is_fair(r)]
for k, v in [("games", pooled["games"]), ("rounds", pooled["rounds"]), ("rounds_with_push", len(rows)), ("fair_rounds", len(fair_rows))]:
    if facts[k] != v:
        fail(f"{k} = {v}", facts[k])


def flags(fold):
    simple, fair = {}, {}
    for key, rs in fm.pushes_of([r for r in rows if r["fold"] == fold and r["buy"] == "full"]).items():
        for resp in fm.all_responses(rs):
            n = fm.naive(rs, resp)
            if min(n[0], n[1]) >= fm.MIN and (n[4] < 0 or n[3] > 0):
                simple[key + (resp,)] = n
            frs = [r for r in rs if fm.is_fair(r)]
            w, p = fm.matched(frs, resp, "attackers_won"), fm.matched(frs, resp, "planted")
            fair[key + (resp,)] = (w, p, fm.verdict(w, p))
    return simple, fair


simple_t, fair_t = flags("tune")
_, fair_h = flags("holdout")
passed = [k for k in simple_t if fair_t[k][2] in ("held up", "only cut plants")]
held = [k for k in passed if k in fair_h and fair_h[k][2] == fair_t[k][2]]
want = {"simple.flagged": len(simple_t), "fair.flagged": len(passed), "fair.replicated": len(held),
        "impact.before_wrong": len(simple_t) - len(held), "impact.of": len(simple_t)}
for path, v in want.items():
    a, b = path.split(".")
    if facts[a].get(b) != v:
        fail(f"{path} = {v}", facts[a].get(b))
h = facts["headline"]
best = max((k for k in fair_t if fair_t[k][2] == "held up"), key=lambda k: -fair_t[k][0][2], default=None)
if best is None or (h["site"], h["group"], h["response"]) != best:
    fail(f"headline = the largest round-win gap that held up on the tune fold: {best}", (h.get("site"), h.get("group"), h.get("response")))
hw = fair_h.get(best, ((0, 0, 0.0, 0.0, 0.0),))[0]
saw = (h["holdout"]["n_resp"], h["holdout"]["n_none"], h["holdout"]["win_gap"], *h["holdout"]["win_range"])
again = hw[4] < 0 and min(hw[0], hw[1]) >= fm.MIN  # a handful of rounds can not confirm anything, whatever the range says
if any(abs(a - b) > 0.6 for a, b in zip(saw, hw)) or h["replicated"] != again:
    fail(f"headline on holdout {[round(x, 1) for x in hw]}, replicated {again}", f"{list(saw)}, {h['replicated']}")

import duckdb  # noqa: E402  the second way: the DataGrip query file, run by a different engine

sql = fm.ROOT / "sql" / "headline.sql"
if not sql.exists():
    fail("sql/headline.sql, the DataGrip query that recounts the headline", "no such file")
db = duckdb.connect()
db.execute(f"create view rounds as select * from read_json_auto('{fm.ROUNDS}')")
got = db.execute(sql.read_text()).fetchone()
if tuple(got[:2]) != (hw[0], hw[1]):
    fail(f"sql/headline.sql to return {hw[0]}, {hw[1]}", got)

tally_path = fm.ROOT / "docs" / "pushcheck.json"
if not tally_path.exists():
    fail("docs/pushcheck.json: 20 rounds marked right or wrong by eye", "no such file")
tally = json.loads(tally_path.read_text())
index = {(str(r["series"]), str(r["game"]), str(r["round"])): r for r in rows}
real = [t for t in tally if (str(t["series"]), str(t["game"]), str(t["round"])) in index and isinstance(t.get("right"), bool)]
right = sum(t["right"] for t in real)
if len(real) < 20 or facts["push_rule"] != {"checked": len(real), "right": right}:
    fail(f"20 or more marked real rounds and push_rule = checked {len(real)}, right {right}", facts["push_rule"])
if not re.search(r"\d", str(facts["test_size"])):
    fail("test_size to say how many holdout rounds there are", facts["test_size"])

told = (fm.ROOT / "README.md").read_text()
if f"{right} of {len(real)} rounds were right to both readers" not in told or "two AI models from different companies, not a person" not in told or "pass mark" not in told:
    fail("the README to say how many both readers called right, that no person read them, and the pass mark", "missing")

dump = json.dumps(facts)
readme = re.sub(r"\d{4}-\d{2}-\d{2}|\b20\d\d\b", "", (fm.ROOT / "README.md").read_text())
loose = [n for n in re.findall(r"\d[\d,]{2,}", readme) if not re.search(rf"\b{n.replace(',', '')}\b", dump)]
if loose:
    fail("every number in README.md to appear in docs/facts.json", ", ".join(loose))
print(f"numbers PASS: {len(rows)} pushes, {len(fair_rows)} fair. Headline {best}: holdout {hw[2]:+.0f} pts ({hw[3]:+.0f} to {hw[4]:+.0f}) on "
      f"{hw[0]} against {hw[1]} rounds, replicated {again}. Simple table flagged {len(simple_t)}, {len(held)} hold up fairly on new rounds: "
      f"{len(simple_t) - len(held)} of {len(simple_t)} calls not supported. Push rule right on {right} of {len(real)}. SQL recount agrees.")
