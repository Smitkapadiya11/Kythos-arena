import { HALF, MAPS, type MapDef } from './maps';
import { ROBOTS } from './robots';
import type { FeedItem, GameEvent, Input, MapId, ModeId, Orb, Pickup, Robot, RobotId, Wall, Zone } from './types';

export const TICK = 1 / 30;
export const RESPAWN = 3;
export const AMMO_MAX = 5;
export const AMMO_REGEN = 0.6;
export const CHARGE_TIME = 0.65;
export const DASH_CD = 2.5;
export const SPECIAL_CD = 8;
export const MATCH_TIME = 300;
export const GRAVITY = 9;
export const ORB_HIT_R = 0.5;
export const JUMP_V = 7.2;
export const ROBOT_GRAVITY = 22;
export const SLIDE_TIME = 0.65;
export const SLIDE_CD = 1.1;
export const HEAD_MULT = 1.5;
export const AIR_MULT = 1.25;
/** Hit box top above the feet: low while sliding. */
export const bodyTop = (r: { slideTime: number }) => (r.slideTime > 0 ? 1.0 : 2.0);

export const MODE_INFO: Record<ModeId, { name: string; blurb: string; limit: number; size: number }> = {
  tdm: { name: 'Team Battle', blurb: '5 vs 5, first team to 30 knockouts', limit: 30, size: 10 },
  ffa: { name: 'Free-for-All', blurb: 'Everyone vs everyone, first to 15', limit: 15, size: 10 },
  ai: { name: 'Survival', blurb: 'You vs 15 tough bots, first to 20', limit: 20, size: 16 },
};

export const LAUNCH_Y = 1.6;
export function orbParams(charge: number, over: boolean) {
  const c = Math.max(0, Math.min(1, charge));
  return { speed: 25 + 9 * c, dmg: (34 + 22 * c) * (over ? 2 : 1) };
}
export function clampPitch(p: number) {
  return Math.max(-0.3, Math.min(0.9, isFinite(p) ? p : 0.2));
}
/** Launch velocity split for a throw. */
export function launch(charge: number, pitch: number) {
  const { speed } = orbParams(charge, false);
  const p = clampPitch(pitch);
  return { vh: speed * Math.cos(p), vy: speed * Math.sin(p) + 1 };
}
/** Horizontal distance an orb travels before landing. */
export function throwRange(charge: number, pitch: number) {
  const { vh, vy } = launch(charge, pitch);
  const t = (vy + Math.sqrt(vy * vy + 2 * GRAVITY * LAUNCH_Y)) / GRAVITY;
  return { range: vh * t, time: t, vh };
}
/** Flattest pitch that lands at distance d (or the max-range pitch if out of reach). */
export function pitchFor(d: number, charge: number) {
  let lo = -0.3, hi = 0.75;
  if (throwRange(charge, hi).range <= d) return hi;
  if (throwRange(charge, lo).range >= d) return lo;
  for (let i = 0; i < 18; i++) {
    const mid = (lo + hi) / 2;
    if (throwRange(charge, mid).range < d) lo = mid; else hi = mid;
  }
  return (lo + hi) / 2;
}

export function rnd(a: number, b: number) {
  return a + Math.random() * (b - a);
}

export function inRect(x: number, z: number, r: { x: number; z: number; w: number; d: number }, pad = 0) {
  return Math.abs(x - r.x) <= r.w / 2 + pad && Math.abs(z - r.z) <= r.d / 2 + pad;
}

