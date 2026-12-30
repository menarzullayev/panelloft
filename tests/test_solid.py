import numpy as np
import pytest

from panelloft import (
    Frame,
    Solid,
    circle,
    extrude,
    helix,
    lerp,
    loft,
    panel,
    polygon,
    rect,
    revolve,
    slab,
    spline3,
    table,
    tube,
    yz,
)


def flat(w=100.0, h=60.0, n=9):
    x, y = np.meshgrid(np.linspace(0, w, n), np.linspace(0, h, n), indexing="ij")
    return np.stack([x, y, 0 * x], -1)


def test_slab_has_the_exact_volume():
    p = flat()
    assert Solid.from_grids(slab(p, p + [0, 0, 5])).volume == pytest.approx(100 * 60 * 5)


def test_panel_is_closed_and_grows_by_its_edge_radius():
    s = Solid.from_grids(panel(flat(), 5, 2, toward=(0, 0, 1)))
    assert s.bounds == pytest.approx(np.array([[-2, -2, -5], [102, 62, 0]]), abs=1e-3)
    assert 100 * 60 * 5 < s.volume < 104 * 64 * 5


def test_panel_faces_the_side_asked_for():
    up = Solid.from_grids(panel(flat(), 5, toward=(0, 0, 1))).bounds
    down = Solid.from_grids(panel(flat(), 5, toward=(0, 0, -1))).bounds
    assert up[0, 2] == pytest.approx(-5) and down[1, 2] == pytest.approx(5)


def test_open_grids_are_refused():
    with pytest.raises(ValueError):
        Solid.from_grids([flat()])


def test_cut_and_mirror():
    s = extrude(rect(40, 40), 10) - extrude(circle(20, segments=256), 10)
    assert s.volume == pytest.approx((1600 - np.pi * 100) * 10, rel=1e-3)
    pair = s.moved(100).both_sides()
    assert pair.volume == pytest.approx(2 * s.volume)
    assert pair.bounds[0, 0] == pytest.approx(-pair.bounds[1, 0])


def test_revolve_loft_and_tube_volumes():
    assert revolve(rect(10, 4, (20, 0)), segments=256).volume == pytest.approx(
        2 * np.pi * 20 * 40, rel=2e-3
    )
    ring = np.array([[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]], float)
    assert loft([ring, ring + [0, 0, 7]]).volume == pytest.approx(700)
    assert tube([[0, 0, 0], [0, 0, 50]], 10, sides=128).volume == pytest.approx(
        np.pi * 25 * 50, rel=1e-3
    )
    coil = helix(60, 20, 3)
    length = np.linalg.norm(np.diff(coil, axis=0), axis=1).sum()
    assert tube(coil, 6, sides=48).volume == pytest.approx(np.pi * 9 * length, rel=2e-2)


def test_frames_put_sketches_where_they_say():
    s = extrude(polygon([[1, 2], [3, 2], [3, 6], [1, 6]]), 5, yz(100))
    assert s.bounds == pytest.approx(np.array([[100, 1, 2], [105, 3, 6]]))
    m = Frame(z=(0, 2, 0), x=(1, 1, 0)).matrix
    assert m[:, :3] @ m[:, :3].T == pytest.approx(np.eye(3))


def test_curves():
    f = table([0, 1, 2], [0, 1, 4])
    assert f([0, 1, 2]) == pytest.approx([0, 1, 4])
    assert f(3) - f(2.5) == pytest.approx(f(2.5) - f(2))  # straight past the end
    p = [np.array(q, float) for q in ([0, 0], [3, 1], [5, 4])]
    assert spline3(*p, np.array(1.0)) == pytest.approx(p[1])
    assert spline3(*p, np.array(2.0)) == pytest.approx(p[2])
    assert lerp(2, 4, 0.25) == pytest.approx(2.5)
