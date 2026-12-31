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


def read_file(path, rows, right=20, shift=0.0):
    drawn = pushcheck.pick(rows)
    path.write_text("round,site,second,reader_a,reader_b\n" + "".join(
        f"{n},{r['site']},{r['t'] + shift},right,{'right' if n <= right else 'unsure'}\n" for n, r in enumerate(drawn, 1)))
    return path


def some_rounds():
    return [{"series": "s", "game": "g", "round": f"round-{i}", "site": "ABC"[i % 3], "group": "mid", "t": 20.0 + i} for i in range(40)]


def test_push_marks_count_a_round_only_when_both_readers_said_right(tmp_path):
    counted, why = facts.marks(read_file(tmp_path / "read.csv", some_rounds(), right=15), some_rounds())
    assert counted == {"checked": 20, "right": 15} and why is None


def test_push_marks_from_an_older_rule_do_not_count(tmp_path):
    counted, why = facts.marks(read_file(tmp_path / "read.csv", some_rounds(), shift=1.5), some_rounds())
    assert counted == {"checked": 0, "right": 0}
    assert "20 of the 20 marks are for another site or second" in why


def test_push_rule_says_not_checked_when_a_reading_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(facts, "PUSH_READ", tmp_path / "none.csv")
    monkeypatch.setattr(facts, "PUSH_READ_FIRST", tmp_path / "none.csv")
    second, first, note = facts.push_rule(some_rounds())
    assert second == first == {"checked": 0, "right": 0} and note.startswith("not checked")


def test_push_rule_gives_the_planned_reading_first_and_says_it_did_not_pass(tmp_path, monkeypatch):
    monkeypatch.setattr(facts, "PUSH_READ", read_file(tmp_path / "second.csv", some_rounds(), right=15))
    monkeypatch.setattr(facts, "PUSH_READ_FIRST", read_file(tmp_path / "first.csv", some_rounds(), right=12))
    second, first, note = facts.push_rule(some_rounds())
    assert (first["right"], second["right"]) == (12, 15)
    assert note.index("12 of 20") < note.index("15 of 20") and "did not pass either time" in note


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


def test_page_numbers_are_plain_counts_of_the_matched_rounds():
    rows = made_rows()
    on_page, table, counts = facts.page(rows)
    smoke = [r for r in rows if r["responses"] == ["smoke"]]
    none = [r for r in rows if r["responses"] == ["none"]]
    top = on_page["opens_on"]
    assert (top["site"], top["group"], top["response"]) == ("A", "mid", "smoke")
    assert top["with"]["n"] == len(smoke) == 180 and top["without"]["n"] == len(none) == 180
    assert top["with"]["attackers_won"] == sum(r["attackers_won"] for r in smoke)
    assert top["without"]["planted"] == sum(r["outcome"] == "planted" for r in none)
    assert on_page["answers_tried"] == len(table) == 2 and on_page["verdicts"]["held up"] == 1
    assert on_page["with_enough_rounds"] + on_page["too_few_rounds"] == on_page["answers_tried"]


def test_page_leaves_out_layers_with_only_one_kind_of_round():
    rows = made_rows() + [row(9000 + i, "tune", "smoke", True, True, alive=(3, 2)) for i in range(7)]
    on_page, _, _ = facts.page(rows)
    assert on_page["opens_on"]["with"]["n"] == 180  # nothing to compare the 3 against 2 rounds with


def test_share_rounds_halves_up_like_the_page():
    assert facts.share(1, 8) == 13 and facts.share(119, 199) == 60 and facts.share(0, 0) == 0


def test_page_agrees_names_a_count_that_differs(tmp_path, monkeypatch):
    rows = made_rows()
    _, table, counts = facts.page(rows)
    scene = json.loads(json.dumps({"responses": counts}))
    monkeypatch.setattr(facts, "SCENE", tmp_path / "scene.json")
    facts.SCENE.write_text(json.dumps(scene))
    assert facts.page_agrees(table, counts, {"fair": table}) == []
    scene["responses"]["A|mid|smoke"]["without"]["attackers_won"] += 1
    facts.SCENE.write_text(json.dumps(scene))
    bad = facts.page_agrees(table, counts, {"fair": table[:1]})
    assert len(bad) == 2 and "A|mid|smoke without attackers_won" in bad[1]
