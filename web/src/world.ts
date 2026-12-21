import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { Sky } from 'three/examples/jsm/objects/Sky.js';
import { MeshBVH, acceleratedRaycast } from 'three-mesh-bvh';
import * as BufferGeometryUtils from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { chunkMeshes } from './chunk';
import { PERF_OFF } from './perf';

THREE.Mesh.prototype.raycast = acceleratedRaycast;

/** Sun direction used for the Blender bake (Blender az -35°, el 48°), converted to three.js (Y up). */
export const SUN_DIR = new THREE.Vector3(-0.384, 0.743, 0.548).normalize();

export interface Collider {
  mesh: THREE.Mesh; // geometry.boundsTree is set; matrixWorld may change (doors)
  static?: boolean; // the merged ground/walls of a model: the camera and the shadow look at these
  furniture?: boolean; // classroom desks and chairs: not stepped onto, and passed closer (narrow aisles)
}

/** A classroom chair one can sit on (bake.json chairs): seat centre on the floor (three), the way it faces. */
export interface Seat { p: THREE.Vector3; facing: number; room: THREE.Object3D; piano?: boolean }

export interface Door {
  obj: THREE.Object3D;
  base: THREE.Quaternion;
  swing: number; // radians
  t: number; // 0 closed .. 1 open
  target: number;
  center: THREE.Vector3;
  label: string;
  group: string; // leaves of one door share it (door_x_0, door_x_1 -> door_x)
  parts?: { batch: THREE.BatchedMesh; id: number; mesh: THREE.Object3D }[]; // drawn in a batch (batchDoors)
}

export class World {
  scene = new THREE.Scene();
  colliders: Collider[] = [];
  doors: Door[] = [];
  seats: Seat[] = [];
  staticCollider!: THREE.Mesh;

  constructor(private renderer: THREE.WebGLRenderer) {
    this.setupSky();
  }

  private sky!: Sky;

  /**
   * 中 / 低 (src/tier.ts): draw the sky once into a cube texture and show that as the background, instead
   * of running the sky shader for every sky pixel every frame. The sun does not move, so it looks the same.
   */
  bakeSky(size: number) {
    const rt = new THREE.WebGLCubeRenderTarget(size, { type: THREE.HalfFloatType, generateMipmaps: false });
    const s = new THREE.Scene();
    s.add(this.sky);                               // (taken out of the campus scene)
    new THREE.CubeCamera(1, 3000, rt).update(this.renderer, s);
    this.scene.background = rt.texture;
  }

  private setupSky() {
    const sky = new Sky();
    this.sky = sky;
    sky.scale.setScalar(2500); // box corners must stay inside the camera far plane (3000)
    const u = sky.material.uniforms;
    u['turbidity'].value = 3;
    u['rayleigh'].value = 1.2;
    u['mieCoefficient'].value = 0.004;
    u['mieDirectionalG'].value = 0.8;
    u['sunPosition'].value.copy(SUN_DIR);
    this.scene.add(sky);
    this.scene.fog = new THREE.Fog(0xc4d3e0, 160, 900);

    // lights only affect live (non-baked) objects such as the player and glass
    const sun = new THREE.DirectionalLight(0xfff3e0, 1.6);
    sun.position.copy(SUN_DIR).multiplyScalar(50);
    this.scene.add(sun, sun.target);
    this.scene.add(new THREE.HemisphereLight(0xbcd3ec, 0x5d5c58, 0.5));
    const pmrem = new THREE.PMREMGenerator(this.renderer);
    const envScene = new THREE.Scene();
    envScene.add(sky.clone());
    this.scene.environment = pmrem.fromScene(envScene).texture;
    // three.js Sky radiance is far brighter than the baked scene; scale its reflections down
    this.scene.environmentIntensity = 0.12;
  }

