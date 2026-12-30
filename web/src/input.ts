/** Keyboard + mouse (pointer lock) + touch (virtual stick, drag-to-look, buttons). */
export interface Frame {
  moveX: number; // strafe  -1..1
  moveY: number; // forward -1..1
  run: boolean;
  lookDX: number; // pixels since last frame
  lookDY: number;
  jump: boolean; // edge-triggered
  use: boolean;
  toggleView: boolean;
  fire: boolean;  // held: left mouse button / the 投篮·挥拍 button (minigames)
  quit: boolean;  // Q (minigames: leave)
}

export const isTouch = matchMedia('(pointer: coarse)').matches || 'ontouchstart' in window;

export class Input {
  private keys = new Set<string>();
  private lookDX = 0;
  private lookDY = 0;
  private jump = false;
  private use = false;
  private toggleView = false;
  private fireHeld = false;
  private quit = false;
  private stick = { x: 0, y: 0, id: -1, cx: 0, cy: 0 };
  private lookTouch = { id: -1, x: 0, y: 0 };
  private stickOn = true;
  private dropStick: () => void = () => {};
  enabled = false;
  onPause: () => void = () => {};
  /** Keys go here first while it is set (the piano): true = taken, the game does not see it. */
  capture: ((e: KeyboardEvent, down: boolean) => boolean) | null = null;

  constructor(private canvas: HTMLCanvasElement) {
    addEventListener('keydown', (e) => {
      if (!this.enabled) return;
      if (this.capture?.(e, true)) return;
      this.keys.add(e.code);
      if (e.code === 'Space') { this.jump = true; e.preventDefault(); }
      if (e.code === 'KeyE') this.use = true;
      if (e.code === 'KeyV') this.toggleView = true;
      if (e.code === 'KeyQ') this.quit = true;
    });
    addEventListener('keyup', (e) => { this.keys.delete(e.code); this.capture?.(e, false); });
    addEventListener('blur', () => this.keys.clear());
    document.addEventListener('mousemove', (e) => {
      if (document.pointerLockElement !== canvas) return;
      // (without raw movement a jump of a good part of the window in one event is the browser putting the hidden cursor back, not the hand)
      if (!this.raw && Math.max(Math.abs(e.movementX), Math.abs(e.movementY)) > Math.max(500, innerWidth * 0.45)) return;
      this.lookDX += e.movementX;
      this.lookDY += e.movementY;
    });
    canvas.addEventListener('mousedown', (e) => {
      if (e.button === 0 && this.enabled && document.pointerLockElement === canvas) this.fireHeld = true;
    });
    addEventListener('mouseup', (e) => { if (e.button === 0) this.fireHeld = false; });
    canvas.addEventListener('click', () => {
      if (this.enabled && !isTouch && document.pointerLockElement !== canvas) this.lock();
    });
    document.addEventListener('pointerlockchange', () => {
      // (the lock came only after the mouse was wanted on a page again: given back at once, else nothing on that page could be clicked)
      if (document.pointerLockElement === canvas) { this.had = true; if (!this.wanted) this.letGo(); return; }
      // (taken and given back within a few ms the browser reports "not locked" twice: only a lock one really had and still wants opens the menu)
      const lost = this.had && this.wanted && performance.now() - this.gave > 300;
      this.had = false;
      if (lost && this.enabled && !isTouch) this.onPause();
    });
    if (isTouch) this.setupTouch();
  }

  clearKeys() { this.keys.clear(); }
  /** Something is held or was moved since the last frame. */
  get moved() { return this.keys.size > 0 || this.lookDX !== 0 || this.lookDY !== 0 || this.stick.id !== -1 || this.jump || this.use; }

  /** The walking stick on / off (off at the piano): a touch that holds it is let go. */
  setStick(on: boolean) {
    this.stickOn = on;
    if (!on) this.dropStick();
  }

  /** The mouse's own movement, not the hidden cursor's: on Windows that one is stopped at the window's edge before the browser has put it back
   * in the middle, so the view stuck at some angle and would not turn on (owner). It also leaves out the system's acceleration. */
  private raw = true;
  private wanted = false;
  private had = false;
  private gave = -1e9;
  lock() {
    if (isTouch) return;
    this.wanted = true;
    void this.take(true);
  }
  /** The mouse is needed on the page: it is given back, a lock still being tried is given up; the menu does not open for it. */
  letGo() { this.wanted = false; if (document.pointerLockElement) { this.gave = performance.now(); document.exitPointerLock(); } }
  private async take(again: boolean) {
    const ask = (o?: { unadjustedMovement: boolean }) => (this.canvas.requestPointerLock as (o?: object) => Promise<void> | undefined)?.call(this.canvas, o);
    try {
      if (this.raw) {
        try { await ask({ unadjustedMovement: true }); return; } catch (e) {
          if ((e as DOMException).name !== 'NotSupportedError') throw e;
          this.raw = false;                              // (this system cannot)
        }
      }
      await ask();
    } catch {
      // right after Esc the browser refuses for a second or so: once more then, or the view would not follow the mouse until a click
      if (again) setTimeout(() => { if (this.wanted && this.enabled && !document.pointerLockElement) void this.take(false); }, 1400);
    }
  }

