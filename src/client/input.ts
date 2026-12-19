import type { Input } from '../shared/types';

/**
 * Third-person controls.
 * Desktop: click to lock the mouse, mouse looks around, WASD moves relative to the camera,
 * hold left click to charge, release to throw, right click / E special, Space / Shift dash.
 * Touch: left thumb = move stick, right half drag = look, FIRE button hold/release, DASH and SPECIAL buttons.
 */
export class Controls {
  keys = new Set<string>();
  yaw = 0; // camera yaw, same convention as sim aim: 0 = +x, angle toward +z
  pitch = -0.18; // camera pitch, negative = looking down
  mouseDown = false;
  mouseSpecial = false;
  touch = false;
  locked = false;
  sens = 0.0024;
  touchSens = 0.0065;
  moveId: number | null = null;
  moveOx = 0; moveOy = 0; moveDx = 0; moveDy = 0;
  lookId: number | null = null;
  lookX = 0; lookY = 0;
  fireBtn = false;
  dashBtn = false;
  specialBtn = false;
  jumpBtn = false;
  slideBtn = false;
  enabled = false;
  /** 0..1 from aim assist: look slows down while the crosshair is over an enemy (aim friction). */
  friction = 0;
  moveKnob: HTMLElement;
  moveBase: HTMLElement;
  onLockChange?: (locked: boolean) => void;

  constructor(private el: HTMLElement) {
    if (matchMedia('(pointer: coarse)').matches) { this.touch = true; document.body.classList.add('touch'); }
    this.moveBase = document.getElementById('stick-move')!;
    this.moveKnob = this.moveBase.firstElementChild as HTMLElement;
    try { this.sens = Number(localStorage.getItem('ss_sens') || '') || this.sens; } catch { /* ignore */ }

    addEventListener('keydown', (e) => {
      if ((e.target as HTMLElement)?.tagName === 'INPUT') return;
      this.keys.add(e.code);
      if (e.code === 'Space' || e.code.startsWith('Arrow')) e.preventDefault();
    });
    addEventListener('keyup', (e) => this.keys.delete(e.code));
    addEventListener('blur', () => { this.keys.clear(); this.mouseDown = false; });

    el.addEventListener('mousedown', (e) => {
      if (!this.enabled || this.touch) return;
      if (!this.locked) { this.requestLock(); return; }
      if (e.button === 0) this.mouseDown = true;
      if (e.button === 2) this.mouseSpecial = true;
    });
    addEventListener('mouseup', (e) => {
      if (e.button === 0) this.mouseDown = false;
      if (e.button === 2) this.mouseSpecial = false;
    });
    addEventListener('mousemove', (e) => {
      if (!this.locked || !this.enabled) return;
      const f = 1 - 0.45 * this.friction;
      this.look(e.movementX * this.sens * f, e.movementY * this.sens * f);
    });
    document.addEventListener('pointerlockchange', () => {
      this.locked = document.pointerLockElement === el;
      if (!this.locked) this.mouseDown = false;
      this.onLockChange?.(this.locked);
    });
    el.addEventListener('contextmenu', (e) => e.preventDefault());

    el.addEventListener('touchstart', (e) => this.onTouchStart(e), { passive: false });
    el.addEventListener('touchmove', (e) => this.onTouchMove(e), { passive: false });
    el.addEventListener('touchend', (e) => this.onTouchEnd(e), { passive: false });
    el.addEventListener('touchcancel', (e) => this.onTouchEnd(e), { passive: false });

    // Buttons: holding a button also lets that finger look around (drag while holding FIRE to aim).
    const hold = (id: string, set: (v: boolean) => void) => {
      const b = document.getElementById(id)!;
      let tid: number | null = null, lx = 0, ly = 0;
      b.addEventListener('touchstart', (e) => {
        e.preventDefault(); e.stopPropagation();
        const t = e.changedTouches[0]; tid = t.identifier; lx = t.clientX; ly = t.clientY;
        this.touch = true; document.body.classList.add('touch');
        set(true);
      }, { passive: false });
      b.addEventListener('touchmove', (e) => {
        e.preventDefault(); e.stopPropagation();
        for (const t of Array.from(e.changedTouches)) if (t.identifier === tid) {
          this.look((t.clientX - lx) * this.touchSens * 0.8, (t.clientY - ly) * this.touchSens * 0.8);
          lx = t.clientX; ly = t.clientY;
        }
      }, { passive: false });
      const end = (e: TouchEvent) => { e.preventDefault(); e.stopPropagation(); tid = null; set(false); };
      b.addEventListener('touchend', end, { passive: false });
      b.addEventListener('touchcancel', end, { passive: false });
      b.addEventListener('mousedown', (e) => { e.stopPropagation(); set(true); });
      b.addEventListener('mouseup', (e) => { e.stopPropagation(); set(false); });
    };
    this.throwStick(document.getElementById('btn-fire')!);
    hold('btn-dash', (v) => (this.dashBtn = v));
    hold('btn-special', (v) => (this.specialBtn = v));
    hold('btn-jump', (v) => (this.jumpBtn = v));
    hold('btn-slide', (v) => (this.slideBtn = v));
  }

