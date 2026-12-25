import * as THREE from 'three';
import { portals } from './portal';

/**
 * Real-looking grass on the natural-turf football field (refs/track/*.jpg, refs/campus/playground.jpg):
 * instanced 3D blades in a square of side S around the camera. Every blade has a fixed spot in a lattice
 * that wraps around the camera (so blades stay put in the world as you walk) and is hidden outside the
 * field (the inner edge of the running track) and faded out towards radius R.
 *
 * Colour: once after loading, the baked ground (light-mapped meshes, incl. tree/stand shadows) is rendered from
 * straight above into a texture; each blade takes the ground colour under its root, darker at the root
 * and lighter at the tip, with a little per-blade variation — so it always matches the ground.
 * Field shape = the track's inner stadium (site.json track: centre, axis, straight, r_inner).
 */

const TRACK = { centre: [-47.55, 124.95], axis: [-0.0282, -0.9996], straight: 84.39, rInner: 36.5 };
const TURF_Y = 0.03;                                // top of the turf (build_campus.track)
const BOX = { x0: -87, y0: 43, x1: -8, y1: 207 };   // campus-frame box around the field (capture area)

const vert = /* glsl */ `
#include <common>
#include <logdepthbuf_pars_vertex>
attribute vec2 offset;
uniform vec3 uCam;
uniform vec3 uPlayer;
uniform float uS, uR, uTime;
uniform vec4 uBox;          // x0, y0, w, h (campus frame)
uniform vec2 uC, uU;
uniform float uHalf, uRin;
uniform sampler2D uGround;
varying vec3 vCol;

float h1(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(h1(i), h1(i + vec2(1, 0)), f.x), mix(h1(i + vec2(0, 1)), h1(i + vec2(1, 1)), f.x), f.y);
}

void main() {
  vec2 base = uCam.xz - 0.5 * uS;
  vec2 wp = base + mod(offset - base, uS);                // world xz, fixed in the world
  float r1 = h1(wp), r2 = h1(wp + 3.17), r3 = h1(wp + 7.73), r4 = h1(wp + 11.31);
  // inside the field? (campus frame: x, -z)
  vec2 p = vec2(wp.x, -wp.y) - uC;
  float s = dot(p, uU), q = dot(p, vec2(-uU.y, uU.x));
  float d = length(vec2(s - clamp(s, -uHalf, uHalf), q)) - uRin;
  float dist = length(wp - uCam.xz);
  float fade = smoothstep(uR, uR * 0.55, dist) * smoothstep(-0.1, -0.5, d);
  // clumps: some patches longer and denser, a few thin ones (as in the photos)
  float clump = vnoise(wp * 0.9) * 0.6 + vnoise(wp * 3.1) * 0.4;
  float H = mix(0.06, 0.15, r1 * r1) * (0.65 + 0.7 * clump) * fade;
  if (r4 > 0.25 + 0.75 * clump + 0.2) H = 0.0;             // thinner where the clump value is low

  float t = position.y;
  float yaw = r2 * 6.2832;
  vec2 side = vec2(cos(yaw), sin(yaw));
  vec2 nrm = vec2(-side.y, side.x);
  float w = mix(0.007, 0.013, r3) * (1.0 - t * 0.85);
  // lean + wind sway (stronger near the tip)
  float wind = sin(uTime * 1.6 + dot(wp, vec2(0.31, 0.23))) * 0.5 + 0.5;
  wind = wind * 0.7 + 0.3 * sin(uTime * 4.3 + wp.x * 2.1 + wp.y * 1.7);
  vec2 bend = nrm * (0.15 + 0.45 * r4) * H + vec2(0.8, 0.6) * wind * 0.35 * H;
  // pushed aside around the player's feet
  vec2 away = wp - uPlayer.xz;
  float pd = length(away);
  bend += (pd > 1e-3 ? away / pd : vec2(0.0)) * max(0.0, 0.45 - pd) * 0.6 * step(uPlayer.y, 0.6);
  float tt = t * t;
  vec3 pos = vec3(wp.x, ${TURF_Y.toFixed(3)}, wp.y);
  pos.xz += side * position.x * w + bend * tt;
  pos.y += H * t * (1.0 - 0.25 * tt * (0.15 + 0.45 * r4));

  vec2 uv = vec2((wp.x - uBox.x) / uBox.z, (-wp.y - uBox.y) / uBox.w);
  vec3 g = texture2D(uGround, uv).rgb;
  vec3 tint = mix(vec3(1.0), vec3(1.18, 1.08, 0.72), r3 * r3 * 0.6);       // some yellower blades
  vCol = g * tint * mix(0.42, 1.3, t) * (0.85 + 0.3 * r1);
  gl_Position = projectionMatrix * viewMatrix * vec4(pos, 1.0);
  #include <logdepthbuf_vertex>
}
`;

const frag = /* glsl */ `
varying vec3 vCol;
#include <logdepthbuf_pars_fragment>
void main() {
  #include <logdepthbuf_fragment>
  gl_FragColor = vec4(vCol, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}
`;

export class Grass {
  mesh: THREE.Mesh;
  private mat: THREE.ShaderMaterial;
  private R: number;

