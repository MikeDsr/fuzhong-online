import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { Sky } from 'three/examples/jsm/objects/Sky.js';
import { MeshBVH, acceleratedRaycast } from 'three-mesh-bvh';
import * as BufferGeometryUtils from 'three/examples/jsm/utils/BufferGeometryUtils.js';

THREE.Mesh.prototype.raycast = acceleratedRaycast;

/** Sun direction used for the Blender bake (Blender az -35°, el 48°), converted to three.js (Y up). */
export const SUN_DIR = new THREE.Vector3(-0.384, 0.743, 0.548).normalize();

export interface Collider {
  mesh: THREE.Mesh; // geometry.boundsTree is set; matrixWorld may change (doors)
}

export interface Door {
  obj: THREE.Object3D;
  base: THREE.Quaternion;
  swing: number; // radians
  t: number; // 0 closed .. 1 open
  target: number;
  center: THREE.Vector3;
  label: string;
}

export class World {
  scene = new THREE.Scene();
  colliders: Collider[] = [];
  doors: Door[] = [];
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
    onStage('setup');
    const root = gltf.scene;
    this.scene.add(root);
    root.updateMatrixWorld(true);

    const staticGeos: THREE.BufferGeometry[] = [];
    const doorObjs: THREE.Mesh[] = [];
    root.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      const src = mesh.material as THREE.MeshStandardMaterial;
      const name = src.name || '';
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

    // one merged BVH for everything static
    const merged = BufferGeometryUtils.mergeGeometries(staticGeos);
    (merged as any).boundsTree = new MeshBVH(merged);
    this.staticCollider = new THREE.Mesh(merged);
    this.staticCollider.visible = false;
    this.colliders.push({ mesh: this.staticCollider });

    // interactive doors: each door node gets its own BVH in local space
    const seen = new Set<THREE.Object3D>();
    for (const m of doorObjs) {
      const node = this.doorRoot(m)!;
      const g = m.geometry;
      (g as any).boundsTree = new MeshBVH(g);
      this.colliders.push({ mesh: m });
      if (seen.has(node)) continue;
      seen.add(node);
      const swingDeg = Number(node.userData.door_swing ?? 85);
      const box = new THREE.Box3().setFromObject(node);
      this.doors.push({
        obj: node, base: node.quaternion.clone(), swing: THREE.MathUtils.degToRad(swingDeg),
        t: 0, target: 0, center: box.getCenter(new THREE.Vector3()), label: '铁门',
      });
    }
    return gltf;
  }

  private doorRoot(o: THREE.Object3D): THREE.Object3D | null {
    for (let p: THREE.Object3D | null = o; p; p = p.parent) if (p.name.startsWith('door_')) return p;
    return null;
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
      const box = new THREE.Box3().setFromObject(d.obj);
      box.getCenter(d.center);
    }
  }

  /** Doors whose leaves share a gate: toggle all leaves near the player together. */
  toggleDoorsNear(p: THREE.Vector3, radius = 2.4) {
    const near = this.doors.filter((d) => d.center.distanceTo(p) < radius);
    if (!near.length) return false;
    const open = near[0].target < 0.5;
    for (const d of near) d.target = open ? 1 : 0;
    return true;
  }

  doorNear(p: THREE.Vector3, radius = 2.4) {
    return this.doors.find((d) => d.center.distanceTo(p) < radius) ?? null;
  }
}