  // ----- touch THROW stick (twin-stick style): tap = auto-aim throw, drag = aim with arc preview, release = throw -----
  aimId: number | null = null;
  aimOx = 0; aimOy = 0; aimDx = 0; aimDy = 0; aimManual = false;
  stickHold = 0;
  fireMin = 0; // ticks to keep fire held so even a 10 ms tap registers as a throw
  /** Current throw-stick state for the renderer's aim solver, or null when not aiming. */
  stick(): { manual: boolean; dx: number; dy: number; frac: number } | null {
    if (this.aimId === null && this.fireMin <= 0 && performance.now() > this.stickHold) return null;
    const d = Math.hypot(this.aimDx, this.aimDy);
    return { manual: this.aimManual, dx: this.aimDx, dy: this.aimDy, frac: Math.min(1, d / 80) };
  }
  private throwStick(b: HTMLElement) {
    const ring = document.createElement('div'); ring.className = 'aim-ring'; b.appendChild(ring);
    const knob = document.createElement('div'); knob.className = 'aim-knob'; b.appendChild(knob);
    b.addEventListener('touchstart', (e) => {
      e.preventDefault(); e.stopPropagation();
      if (this.aimId !== null) return;
      const t = e.changedTouches[0];
      const rc = b.getBoundingClientRect();
      this.aimId = t.identifier; this.aimOx = rc.left + rc.width / 2; this.aimOy = rc.top + rc.height / 2;
      this.aimDx = this.aimDy = 0; this.aimManual = false; this.fireMin = 3;
      this.touch = true; document.body.classList.add('touch');
      b.classList.add('aiming');
    }, { passive: false });
    b.addEventListener('touchmove', (e) => {
      e.preventDefault(); e.stopPropagation();
      for (const t of Array.from(e.changedTouches)) if (t.identifier === this.aimId) {
        let dx = t.clientX - this.aimOx, dy = t.clientY - this.aimOy;
        const d = Math.hypot(dx, dy);
        if (d > 22) this.aimManual = true;
        if (d > 80) { dx = dx / d * 80; dy = dy / d * 80; }
        this.aimDx = dx; this.aimDy = dy;
        knob.style.transform = `translate(${dx}px, ${dy}px)`;
      }
    }, { passive: false });
    const end = (e: TouchEvent) => {
      e.preventDefault(); e.stopPropagation();
      for (const t of Array.from(e.changedTouches)) if (t.identifier === this.aimId) {
        this.aimId = null; this.stickHold = performance.now() + 200; knob.style.transform = ''; b.classList.remove('aiming');
      }
    };
    b.addEventListener('touchend', end, { passive: false });
    b.addEventListener('touchcancel', end, { passive: false });
    b.addEventListener('mousedown', (e) => { e.stopPropagation(); this.fireBtn = true; });
    b.addEventListener('mouseup', (e) => { e.stopPropagation(); this.fireBtn = false; });
  }

  requestLock() {
    const r = (this.el as HTMLCanvasElement).requestPointerLock?.() as unknown;
    if (r && typeof (r as Promise<void>).catch === 'function') (r as Promise<void>).catch(() => {});
  }