/** Segment vs axis-aligned rect test in the x/z plane. */
export function segHitsRect(x1: number, z1: number, x2: number, z2: number, r: Wall, pad = 0): boolean {
  const minX = r.x - r.w / 2 - pad, maxX = r.x + r.w / 2 + pad;
  const minZ = r.z - r.d / 2 - pad, maxZ = r.z + r.d / 2 + pad;
  let t0 = 0, t1 = 1;
  const dx = x2 - x1, dz = z2 - z1;
  const clip = (p: number, q: number) => {
    if (p === 0) return q >= 0;
    const t = q / p;
    if (p < 0) { if (t > t1) return false; if (t > t0) t0 = t; }
    else { if (t < t0) return false; if (t < t1) t1 = t; }
    return true;
  };
  return clip(-dx, x1 - minX) && clip(dx, maxX - x1) && clip(-dz, z1 - minZ) && clip(dz, maxZ - z1);
}

export class Game {
  mode: ModeId;
  map: MapDef;
  time = 0;
  duration = MATCH_TIME;
  robots = new Map<number, Robot>();
  orbs: Orb[] = [];
  pickups: Pickup[] = [];
  walls: Wall[];
  zones: Zone[];
  feed: FeedItem[] = [];
  events: GameEvent[] = [];
  teamScore = [0, 0];
  over = false;
  winner = '';
  nextId = 1;
  nextOrb = 1;
  nextErupt = 20;
  eruptWarned = false;

  constructor(mode: ModeId, mapId: MapId) {
    this.mode = mode;
    this.map = MAPS[mapId];
    this.walls = this.map.walls.map((w) => ({ ...w }));
    this.zones = this.map.zones.map((z) => ({ ...z }));
    this.pickups = this.map.pickups.map((p, i) => ({ id: i + 1, kind: p.kind, x: p.x, z: p.z, active: true, respawnAt: 0 }));
  }

  get limit() {
    return MODE_INFO[this.mode].limit;
  }

  teamCount(team: number) {
    let n = 0;
    for (const r of this.robots.values()) if (r.team === team) n++;
    return n;
  }

  addRobot(name: string, type: RobotId, isBot: boolean, team?: number): Robot {
    const id = this.nextId++;
    const def = ROBOTS[type];
    if (team === undefined) {
      if (this.mode === 'tdm') team = this.teamCount(0) <= this.teamCount(1) ? 0 : 1;
      else team = 10 + id;
    }
    const r: Robot = {
      id, name, type, team, isBot, x: 0, z: 0, vx: 0, vz: 0, aim: 0, pitch: 0.2, hp: def.hp, maxHp: def.hp, alive: true,
      respawnAt: 0, y: 0, vy: 0, slideTime: 0, slideCd: 0, prevJump: false, prevSlide: false, ammo: AMMO_MAX, ammoTimer: 0, charge: 0, charging: false, dashCd: 0, dashTime: 0, specialCd: 2,
      shield: 0, overchargeUntil: 0, regenUntil: 0, freeCharges: 0, revealUntil: 0, kills: 0, deaths: 0, streak: 0,
      lastHitBy: 0, spawnProtectUntil: 0, prevFire: false, prevDash: false, prevSpecial: false,
    };
    this.robots.set(id, r);
    this.spawn(r);
    return r;
  }

  removeRobot(id: number) {
    this.robots.delete(id);
  }

  isEnemy(a: Robot, b: Robot) {
    return a.id !== b.id && a.team !== b.team;
  }

  blocked(x: number, z: number, rad: number, y = 0) {
    if (Math.abs(x) > HALF - rad || Math.abs(z) > HALF - rad) return true;
    for (const w of this.walls) if (w.h > y + 0.05 && inRect(x, z, w, rad)) return true;
    return false;
  }

  /** Height of the top you'd stand on at (x, z): low walls you are above, else the ground. */
  floorAt(x: number, z: number, rad: number, y: number) {
    let f = 0;
    for (const w of this.walls) if (w.h <= y + 0.05 && w.h > f && inRect(x, z, w, rad * 0.6)) f = w.h;
    return f;
  }

  inZone(x: number, z: number, kind: Zone['kind']): Zone | null {
    for (const zn of this.zones) if (zn.kind === kind && inRect(x, z, zn)) return zn;
    return null;
  }

