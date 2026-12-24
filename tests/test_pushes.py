"""Tests for the push rules. The rounds here are hand-made shapes to pin the rules down, not match data."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from wst import maps, pushes  # noqa: E402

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
    inside = rnd([(3, at((pushes.ARRIVE_RADIUS, 0)))])
    outside = rnd([(3, at((pushes.ARRIVE_RADIUS + 1, 0)))])
    assert pushes.find_push(inside, SITES) == ("A", 3)
    assert pushes.find_push(outside, SITES) is None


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
    assert cells[("t1", "A", 10, "full", "x")] == {"n": 2, "planted": 1, "turned_back": 0, "held": 1, "attackers_won": 1}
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