  /**
   * dir: 'assets/campus' or 'assets/gate'; sceneFile: the tier's model in it. get(file) gives a file's bytes (src/loader.ts: all start-up
   * downloads run side by side and feed one loading bar). onStage reports the steps after the download.
   */
  async load(dir: string, get: (rel: string) => Promise<ArrayBuffer>, onStage: (s: 'decode' | 'setup') => void = () => {},
    sceneFile = `${dir}/scene.glb`) {
    const draco = new DRACOLoader().setDecoderPath('./draco/');
    const loader = new GLTFLoader().setDRACOLoader(draco);
    const meta = await get(`${dir}/bake.json`)
      .then((b) => JSON.parse(new TextDecoder().decode(b))).catch(() => ({}));
    const glb = await get(sceneFile);               // scene.glb, or scene_low.glb for the 低 tier (src/tier.ts)
    onStage('decode');
    const gltf = await loader.parseAsync(glb, `./${dir}/`);
    onStage('setup');
    const root = gltf.scene;
    this.scene.add(root);
    const { staticGeos, doorObjs } = await this.prepare(root, meta, dir, get);
    this.staticCollider = this.mergeCollider(staticGeos);
    this.colliders.push({ mesh: this.staticCollider, static: true });
    this.addDoors(doorObjs);
    if (!PERF_OFF) chunkMeshes(root, 40, 1e6, 20000);               // (performance: pieces out of view are skipped)
    return gltf;
  }

  /**
   * A model loaded after the start: the 教学楼 interior (assets/teach_in, baked on its own by
   * bake_export.py --only teach_in). Added hidden; its own collider and doors join the campus ones.
   */
  async loadPart(dir: string, get: (rel: string) => Promise<ArrayBuffer>) {
    const draco = new DRACOLoader().setDecoderPath('./draco/');
    const loader = new GLTFLoader().setDRACOLoader(draco);
    const meta = await get(`${dir}/bake.json`).then((b) => JSON.parse(new TextDecoder().decode(b)));
    const gltf = await loader.parseAsync(await get(`${dir}/scene.glb`), `./${dir}/`);
    const root = gltf.scene;
    root.visible = false;
    this.scene.add(root);
    const { staticGeos, doorObjs } = await this.prepare(root, meta, dir, get);
    this.colliders.push({ mesh: this.mergeCollider(staticGeos), static: true });
    const first = this.doors.length;
    this.addDoors(doorObjs);
    if (!PERF_OFF) this.batchDoors(root, this.doors.slice(first));
    if (!PERF_OFF) chunkMeshes(root, 24, 4, 20000);                 // (performance: by place and floor, pieces out of view skipped)
    // piano benches (bake.json pianos: Blender x, y, z of the floor, the way the pianist faces): sit and play
    for (const c of (meta.pianos ?? []) as number[][]) {
      const dir = new THREE.Vector3(Math.cos(c[3]), 0, -Math.sin(c[3]));
      this.seats.push({ p: new THREE.Vector3(c[0], c[2], -c[1]), facing: Math.atan2(-dir.x, -dir.z), room: root, piano: true });
    }
    for (const o of root.children) o.traverse((c) => {                  // textures to the GPU now
      const m = (c as THREE.Mesh).material as THREE.MeshBasicMaterial | undefined;
      if (m?.map) this.renderer.initTexture(m.map);
      if (m?.lightMap) this.renderer.initTexture(m.lightMap);
    });
    return root;
  }