  hidden(r: Robot) {
    return this.time > r.revealUntil && !!this.inZone(r.x, r.z, 'bush');
  }

  spawn(r: Robot) {
    const def = ROBOTS[r.type];
    let best = { x: 0, z: 0, score: -Infinity };
    for (let i = 0; i < 30; i++) {
      let x: number, z: number;
      if (this.mode === 'tdm') {
        x = (r.team === 0 ? -1 : 1) * rnd(20, 27);
        z = rnd(-24, 24);
      } else {
        x = rnd(-26, 26);
        z = rnd(-26, 26);
      }
      if (this.blocked(x, z, def.radius + 0.3) || this.inZone(x, z, 'lava')) continue;
      let minD = 60;
      for (const o of this.robots.values()) {
        if (o === r || !o.alive || !this.isEnemy(r, o)) continue;
        minD = Math.min(minD, Math.hypot(o.x - x, o.z - z));
      }
      const score = minD + Math.random() * 3;
      if (score > best.score) best = { x, z, score };
    }
    r.x = best.x; r.z = best.z; r.vx = 0; r.vz = 0; r.y = 0; r.vy = 0; r.slideTime = 0;
    r.hp = r.maxHp; r.alive = true; r.ammo = AMMO_MAX; r.charge = 0; r.charging = false;
    r.shield = 0; r.overchargeUntil = 0; r.regenUntil = 0; r.freeCharges = 0; r.lastHitBy = 0;
    r.spawnProtectUntil = this.time + 2.5;
    r.aim = Math.atan2(-r.z, -r.x);
  }

  quiet = false;
  emit(e: GameEvent) {
    if (this.quiet) return;
    this.events.push(e);
  }

  step(dt: number, inputs: Map<number, Input>) {
    if (this.over) return;
    this.events = [];
    this.time += dt;
    // Expire temporary walls
    this.walls = this.walls.filter((w) => w.expires === undefined || w.expires > this.time);

    for (const r of this.robots.values()) this.updateRobot(r, inputs.get(r.id), dt);
    this.updateOrbs(dt);
    this.updatePickups();
    this.updateHazards(dt);
    this.feed = this.feed.filter((f) => this.time - f.t < 6);
    this.checkEnd();
  }

  updateRobot(r: Robot, inp: Input | undefined, dt: number) {
    const def = ROBOTS[r.type];
    if (!r.alive) {
      if (this.time >= r.respawnAt) this.spawn(r);
      return;
    }
    const input = inp ?? { mx: 0, mz: 0, aim: r.aim, pitch: r.pitch, fire: false, dash: false, special: false };
    r.aim = input.aim;
    r.pitch = clampPitch(input.pitch);
    this.aimTgt.set(r.id, input.tgt ?? 0);
    r.specialCd = Math.max(0, r.specialCd - dt);

    // Ammo regen
    if (r.ammo < AMMO_MAX) {
      r.ammoTimer += dt;
      if (r.ammoTimer >= AMMO_REGEN) { r.ammo++; r.ammoTimer = 0; }
    } else r.ammoTimer = 0;

    // Regen special
    if (this.time < r.regenUntil) r.hp = Math.min(r.maxHp, r.hp + (35 / 3) * dt);

    this.physics(r, input, dt);

    // Special (rising edge)
    if (input.special && !r.prevSpecial && r.specialCd <= 0) this.useSpecial(r);

    // Throwing: hold to charge, release to throw
    if (input.fire) {
      if (r.ammo >= 1) {
        r.charging = true;
        r.charge = r.freeCharges > 0 ? 1 : Math.min(1, r.charge + dt / CHARGE_TIME);
      }
    } else if (r.prevFire && r.charging) {
      this.throwOrb(r, r.aim, r.freeCharges > 0 ? 1 : r.charge, true);
      if (r.freeCharges > 0) r.freeCharges--;
      r.charging = false; r.charge = 0;
    } else {
      r.charging = false; r.charge = 0;
    }
    r.prevFire = input.fire; r.prevSpecial = input.special;
  }

