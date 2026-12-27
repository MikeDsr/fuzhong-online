import * as THREE from 'three';

/**
 * Polished floors of the 教学楼 interior (terrazzo, marble, glazed tiles): a planar mirror at the height of the
 * floor the player stands on, blended in by a Fresnel term. The baked materials are unlit (MeshBasicMaterial);
 * the reflection is added before tone mapping. Same projection as three's Reflector (oblique near plane, so
 * nothing below the floor shows), rendered at half size and softened with a small blur in the floor shader.
 * Only fragments within a few centimetres of the mirror plane get it (the other floors, stair treads at other
 * heights and walls do not).
 */
export class FloorReflection {
  readonly rt: THREE.WebGLRenderTarget;
  private cam = new THREE.PerspectiveCamera();
  private texMat = new THREE.Matrix4();
  private none = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1);
  private uni = {
    reflMap: { value: null as THREE.Texture | null },
    reflMatrix: { value: new THREE.Matrix4() },
    reflPlaneY: { value: 0 },
    reflOn: { value: 0 },
    reflTexel: { value: new THREE.Vector2(1, 1) },
  };
  private mats = new Set<THREE.Material>();
  active = false;
  // scratch (update() runs every frame indoors: no new objects per frame)
  private sz = new THREE.Vector2();
  private n = new THREE.Vector3(0, 1, 0);
  private P = new THREE.Vector3();
  private cp = new THREE.Vector3();
  private rot = new THREE.Matrix4();
  private view = new THREE.Vector3();
  private look = new THREE.Vector3();
  private target = new THREE.Vector3();
  private plane = new THREE.Plane();
  private clip = new THREE.Vector4();
  private qv = new THREE.Vector4();

  constructor(private renderer: THREE.WebGLRenderer, private scale = 0.5) {
    this.rt = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, depthBuffer: true });
    this.rt.texture.generateMipmaps = false;
    this.none.needsUpdate = true;
    this.uni.reflMap.value = this.rt.texture;
    this.uni.reflMatrix.value = this.texMat;
  }

  /** Make a baked floor material reflective. strength: reflectance at grazing angles (polish). near: read the mirror two of its pixels
   *  towards the viewer (else the blur picks up the light behind a wall along its foot). */
  patch(mat: THREE.MeshBasicMaterial, strength: number, near = false) {
    if (this.mats.has(mat)) return;
    this.mats.add(mat);
    const u = this.uni;
    mat.onBeforeCompile = (sh) => {
      Object.assign(sh.uniforms, u, { reflStrength: { value: strength } });
      sh.vertexShader = sh.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec3 vReflW;')
        .replace('#include <fog_vertex>', '#include <fog_vertex>\nvReflW = (modelMatrix * vec4(transformed, 1.0)).xyz;');
      sh.fragmentShader = sh.fragmentShader
        .replace('#include <common>', `#include <common>
varying vec3 vReflW;
uniform sampler2D reflMap;
uniform mat4 reflMatrix;
uniform float reflPlaneY, reflOn, reflStrength;
uniform vec2 reflTexel;`)
        .replace('#include <tonemapping_fragment>', `if (reflOn > 0.5 && abs(vReflW.y - reflPlaneY) < 0.035) {
  vec4 pc = reflMatrix * vec4(vReflW, 1.0);
  vec2 uv = pc.xy / pc.w;
  ${near ? `vec3 q = cameraPosition - vReflW; q.y = 0.0;
  vec4 pn = reflMatrix * vec4(vReflW + normalize(q) * min(0.05, length(q) * 0.2), 1.0);
  vec2 dn = (pn.xy / pn.w - uv) / reflTexel;
  uv += dn / max(length(dn), 1e-4) * 2.2 * reflTexel;` : ''}
  vec2 o = reflTexel * 1.5;
  vec3 r = texture2D(reflMap, uv).rgb * 0.36
         + (texture2D(reflMap, uv + vec2(o.x, 0.0)).rgb + texture2D(reflMap, uv - vec2(o.x, 0.0)).rgb
          + texture2D(reflMap, uv + vec2(0.0, o.y)).rgb + texture2D(reflMap, uv - vec2(0.0, o.y)).rgb) * 0.16;
  float ndv = clamp(normalize(cameraPosition - vReflW).y, 0.0, 1.0);
  float f = reflStrength * (0.05 + 0.95 * pow(1.0 - ndv, 5.0));
  gl_FragColor.rgb = mix(gl_FragColor.rgb, r, f);
}
#include <tonemapping_fragment>`);
    };
    mat.customProgramCacheKey = () => near ? 'floor_reflection_near' : 'floor_reflection';
    mat.needsUpdate = true;
  }

  get count() { return this.mats.size; }

  /** Render the mirror view for a floor at height y (three units), or switch the reflections off. */
  update(scene: THREE.Scene, camera: THREE.PerspectiveCamera, y: number | null) {
    const u = this.uni;
    if (y === null || !this.mats.size || camera.position.y < y + 0.05) {
      u.reflOn.value = 0;
      this.active = false;
      return;
    }
    const r = this.renderer;
    const size = r.getDrawingBufferSize(this.sz);
    const w = Math.max(4, Math.round(size.x * this.scale)), h = Math.max(4, Math.round(size.y * this.scale));
    if (this.rt.width !== w || this.rt.height !== h) this.rt.setSize(w, h);
    u.reflTexel.value.set(1 / w, 1 / h);

    // virtual camera mirrored in the plane y (three's Reflector, normal +Y)
    const n = this.n.set(0, 1, 0);
    const P = this.P.set(0, y, 0);
    camera.updateMatrixWorld();
    const cp = this.cp.setFromMatrixPosition(camera.matrixWorld);
    const rot = this.rot.extractRotation(camera.matrixWorld);
    const view = this.view.copy(P).sub(cp).reflect(n).negate().add(P);
    const look = this.look.set(0, 0, -1).applyMatrix4(rot).add(cp);
    const target = this.target.copy(P).sub(look).reflect(n).negate().add(P);
    const c = this.cam;
    c.position.copy(view);
    c.up.set(0, 1, 0).applyMatrix4(rot).reflect(n);
    c.lookAt(target);
    c.near = camera.near; c.far = camera.far;
    c.updateMatrixWorld();
    c.projectionMatrix.copy(camera.projectionMatrix);
    this.texMat.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1);
    this.texMat.multiply(c.projectionMatrix).multiply(c.matrixWorldInverse);
    // oblique near plane: clip everything under the floor
    const plane = this.plane.setFromNormalAndCoplanarPoint(n, P);
    plane.applyMatrix4(c.matrixWorldInverse);
    const clip = this.clip.set(plane.normal.x, plane.normal.y, plane.normal.z, plane.constant);
    const pm = c.projectionMatrix.elements;
    const q = this.qv.set(
      (Math.sign(clip.x) + pm[8]) / pm[0], (Math.sign(clip.y) + pm[9]) / pm[5], -1, (1 + pm[10]) / pm[14]);
    clip.multiplyScalar(2 / clip.dot(q));
    pm[2] = clip.x; pm[6] = clip.y; pm[10] = clip.z + 1 - 0.003; pm[14] = clip.w;
    c.projectionMatrixInverse.copy(c.projectionMatrix).invert();

    u.reflOn.value = 0;                              // the floor itself must not read the target it writes,
    u.reflMap.value = this.none;                     // nor have it bound (WebGL refuses to draw it, with a warning each time)
    u.reflPlaneY.value = y;
    const prevRT = r.getRenderTarget();
    const prevXr = r.xr.enabled;
    const prevShadow = r.shadowMap.autoUpdate;
    r.xr.enabled = false;
    r.shadowMap.autoUpdate = false;
    r.setRenderTarget(this.rt);
    r.clear();
    r.render(scene, c);
    r.setRenderTarget(prevRT);
    r.xr.enabled = prevXr;
    r.shadowMap.autoUpdate = prevShadow;
    u.reflMap.value = this.rt.texture;
    u.reflOn.value = 1;
    this.active = true;
  }
}
