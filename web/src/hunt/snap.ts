import * as THREE from 'three';

/**
 * Photos taken in the campus itself: one more picture is drawn with another camera into a corner of the screen's own canvas and copied out in
 * the same instant; the frame that follows covers it. Whatever is seen from there is made visible for it (ctx.see).
 */
export interface View { x: number; y: number; z: number; yaw: number; pitch: number; fov: number }
export class Snap {
  private cam: THREE.PerspectiveCamera;
  private was = new THREE.Vector3(); private wasQ = new THREE.Quaternion();
  constructor(private renderer: THREE.WebGLRenderer, private scene: THREE.Scene, private camera: THREE.PerspectiveCamera, private see: (p: THREE.Vector3) => void) { this.cam = camera; }

  /** The view into `to` (its own size); keep: what to leave out of the picture. */
  take(to: HTMLCanvasElement, v: View, home: THREE.Vector3, hide: THREE.Object3D[] = [], mirrored = false) {
    const r = this.renderer, c = this.cam, W = to.width, H = to.height, pr = r.getPixelRatio();
    const fov = c.fov, asp = c.aspect, near = c.near, exp = r.toneMappingExposure, seen = hide.map((o) => o.visible);
    this.was.copy(c.position); this.wasQ.copy(c.quaternion);
    c.position.set(v.x, v.y, v.z); c.rotation.set(v.pitch, v.yaw, 0, 'YXZ');
    c.fov = v.fov; c.aspect = W / H; c.near = 0.12; c.updateProjectionMatrix(); c.updateMatrixWorld(true);
    hide.forEach((o) => { o.visible = false; });
    // (drawn at the photo's size, or as large as the canvas allows)
    const el = r.domElement, k = Math.min(1, el.width / W, el.height / H), w = Math.floor(W * k), h = Math.floor(H * k);
    try {
      this.see(c.position);
      r.setViewport(0, 0, w / pr, h / pr); r.setScissor(0, 0, w / pr, h / pr); r.setScissorTest(true);
      r.render(this.scene, c);
      const x = to.getContext('2d')!;
      x.save();
      if (mirrored) { x.translate(W, 0); x.scale(-1, 1); }
      x.imageSmoothingQuality = 'high';
      x.drawImage(el, 0, el.height - h, w, h, 0, 0, W, H);
      x.restore();
    } finally {
      r.setScissorTest(false);
      const s = r.getSize(new THREE.Vector2());
      r.setViewport(0, 0, s.x, s.y);
      c.position.copy(this.was); c.quaternion.copy(this.wasQ); c.fov = fov; c.aspect = asp; c.near = near; c.updateProjectionMatrix(); c.updateMatrixWorld(true);
      hide.forEach((o, i) => { o.visible = seen[i]; });
      this.see(home);
      r.toneMappingExposure = exp;
    }
  }
}
export const photo = (w = 640, h = 420) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