  /** Movement only (no throwing/specials): also used by clients to predict their own fighter. */
  physics(r: Robot, input: Input, dt: number) {
    const def = ROBOTS[r.type];
    r.dashCd = Math.max(0, r.dashCd - dt);
    // Movement
    let mx = input.mx, mz = input.mz;
    const len = Math.hypot(mx, mz);
    if (len > 1) { mx /= len; mz /= len; }
    const speed = def.speed * (r.charging ? 0.75 : 1);
    const tx = mx * speed, tz = mz * speed;
    const floor = this.floorAt(r.x, r.z, def.radius, r.y);
    const grounded = r.y <= floor + 0.01;
    const ice = this.inZone(r.x, r.z, 'ice');
    const grip = !grounded ? 2.5 : ice ? 1.6 : 14;
    r.slideCd = Math.max(0, r.slideCd - dt);
    // Jump (rising edge)
    if (input.jump && !r.prevJump && grounded && r.slideTime <= 0) {
      r.vy = JUMP_V;
      this.emit({ kind: 'jump', x: r.x, z: r.z, a: r.id });
    }
    // Slide (rising edge): burst forward low to the ground, throws pass over you
    if (input.slide && !r.prevSlide && grounded && r.slideCd <= 0 && r.dashTime <= 0) {
      const dl = Math.hypot(mx, mz);
      const ax = dl > 0.2 ? mx / dl : Math.cos(r.aim), az = dl > 0.2 ? mz / dl : Math.sin(r.aim);
      const sp = Math.max(def.speed * 1.55, Math.hypot(r.vx, r.vz));
      r.vx = ax * sp; r.vz = az * sp; r.slideTime = SLIDE_TIME; r.slideCd = SLIDE_CD;
      this.emit({ kind: 'slide', x: r.x, z: r.z, a: r.id });
    }
    // Vertical
    r.vy -= ROBOT_GRAVITY * dt;
    r.y += r.vy * dt;
    if (r.y <= floor) { r.y = floor; r.vy = Math.max(0, r.vy); }
    if (r.slideTime > 0) {
      r.slideTime -= dt;
      const k = Math.exp(-1.6 * dt); r.vx *= k; r.vz *= k; // friction
    } else if (r.dashTime > 0) {
      r.dashTime -= dt;
    } else {
      const k = Math.min(1, grip * dt);
      r.vx += (tx - r.vx) * k;
      r.vz += (tz - r.vz) * k;
    }
    // Dash (rising edge)
    if (input.dash && !r.prevDash && r.dashCd <= 0) {
      const dl = Math.hypot(mx, mz);
      const ax = dl > 0.2 ? mx / dl : Math.cos(r.aim), az = dl > 0.2 ? mz / dl : Math.sin(r.aim);
      r.vx = ax * 22; r.vz = az * 22; r.dashTime = 0.16; r.dashCd = DASH_CD;
      this.emit({ kind: 'dash', x: r.x, z: r.z, a: r.id });
    }
    let px = 0, pz = 0;
    const conv = this.inZone(r.x, r.z, 'conveyor');
    if (conv) { px = conv.px ?? 0; pz = conv.pz ?? 0; }
    this.moveRobot(r, (r.vx + px) * dt, (r.vz + pz) * dt, def.radius);

    r.prevDash = input.dash; r.prevJump = !!input.jump; r.prevSlide = !!input.slide;
  }

