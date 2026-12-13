import * as THREE from 'three';
import { buildAvatar, disposeAvatar, type Avatar } from './avatar';
import { HAIRS, HAIR_COLORS, saveProfile, type Gender, type Profile } from './profile';

/**
 * The menu (Tab, Esc, or ≡ on phones): 游戏 (continue + settings), 角色 (looks + name, with a turning
 * preview), 游戏介绍, 关于作者. It only edits the profile and calls back; main.ts applies the changes.
 */
export interface PanelHooks {
  onResume: () => void;                 // 继续游戏
  onLook: (p: Profile) => void;         // gender / hair / colour changed
  onSettings: (p: Profile) => void;     // sensitivity, fps shown
  onView: (firstPerson: boolean) => void;
  isFirstPerson: () => boolean;
}

const $ = (id: string) => document.getElementById(id)!;

export class Panel {
  isOpen = false;
  private tab = 'game';
  private preview: Preview | null = null;

  constructor(private profile: Profile, private hooks: PanelHooks) {
    const root = $('panel');
    root.querySelectorAll<HTMLButtonElement>('.tabs button').forEach((b) =>
      b.addEventListener('click', () => this.show(b.dataset.tab!)));
    $('resume').addEventListener('click', () => hooks.onResume());
    // a click on the dim backdrop (outside the card) also continues
    root.addEventListener('pointerdown', (e) => { if (e.target === root) hooks.onResume(); });

    // ---- 游戏
    const sens = $('set-sens') as HTMLInputElement;
    sens.value = String(profile.sens);
    const sensV = () => { $('set-sens-v').textContent = `${Math.round(profile.sens * 100)}%`; };
    sensV();
    sens.addEventListener('input', () => {
      profile.sens = Number(sens.value);
      sensV();
      this.save();
      hooks.onSettings(profile);
    });
    this.seg('set-view', (v) => hooks.onView(v === '1'));
    this.seg('set-fps', (v) => {
      profile.showFps = v === '1';
      this.save();
      hooks.onSettings(profile);
    });

    // ---- 角色
    this.seg('role-gender', (v) => {
      const g = v as Gender;
      if (g === profile.look.gender) return;
      profile.look.gender = g;
      profile.look.hair = HAIRS[g][0][0];
      this.fillHair();
      this.lookChanged();
    });
    this.fillHair();
    const sw = $('role-color');
    for (const [key, [css, label]] of Object.entries(HAIR_COLORS)) {
      const b = document.createElement('button');
      b.dataset.v = key;
      b.title = label;
      b.style.background = css;
      b.addEventListener('click', () => {
        profile.look.hairColor = key;
        this.lookChanged();
      });
      sw.appendChild(b);
    }
    const name = $('role-name') as HTMLInputElement;
    name.value = profile.name;
    name.addEventListener('input', () => {
      profile.name = name.value.slice(0, 12);
      this.save();
    });
    this.refresh();
  }

  open(tab?: string) {
    this.isOpen = true;
    $('panel').classList.remove('hidden');
    this.refresh();
    this.show(tab ?? this.tab);
  }

  close() {
    this.isOpen = false;
    $('panel').classList.add('hidden');
    (document.activeElement as HTMLElement | null)?.blur?.();
    this.preview?.stop();
  }

  private show(tab: string) {
    this.tab = tab;
    $('panel').querySelectorAll<HTMLElement>('.tabs button').forEach((b) => b.classList.toggle('on', b.dataset.tab === tab));
    $('panel').querySelectorAll<HTMLElement>('section[data-page]').forEach((s) =>
      s.classList.toggle('hidden', s.dataset.page !== tab));
    if (tab === 'role' && this.isOpen) {
      this.preview ??= new Preview($('role-preview') as HTMLCanvasElement);
      this.preview.setLook(this.profile);
      this.preview.start();
    } else {
      this.preview?.stop();
    }
  }

  /** Mark the selected buttons to match the profile. */
  private refresh() {
    const p = this.profile;
    this.mark('set-view', this.hooks.isFirstPerson() ? '1' : '3');
    this.mark('set-fps', p.showFps ? '1' : '0');
    this.mark('role-gender', p.look.gender);
    this.mark('role-hair', p.look.hair);
    this.mark('role-color', p.look.hairColor);
  }

