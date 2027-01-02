"""Tests for the push rules. The rounds here are hand-made shapes to pin the rules down, not match data."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from wst import build, fair, maps, pushes  # noqa: E402

SITES = {"A": [0, 0], "B": [10000, 0]}
SIDE = {"a1": "attacker", "a2": "attacker", "a3": "attacker", "d1": "defender"}
FAR = (5000, 5000)


def rnd(samples, casts=(), plant=None, winner="defender", loadout=20000):
    return {"series": "s", "game": "g", "round": "round-1", "date": "2026-01-01", "side_of": SIDE,
            "attacker": {"id": "t1", "name": "T1", "loadout": loadout}, "defender": {"id": "t2", "name": "T2"},
            "samples": list(samples), "casts": list(casts), "plant": plant, "winner": winner}


def at(xy):
    return {"a1": xy, "a2": xy, "a3": xy, "d1": (0, 0)}


def test_push_needs_three_attackers_inside_the_radius():
    two = {"a1": (100, 0), "a2": (100, 0), "a3": FAR, "d1": (0, 0)}
    r = rnd([(5, two), (12, at((100, 0)))])
    assert pushes.find_push(r, SITES) == ("A", 12)


def test_defenders_on_site_are_not_a_push():
    r = rnd([(5, {"a1": FAR, "a2": FAR, "a3": FAR, "d1": (0, 0)})])
    assert pushes.find_push(r, SITES) is None
    assert pushes.describe(r, SITES) is None


def test_edge_of_radius():
    far, on = pushes.ARRIVE_RADIUS, pushes.ON_SITE_RADIUS
    group = lambda first, rest: rnd([(3, {"a1": (first, 0), "a2": (rest, 0), "a3": (rest, 0), "d1": (0, 0)})])
    assert pushes.find_push(group(on, far), SITES) == ("A", 3)
    assert pushes.find_push(group(on, far + 1), SITES) is None
    assert pushes.find_push(group(on + 1, far), SITES) is None  # three at the edge, nobody on planting ground yet


def test_the_other_site_needs_the_same_arrival():
    edge = (10000 - pushes.ARRIVE_RADIUS, 0)
    assert pushes.went_next(rnd([(20, at((0, 0))), (50, at(edge))]), "A", 20, SITES) is None
    assert pushes.went_next(rnd([(20, at((0, 0))), (50, at((10000, 0)))]), "A", 20, SITES) == "B"


def test_response_must_be_a_defender_cast_just_before_and_near():
    cast = lambda t, side, x=0: {"t": t, "side": side, "ability": f"{side}-{t}-{x}", "x": x, "y": 0}
    r = rnd([(20, at((0, 0)))], casts=[
        cast(15, "defender"),            # counts
        cast(15, "attacker"),            # wrong side
        cast(9, "defender"),             # too early
        cast(20, "defender"),            # at arrival, not before
        cast(15, "defender", x=9000),    # other side of the map
    ])
    assert pushes.responses(r, SITES["A"], 20) == ["defender-15-0"]


def test_no_response_is_labelled_none():
    assert pushes.describe(rnd([(20, at((0, 0)))]), SITES)["responses"] == ["none"]


def test_outcomes():
    here = rnd([(20, at((0, 0)))], plant={"t": 30, "x": 50, "y": 0})
    there = rnd([(20, at((0, 0)))], plant={"t": 60, "x": 9900, "y": 0})
    rotated = rnd([(20, at((0, 0))), (50, at((10000, 0)))])
    stayed = rnd([(20, at((0, 0))), (50, at((300, 0)))])
    assert pushes.outcome(here, "A", 20, SITES) == "planted"
    assert pushes.outcome(there, "A", 20, SITES) == "turned_back"
    assert pushes.outcome(rotated, "A", 20, SITES) == "turned_back"
    assert pushes.outcome(stayed, "A", 20, SITES) == "held"
    won_anyway = rnd([(20, at((0, 0))), (50, at((300, 0)))], winner="attacker")
    assert pushes.outcome(won_anyway, "A", 20, SITES) == "wiped"  # no plant, attackers won: not a stop


def test_went_next_names_the_other_site():
    here = rnd([(20, at((0, 0)))], plant={"t": 30, "x": 50, "y": 0})
    planted_there = rnd([(20, at((0, 0)))], plant={"t": 60, "x": 9900, "y": 0})
    rotated = rnd([(20, at((0, 0))), (50, at((10000, 0)))])
    stayed = rnd([(20, at((0, 0))), (50, at((300, 0)))])
    assert pushes.went_next(here, "A", 20, SITES) is None
    assert pushes.went_next(planted_there, "A", 20, SITES) == "B"
    assert pushes.went_next(rotated, "A", 20, SITES) == "B"
    assert pushes.went_next(stayed, "A", 20, SITES) is None
    assert pushes.describe(planted_there, SITES)["next"] == "B"
    assert pushes.describe(planted_there, SITES)["next_planted"] is True
    assert pushes.describe(rotated, SITES)["next_planted"] is False


def test_next_counts_add_up_to_the_rounds_that_turned_back():
    rows = [pushes.describe(r, SITES) for r in (
        rnd([(20, at((0, 0)))], plant={"t": 30, "x": 50, "y": 0}),
        rnd([(20, at((0, 0)))], plant={"t": 60, "x": 9900, "y": 0}),
        rnd([(20, at((0, 0))), (50, at((10000, 0)))]),
        rnd([(20, at((0, 0))), (50, at((300, 0)))]))]
    assert pushes.pool_next(rows) == {("t1", "A", "mid", "B"): {"n": 2, "planted": 1}}


def test_build_stops_before_writing_when_the_feed_was_not_read():
    assert build.unread(0, [], 396) == "No rounds were read from 396 series. Nothing was written."
    assert "3 of 396 series could not be read" in build.unread(8000, [["1", "x"], ["2", "x"], ["3", "x"]], 396)
    assert build.unread(8137, [], 396) is None


def test_time_groups():
    assert [pushes.group(t) for t in (0, 19.9, 20, 39.9, 40, 95)] == ["early", "early", "mid", "mid", "late", "late"]


def test_living_counts_follow_deaths_and_revives_and_skip_players_never_on_the_map():
    r = rnd([(1, at((0, 0))), (20, at((0, 0)))])
    r["side_of"] = {**SIDE, "d2": "defender", "bench": "defender"}
    r["samples"][0][1]["d2"] = (0, 0)
    r["life"] = [(5, "d2", False), (8, "a1", False), (12, "a1", True), (30, "a2", False)]
    alive, dead = pushes.alive_at(r, 20)
    assert alive == {"attacker": 3, "defender": 1} and dead == {"d2"}


def test_defenders_near_uses_last_known_position_of_the_living():
    side = {**SIDE, "d2": "defender", "d3": "defender"}
    r = rnd([(1, {"d1": (0, 0), "d2": (pushes.NEAR_RADIUS, 0), "d3": (pushes.NEAR_RADIUS + 1, 0)}),
             (10, {"d1": (9000, 0)}),      # d1 walked away
             (25, {"d3": (0, 0)})])        # after arrival, does not count
    r["side_of"] = side
    assert pushes.defenders_near(r, SITES["A"], 20, set()) == 1
    assert pushes.defenders_near(r, SITES["A"], 20, {"d2"}) == 0


def test_describe_carries_what_the_fair_comparison_needs():
    r = rnd([(20, at((0, 0)))])
    r["defender"]["loadout"] = pushes.FULL_BUY
    row = pushes.describe(r, SITES)
    assert (row["group"], row["buy"], row["def_buy"]) == ("mid", "full", "full")
    assert (row["att_alive"], row["def_alive"], row["def_near"]) == (3, 1, 1)


def test_buy_type_and_bucket():
    assert pushes.buy_type(pushes.FULL_BUY) == "full"
    assert pushes.buy_type(pushes.FULL_BUY - 1) == "not_full"
    assert pushes.bucket(19.9) == 10 and pushes.bucket(20) == 20


def test_pool_counts_each_round_once_per_ability_and_once_in_any():
    rows = [
        {"team": "t1", "site": "A", "bucket": 10, "buy": "full", "responses": ["x", "y"], "outcome": "planted", "attackers_won": True},
        {"team": "t1", "site": "A", "bucket": 10, "buy": "full", "responses": ["x"], "outcome": "held", "attackers_won": False},
        {"team": "t1", "site": "A", "bucket": 10, "buy": "not_full", "responses": ["x"], "outcome": "held", "attackers_won": False},
    ]
    cells = pushes.pool(rows)
    assert cells[("t1", "A", 10, "full", "x")] == {"n": 2, "planted": 1, "turned_back": 0, "held": 1, "wiped": 0, "attackers_won": 1}
    assert cells[("t1", "A", 10, "full", "y")]["n"] == 1
    assert cells[("t1", "A", 10, "full", "any")]["n"] == 2
    assert cells[("t1", "A", 10, "not_full", "x")]["n"] == 1  # buy types never mix


def test_minimap_transform_swaps_axes():
    m = {"xMultiplier": 0.0001, "yMultiplier": -0.0001, "xScalarToAdd": 0.5, "yScalarToAdd": 0.5}
    u, v = maps.to_minimap(m, 1000, 2000)
    assert abs(u - 0.7) < 1e-9 and abs(v - 0.4) < 1e-9


def test_path_keeps_one_point_per_five_seconds():
    r = rnd([(1, at((0, 0))), (2, at((10, 0))), (6, at((20, 0))), (40, at((30, 0)))])
    assert pushes.centroid_path(r, 30) == [(10, 0), (20, 0)]


def fair_row(responses, att, dfn, won, planted, **over):
    return {"site": "A", "group": "early", "buy": "full", "def_buy": "full", "def_near": 1, "date": "2026-01-01",
            "att_alive": att, "def_alive": dfn, "responses": responses,
            "outcome": "planted" if planted else ("wiped" if won else "held"), "attackers_won": won, **over}


def test_fair_rounds_need_both_full_buys_and_a_defender_near():
    assert fair.is_fair(fair_row(["none"], 5, 5, True, True))
    assert not fair.is_fair(fair_row(["none"], 5, 5, True, True, def_buy="not_full"))
    assert not fair.is_fair(fair_row(["none"], 5, 5, True, True, buy="not_full"))
    assert not fair.is_fair(fair_row(["none"], 5, 5, True, True, def_near=0))


def test_compare_only_inside_the_same_living_counts():
    # 5v5: smoke 1 of 4 won, none 3 of 4 won. 5v4 has smoke rounds only, so it is left out.
    rows = ([fair_row(["smoke"], 5, 5, i < 1, i < 1) for i in range(4)]
            + [fair_row(["none"], 5, 5, i < 3, i < 3) for i in range(4)]
            + [fair_row(["smoke"], 5, 4, True, True) for _ in range(9)]
            + [fair_row(["flash"], 5, 5, True, True)])  # another ability: neither side
    c = fair.compare(rows, "smoke")
    assert (c["n_resp"], c["n_none"], c["layers"]) == (4, 4, 1)
    assert c["win_gap"] == -50.0 and c["plant_gap"] == -50.0
    assert c["win_range"][0] < -50 < c["win_range"][1]


def test_an_unfair_mix_does_not_fake_a_gap():
    # The smoke comes out more in 5v3 rounds, which attackers win anyway. Inside each layer it changes nothing.
    rows = ([fair_row(["smoke"], 5, 3, True, True) for _ in range(30)] + [fair_row(["none"], 5, 3, True, True) for _ in range(10)]
            + [fair_row(["smoke"], 5, 5, i < 5, i < 5) for i in range(10)] + [fair_row(["none"], 5, 5, i < 15, i < 15) for i in range(30)])
    assert fair.compare(rows, "smoke")["win_gap"] == 0.0


def test_verdicts():
    c = lambda win, plant, n=30: {"n_resp": n, "n_none": 30, "win_range": win, "plant_range": plant}
    assert fair.verdict(c([-20, -2], [-5, 5])) == "held up"
    assert fair.verdict(c([-10, 4], [-30, -8])) == "only cut plants"
    assert fair.verdict(c([1, 20], [-30, -8])) == "went worse"
    assert fair.verdict(c([-10, 10], [-10, 10])) == "no clear effect"
    assert fair.verdict(c([-20, -2], [-5, 5], n=19)) == "too few rounds"


def test_holdout_is_the_newest_dates_with_no_overlap():
    rows = [fair_row(["none"], 5, 5, True, True, date=f"2026-01-{d:02d}") for d in range(1, 11) for _ in range(10)]
    cut = fair.split_folds(rows)
    assert cut == "2026-01-08"
    assert all((r["fold"] == "holdout") == (r["date"] >= cut) for r in rows)


def test_the_public_excerpt_is_small_and_names_no_match_or_player():
    row = lambda i, site: {"team": "t1", "site": site, "group": "late", "outcome": "held", "attackers_won": False, "responses": ["none"],
                           "path": [[0.5, 0.5], [1.2, 0.5]], "series": f"series-{i}", "game": "game-x", "round": f"round-{i}", "date": "2026-01-01"}
    rows = [row(i, "A") for i in range(12)] + [row(99, "B")]
    got = build.team_rounds(rows)
    assert got["t1"]["push"] == "A|late" and got["t1"]["of"] == 12 and len(got["t1"]["rounds"]) == build.TEAM_ROUNDS
    assert got["t1"]["rounds"][0] == ["held", 0, [[0.5, 0.5]], []]
    assert not any(word in str(got) for word in ("series", "game-x", "round-", "2026"))