  moveRobot(r: Robot, dx: number, dz: number, rad: number) {
    // Axis-separated movement with wall push-out (walls lower than your feet don't block)
    const nx = r.x + dx;
    if (!this.blocked(nx, r.z, rad, r.y)) r.x = nx; else r.vx = 0;
    const nz = r.z + dz;
    if (!this.blocked(r.x, nz, rad, r.y)) r.z = nz; else r.vz = 0;
    // If stuck inside a new temp wall, nudge out
    if (this.blocked(r.x, r.z, rad)) {
      for (let a = 0; a < 16; a++) {
        const ang = (a / 16) * Math.PI * 2;
        for (let d = 0.5; d < 4; d += 0.5) {
          const x = r.x + Math.cos(ang) * d, z = r.z + Math.sin(ang) * d;
          if (!this.blocked(x, z, rad)) { r.x = x; r.z = z; return; }
        }
      }
    }
  }

  /** Aim-lock targets per robot (humans only send one). */
  aimTgt = new Map<number, number>();
  homeFor(r: Robot) {
    const id = this.aimTgt.get(r.id);
    if (!id || r.isBot) return undefined;
    const t = this.robots.get(id);
    return t && t.alive && this.isEnemy(r, t) && Math.hypot(t.x - r.x, t.z - r.z) < 40 ? id : undefined;
  }
  /** Bullet magnetism: bend a locked throw gently toward its target (can still be dodged by moving sideways). */
  steer(o: Orb, dt: number) {
    const t = o.home ? this.robots.get(o.home) : undefined;
    if (!t || !t.alive) { o.home = undefined; return; }
    const hs = Math.hypot(o.vx, o.vz) || 1;
    const dx0 = t.x - o.x, dz0 = t.z - o.z, d0 = Math.hypot(dx0, dz0);
    if (d0 < 0.4) return;
    const eta = d0 / hs;
    const tx = t.x + t.vx * eta * 0.5 - o.x, tz = t.z + t.vz * eta * 0.5 - o.z;
    const cur = Math.atan2(o.vz, o.vx), want = Math.atan2(tz, tx);
    const diff = Math.atan2(Math.sin(want - cur), Math.cos(want - cur));
    if (Math.abs(diff) > 0.25) { o.home = undefined; return; } // target left the cone: give up
    const turn = Math.max(-0.35 * dt, Math.min(0.35 * dt, diff));
    const a = cur + turn;
    o.vx = Math.cos(a) * hs; o.vz = Math.sin(a) * hs;
    // vertical: ease toward the arc that arrives at chest height
    const vyReq = (t.y + 1.15 - o.y) / Math.max(0.08, eta) + 0.5 * GRAVITY * eta;
    o.vy += (vyReq - o.vy) * Math.min(1, 0.6 * dt);
  }

  throwOrb(r: Robot, ang: number, charge: number, useAmmo: boolean) {
    if (useAmmo) {
      if (r.ammo < 1) return;
      r.ammo--;
    }
    const over = this.time < r.overchargeUntil;
    const p = orbParams(charge, over);
    const l = launch(charge, r.pitch);
    const def = ROBOTS[r.type];
    const cx = Math.cos(ang), cz = Math.sin(ang);
    this.orbs.push({
      id: this.nextOrb++, owner: r.id, team: r.team,
      x: r.x + cx * (def.radius + 0.3), y: LAUNCH_Y + r.y, z: r.z + cz * (def.radius + 0.3),
      vx: cx * l.vh, vy: l.vy, vz: cz * l.vh, dmg: p.dmg, big: charge > 0.95 || over,
      home: this.homeFor(r),
    });
    r.revealUntil = this.time + 1.5;
    r.spawnProtectUntil = 0;
    this.emit({ kind: 'throw', x: r.x, z: r.z, a: r.id, s: charge > 0.95 ? 'big' : '' });
  }

