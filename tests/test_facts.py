"""Tests for the facts script, the SQL recount and the push check picker. Hand-made rows, not match data."""
import json
import pathlib
import random
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from wst import facts, pushcheck  # noqa: E402


def row(i, fold, response, won, planted, alive=(5, 5), site="A", group="mid", buy="full"):
    return {"series": "s", "game": "g", "round": f"round-{i}", "date": "2026-01-01", "fold": fold, "team": "t",
            "site": site, "group": group, "buy": buy, "def_buy": "full", "att_alive": alive[0], "def_alive": alive[1],
            "def_near": 2, "responses": [response], "outcome": "planted" if planted else "held", "attackers_won": won}


def made_rows():
    """A response that cuts attacker wins on both folds, in two layers of living player counts, plus noise."""
    rng = random.Random(7)
    rows, i = [], 0
    for fold, n in (("tune", 60), ("holdout", 30)):
        for alive in ((5, 5), (5, 4)):
            for response, p in (("smoke", 0.2), ("none", 0.7), ("flash", 0.7)):
                for _ in range(n):
                    i += 1
                    won = rng.random() < p
                    rows.append(row(i, fold, response, won, won or rng.random() < 0.3, alive))
    return rows


def test_simple_counts_plants_with_no_matching():
    rows = [row(i, "tune", "smoke", False, i < 5) for i in range(20)] + [row(100 + i, "tune", "none", True, i < 15) for i in range(20)]
    s = facts.simple(rows, "smoke")
    assert (s["n_resp"], s["n_none"], s["plant_gap"]) == (20, 20, -50.0)
    assert facts.simple_flags(s)


def test_simple_does_not_flag_under_twenty_rounds():
    rows = [row(i, "tune", "smoke", False, False) for i in range(19)] + [row(100 + i, "tune", "none", True, True) for i in range(40)]
    assert not facts.simple_flags(facts.simple(rows, "smoke"))


def test_fold_tables_keep_the_folds_apart():
    rows = made_rows()
    _, tune = facts.fold_tables(rows, "tune")
    _, hold = facts.fold_tables(rows, "holdout")
    assert tune[("A", "mid", "smoke")]["n_resp"] == 120 and hold[("A", "mid", "smoke")]["n_resp"] == 60
    assert tune[("A", "mid", "smoke")]["verdict"] == "held up"


def test_sql_recount_agrees_with_the_app_maths(tmp_path):
    duckdb = pytest.importorskip("duckdb")
    rows = made_rows()
    path = tmp_path / "rounds.json"
    path.write_text(json.dumps(rows))
    db = duckdb.connect()
    db.execute(f"create view rounds as select * from read_json_auto('{path}')")
    got = db.execute((ROOT / "sql" / "headline.sql").read_text()).fetchone()
    _, tune = facts.fold_tables(rows, "tune")
    _, hold = facts.fold_tables(rows, "holdout")
    best = min((k for k, c in tune.items() if c["verdict"] == "held up"), key=lambda k: tune[k]["win_gap"])
    h = hold[best]
    assert tuple(got[5:8]) == best
    assert (got[0], got[1]) == (h["n_resp"], h["n_none"])
    assert got[2] == pytest.approx(h["win_gap"], abs=0.11)
    assert got[3] == pytest.approx(h["win_range"][0], abs=0.11) and got[4] == pytest.approx(h["win_range"][1], abs=0.11)


def test_push_rule_counts_only_real_rounds_marked_true_or_false(tmp_path, monkeypatch):
    rows = [row(i, "tune", "none", True, True) for i in range(25)]
    marks = [{"series": "s", "game": "g", "round": f"round-{i}", "right": i % 5 != 0} for i in range(22)]
    marks += [{"series": "s", "game": "g", "round": "round-23", "right": None},      # not marked
              {"series": "s", "game": "g", "round": "round-999", "right": True}]     # not a real round
    path = tmp_path / "pushcheck.json"
    path.write_text(json.dumps(marks))
    monkeypatch.setattr(facts, "PUSHCHECK", path)
    counted, _ = facts.push_rule(rows)
    assert counted == {"checked": 22, "right": 17}


def test_push_rule_says_not_checked_when_the_file_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(facts, "PUSHCHECK", tmp_path / "nothing.json")
    counted, note = facts.push_rule([])
    assert counted == {"checked": 0, "right": 0} and note.startswith("not checked yet")


def test_pushcheck_picks_the_same_spread_of_rounds_every_time():
    rows = [row(i, "tune", "none", True, True, site=s, group=g) for i, (s, g) in
            enumerate((s, g) for s in "ABC" for g in ("early", "mid", "late") for _ in range(10))]
    a, b = pushcheck.pick(rows), pushcheck.pick(list(reversed(rows)))
    assert [r["round"] for r in a] == [r["round"] for r in b] and len(a) == 20
    assert len({(r["site"], r["group"]) for r in a}) == 9
    assert len({r["round"] for r in a}) == 20



def test_pushcheck_site_letter_sits_inside_its_own_circle_and_on_the_image():
    radius = 150
    for x, y in [(360, 150), (360, 450), (375, 735), (5, 5), (895, 895)]:
        lx, ly = pushcheck.label_spot(x, y, radius)
        assert 0 < lx < pushcheck.SIZE and pushcheck.BAR < ly - 14 and ly + 14 < pushcheck.SIZE
    for x, y in [(360, 150), (360, 450), (375, 735)]:  # about where the three Haven sites fall
        lx, ly = pushcheck.label_spot(x, y, radius)
        assert (lx - x) ** 2 + (ly - y) ** 2 < radius ** 2


def test_pushcheck_draws_nothing_from_after_the_arrival():
    import inspect
    source = inspect.getsource(pushcheck.draw)
    assert 'rnd.get("plant")' not in source and "outcome" not in source
