import itertools
import json
from pathlib import Path

import numpy as np
import pytest

from solenne_v12.car import build
from solenne_v12.shape import LIMITS, Shape

CASES = Path(__file__).parent / "shape_cases.json"
CORNERS = [dict(zip(LIMITS, c, strict=True)) for c in itertools.product(*LIMITS.values())]


def grid():
    a = [np.linspace(*r) for r in ((-1130, 1130, 13), (-2450, 2420, 60), (0, 1200, 40))]
    return np.stack(np.meshgrid(*a, indexing="ij"), -1).reshape(-1, 3)


def test_zero_changes_nothing():
    assert Shape()(grid()) == pytest.approx(grid())


def test_dials_have_limits():
    with pytest.raises(ValueError, match="roof"):
        Shape(roof=500)


def test_space_never_folds():
    """Even with every dial at its end, height keeps rising and length keeps running back."""
    p = grid()
    for dials in CORNERS:
        f = Shape(**dials)
        for axis in (1, 2):
            step = np.eye(3)[axis] * 5
            assert (f(p + step) - f(p))[:, axis].min() > 1


@pytest.fixture(scope="module")
def long_car():
    return build(Shape(**{k: v[1] for k, v in LIMITS.items()}))


def test_whole_car_follows(long_car):
    plain = build()
    size = [np.array([s.bounds for s, _, _ in c.parts.values()]) for c in (plain, long_car)]
    length = [a[:, 1, 1].max() - a[:, 0, 1].min() for a in size]
    assert length[1] - length[0] == pytest.approx(LIMITS["wheelbase"][1], abs=1)
    for name in ("tire_front_left", "steering_wheel", "engine_block"):
        a, b = plain.parts[name][0], long_car.parts[name][0]
        assert np.ptp(b.bounds, axis=0) == pytest.approx(np.ptp(a.bounds, axis=0)), name
    assert long_car.parts["tire_rear_right"][0].bounds[0, 2] == pytest.approx(0, abs=1)


@pytest.mark.parametrize(
    "a, b",
    [
        ("door_left", "fender_left"),
        ("roof", "windshield"),
        ("tire_front_left", "liner_front_left"),
        ("tire_rear_left", "liner_rear_left"),
        ("tire_front_left", "fender_left"),
        ("tire_rear_left", "quarter_left"),
    ],
)
def test_stretched_neighbours_do_not_touch(long_car, a, b):
    both = long_car.parts[a][0] & long_car.parts[b][0]
    assert both.volume == pytest.approx(0, abs=1)


def test_numbers_for_the_web_page():
    """The page has its own copy of the formula. Delete the file and run this to rewrite it."""
    rng = np.random.default_rng(12)
    cases = []
    for i in range(6):
        d = {k: round(float(rng.uniform(*v)), 1) for k, v in LIMITS.items()}
        p = np.round(rng.uniform([-1130, -2450, 0], [1130, 2420, 1200], (40, 3)), 1)
        moved = np.round(Shape(**d)(p), 5)
        cases.append({"dials": d, "points": p.tolist(), "moved": moved.tolist()})
    now = json.loads(json.dumps({"limits": LIMITS, "cases": cases}))
    if not CASES.exists():
        CASES.write_text(json.dumps(now, separators=(",", ":")) + "\n")
    saved = json.loads(CASES.read_text())
    assert saved["limits"] == now["limits"]
    for a, b in zip(saved["cases"], now["cases"], strict=True):
        assert a["dials"] == b["dials"]
        assert np.array(a["moved"]) == pytest.approx(np.array(b["moved"]))