  useSpecial(r: Robot) {
    r.specialCd = SPECIAL_CD;
    const cx = Math.cos(r.aim), cz = Math.sin(r.aim);
    this.emit({ kind: 'special', x: r.x, z: r.z, a: r.id, s: r.type });
    switch (r.type) {
      case 'bolt':
        for (const off of [-0.2, 0, 0.2]) this.throwOrb(r, r.aim + off, 0.25, false);
        break;
      case 'tanko': {
        const along = Math.abs(cx) > Math.abs(cz);
        this.walls.push({
          x: r.x + cx * 2.4, z: r.z + cz * 2.4, w: along ? 1 : 3.4, d: along ? 3.4 : 1, h: 2.2, kind: 'temp',
          expires: this.time + 6,
        });
        break;
      }
      case 'zipp': {
        const def = ROBOTS.zipp;
        let bx = r.x, bz = r.z;
        for (let d = 0.5; d <= 7; d += 0.5) {
          const x = r.x + cx * d, z = r.z + cz * d;
          if (this.blocked(x, z, def.radius)) break;
          bx = x; bz = z;
        }
        r.x = bx; r.z = bz;
        break;
      }
      case 'mossbot':
        r.regenUntil = this.time + 3;
        break;
      case 'pincer':
        for (const o of this.robots.values()) {
          if (!o.alive || !this.isEnemy(r, o)) continue;
          const dx = o.x - r.x, dz = o.z - r.z, d = Math.hypot(dx, dz);
          if (d < 6 && d > 0.01) {
            o.vx = (dx / d) * 16; o.vz = (dz / d) * 16; o.dashTime = 0.2;
            this.damage(o, r, 25);
          }
        }
        break;
      case 'glimmer':
        r.freeCharges = 3;
        break;
    }
  }

  updateOrbs(dt: number) {
    const keep: Orb[] = [];
    outer: for (const o of this.orbs) {
      o.vy -= GRAVITY * dt;
      if (o.home) this.steer(o, dt);
      o.x += o.vx * dt; o.y += o.vy * dt; o.z += o.vz * dt;
      for (const r of this.robots.values()) {
        if (!r.alive || r.id === o.owner || r.team === o.team) continue;
        const rad = ROBOTS[r.type].radius;
        const rel = o.y - r.y;
        if (rel > -0.3 && rel < bodyTop(r) + 0.2 && Math.hypot(r.x - o.x, r.z - o.z) < rad + ORB_HIT_R) {
          const head = r.slideTime <= 0 && rel > 1.5;
          const air = r.y - this.floorAt(r.x, r.z, rad, r.y) > 0.35;
          o.dmg *= (head ? HEAD_MULT : 1) * (air ? AIR_MULT : 1);
          const tag = head ? (air ? 'head air' : 'head') : air ? 'air' : '';
          const owner = this.robots.get(o.owner);
          // small knockback
          const sp = Math.hypot(o.vx, o.vz) || 1;
          r.vx += (o.vx / sp) * 4; r.vz += (o.vz / sp) * 4;
          this.emit({ kind: 'hit', x: o.x, z: o.z, a: o.owner, b: r.id, s: String(Math.round(o.dmg)) + (tag ? ' ' + tag : '') });
          this.damage(r, owner, o.dmg);
          continue outer;
        }
      }
      if (o.y <= 0 || Math.abs(o.x) > HALF || Math.abs(o.z) > HALF) {
        this.emit({ kind: 'splash', x: o.x, z: o.z, y: Math.max(0, o.y), s: o.big ? 'big' : '' });
        continue;
      }
      for (const w of this.walls) {
        if (o.y < w.h && inRect(o.x, o.z, w, 0.15)) {
          this.emit({ kind: 'splash', x: o.x, z: o.z, y: Math.max(0, o.y), s: o.big ? 'big' : '' });
          continue outer;
        }
      }
      keep.push(o);
    }
    this.orbs = keep;
  }

  damage(r: Robot, by: Robot | undefined, amount: number, cause = '') {
    if (!r.alive || this.time < r.spawnProtectUntil) return;
    if (r.shield > 0) {
      const a = Math.min(r.shield, amount);
      r.shield -= a; amount -= a;
    }
    r.hp -= amount;
    if (by) r.lastHitBy = by.id;
    if (r.hp <= 0) this.kill(r, by, cause);
  }

