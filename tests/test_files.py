import struct
import zipfile
from xml.etree import ElementTree

import numpy as np
import pytest

from panelloft import Material, Scene, Solid, box, text
from solenne_v12.kit import SCALE, build_kit, plate
from solenne_v12.materials import FONT

RED = Material("red", "#aa1122")
NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}


def stl_volume(path):
    raw = path.read_bytes()
    n = struct.unpack("<I", raw[80:84])[0]
    a = np.frombuffer(raw[84:], np.dtype([("v", "<f4", (4, 3)), ("extra", "<u2")]))
    assert len(a) == n
    p = a["v"][:, 1:].astype(float)
    return np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() / 6


def test_stl_keeps_the_volume(tmp_path):
    s = Scene("two")
    s.add("a", box((0, 0, 0), (10, 20, 30)), RED)
    s.add("b", box((50, 0, 0), (60, 10, 10)), RED)
    assert stl_volume(s.write_stl(tmp_path / "a.stl")) == pytest.approx(7000)
    half = s.write_stl(tmp_path / "b.stl", scale=0.5, names=["b"])
    assert stl_volume(half) == pytest.approx(125)


def test_3mf_holds_named_colored_objects(tmp_path):
    s = Scene("one")
    s.add("a & b", box((0, 0, 0), (10, 20, 30)), RED)
    with zipfile.ZipFile(s.write_3mf(tmp_path / "a.3mf", scale=0.1)) as z:
        assert {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"} == set(z.namelist())
        root = ElementTree.fromstring(z.read("3D/3dmodel.model"))
    assert root.get("unit") == "millimeter"
    assert root.find(".//m:base", NS).get("displaycolor") == "#AA1122FF"
    thing = root.find(".//m:object", NS)
    assert thing.get("name") == "a & b"
    x = [float(v.get("z")) for v in thing.iter(f"{{{NS['m']}}}vertex")]
    assert max(x) == pytest.approx(3)


def test_text_is_centered_and_as_tall_as_asked():
    a = text("HIT", 10, FONT, at=(5, 7))
    x0, y0, x1, y1 = a.bounds()
    assert y1 - y0 == pytest.approx(10, abs=0.1)
    assert (x0 + x1) / 2 == pytest.approx(5, abs=0.6) and (y0 + y1) / 2 == pytest.approx(7)
    assert len(text("O", 10, FONT).to_polygons()) == 2


def test_kit_pieces_can_be_printed():
    kit = build_kit()
    assert len(kit.parts["body"][0].body.decompose()) == 1
    bed = plate(kit)
    assert len(bed.parts) == 10
    a = np.array([s.bounds for s, _, _ in bed.parts.values()]) * SCALE
    assert (a[:, 1].max(0) - a[:, 0].min(0))[:2].max() < 220
    assert a[:, 0, 2] == pytest.approx(0, abs=1e-6)
    parts = [s for s, _, _ in bed.parts.values()]
    apart = sum(s.volume for s in parts)
    assert Solid.union(parts).volume == pytest.approx(apart, rel=1e-6), "pieces overlap"