  /**
   * Classroom furniture (assets/teach_cls, bake_export.py --only teach_cls): the furniture of one south and
   * two north classrooms (2F up; 1F behind the arcade), baked in place, copied into every enterable room (bake.json rooms: v 's'/'n'/'n1' and
   * the offset dx, dy, dz in Blender metres). The baker joins the sets into the same meshes: each triangle goes
   * to the variant whose room centre (bake.json canon) is nearest. Shared geometry, one collider per room.
   * Returns the parent of all the copies (hidden until shown by the caller).
   */
  async loadRooms(dir: string, get: (rel: string) => Promise<ArrayBuffer>) {
    const draco = new DRACOLoader().setDecoderPath('./draco/');
    const loader = new GLTFLoader().setDRACOLoader(draco);
    const meta = await get(`${dir}/bake.json`).then((b) => JSON.parse(new TextDecoder().decode(b)));
    const gltf = await loader.parseAsync(await get(`${dir}/scene.glb`), `./${dir}/`);
    const root = gltf.scene;
    await this.prepare(root, meta, dir, get);        // materials; its merged collider is not used
    root.updateMatrixWorld(true);
    // each variant's room centre (bake.json canon, Blender x, y, z): a triangle belongs to the nearest one
    const canon = Object.entries((meta.canon ?? { s: [35.75, 107.98, 4.05], n: [35.75, 96.43, 4.05] }) as
      Record<string, number[]>).map(([k, c]) => ({ k, c: new THREE.Vector3(c[0], c[2] + 1.2, -c[1]) }));
    // and its room's box (bake.json boxes, Blender x0, y0, z0, x1, y1, z1): a triangle inside one belongs to it
    const boxes = Object.entries((meta.boxes ?? {}) as Record<string, number[]>).map(([k, b]) =>
      ({ k, b: new THREE.Box3(new THREE.Vector3(b[0], b[2], -b[4]), new THREE.Vector3(b[3], b[5], -b[1])) }));
    const sets: Record<string, THREE.Mesh[]> = {};
    const cols: Record<string, THREE.BufferGeometry[]> = {};
    for (const { k } of canon) { sets[k] = []; cols[k] = []; }
    const tc = new THREE.Vector3();
    root.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!m.isMesh) return;
      const g0 = m.geometry.index ? m.geometry : BufferGeometryUtils.mergeVertices(m.geometry);
      const g = g0.clone();
      g.applyMatrix4(m.matrixWorld);
      const pos = g.attributes.position, idx = g.index!;
      const out: Record<string, number[]> = {};
      for (const { k } of canon) out[k] = [];
      for (let i = 0; i < idx.count; i += 3) {
        const a = idx.getX(i), b = idx.getX(i + 1), c = idx.getX(i + 2);
        tc.set((pos.getX(a) + pos.getX(b) + pos.getX(c)) / 3, (pos.getY(a) + pos.getY(b) + pos.getY(c)) / 3,
          (pos.getZ(a) + pos.getZ(b) + pos.getZ(c)) / 3);
        const inBox = boxes.find((e) => e.b.containsPoint(tc));
        if (inBox && out[inBox.k]) { out[inBox.k].push(a, b, c); continue; }
        let best = canon[0], bd = Infinity;
        for (const e of canon) { const d = e.c.distanceToSquared(tc); if (d < bd) { bd = d; best = e; } }
        out[best.k].push(a, b, c);
      }
      for (const { k } of canon) {
        if (!out[k].length) continue;
        const gk = new THREE.BufferGeometry();
        for (const [name, attr] of Object.entries(g.attributes)) gk.setAttribute(name, attr);
        gk.setIndex(out[k]);
        sets[k].push(new THREE.Mesh(gk, m.material));
        const c = gk.toNonIndexed();
        for (const name of Object.keys(c.attributes)) if (name !== 'position') c.deleteAttribute(name);
        cols[k].push(c);
      }
    });
    const colGeo: Record<string, THREE.BufferGeometry | null> = {};
    const mid: Record<string, THREE.Vector3> = {};
    for (const { k } of canon) {
      colGeo[k] = cols[k].length ? BufferGeometryUtils.mergeGeometries(cols[k]) : null;
      if (colGeo[k]) {
        (colGeo[k] as any).boundsTree = new MeshBVH(colGeo[k]!);
        colGeo[k]!.computeBoundingBox();
        // the room's middle at floor level: medians, so a stray piece cannot move it
        const p = colGeo[k]!.attributes.position;
        const xs: number[] = [], ys: number[] = [], zs: number[] = [];
        for (let i = 0; i < p.count; i += 7) { xs.push(p.getX(i)); ys.push(p.getY(i)); zs.push(p.getZ(i)); }
        const med = (a: number[]) => a.sort((u, w) => u - w)[a.length >> 1];
        const lo = (a: number[]) => a.sort((u, w) => u - w)[Math.floor(a.length * 0.02)];
        mid[k] = new THREE.Vector3(med(xs), lo(ys), med(zs));
      }
    }
    const all = new THREE.Group();
    all.name = 'teach_rooms';
    all.visible = false;
    for (const r of (meta.rooms ?? []) as { v: string; dx: number; dy: number; dz: number }[]) {
      const grp = new THREE.Group();
      for (const m of sets[r.v] ?? []) grp.add(new THREE.Mesh(m.geometry, m.material));
      grp.position.set(r.dx, r.dz, -r.dy);           // Blender (x, y, z) -> three (x, z, -y)
      if (mid[r.v]) grp.userData.center = mid[r.v].clone().add(grp.position);   // its floor, middle (main.ts)
      all.add(grp);
      for (const c of ((meta.chairs ?? {})[r.v] ?? []) as number[][]) {
        // Blender (x, y, z, facing about +Z from +x) -> three; the figure's front is its -z
        const dir = new THREE.Vector3(Math.cos(c[3]), 0, -Math.sin(c[3]));
        this.seats.push({ p: new THREE.Vector3(c[0] + r.dx, c[2] + r.dz, -(c[1] + r.dy)),
          facing: Math.atan2(-dir.x, -dir.z), room: grp });
      }
      if (colGeo[r.v]) {
        const cm = new THREE.Mesh(colGeo[r.v]!);
        cm.visible = false;
        cm.position.copy(grp.position);
        cm.updateMatrixWorld(true);
        this.colliders.push({ mesh: cm, furniture: true });
      }
    }
    this.scene.add(all);
    for (const { k } of canon) for (const m of sets[k]) {        // textures to the GPU now
      const mat = m.material as THREE.MeshBasicMaterial;
      if (mat.map) this.renderer.initTexture(mat.map);
      if (mat.lightMap) this.renderer.initTexture(mat.lightMap);
    }
    return all;
  }

  /** Baked materials to their web versions; static geometry (world space) for the collider; door meshes. */
  private async prepare(root: THREE.Object3D, meta: any, dir: string, get: (rel: string) => Promise<ArrayBuffer>) {
    const s = Number(meta.hdrScale ?? 8);
    const hdr = new THREE.Color(s, s, s);
    // ground with a repeating detail texture: light map baked without albedo, on the 2nd UV set
    // (one per group of objects: bake.json lightMaps = { object name: file }; older bakes: lightMap)
    const lmFiles: Record<string, string> = meta.lightMaps ?? (meta.lightMap ? { lbaked_light: meta.lightMap } : {});
    const lightMaps = new Map<string, THREE.Texture>();
    await Promise.all(Object.entries(lmFiles).map(async ([obj, file]) => {
      const src = URL.createObjectURL(new Blob([await get(`${dir}/${file}`)], { type: 'image/webp' }));
      const t = await new THREE.TextureLoader().loadAsync(src);
      URL.revokeObjectURL(src);
      t.flipY = false;
      t.colorSpace = THREE.SRGBColorSpace;
      t.channel = 1;
      lightMaps.set(obj, t);
    }));
    const lmKeys = [...lightMaps.keys()].sort((a, b) => b.length - a.length);   // longest name first
    const lightMapFor = (o: THREE.Object3D): THREE.Texture | null => {
      for (let p: THREE.Object3D | null = o; p; p = p.parent) {
        const k = lmKeys.find((key) => p!.name.startsWith(key));
        if (k) return lightMaps.get(k)!;
      }
      return null;
    };
    root.updateMatrixWorld(true);

    const staticGeos: THREE.BufferGeometry[] = [];
    const doorObjs: THREE.Mesh[] = [];
    root.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      const src = mesh.material as THREE.MeshStandardMaterial;
      const name = src.name || '';
      mesh.userData.baked = name;                    // the material's bake name (main.ts: polished floors)
      if (name.startsWith('tbaked_')) {
        // baked radiance / hdrScale, sRGB-encoded -> scale back up, renderer applies AgX
        mesh.material = new THREE.MeshBasicMaterial({ map: src.map, color: hdr, fog: true });
      } else if (name.startsWith('lbaked_') && lightMapFor(mesh)) {
        const lightMap = lightMapFor(mesh);
        // sharp tiled paving/grass/asphalt x baked light (stored / hdrScale; three divides by pi)
        const map = src.map;
        if (map) map.anisotropy = this.renderer.capabilities.getMaxAnisotropy();
        mesh.material = new THREE.MeshBasicMaterial({
          map, lightMap, lightMapIntensity: s * Math.PI, fog: true,
        });
      } else if (name.startsWith('vbaked')) {
        mesh.material = new THREE.MeshBasicMaterial({ vertexColors: true, color: hdr, fog: true });
      } else if (name.startsWith('led_')) {
        // 教学楼 interior: the atrium's LED screen and the class signs, glowing (not lit by anything)
        const map = src.map ?? src.emissiveMap;
        if (map) map.anisotropy = this.renderer.capabilities.getMaxAnisotropy();
        mesh.material = new THREE.MeshBasicMaterial({ map, color: new THREE.Color(1.25, 1.25, 1.25), fog: true });
      } else if (name.startsWith('door_label')) {
        // the fire doors' printed label: on the leaf, unlit; dimmed to sit with the baked surfaces around it
        mesh.material = new THREE.MeshBasicMaterial({ map: src.map, color: new THREE.Color(0.32, 0.32, 0.32), fog: true });
      } else if (name.startsWith('clear_glass')) {
        mesh.material = new THREE.MeshStandardMaterial({
          color: 0xcfe0dc, roughness: 0.05, metalness: 0.0, transparent: true, opacity: 0.22,
          envMapIntensity: 1.5, depthWrite: false,
        });
        mesh.renderOrder = 2;
      } else if (name.startsWith('dome_metal')) {
        // observatory dome: brushed silver panels reflecting the sky
        mesh.material = new THREE.MeshStandardMaterial({
          color: 0xc9ccd1, roughness: 0.32, metalness: 0.95, envMapIntensity: 6, flatShading: true,
        });
      } else if (name.startsWith('gold_leaf')) {
        // gilded lettering (勤慎诚勇)
        // (a pure metal shows only the reflected env, which is the dark ground for letters seen
        // level: the stone and the south gate came out black. Part diffuse + a faint glow keeps it gold.)
        mesh.material = new THREE.MeshStandardMaterial({
          color: 0xe0ae48, roughness: 0.35, metalness: 0.45, envMapIntensity: 6,
          emissive: 0x7a5a1c, emissiveIntensity: 0.55,
        });
      } else if (name.startsWith('school_badge')) {
        // the school badge image, lit live
        mesh.material = new THREE.MeshStandardMaterial({ map: src.map, roughness: 0.55, metalness: 0 });
      } else if (name.startsWith('glass_navy')) {
        // the rear bay of the teaching building: near-black blue glass (owner photos), a darker, bluer
        // version of glass_dark
        mesh.material = new THREE.MeshStandardMaterial({
          color: 0x2c4466, roughness: 0.05, metalness: 0.94, envMapIntensity: 5,
        });
      } else if (name.startsWith('glass_dark')) {
        mesh.material = new THREE.MeshStandardMaterial({
          // tinted window glass: mostly a sky reflection (the scene env is scaled to 0.12, so boost it here)
          color: 0x5d7f8f, roughness: 0.06, metalness: 0.92, envMapIntensity: 7,
        });
      }
      const isDoor = this.doorRoot(mesh) !== null;
      if (isDoor) { doorObjs.push(mesh); return; }
      if (/cable/i.test(name)) return; // overhead wires: no collision
      const g = mesh.geometry.index ? mesh.geometry.toNonIndexed() : mesh.geometry.clone();
      for (const k of Object.keys(g.attributes)) if (k !== 'position') g.deleteAttribute(k);
      g.morphAttributes = {};
      g.applyMatrix4(mesh.matrixWorld);
      staticGeos.push(g);
    });

    return { staticGeos, doorObjs };
  }

  private mergeCollider(geos: THREE.BufferGeometry[]) {
    // one merged BVH for everything static
    const merged = BufferGeometryUtils.mergeGeometries(geos);
    (merged as any).boundsTree = new MeshBVH(merged);
    const m = new THREE.Mesh(merged);
    m.visible = false;
    return m;
  }

  private addDoors(doorObjs: THREE.Mesh[]) {
    // interactive doors: each door node gets its own BVH in local space
    const seen = new Set<THREE.Object3D>();
    for (const m of doorObjs) {
      const node = this.doorRoot(m)!;
      if (node.name.includes('curtain')) continue;   // door curtains (toilets): soft, one walks through them
      const g = m.geometry;
      (g as any).boundsTree = new MeshBVH(g);
      this.colliders.push({ mesh: m });
      if (seen.has(node)) continue;
      seen.add(node);
      const swingDeg = Number(node.userData.door_swing ?? 85);
      const box = new THREE.Box3().setFromObject(node);
      const n = node.name;
      const label = n.startsWith('door_teach') ? '玻璃门'
        : n.startsWith('door_tin_stair') || n.startsWith('door_tin_es') || /^door_tin_w[0-3]_/.test(n) ? '防火门'
        : n.startsWith('door_tin_wcs') ? '隔间门' : n.startsWith('door_tin_east') ? '铁门'
        : n.startsWith('door_tin') ? '教室门' : '铁门';
      // the fire doors of the stairs and corridor ends stand open (owner 2026-12-21); E still shuts them
      const open = label === '防火门' ? 1 : 0;
      this.doors.push({
        obj: node, base: node.quaternion.clone(), swing: THREE.MathUtils.degToRad(swingDeg),
        t: 0, target: open, center: box.getCenter(new THREE.Vector3()), label, group: n.replace(/_\d+$/, ''),
      });
    }
  }

  /**
   * Performance: the interior's ~200 doors are ~800 small meshes (4 material parts each), one draw call
   * each, every frame (and again for the floor mirror). Here the parts that share a material are drawn by one
   * BatchedMesh, every part an instance with its own matrix (update() moves it with its door), culled one by
   * one against the view as before. The original meshes stay where they were, hidden: the colliders and the
   * door logic keep using them. The picture is the same.
   */
  private batchDoors(root: THREE.Object3D, doors: Door[]) {
    root.updateMatrixWorld(true);
    const rootInv = new THREE.Matrix4().copy(root.matrixWorld).invert();
    // parts by material (same look) and vertex layout (one buffer)
    const groups = new Map<string, { mat: THREE.Material; parts: { door: Door; mesh: THREE.Mesh }[] }>();
    for (const d of doors) d.obj.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!m.isMesh || Array.isArray(m.material) || (m as any).isInstancedMesh) return;
      const mat = m.material as THREE.MeshBasicMaterial & THREE.MeshStandardMaterial;
      const g = m.geometry;
      const layout = Object.entries(g.attributes).map(([n, a]) => {
        const b = a as THREE.BufferAttribute;
        return `${n}:${b.itemSize}:${b.normalized}:${b.array.constructor.name}`;
      }).sort().join(',') + `|idx:${!!g.index}` + `|morph:${Object.keys(g.morphAttributes).length}`;
      const c = mat.color;
      const look = `${mat.type}|${mat.name}|${mat.map?.uuid ?? ''}|${mat.vertexColors}|${mat.transparent}|${mat.opacity}|` +
        `${c ? `${c.r},${c.g},${c.b}` : ''}|${mat.side}|${mat.depthWrite}|${m.renderOrder}`;
      const key = look + '#' + layout;
      if (!groups.has(key)) groups.set(key, { mat, parts: [] });
      groups.get(key)!.parts.push({ door: d, mesh: m });
    });
    const mtx = new THREE.Matrix4();
    for (const { mat, parts } of groups.values()) {
      if (parts.length < 2 || Object.keys(parts[0].mesh.geometry.morphAttributes).length) continue;
      let nv = 0, ni = 0;
      for (const { mesh } of parts) {
        nv += mesh.geometry.attributes.position.count;
        ni += mesh.geometry.index ? mesh.geometry.index.count : 0;
      }
      const batch = new THREE.BatchedMesh(parts.length, nv, Math.max(ni, 1), mat);
      batch.name = 'batched_doors';                 // (no door_ prefix: doorRoot() must not take it for a door)
      batch.renderOrder = parts[0].mesh.renderOrder;
      batch.frustumCulled = false;                   // (each part is culled on its own)
      for (const p of parts) {
        const id = batch.addInstance(batch.addGeometry(p.mesh.geometry));
        batch.setMatrixAt(id, mtx.multiplyMatrices(rootInv, p.mesh.matrixWorld));
        (p.door.parts ??= []).push({ batch, id, mesh: p.mesh });
        p.mesh.visible = false;
      }
      root.add(batch);
    }
    this.batchRootInv.set(root, rootInv);
  }
  private batchRootInv = new Map<THREE.Object3D, THREE.Matrix4>();
  private bm = new THREE.Matrix4();

  private doorRoot(o: THREE.Object3D): THREE.Object3D | null {
    // outermost door_ node: a door's material parts are children of its first part (bake_export.py)
    let root: THREE.Object3D | null = null;
    for (let p: THREE.Object3D | null = o; p; p = p.parent) if (p.name.startsWith('door_')) root = p;
    return root;
  }

  private q = new THREE.Quaternion();
  private axis = new THREE.Vector3(0, 1, 0);

  update(dt: number) {
    for (const d of this.doors) {
      if (d.t === d.target) continue;
      const step = dt * 1.4;
      d.t = d.target > d.t ? Math.min(d.target, d.t + step) : Math.max(d.target, d.t - step);
      const e = d.t * d.t * (3 - 2 * d.t); // smoothstep
      this.q.setFromAxisAngle(this.axis, d.swing * e);
      d.obj.quaternion.copy(this.q).multiply(d.base);
      d.obj.updateMatrixWorld(true);
      for (const p of d.parts ?? []) {
        const inv = this.batchRootInv.get(p.batch.parent!);
        p.batch.setMatrixAt(p.id, inv ? this.bm.multiplyMatrices(inv, p.mesh.matrixWorld) : p.mesh.matrixWorld);
      }
      const box = new THREE.Box3().setFromObject(d.obj);
      box.getCenter(d.center);
    }
  }

  /** The nearest free chair within reach of p (classrooms whose furniture is shown). */
  seatNear(p: THREE.Vector3, reach = 0.95): Seat | null {
    let best: Seat | null = null, bd = reach;
    for (const s of this.seats) {
      if (Math.abs(s.p.y - p.y) > 0.6 || !s.room.visible || !s.room.parent?.visible) continue;
      const d = Math.hypot(s.p.x - p.x, s.p.z - p.z);
      if (d < bd) { bd = d; best = s; }
    }
    return best;
  }

  /** Doors whose leaves share a gate: toggle all leaves near the player together, and every leaf of the
   * same door (names door_x_0, door_x_1: the two leaves of a double door). */
  toggleDoorsNear(p: THREE.Vector3, radius = 2.4) {
    const near = this.doors.filter((d) => d.center.distanceTo(p) < radius);
    if (!near.length) return false;
    const open = near[0].target < 0.5;
    const groups = new Set(near.map((d) => d.group));
    for (const d of this.doors) if (groups.has(d.group)) d.target = open ? 1 : 0;
    return true;
  }

  doorNear(p: THREE.Vector3, radius = 2.4) {
    return this.doors.find((d) => d.center.distanceTo(p) < radius) ?? null;
  }
}