  kill(r: Robot, by: Robot | undefined, cause: string) {
    r.alive = false; r.hp = 0; r.deaths++; r.streak = 0;
    r.respawnAt = this.time + RESPAWN;
    r.charging = false; r.charge = 0;
    let killer = by;
    if (!killer && r.lastHitBy) killer = this.robots.get(r.lastHitBy);
    let note: string | undefined;
    if (killer && killer.id !== r.id) {
      killer.kills++; killer.streak++;
      if (killer.streak === 3) note = 'on a roll';
      if (killer.streak === 5) note = 'unstoppable';
      if (this.mode === 'tdm') this.teamScore[killer.team]++;
    }
    this.feed.push({
      t: this.time, killer: killer ? killer.name : cause || 'the arena', victim: r.name,
      kTeam: killer ? killer.team : -1, vTeam: r.team, note,
    });
    this.emit({ kind: 'kill', x: r.x, z: r.z, a: killer?.id, b: r.id });
  }

  updatePickups() {
    for (const p of this.pickups) {
      if (!p.active) {
        if (this.time >= p.respawnAt) p.active = true;
        continue;
      }
      for (const r of this.robots.values()) {
        if (!r.alive || Math.hypot(r.x - p.x, r.z - p.z) > 1.3) continue;
        if (p.kind === 'repair') { if (r.hp >= r.maxHp) continue; r.hp = Math.min(r.maxHp, r.hp + 40); }
        if (p.kind === 'overcharge') r.overchargeUntil = this.time + 8;
        if (p.kind === 'shield') r.shield = 50;
        p.active = false; p.respawnAt = this.time + 15;
        this.emit({ kind: 'pickup', x: p.x, z: p.z, a: r.id, s: p.kind });
        break;
      }
    }
  }

  updateHazards(dt: number) {
    for (const r of this.robots.values()) {
      if (!r.alive) continue;
      if (this.inZone(r.x, r.z, 'lava')) {
        const by = r.lastHitBy ? this.robots.get(r.lastHitBy) : undefined;
        if (r.shield > 0) r.shield = Math.max(0, r.shield - 20 * dt);
        else { r.hp -= 20 * dt; if (r.hp <= 0) this.kill(r, by, 'lava'); }
      }
    }
    if (this.map.erupts) {
      if (!this.eruptWarned && this.time >= this.nextErupt - 1.5) {
        this.eruptWarned = true;
        for (const v of this.map.erupts) this.emit({ kind: 'erupt', x: v.x, z: v.z, s: 'warn' });
      }
      if (this.time >= this.nextErupt) {
        this.nextErupt += 20; this.eruptWarned = false;
        for (const v of this.map.erupts) {
          this.emit({ kind: 'erupt', x: v.x, z: v.z, s: 'boom' });
          for (const r of this.robots.values()) {
            if (r.alive && Math.hypot(r.x - v.x, r.z - v.z) < 3.5) {
              this.damage(r, r.lastHitBy ? this.robots.get(r.lastHitBy) : undefined, 40, 'a lava vent');
            }
          }
        }
      }
    }
  }

  standings(): Robot[] {
    return [...this.robots.values()].sort((a, b) => b.kills - a.kills || a.deaths - b.deaths);
  }

  checkEnd() {
    let done = this.time >= this.duration;
    if (this.mode === 'tdm') {
      if (this.teamScore[0] >= this.limit || this.teamScore[1] >= this.limit) done = true;
    } else {
      for (const r of this.robots.values()) if (r.kills >= this.limit) done = true;
    }
    if (!done) return;
    this.over = true;
    if (this.mode === 'tdm') {
      const [a, b] = this.teamScore;
      this.winner = a === b ? 'Draw' : a > b ? 'Cyan team wins' : 'Magenta team wins';
    } else {
      const top = this.standings()[0];
      this.winner = top ? `${top.name} wins` : 'Draw';
    }
  }
}