  releaseLock() {
    if (document.pointerLockElement) document.exitPointerLock();
  }

  look(dx: number, dy: number) {
    this.yaw += dx;
    this.pitch = Math.max(-0.75, Math.min(0.55, this.pitch - dy));
  }

  onTouchStart(e: TouchEvent) {
    if (!this.enabled) return;
    e.preventDefault();
    this.touch = true;
    document.body.classList.add('touch');
    for (const t of Array.from(e.changedTouches)) {
      if (t.clientX < innerWidth * 0.42 && this.moveId === null) {
        this.moveId = t.identifier; this.moveOx = t.clientX; this.moveOy = t.clientY; this.moveDx = this.moveDy = 0;
        this.moveBase.style.display = 'block';
        this.moveBase.style.left = `${t.clientX}px`;
        this.moveBase.style.top = `${t.clientY}px`;
        this.moveKnob.style.transform = 'translate(0,0)';
      } else if (this.lookId === null) {
        this.lookId = t.identifier; this.lookX = t.clientX; this.lookY = t.clientY;
      }
    }
  }

  onTouchMove(e: TouchEvent) {
    if (!this.enabled) return;
    e.preventDefault();
    for (const t of Array.from(e.changedTouches)) {
      if (t.identifier === this.moveId) {
        let dx = t.clientX - this.moveOx, dy = t.clientY - this.moveOy;
        const d = Math.hypot(dx, dy);
        if (d > 50) { dx = (dx / d) * 50; dy = (dy / d) * 50; }
        this.moveDx = dx; this.moveDy = dy;
        this.moveKnob.style.transform = `translate(${dx}px, ${dy}px)`;
      } else if (t.identifier === this.lookId) {
        this.look((t.clientX - this.lookX) * this.touchSens, (t.clientY - this.lookY) * this.touchSens);
        this.lookX = t.clientX; this.lookY = t.clientY;
      }
    }
  }

  onTouchEnd(e: TouchEvent) {
    e.preventDefault();
    for (const t of Array.from(e.changedTouches)) {
      if (t.identifier === this.moveId) {
        this.moveId = null; this.moveDx = this.moveDy = 0;
        this.moveBase.style.display = 'none';
      } else if (t.identifier === this.lookId) this.lookId = null;
    }
  }

  /** Sample the input for one sim tick. `assist` may nudge yaw toward a target (touch aim assist). */
  read(assist?: (yaw: number) => number | null): Input {
    let fx = 0, sx = 0; // forward / strafe
    const k = this.keys;
    if (k.has('KeyW') || k.has('ArrowUp')) fx += 1;
    if (k.has('KeyS') || k.has('ArrowDown')) fx -= 1;
    if (k.has('KeyA') || k.has('ArrowLeft')) sx -= 1;
    if (k.has('KeyD') || k.has('ArrowRight')) sx += 1;
    if (this.moveId !== null) { fx = -this.moveDy / 50; sx = this.moveDx / 50; }
    const fire = this.mouseDown || this.fireBtn || this.aimId !== null || this.fireMin > 0;
    if (this.fireMin > 0) this.fireMin--;
    void assist;
    // mobile auto-camera: while running sideways with the stick and not dragging the view, swing the camera around
    if (this.moveId !== null && this.lookId === null && this.aimId === null) this.yaw += sx * Math.abs(sx) * 0.045;
    const cy = Math.cos(this.yaw), syw = Math.sin(this.yaw);
    // forward = (cos yaw, sin yaw); right = (-sin yaw, cos yaw)
    const mx = fx * cy - sx * syw;
    const mz = fx * syw + sx * cy;
    return {
      mx, mz,
      aim: this.yaw,
      pitch: Math.max(-0.3, Math.min(0.9, this.pitch + 0.42)),
      fire,
      dash: k.has('ShiftLeft') || k.has('ShiftRight') || this.dashBtn,
      jump: k.has('Space') || this.jumpBtn,
      slide: k.has('KeyC') || k.has('ControlLeft') || this.slideBtn,
      special: k.has('KeyE') || k.has('KeyQ') || this.mouseSpecial || this.specialBtn,
    };
  }
}
