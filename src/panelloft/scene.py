"""Parts with materials and joints, written as one binary glTF file."""

from __future__ import annotations

import json
import struct
import zipfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import numpy as np
from scipy.sparse import coo_matrix

from .curves import Array
from .solid import Frame, Index, Solid


@dataclass(frozen=True)
class Material:
    """A physically based material. Extra values land in the file for viewers to use."""

    name: str
    color: str
    metallic: float = 0
    roughness: float = 0.5
    coat: float = 0
    alpha: float = 1
    glow: float = 0

    def gltf(self) -> dict[str, Any]:
        s = [int(self.color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        rgb = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in s]
        d: dict[str, Any] = {
            "name": self.name,
            "pbrMetallicRoughness": {
                "baseColorFactor": [*rgb, self.alpha],
                "metallicFactor": self.metallic,
                "roughnessFactor": self.roughness,
            },
        }
        if self.alpha < 1:
            d["alphaMode"] = "BLEND"
        ext: dict[str, Any] = {}
        if self.coat:
            ext["KHR_materials_clearcoat"] = {
                "clearcoatFactor": self.coat,
                "clearcoatRoughnessFactor": 0.03,
            }
        if self.glow:
            d["emissiveFactor"] = rgb
            ext["KHR_materials_emissive_strength"] = {"emissiveStrength": self.glow}
        if ext:
            d["extensions"] = ext
        return d


@dataclass(frozen=True)
class Joint:
    """How a group moves: turning about its frame's z in degrees, or sliding along it in mm."""

    kind: str
    frame: Frame
    low: float = 0
    high: float = 0


@dataclass
class Scene:
    """Named parts, some of them grouped under a joint.

    notes   extra facts about parts, written into the file for viewers to use
    anchors parts that keep their shape when the scene is bent: each follows its anchor point
    """

    name: str
    joints: dict[str, Joint] = field(default_factory=dict)
    parts: dict[str, tuple[Solid, Material, str | None]] = field(default_factory=dict)
    notes: dict[str, dict[str, Any]] = field(default_factory=dict)
    anchors: dict[str, tuple[float, float, float]] = field(default_factory=dict)

    def add(self, name: str, solid: Solid, material: Material, group: str | None = None) -> None:
        if name in self.parts:
            raise ValueError(f"there is already a part called {name!r}")
        if group is not None and group not in self.joints:
            raise ValueError(f"there is no joint called {group!r}")
        if solid.body.is_empty():
            raise ValueError(f"part {name!r} came out empty")
        self.parts[name] = (solid, material, group)

    def add_pair(
        self, name: str, solid: Solid, material: Material, group: str | None = None
    ) -> None:
        """Add a part as drawn (left) and its mirror image (right)."""
        for side, s in (("left", solid), ("right", solid.mirrored())):
            self.add(f"{name}_{side}", s, material, f"{group}_{side}" if group else None)

    def warped(self, f: Callable[[Array], Array]) -> Scene:
        """Bend the whole scene. `f` maps an (n, 3) array of points to their new places."""

        def follow(point: Any) -> Array:
            a = np.array([point], float)
            return np.asarray(f(a) - a)[0]

        joints = {}
        for name, j in self.joints.items():
            x, y, z = np.add(j.frame.origin, follow(j.frame.origin))
            joints[name] = replace(j, frame=replace(j.frame, origin=(x, y, z)))
        out = Scene(self.name, joints, notes=self.notes)
        for name, (solid, material, group) in self.parts.items():
            if name in self.anchors:
                at = self.anchors[name]
                solid = solid.moved(*follow(at))
                x, y, z = np.add(at, follow(at))
                out.anchors[name] = (x, y, z)
            else:
                solid = solid.warped(f)
            out.add(name, solid, material, group)
        return out

    @property
    def triangles(self) -> int:
        return sum(s.body.num_tri() for s, _, _ in self.parts.values())

    def write_glb(self, path: str | Path, crease: float = 32) -> Path:
        """Write the scene in metres with y up, which is what glTF viewers expect."""
        blob = bytearray()
        views: list[dict[str, Any]] = []
        accessors: list[dict[str, Any]] = []
        meshes: list[dict[str, Any]] = []
        materials: list[Material] = []
        nodes: list[dict[str, Any]] = [
            {"name": self.name, "rotation": [-(0.5**0.5), 0, 0, 0.5**0.5], "children": []}
        ]
        home = {}
        for name, j in self.joints.items():
            home[name] = len(nodes)
            nodes[0]["children"].append(len(nodes))
            m = np.vstack([j.frame.matrix, [0, 0, 0, 1]])
            m[:3, 3] /= 1000
            nodes.append(
                {
                    "name": name,
                    "matrix": m.T.reshape(-1).tolist(),
                    "children": [],
                    "extras": {"joint": j.kind, "low": j.low, "high": j.high},
                }
            )

        def store(a: np.ndarray, kind: str, target: int, bounds: bool = False) -> int:
            while len(blob) % 4:
                blob.append(0)
            views.append(
                {
                    "buffer": 0,
                    "byteOffset": len(blob),
                    "byteLength": a.nbytes,
                    "target": target,
                }
            )
            blob.extend(a.tobytes())
            d: dict[str, Any] = {
                "bufferView": len(views) - 1,
                "count": len(a) if kind != "SCALAR" else a.size,
                "componentType": 5126 if a.dtype == np.float32 else 5125,
                "type": kind,
            }
            if bounds:
                d["min"], d["max"] = a.min(0).tolist(), a.max(0).tolist()
            accessors.append(d)
            return len(accessors) - 1

        for name, (solid, material, group) in self.parts.items():
            points, normal, faces = shade(*solid.mesh(), crease)
            if group is not None:
                m = self.joints[group].frame.matrix
                points, normal = (points - m[:, 3]) @ m[:, :3], normal @ m[:, :3]
            if material not in materials:
                materials.append(material)
            meshes.append(
                {
                    "name": name,
                    "primitives": [
                        {
                            "attributes": {
                                "POSITION": store(
                                    (points / 1000).astype(np.float32), "VEC3", 34962, True
                                ),
                                "NORMAL": store(normal.astype(np.float32), "VEC3", 34962),
                            },
                            "indices": store(faces.astype(np.uint32).reshape(-1), "SCALAR", 34963),
                            "material": materials.index(material),
                        }
                    ],
                }
            )
            nodes[home[group] if group else 0]["children"].append(len(nodes))
            node = {"name": name, "mesh": len(meshes) - 1}
            extras = dict(self.notes.get(name, {}))
            if name in self.anchors:
                extras["anchor"] = [round(float(v), 3) for v in self.anchors[name]]
            nodes.append({**node, "extras": extras} if extras else node)

        while len(blob) % 4:
            blob.append(0)
        doc = {
            "asset": {"version": "2.0", "generator": "panelloft"},
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": [{k: v for k, v in n.items() if v != []} for n in nodes],
            "meshes": meshes,
            "materials": [m.gltf() for m in materials],
            "accessors": accessors,
            "bufferViews": views,
            "buffers": [{"byteLength": len(blob)}],
            "extensionsUsed": ["KHR_materials_clearcoat", "KHR_materials_emissive_strength"],
        }
        text = json.dumps(doc, separators=(",", ":")).encode()
        text += b" " * (-len(text) % 4)
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(blob)))
            f.write(struct.pack("<I4s", len(text), b"JSON") + text)
            f.write(struct.pack("<I4s", len(blob), b"BIN\0") + blob)
        return path

    def _pick(self, names: Iterable[str] | None) -> dict[str, tuple[Solid, Material, str | None]]:
        return self.parts if names is None else {n: self.parts[n] for n in names}

    def write_stl(
        self, path: str | Path, scale: float = 1, names: Iterable[str] | None = None
    ) -> Path:
        """Write the parts as one binary STL file in millimetres."""
        tri = []
        for solid, _, _ in self._pick(names).values():
            points, faces = solid.mesh()
            tri.append(points[faces] * scale)
        p = np.concatenate(tri)
        n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        a = np.zeros(len(p), np.dtype([("v", "<f4", (4, 3)), ("extra", "<u2")]))
        a["v"][:, 0], a["v"][:, 1:] = n, p
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"panelloft".ljust(80) + struct.pack("<I", len(a)) + a.tobytes())
        return path

    def write_3mf(
        self, path: str | Path, scale: float = 1, names: Iterable[str] | None = None
    ) -> Path:
        """Write the parts as a 3MF file for a slicer: separate, named and colored objects."""
        parts = self._pick(names)
        materials = list(dict.fromkeys(m for _, m, _ in parts.values()))
        base = "".join(
            f'<base name="{escape(m.name)}" displaycolor="{m.color.upper()}FF"/>' for m in materials
        )
        out = [
            '<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
            'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
            f'<metadata name="Title">{escape(self.name)}</metadata>'
            f'<resources><basematerials id="1">{base}</basematerials>'
        ]
        items = []
        for i, (name, (solid, material, _)) in enumerate(parts.items(), 2):
            points, faces = solid.mesh()
            v = "".join(
                f'<vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in points * scale
            )
            t = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in faces)
            out.append(
                f'<object id="{i}" type="model" name="{escape(name)}" pid="1" '
                f'pindex="{materials.index(material)}"><mesh><vertices>{v}</vertices>'
                f"<triangles>{t}</triangles></mesh></object>"
            )
            items.append(f'<item objectid="{i}"/>')
        out.append(f"</resources><build>{''.join(items)}</build></model>")
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", CONTENT_TYPES)
            z.writestr("_rels/.rels", RELATIONS)
            z.writestr("3D/3dmodel.model", "".join(out))
        return path


CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" '
    'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="model" '
    'ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'
)
RELATIONS = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="r1" Target="/3D/3dmodel.model" '
    'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
)


def shade(points: Array, faces: Index, crease: float) -> tuple[Array, Array, Index]:
    """Give each face corner a normal: smooth across gentle bends, sharp past `crease` degrees."""
    p = points[faces]
    area = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    unit = area / np.maximum(np.linalg.norm(area, axis=1, keepdims=True), 1e-12)
    n = len(faces)
    face, vert = np.repeat(np.arange(n), 3), faces.reshape(-1)
    use = coo_matrix((np.ones(3 * n), (np.arange(3 * n), vert)), shape=(3 * n, len(points))).tocsr()
    pair = (use @ use.T).tocoo()  # corners that share a vertex
    near = np.einsum("ij,ij->i", unit[face[pair.row]], unit[face[pair.col]])
    ok = near > np.cos(np.radians(crease))
    a, b = pair.row[ok], pair.col[ok]
    normal = np.zeros((3 * n, 3))
    np.add.at(normal, a, area[face[b]])
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
    key = np.column_stack([vert, np.round(normal * 512)]).astype(np.int64)
    _, first, back = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return points[vert[first]], normal[first], back.reshape(-1, 3)
