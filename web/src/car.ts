import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { bend, bendNormal, FLAT, lift, stretch, wide, type Dials } from "./warp";
import { weave } from "./studio";

type Material = THREE.MeshPhysicalMaterial;

/** One part of the car. Its geometry is stored around `home`, in its joint's frame, in mm. */
export interface Part {
  name: string;
  system: string;
  mesh: THREE.Mesh<THREE.BufferGeometry, Material>;
  material: Material;
  joint?: Joint;
  home: THREE.Vector3;
  points: Float32Array; // as designed, in car coordinates
  normals: Float32Array;
  anchor?: THREE.Vector3; // set on parts that keep their shape
  apart: THREE.Vector3; // where the part flies in the exploded view, in its joint's frame
}

export interface Joint {
  name: string;
  node: THREE.Group;
  frame: THREE.Matrix4; // as designed
  rest: THREE.Matrix4;
  low: number;
  high: number;
}

const UP = new THREE.Matrix4().makeRotationX(Math.PI / 2).scale(new THREE.Vector3(1e3, 1e3, 1e3));

export async function loadScene(
  file: string, progress?: (share: number) => void,
): Promise<THREE.Group> {
  const g = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
    .loadAsync(import.meta.env.BASE_URL + file, (e) => e.total && progress?.(e.loaded / e.total));
  return g.scene;
}

export class Car {
  /** Millimetres with z up inside, metres with y up outside. */
  readonly root = new THREE.Group();
  readonly parts: Part[] = [];
  readonly byName = new Map<string, Part>();
  readonly joints = new Map<string, Joint>();
  readonly materials = new Set<Material>();
  paint!: Material;
  dials: Dials = { ...FLAT };
  private lamps: [Material, number][] = [];

  constructor(file: THREE.Object3D) {
    this.root.rotation.x = -Math.PI / 2;
    this.root.scale.setScalar(1e-3);
    file.updateWorldMatrix(true, true);
    file.traverse((o) => {
      if (o.userData.joint) this.addJoint(o);
    });
    file.traverse((o) => {
      if (o instanceof THREE.Mesh) this.addPart(o);
    });
    const twill = weave();
    for (const m of this.materials) {
      if (m.name === "carbon") {
        m.map = twill;
        m.color.set(0xffffff);
        m.clearcoat = 0.4;
      }
      if (m.name === "paint") this.paint = m;
      if (m.name.startsWith("light_")) this.lamps.push([m, m.emissiveIntensity]);
      if (m.transparent) m.depthWrite = false;
    }
    this.planExplosion();
    this.root.updateMatrixWorld(true);
  }

  private addJoint(o: THREE.Object3D): void {
    const frame = UP.clone().multiply(o.matrixWorld);
    const at = new THREE.Vector3(), turn = new THREE.Quaternion(), size = new THREE.Vector3();
    frame.decompose(at, turn, size);
    frame.compose(at, turn, new THREE.Vector3(1, 1, 1));
    const node = new THREE.Group();
    node.name = o.name;
    node.matrixAutoUpdate = false;
    node.matrix.copy(frame);
    this.root.add(node);
    const { low, high } = o.userData as { low: number; high: number };
    this.joints.set(o.name, { name: o.name, node, frame, rest: frame.clone(), low, high });
  }

  private addPart(o: THREE.Mesh): void {
    const note = { ...o.parent?.userData, ...o.userData } as { system?: string; anchor?: number[] };
    const name = o.name.replace(/_\d+$/, ""); // the loader numbers a part named like its joint
    const material = o.material as Material;
    this.materials.add(material);
    const toCar = UP.clone().multiply(o.matrixWorld);
    const p = o.geometry.getAttribute("position"), n = o.geometry.getAttribute("normal");
    const points = new Float32Array(p.count * 3), normals = new Float32Array(p.count * 3);
    const v = new THREE.Vector3(), turn = new THREE.Matrix3().getNormalMatrix(toCar);
    for (let i = 0; i < p.count; i++) {
      v.fromBufferAttribute(p, i).applyMatrix4(toCar).toArray(points, 3 * i);
      v.fromBufferAttribute(n, i).applyMatrix3(turn).normalize().toArray(normals, 3 * i);
    }
    let up: THREE.Object3D | null = o;
    while (up && !up.userData.joint) up = up.parent;
    const joint = up ? this.joints.get(up.name) : undefined;

    const geometry = new THREE.BufferGeometry();
    geometry.setIndex(o.geometry.getIndex());
    geometry.setAttribute("position", new THREE.BufferAttribute(new Float32Array(points.length), 3));
    geometry.setAttribute("normal", new THREE.BufferAttribute(new Float32Array(points.length), 3));
    if (material.name === "carbon") geometry.setAttribute("uv", weaveUv(points, normals));
    const mesh = new THREE.Mesh(geometry, material);
    mesh.name = name;
    if (material.transparent) mesh.renderOrder = 1;
    (joint?.node ?? this.root).add(mesh);

    const box = new THREE.Box3().setFromArray(points);
    const part: Part = {
      name, system: note.system ?? "body", mesh, material, joint, points, normals,
      home: box.getCenter(new THREE.Vector3()), apart: new THREE.Vector3(),
      anchor: note.anchor && new THREE.Vector3().fromArray(note.anchor),
    };
    if (joint) part.home.applyMatrix4(joint.frame.clone().invert());
    mesh.position.copy(part.home);
    mesh.userData.part = part;
    this.parts.push(part);
    this.byName.set(name, part);
    this.fill(part, FLAT, true);
  }

