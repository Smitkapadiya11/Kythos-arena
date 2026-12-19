import type { Input } from '../shared/types';

/** Collects keyboard/mouse and twin-stick touch input into an Input each frame. */
export class Controls {
  keys = new Set<string>();
  mouseX = 0;
  mouseY = 0;
  mouseDown = false;
  mouseSpecial = false;
  hasMouse = false;
  touch = false;
  // touch sticks
  moveId: number | null = null;
  moveOx = 0; moveOy = 0; moveDx = 0; moveDy = 0;
  aimId: number | null = null;
  aimOx = 0; aimOy = 0; aimDx = 0; aimDy = 0;
  aimStart = 0;
  aimActive = false; // dragged far enough to aim
  tapFire = 0; // frames of auto-aimed quick throw
  dashBtn = false;
  specialBtn = false;
  lastAim = 0;
  enabled = false;
  moveKnob: HTMLElement;
  aimKnob: HTMLElement;
  moveBase: HTMLElement;
  aimBase: HTMLElement;

  constructor(private el: HTMLElement) {
    this.moveBase = document.getElementById('stick-move')!;
    this.aimBase = document.getElementById('stick-aim')!;
    this.moveKnob = this.moveBase.firstElementChild as HTMLElement;
    this.aimKnob = this.aimBase.firstElementChild as HTMLElement;

    addEventListener('keydown', (e) => {
      if ((e.target as HTMLElement)?.tagName === 'INPUT') return;
      this.keys.add(e.code);
      if (e.code === 'Space' || e.code.startsWith('Arrow')) e.preventDefault();
    });
    addEventListener('keyup', (e) => this.keys.delete(e.code));
    addEventListener('blur', () => { this.keys.clear(); this.mouseDown = false; });
    el.addEventListener('mousemove', (e) => { this.mouseX = e.clientX; this.mouseY = e.clientY; this.hasMouse = true; });
    el.addEventListener('mousedown', (e) => {
      if (e.button === 0) this.mouseDown = true;
      if (e.button === 2) this.mouseSpecial = true;
    });
    addEventListener('mouseup', (e) => {
      if (e.button === 0) this.mouseDown = false;
      if (e.button === 2) this.mouseSpecial = false;
    });
    el.addEventListener('contextmenu', (e) => e.preventDefault());

    el.addEventListener('touchstart', (e) => this.onTouchStart(e), { passive: false });
    el.addEventListener('touchmove', (e) => this.onTouchMove(e), { passive: false });
    el.addEventListener('touchend', (e) => this.onTouchEnd(e), { passive: false });
    el.addEventListener('touchcancel', (e) => this.onTouchEnd(e), { passive: false });

    const hold = (id: string, set: (v: boolean) => void) => {
      const b = document.getElementById(id)!;
      b.addEventListener('touchstart', (e) => { e.preventDefault(); e.stopPropagation(); set(true); }, { passive: false });
      b.addEventListener('touchend', (e) => { e.preventDefault(); e.stopPropagation(); set(false); }, { passive: false });
      b.addEventListener('mousedown', (e) => { e.stopPropagation(); set(true); });
      b.addEventListener('mouseup', (e) => { e.stopPropagation(); set(false); });
    };
    hold('btn-dash', (v) => (this.dashBtn = v));
    hold('btn-special', (v) => (this.specialBtn = v));
  }

  onTouchStart(e: TouchEvent) {
    if (!this.enabled) return;
    e.preventDefault();
    this.touch = true;
    document.body.classList.add('touch');
    for (const t of Array.from(e.changedTouches)) {
      if (t.clientX < innerWidth / 2 && this.moveId === null) {
        this.moveId = t.identifier; this.moveOx = t.clientX; this.moveOy = t.clientY; this.moveDx = this.moveDy = 0;
        this.showStick(this.moveBase, t.clientX, t.clientY);
      } else if (t.clientX >= innerWidth / 2 && this.aimId === null) {
        this.aimId = t.identifier; this.aimOx = t.clientX; this.aimOy = t.clientY; this.aimDx = this.aimDy = 0;
        this.aimStart = performance.now(); this.aimActive = false;
        this.showStick(this.aimBase, t.clientX, t.clientY);
      }
    }
  }

