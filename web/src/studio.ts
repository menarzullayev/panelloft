import * as THREE from "three";

/** A dark room with softboxes, turned into the light and the reflections on the car. */
export function studioLight(renderer: THREE.WebGLRenderer): THREE.Texture {
  const room = new THREE.Scene();
  room.background = new THREE.Color(0x07080a);
  const box = (w: number, h: number, power: number, at: [number, number, number]) => {
    const m = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide });
    m.color.setScalar(power);
    const o = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m);
    o.position.set(...at);
    o.lookAt(0, 0.5, 0);
    room.add(o);
  };
  box(2.2, 9, 9, [0, 6, 0]); // long overhead strip, along the car
  box(0.7, 8, 4, [-3.2, 5.4, 0]);
  box(0.7, 8, 4, [3.2, 5.4, 0]);
  box(9, 0.6, 7, [-7, 2.4, 0]);
  box(9, 0.6, 7, [7, 2.4, 0]);
  box(5, 0.8, 5, [0, 2.6, 8]);
  box(5, 0.8, 5, [0, 2.6, -8]);
  const floor = new THREE.Mesh(
    new THREE.CircleGeometry(12, 32), new THREE.MeshBasicMaterial({ color: 0x0c0d10 }),
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -0.4;
  room.add(floor);
  const maker = new THREE.PMREMGenerator(renderer);
  const map = maker.fromScene(room, 0.015).texture;
  maker.dispose();
  return map;
}

/** Floor that fades into the dark, with a soft contact shadow under the car. */
export function studioFloor(): THREE.Object3D {
  const paint = (draw: (c: CanvasRenderingContext2D, n: number) => void) => {
    const c = document.createElement("canvas");
    c.width = c.height = 512;
    draw(c.getContext("2d")!, 512);
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    return t;
  };
  const pool = paint((c, n) => {
    const g = c.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2);
    g.addColorStop(0, "#3a3c42");
    g.addColorStop(0.35, "#232429");
    g.addColorStop(1, "#0b0c0e");
    c.fillStyle = g;
    c.fillRect(0, 0, n, n);
  });
  const shade = paint((c, n) => {
    c.filter = "blur(26px)";
    c.fillStyle = "#000";
    c.fillRect(n * 0.27, n * 0.12, n * 0.46, n * 0.76);
    c.filter = "blur(9px)";
    c.fillRect(n * 0.31, n * 0.17, n * 0.38, n * 0.66);
  });
  const group = new THREE.Group();
  const add = (w: number, h: number, y: number, m: THREE.Material) => {
    const o = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m);
    o.rotation.x = -Math.PI / 2;
    o.position.y = y;
    group.add(o);
  };
  add(30, 30, -0.002, new THREE.MeshBasicMaterial({ map: pool, toneMapped: false }));
  add(3.7, 6.3, 0.002, new THREE.MeshBasicMaterial({ map: shade, transparent: true, depthWrite: false }));
  return group;
}

/** Twill weave for the carbon parts, laid on by projecting along the main axis of each normal. */
export function weave(): THREE.Texture {
  const c = document.createElement("canvas");
  c.width = c.height = 64;
  const g = c.getContext("2d")!;
  for (let y = 0; y < 4; y++) {
    for (let x = 0; x < 4; x++) {
      const warp = (x + y) % 4 < 2;
      const f = warp ? g.createLinearGradient(x * 16, 0, x * 16 + 16, 0)
        : g.createLinearGradient(0, y * 16, 0, y * 16 + 16);
      const [edge, mid] = warp ? ["#1a1b1e", "#34363b"] : ["#0c0d0f", "#1b1c20"];
      f.addColorStop(0, edge);
      f.addColorStop(0.5, mid);
      f.addColorStop(1, edge);
      g.fillStyle = f;
      g.fillRect(x * 16, y * 16, 16, 16);
    }
  }
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

export function projectUv(o: THREE.Mesh, size: number): void {
  const p = o.geometry.getAttribute("position");
  const n = o.geometry.getAttribute("normal");
  const uv = new Float32Array(p.count * 2);
  const v = new THREE.Vector3();
  const w = new THREE.Vector3();
  const turn = new THREE.Matrix3().getNormalMatrix(o.matrixWorld);
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld);
    w.fromBufferAttribute(n, i).applyMatrix3(turn);
    const [x, y, z] = [Math.abs(w.x), Math.abs(w.y), Math.abs(w.z)];
    const [a, b] = y >= x && y >= z ? [v.x, v.z] : x >= z ? [v.z, v.y] : [v.x, v.y];
    uv[2 * i] = a / size;
    uv[2 * i + 1] = b / size;
  }
  o.geometry.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
}