  /** Write a part's geometry for a shape. Normals take longer, so sliders skip them. */
  private fill(part: Part, d: Dials, withNormals: boolean): void {
    const { points: a, normals: b, joint, mesh, home } = part;
    const g = mesh.geometry;
    const out = g.getAttribute("position").array as Float32Array;
    const nor = g.getAttribute("normal").array as Float32Array;
    const m = joint ? joint.rest.clone().invert().elements : new THREE.Matrix4().elements;
    const k = wide(d);
    for (let i = 0; i < a.length; i += 3) {
      const x = a[i], y = a[i + 1], z = a[i + 2];
      const u = x * k, v = y + stretch(d, y), w = z + lift(d, x, y, z);
      out[i] = m[0] * u + m[4] * v + m[8] * w + m[12] - home.x;
      out[i + 1] = m[1] * u + m[5] * v + m[9] * w + m[13] - home.y;
      out[i + 2] = m[2] * u + m[6] * v + m[10] * w + m[14] - home.z;
      if (!withNormals) continue;
      const [p, q, r] = bendNormal(d, x, y, z, b[i], b[i + 1], b[i + 2]);
      nor[i] = m[0] * p + m[4] * q + m[8] * r;
      nor[i + 1] = m[1] * p + m[5] * q + m[9] * r;
      nor[i + 2] = m[2] * p + m[6] * q + m[10] * r;
    }
    g.getAttribute("position").needsUpdate = true;
    if (withNormals) g.getAttribute("normal").needsUpdate = true;
    g.computeBoundingSphere();
    g.computeBoundingBox();
  }

  /** Bend the car. `done` also refreshes the shading. */
  reshape(d: Dials, done: boolean): void {
    const at = new THREE.Vector3();
    for (const j of this.joints.values()) {
      at.setFromMatrixPosition(j.frame);
      j.rest.copy(j.frame).setPosition(...bend(d, at.x, at.y, at.z));
      j.node.matrix.copy(j.rest);
      j.node.matrixWorldNeedsUpdate = true;
    }
    for (const part of this.parts) {
      if (!part.anchor) {
        this.fill(part, d, done);
        continue;
      }
      if (part.joint) continue; // moves with its wheel
      const { x, y, z } = part.anchor;
      const old = new THREE.Vector3(...bend(this.dials, x, y, z));
      const shift = new THREE.Vector3(...bend(d, x, y, z)).sub(old);
      part.home.add(shift);
      part.mesh.position.add(shift);
    }
    this.dials = { ...d };
    this.root.updateMatrixWorld(true);
  }

  /** Move a joint: 0 is closed or lowered, 1 is as far as it goes. Wheels take radians. */
  move(name: string, share: number): void {
    const j = this.joints.get(name)!;
    const t = new THREE.Matrix4();
    if (name === "wing") t.makeTranslation(0, 0, share * j.high);
    else if (name.startsWith("door_")) t.makeRotationZ(share * THREE.MathUtils.degToRad(j.low || j.high));
    else t.makeRotationZ(share);
    j.node.matrix.multiplyMatrices(j.rest, t);
    j.node.matrixWorldNeedsUpdate = true;
  }

  lights(on: boolean): void {
    for (const [m, k] of this.lamps) m.emissiveIntensity = on ? k : 0.02;
  }

  /** Overall size in millimetres, with everything closed. */
  box(): THREE.Box3 {
    const box = new THREE.Box3(), v = new THREE.Vector3();
    for (const { points: p } of this.parts) {
      for (let i = 0; i < p.length; i += 9) {
        box.expandByPoint(v.set(...bend(this.dials, p[i], p[i + 1], p[i + 2])));
      }
    }
    return box;
  }

  private planExplosion(): void {
    const mid = new THREE.Vector3(0, 0, 500);
    const layers: [RegExp, number][] = [ // height of whole layers, from the floor up
      [/underfloor|rear_tray/, 0], [/roof|headliner|engine_glass|windshield|side_glass|buttress|pillar/, 1500],
      [/engine_vents|hood$|wiper|cowl|hood_vanes/, 1250], [/hood_tray/, 900],
    ];
    const rise: Record<string, number> = { engine: 620, cabin: 620, body: 180, trim: 180, rear: 180, chassis: 180 };
    for (const part of this.parts) {
      const c = part.home.clone();
      if (part.joint) c.applyMatrix4(part.joint.frame);
      const go = c.clone().sub(mid).multiply(new THREE.Vector3(0.85, 0.42, 0.15));
      const layer = layers.find(([test]) => test.test(part.name));
      if (part.system === "engine" || part.system === "cabin") go.set(go.x * 0.2, go.y * 0.45, 0);
      go.z += layer ? layer[1] : rise[part.system];
      if (part.joint) go.applyMatrix3(new THREE.Matrix3().setFromMatrix4(part.joint.frame).transpose());
      part.apart.copy(go);
    }
  }
}

/** Texture coordinates for the carbon weave, laid on along the main axis of each normal. */
function weaveUv(p: Float32Array, n: Float32Array, size = 24): THREE.BufferAttribute {
  const uv = new Float32Array((p.length / 3) * 2);
  for (let i = 0, k = 0; i < p.length; i += 3, k += 2) {
    const x = Math.abs(n[i]), y = Math.abs(n[i + 1]), z = Math.abs(n[i + 2]);
    const [a, b] = z >= x && z >= y ? [0, 1] : x >= y ? [1, 2] : [0, 2];
    uv[k] = p[i + a] / size;
    uv[k + 1] = p[i + b] / size;
  }
  return new THREE.BufferAttribute(uv, 2);
}