  onTouchMove(e: TouchEvent) {
    if (!this.enabled) return;
    e.preventDefault();
    for (const t of Array.from(e.changedTouches)) {
      if (t.identifier === this.moveId) {
        [this.moveDx, this.moveDy] = clampStick(t.clientX - this.moveOx, t.clientY - this.moveOy);
        this.moveKnob.style.transform = `translate(${this.moveDx}px, ${this.moveDy}px)`;
      } else if (t.identifier === this.aimId) {
        [this.aimDx, this.aimDy] = clampStick(t.clientX - this.aimOx, t.clientY - this.aimOy);
        if (Math.hypot(this.aimDx, this.aimDy) > 14) this.aimActive = true;
        this.aimKnob.style.transform = `translate(${this.aimDx}px, ${this.aimDy}px)`;
      }
    }
  }

  onTouchEnd(e: TouchEvent) {
    e.preventDefault();
    for (const t of Array.from(e.changedTouches)) {
      if (t.identifier === this.moveId) {
        this.moveId = null; this.moveDx = this.moveDy = 0;
        this.moveBase.style.display = 'none';
      } else if (t.identifier === this.aimId) {
        // A quick tap without dragging = auto-aimed quick throw
        if (!this.aimActive && performance.now() - this.aimStart < 250) this.tapFire = 2;
        this.aimId = null; this.aimActive = false; this.aimDx = this.aimDy = 0;
        this.aimBase.style.display = 'none';
      }
    }
  }

  showStick(base: HTMLElement, x: number, y: number) {
    base.style.display = 'block';
    base.style.left = `${x}px`;
    base.style.top = `${y}px`;
    (base.firstElementChild as HTMLElement).style.transform = 'translate(0,0)';
  }

  /**
   * Build the input. `screenAim` maps a screen point to an aim angle; `autoAim` picks an angle to the nearest enemy.
   * Camera looks down -z, so screen up = world -z and screen right = world +x.
   */
  read(screenAim: (x: number, y: number) => number | null, autoAim: () => number | null): Input {
    let mx = 0, mz = 0;
    const k = this.keys;
    if (k.has('KeyW') || k.has('ArrowUp')) mz -= 1;
    if (k.has('KeyS') || k.has('ArrowDown')) mz += 1;
    if (k.has('KeyA') || k.has('ArrowLeft')) mx -= 1;
    if (k.has('KeyD') || k.has('ArrowRight')) mx += 1;
    let fire = this.mouseDown;
    let aim = this.lastAim;

    if (this.moveId !== null) {
      mx = this.moveDx / 50; mz = this.moveDy / 50;
    }
    if (this.aimId !== null && this.aimActive) {
      aim = Math.atan2(this.aimDy, this.aimDx);
      fire = true;
    } else if (this.tapFire > 0) {
      const a = autoAim();
      if (a !== null) aim = a;
      // first frame holds fire, second releases -> quick throw
      fire = this.tapFire === 2;
      this.tapFire--;
    } else if (this.hasMouse && !this.touch) {
      const a = screenAim(this.mouseX, this.mouseY);
      if (a !== null) aim = a;
    } else if (this.touch && Math.hypot(mx, mz) > 0.3 && this.aimId === null) {
      aim = Math.atan2(mz, mx);
    }
    this.lastAim = aim;
    return {
      mx, mz, aim, fire,
      dash: k.has('Space') || k.has('ShiftLeft') || this.dashBtn,
      special: k.has('KeyE') || k.has('KeyQ') || this.mouseSpecial || this.specialBtn,
    };
  }
}

function clampStick(dx: number, dy: number): [number, number] {
  const d = Math.hypot(dx, dy), max = 50;
  return d > max ? [(dx / d) * max, (dy / d) * max] : [dx, dy];
}