  private fillHair() {
    const el = $('role-hair');
    el.textContent = '';
    for (const [key, label] of HAIRS[this.profile.look.gender]) {
      const b = document.createElement('button');
      b.dataset.v = key;
      b.textContent = label;
      b.addEventListener('click', () => {
        this.profile.look.hair = key;
        this.lookChanged();
      });
      el.appendChild(b);
    }
  }

  private lookChanged() {
    this.save();
    this.refresh();
    this.preview?.setLook(this.profile);
    this.hooks.onLook(this.profile);
  }

  private seg(id: string, fn: (v: string) => void) {
    $(id).addEventListener('click', (e) => {
      const b = (e.target as HTMLElement).closest('button');
      if (!b?.dataset.v) return;
      fn(b.dataset.v);
      this.refresh();
    });
  }

  private mark(id: string, v: string) {
    $(id).querySelectorAll<HTMLElement>('button').forEach((b) => b.classList.toggle('on', b.dataset.v === v));
  }

  private save() {
    saveProfile(this.profile);
  }
}

/** The turning figure on the 角色 page: its own small renderer, drawn only while that page is open. */
class Preview {
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private camera = new THREE.PerspectiveCamera(30, 1, 0.1, 20);
  private avatar: Avatar | null = null;
  private spin = 0.5;
  private drag: { id: number; x: number } | null = null;
  private running = false;
  private last = 0;

  constructor(private canvas: HTMLCanvasElement) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.AgXToneMapping;
    this.renderer.toneMappingExposure = 0.9;
    this.scene.add(new THREE.HemisphereLight(0xdfe9f5, 0x6b675f, 1.6));
    const key = new THREE.DirectionalLight(0xfff3e0, 2.2);
    key.position.set(-2, 3, -3);
    const rim = new THREE.DirectionalLight(0xbcd3ec, 1.0);
    rim.position.set(2, 2, 3);
    this.scene.add(key, rim);
    const floor = new THREE.Mesh(new THREE.CircleGeometry(0.55, 40).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.18 }));
    floor.position.y = 0.001;
    this.scene.add(floor);
    this.camera.position.set(0, 1.05, -4.2);
    this.camera.lookAt(0, 0.92, 0);
    canvas.addEventListener('pointerdown', (e) => {
      this.drag = { id: e.pointerId, x: e.clientX };
      canvas.setPointerCapture(e.pointerId);
    });
    canvas.addEventListener('pointermove', (e) => {
      if (this.drag?.id !== e.pointerId) return;
      this.spin += (e.clientX - this.drag.x) * 0.012;
      this.drag.x = e.clientX;
    });
    const end = () => { this.drag = null; };
    canvas.addEventListener('pointerup', end);
    canvas.addEventListener('pointercancel', end);
  }

  setLook(p: Profile) {
    if (this.avatar) {
      this.scene.remove(this.avatar.group);
      disposeAvatar(this.avatar);
    }
    this.avatar = buildAvatar(p.look, true);
    this.scene.add(this.avatar.group);
  }

  start() {
    if (this.running) return;
    this.running = true;
    this.last = performance.now();
    const loop = (t: number) => {
      if (!this.running) return;
      const dt = Math.min(0.1, (t - this.last) / 1000);
      this.last = t;
      const w = this.canvas.clientWidth, h = this.canvas.clientHeight;
      if (w && h && (this.canvas.width !== Math.round(w * this.renderer.getPixelRatio()) ||
          this.canvas.height !== Math.round(h * this.renderer.getPixelRatio()))) {
        this.renderer.setSize(w, h, false);
        this.camera.aspect = w / h;
        this.camera.updateProjectionMatrix();
      }
      if (!this.drag) this.spin += dt * 0.6;
      if (this.avatar) this.avatar.group.rotation.y = this.spin;
      this.renderer.render(this.scene, this.camera);
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
  }

  stop() {
    this.running = false;
  }
}
