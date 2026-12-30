import numpy as np
import pytest

pytest.importorskip("build123d", reason="needs panelloft[cad]")

from panelloft import (  # noqa: E402
    Material,
    Scene,
    box,
    circle,
    extrude,
    polygon,
    rect,
    revolve,
    tube,
)
from panelloft.cad import exact, write_step  # noqa: E402
from solenne_v12.car import build  # noqa: E402


@pytest.fixture(scope="module")
def car():
    return build()


def test_arcs_become_true_arcs():
    plate = extrude(rect(40, 20, corner=5) - circle(8), 10)
    e = exact(plate)
    assert e.volume == pytest.approx((800 - (4 - np.pi) * 25 - np.pi * 16) * 10, rel=1e-6)
    assert len(e.faces()) == 11  # two flat faces, four sides, four corners and the hole


def test_simple_shapes():
    assert exact(box((1, 2, 3), (11, 22, 33))).volume == pytest.approx(6000)
    ring = revolve(circle(10, (30, 0)))
    assert exact(ring).volume == pytest.approx(2 * np.pi * 30 * np.pi * 25, rel=1e-3)
    s = extrude(polygon([[0, 0], [30, 0], [0, 40]]), 5).turned(z=30).moved(7).mirrored()
    assert exact(s).volume == pytest.approx(3000)
    hoop = tube([[50, 0, 0], [0, 50, 0], [-50, 0, 0], [0, -50, 0], [50, 0, 0]], 8, True)
    assert exact(hoop).volume == pytest.approx(hoop.volume, rel=0.03)


@pytest.mark.parametrize(
    "name",
    ["hood", "door_left", "quarter_right", "wing", "wheel_front_left", "tire_rear_left"]
    + ["engine_block", "exhaust_headers", "steering_wheel", "seat_left", "plate_letters"],
)
def test_both_kernels_agree(car, name):
    """The mesh is made of flat facets, so the exact part is a little fuller."""
    solid = car.parts[name][0]
    e = exact(solid)
    assert e.is_valid
    assert e.volume == pytest.approx(solid.volume, rel=0.03)
    box3 = e.bounding_box()
    assert np.array([tuple(box3.min), tuple(box3.max)]) == pytest.approx(solid.bounds, abs=0.5)


def test_step_keeps_names(tmp_path):
    s = Scene("pair")
    s.add_pair("block", box((5, 0, 0), (10, 5, 5)), Material("red", "#aa1122"))
    words = write_step(s, tmp_path / "pair.step").read_text()
    assert "'block_left'" in words and "'block_right'" in words and "COLOUR_RGB" in words


def test_bent_shapes_are_refused():
    with pytest.raises(ValueError, match="no exact form"):
        exact(box((0, 0, 0), (1, 1, 1)).warped(lambda p: p * 2))
