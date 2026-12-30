import json
import struct

import numpy as np
import pytest

from solenne_v12.car import build
from solenne_v12.form import Form, Shape


@pytest.fixture(scope="module")
def car():
    return build()


def test_every_part_is_a_solid(car):
    assert len(car.parts) > 150
    for name, (solid, _, _) in car.parts.items():
        assert solid.volume > 0, name


def test_car_is_the_size_it_should_be(car):
    a = np.array([s.bounds for n, (s, _, _) in car.parts.items() if "mirror" not in n])
    size = a[:, 1].max(0) - a[:, 0].min(0)
    assert size == pytest.approx([2040, 4890, 1160], abs=60)


def test_wheels_stand_on_the_ground(car):
    for name in ("tire_front_left", "tire_rear_right"):
        assert car.parts[name][0].bounds[0, 2] == pytest.approx(0, abs=1)


def test_left_and_right_match(car):
    for name, (solid, _, _) in car.parts.items():
        if name.endswith("_left"):
            other = car.parts[name.removesuffix("left") + "right"][0]
            assert other.volume == pytest.approx(solid.volume, rel=1e-3), name


@pytest.mark.parametrize(
    "a, b",
    [
        ("door_left", "fender_left"),
        ("door_left", "quarter_left"),
        ("hood", "fender_left"),
        ("nose", "hood"),
        ("roof", "windshield"),
        ("tire_front_left", "liner_front_left"),
        ("tire_rear_left", "liner_rear_left"),
        ("brake_disc_front_left", "caliper_front_left"),
        ("seat_left", "steering_wheel"),
    ],
)
def test_neighbours_do_not_touch(car, a, b):
    assert (car.parts[a][0] & car.parts[b][0]).volume == pytest.approx(0, abs=1)


def test_glb_is_well_formed(car, tmp_path):
    raw = car.write_glb(tmp_path / "car.glb").read_bytes()
    magic, version, length, size, kind = struct.unpack("<4sIII4s", raw[:20])
    assert (magic, version, length, kind) == (b"glTF", 2, len(raw), b"JSON")
    doc = json.loads(raw[20 : 20 + size])
    assert len(doc["meshes"]) == len(car.parts)
    names = {n["name"] for n in doc["nodes"]}
    assert {"door_left", "door_right", "wing", "wheel_front_left"} <= names


def test_shape_dials_change_the_body():
    a, b = Form(), Form(Shape(width=1.05, roof=1.1))
    assert b.lower(0, 3)[0] == pytest.approx(1.05 * a.lower(0, 3)[0])
    assert b.canopy(100, 1)[2] > a.canopy(100, 1)[2] + 20


def test_surfaces_meet_where_they_share_a_line():
    f = Form()
    belt = f.canopy(100, 0)
    assert f.lower(belt[1], 1)[0] == pytest.approx(belt[0], abs=1)
    p = f.plan(700, -1900)
    assert p[:2] == pytest.approx([700, -1900])
    q = f.flank(0, 500)
    assert f.lower(0, 3)[0] > q[0] > f.lower(0, 5)[0] - 80