  private setupTouch() {
    const stickEl = document.getElementById('stick')!;
    const knob = document.getElementById('knob')!;
    const R = 55;
    stickEl.addEventListener('pointerdown', (e) => {
      const r = stickEl.getBoundingClientRect();
      this.stick.id = e.pointerId;
      this.stick.cx = r.left + r.width / 2;
      this.stick.cy = r.top + r.height / 2;
      stickEl.setPointerCapture(e.pointerId);
      move(e);
    });
    // the stick also comes to the thumb: a touch anywhere in the lower left starts it right there
    const floatStick = (e: PointerEvent) => {
      this.stick.id = e.pointerId;
      this.stick.cx = e.clientX; this.stick.cy = e.clientY;
      const h = stickEl.offsetWidth / 2;
      stickEl.style.left = `${e.clientX - h}px`;
      stickEl.style.top = `${e.clientY - h}px`;
      stickEl.style.bottom = 'auto';
      stickEl.classList.add('float');
      stickEl.setPointerCapture(e.pointerId);
      move(e);
    };
    const move = (e: PointerEvent) => {
      if (e.pointerId !== this.stick.id) return;
      let dx = e.clientX - this.stick.cx;
      let dy = e.clientY - this.stick.cy;
      const d = Math.hypot(dx, dy);
      if (d > R) { dx *= R / d; dy *= R / d; }
      this.stick.x = dx / R;
      this.stick.y = -dy / R;
      knob.style.transform = `translate(${dx}px, ${dy}px)`;
      stickEl.classList.toggle('run', d > R * 0.95);       // pushed to the edge: running (see frame())
    };
    stickEl.addEventListener('pointermove', move);
    this.dropStick = () => {
      this.stick.id = -1; this.stick.x = this.stick.y = 0;
      knob.style.transform = '';
      stickEl.classList.remove('run', 'float');
      stickEl.style.left = stickEl.style.top = stickEl.style.bottom = '';
    };
    const end = (e: PointerEvent) => { if (e.pointerId === this.stick.id) this.dropStick(); };
    stickEl.addEventListener('pointerup', end);
    stickEl.addEventListener('pointercancel', end);

    // drag anywhere on the canvas to look (the lower left starts the stick instead)
    this.canvas.addEventListener('pointerdown', (e) => {
      if (this.stickOn && this.stick.id === -1 && e.clientX < innerWidth * 0.42 && e.clientY > innerHeight * 0.38) { floatStick(e); return; }
      if (this.lookTouch.id !== -1) return;
      this.lookTouch = { id: e.pointerId, x: e.clientX, y: e.clientY };
    });
    this.canvas.addEventListener('pointermove', (e) => {
      if (e.pointerId !== this.lookTouch.id) return;
      this.lookDX += (e.clientX - this.lookTouch.x) * 1.6;
      this.lookDY += (e.clientY - this.lookTouch.y) * 1.6;
      this.lookTouch.x = e.clientX; this.lookTouch.y = e.clientY;
    });
    const lend = (e: PointerEvent) => { if (e.pointerId === this.lookTouch.id) this.lookTouch.id = -1; };
    this.canvas.addEventListener('pointerup', lend);
    this.canvas.addEventListener('pointercancel', lend);

    // buttons: pressed look and a short buzz (Android) on touch
    const press = (el: HTMLElement) => {
      el.addEventListener('pointerdown', () => { el.classList.add('on'); navigator.vibrate?.(8); });
      for (const ev of ['pointerup', 'pointercancel', 'pointerleave'] as const) el.addEventListener(ev, () => el.classList.remove('on'));
    };
    for (const id of ['btn-jump', 'btn-use', 'btn-view', 'btn-fire']) press(document.getElementById(id)!);
    const btn = (id: string, fn: () => void) =>
      document.getElementById(id)!.addEventListener('pointerdown', (e) => { e.preventDefault(); fn(); });
    btn('btn-jump', () => (this.jump = true));
    btn('btn-use', () => (this.use = true));
    btn('btn-view', () => (this.toggleView = true));
    const fire = document.getElementById('btn-fire')!;
    fire.addEventListener('pointerdown', (e) => { e.preventDefault(); this.fireHeld = true; fire.setPointerCapture(e.pointerId); });
    for (const ev of ['pointerup', 'pointercancel'] as const) fire.addEventListener(ev, () => (this.fireHeld = false));
  }

  frame(): Frame {
    const k = this.keys;
    let mx = (k.has('KeyD') || k.has('ArrowRight') ? 1 : 0) - (k.has('KeyA') || k.has('ArrowLeft') ? 1 : 0);
    let my = (k.has('KeyW') || k.has('ArrowUp') ? 1 : 0) - (k.has('KeyS') || k.has('ArrowDown') ? 1 : 0);
    let run = k.has('ShiftLeft') || k.has('ShiftRight');
    if (this.stick.id !== -1) {
      mx = this.stick.x; my = this.stick.y;
      run = Math.hypot(mx, my) > 0.95;
    }
    const f: Frame = {
      moveX: mx, moveY: my, run,
      lookDX: this.lookDX, lookDY: this.lookDY,
      jump: this.jump, use: this.use, toggleView: this.toggleView, fire: this.fireHeld && this.enabled, quit: this.quit,
    };
    this.lookDX = this.lookDY = 0;
    this.jump = this.use = this.toggleView = this.quit = false;
    return f;
  }
}