  /** level (src/tier.ts): 0 computers (v1.2), 1 a little sparser and nearer (中), 2 phones (v1.2 on phones). */
  constructor(renderer: THREE.WebGLRenderer, scene: THREE.Scene, level: 0 | 1 | 2) {
    this.R = [13, 11, 8][level];
    const S = 2 * this.R + 2;
    const G = [300, 220, 140][level];              // blades per side of the square (~115 / ~85 / ~60 per m²)
    const ground = this.captureGround(renderer, scene);

    // one blade: 3 segments, 7 vertices (x = side -1..1, y = 0..1 along the blade)
    const geo = new THREE.InstancedBufferGeometry();
    const P = [-1, 0, 0, 1, 0, 0, -1, 1 / 3, 0, 1, 1 / 3, 0, -1, 2 / 3, 0, 1, 2 / 3, 0, 0, 1, 0];
    geo.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
    geo.setIndex([0, 1, 3, 0, 3, 2, 2, 3, 5, 2, 5, 4, 4, 5, 6]);
    const off = new Float32Array(G * G * 2);
    const sp = S / G;
    let k = 0;
    for (let i = 0; i < G; i++) {
      for (let j = 0; j < G; j++) {
        off[k++] = (i + Math.random()) * sp;
        off[k++] = (j + Math.random()) * sp;
      }
    }
    geo.setAttribute('offset', new THREE.InstancedBufferAttribute(off, 2));
    geo.instanceCount = G * G;
    geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e5);

    const c = TRACK;
    this.mat = new THREE.ShaderMaterial({
      vertexShader: vert,
      fragmentShader: frag,
      side: THREE.DoubleSide,
      uniforms: {
        uCam: { value: new THREE.Vector3() },
        uPlayer: { value: new THREE.Vector3() },
        uS: { value: S },
        uR: { value: this.R },
        uTime: { value: 0 },
        uBox: { value: new THREE.Vector4(BOX.x0, BOX.y0, BOX.x1 - BOX.x0, BOX.y1 - BOX.y0) },
        uC: { value: new THREE.Vector2(c.centre[0], c.centre[1]) },
        uU: { value: new THREE.Vector2(c.axis[0], c.axis[1]) },
        uHalf: { value: c.straight / 2 },
        uRin: { value: c.rInner },
        uGround: { value: ground },
      },
    });
    this.mesh = new THREE.Mesh(geo, this.mat);
    this.mesh.frustumCulled = false;
    this.mesh.name = 'grass_blades';
    scene.add(this.mesh);
    portals.box(this.mesh, new THREE.Box3(new THREE.Vector3(BOX.x0, -0.5, -BOX.y1), new THREE.Vector3(BOX.x1, 0.6, -BOX.y0)));
  }

  /** Render the baked turf from straight above into a linear HDR texture (no tone mapping). */
  private captureGround(renderer: THREE.WebGLRenderer, scene: THREE.Scene) {
    const LAYER = 7;
    portals.showAll();                               // (it uses the layers too)
    const turf: THREE.Object3D[] = [];
    // the exporter merges the detail ground (turf, rubber, paving) into light-mapped meshes
    scene.traverse((o) => {
      const m = (o as THREE.Mesh).material as THREE.MeshBasicMaterial | undefined;
      if ((o as THREE.Mesh).isMesh && m && m.lightMap) { o.layers.enable(LAYER); turf.push(o); }
    });
    const W = BOX.x1 - BOX.x0, H = BOX.y1 - BOX.y0;
    const rt = new THREE.WebGLRenderTarget(512, 1024, { type: THREE.HalfFloatType, depthBuffer: true });
    rt.texture.generateMipmaps = true;
    rt.texture.minFilter = THREE.LinearMipmapLinearFilter;
    const cam = new THREE.OrthographicCamera(-W / 2, W / 2, H / 2, -H / 2, 1, 200);
    cam.position.set((BOX.x0 + BOX.x1) / 2, 100, -(BOX.y0 + BOX.y1) / 2);
    cam.up.set(0, 0, -1);
    cam.lookAt(cam.position.x, 0, cam.position.z);
    cam.layers.set(LAYER);
    const fog = scene.fog, bg = scene.background;
    scene.fog = null;
    scene.background = new THREE.Color(0.08, 0.14, 0.04);
    const prevRT = renderer.getRenderTarget();
    renderer.setRenderTarget(rt);
    renderer.clear();
    renderer.render(scene, cam);
    renderer.setRenderTarget(prevRT);
    scene.fog = fog;
    scene.background = bg;
    for (const o of turf) o.layers.disable(LAYER);
    return rt.texture;
  }

  /** Take the blades out of the scene and free them (the tier stepped down: made again sparser). */
  dispose() {
    portals.drop(this.mesh);
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    for (const u of Object.values(this.mat.uniforms)) if (u.value instanceof THREE.Texture) u.value.dispose();
    this.mat.dispose();
  }

  update(time: number, camPos: THREE.Vector3, player: THREE.Vector3) {
    const u = this.mat.uniforms;
    u.uTime.value = time;
    u.uCam.value.copy(camPos);
    u.uPlayer.value.set(player.x, player.y, player.z);
    // only draw when the camera is near the field
    const px = camPos.x - TRACK.centre[0], py = -camPos.z - TRACK.centre[1];
    const s = px * TRACK.axis[0] + py * TRACK.axis[1];
    const q = -px * TRACK.axis[1] + py * TRACK.axis[0];
    const cs = Math.max(-TRACK.straight / 2, Math.min(TRACK.straight / 2, s));
    this.mesh.visible = Math.hypot(s - cs, q) - TRACK.rInner < this.R + 2;
  }
}
