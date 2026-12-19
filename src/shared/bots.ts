import { findCover, findPath } from './nav';
import { ROBOTS } from './robots';
import { type Game, segHitsRect, pitchFor, throwRange } from './sim';
import type { Difficulty, Input, Robot } from './types';

const DIFF: Record<Difficulty, { react: number; aimErr: number; dodge: number; lead: number; special: number }> = {
  easy: { react: 0.6, aimErr: 0.22, dodge: 0.15, lead: 0.2, special: 0.2 },
  normal: { react: 0.35, aimErr: 0.15, dodge: 0.45, lead: 0.6, special: 0.6 },
  hard: { react: 0.2, aimErr: 0.08, dodge: 0.8, lead: 0.85, special: 1 },
};


/** Who each bot is currently going after, per game (so bots can spread out). */
const claims = new WeakMap<Game, Map<number, number>>();
function claimsOf(g: Game) { let m = claims.get(g); if (!m) { m = new Map(); claims.set(g, m); } return m; }

export class BotBrain {
  id: number;
  diff: Difficulty;
  focusId = 0; // id of a robot to prefer (e.g. the human in AI mode)
  target = 0;
  thinkTimer = 0;
  strafe = 1;
  strafeTimer = 0;
  wantCharge = 0;
  holding = false;
  dodgeX = 0;
  dodgeZ = 0;
  dodgeTimer = 0;
  aimJitter = 0;
  // navigation
  path: { x: number; z: number }[] = [];
  pathGoal = { x: 0, z: 0 };
  pathTimer = 0;
  retreatUntil = 0;
  out: Input = { mx: 0, mz: 0, aim: 0, pitch: 0.2, fire: false, dash: false, special: false };

  constructor(id: number, diff: Difficulty) {
    this.id = id;
    this.diff = diff;
  }

  canSee(g: Game, a: Robot, b: Robot) {
    if (g.hidden(b) && Math.hypot(a.x - b.x, a.z - b.z) > 4) return false;
    for (const w of g.walls) if (w.h >= 2 && segHitsRect(a.x, a.z, b.x, b.z, w)) return false;
    return true;
  }

  pickTarget(g: Game, me: Robot): Robot | undefined {
    let best: Robot | undefined, bestScore = Infinity;
    const cl = claimsOf(g);
    const hunters = new Map<number, number>();
    for (const [bid, tid] of cl) if (bid !== me.id && g.robots.get(bid)?.alive) hunters.set(tid, (hunters.get(tid) ?? 0) + 1);
    for (const o of g.robots.values()) {
      if (!o.alive || !g.isEnemy(me, o)) continue;
      const d = Math.hypot(o.x - me.x, o.z - me.z);
      let score = d;
      if (!this.canSee(g, me, o)) score += 25;
      score -= (1 - o.hp / o.maxHp) * 8; // finish weak robots
      const revenge = o.id === me.lastHitBy;
      if (revenge) score -= 8;
      if (o.id === this.focusId) score -= 6;
      if (o.id === this.target) score -= 4; // stickiness
      // spread out: each bot already on this target makes it much less attractive (max ~2 per target)
      const h = hunters.get(o.id) ?? 0;
      score += h * 10 + (h >= 2 ? 40 : 0);
      // humans are not the default target: bots fight each other unless you are close or hit them
      if (!o.isBot && !revenge && o.id !== this.focusId) score += 5;
      if (g.time < o.spawnProtectUntil) score += 30;
      if (score < bestScore) { bestScore = score; best = o; }
    }
    return best;
  }

  steer(g: Game, me: Robot, dx: number, dz: number): [number, number] {
    const len = Math.hypot(dx, dz);
    if (len < 0.01) return [0, 0];
    dx /= len; dz /= len;
    const rad = ROBOTS[me.type].radius;
    const base = Math.atan2(dz, dx);
    for (const off of [0, 0.5, -0.5, 1, -1, 1.6, -1.6, 2.4, -2.4]) {
      const a = base + off * this.strafe;
      const px = me.x + Math.cos(a) * 1.8, pz = me.z + Math.sin(a) * 1.8;
      if (!g.blocked(px, pz, rad) && !g.inZone(px, pz, 'lava')) return [Math.cos(a), Math.sin(a)];
    }
    return [dx, dz];
  }

  think(g: Game, me: Robot, dt: number): Input {
    const p = DIFF[this.diff];
    const out = this.out;
    out.dash = false; out.jump = false; out.slide = false;
    out.special = false;
    if (!me.alive) { out.fire = false; this.holding = false; return out; }

    this.thinkTimer -= dt;
    this.strafeTimer -= dt;
    this.dodgeTimer -= dt;
    if (this.strafeTimer <= 0) { this.strafe = Math.random() < 0.5 ? 1 : -1; this.strafeTimer = 0.8 + Math.random() * 1.6; }
    if (this.thinkTimer <= 0) {
      this.thinkTimer = p.react;
      const t = this.pickTarget(g, me);
      this.target = t ? t.id : 0;
      claimsOf(g).set(me.id, this.target);
      this.aimJitter = (Math.random() * 2 - 1) * p.aimErr;
    }
    const tgt = this.target ? g.robots.get(this.target) : undefined;

    // Dodge incoming orbs
    if (this.dodgeTimer <= 0) {
      for (const o of g.orbs) {
        if (o.team === me.team) continue;
        const rx = me.x - o.x, rz = me.z - o.z;
        const sp2 = o.vx * o.vx + o.vz * o.vz;
        const tc = (rx * o.vx + rz * o.vz) / sp2;
        if (tc < 0 || tc > 0.6) continue;
        const cx = o.x + o.vx * tc - me.x, cz = o.z + o.vz * tc - me.z;
        if (Math.hypot(cx, cz) < 1.6 && Math.random() < p.dodge) {
          const sp = Math.sqrt(sp2);
          let px = -o.vz / sp, pz = o.vx / sp;
          if (px * cx + pz * cz > 0) { px = -px; pz = -pz; }
          this.dodgeX = px; this.dodgeZ = pz; this.dodgeTimer = 0.35;
          if (tc < 0.3) {
            const roll = Math.random();
            if (o.y > 1.1 && me.slideCd <= 0 && roll < p.dodge * 0.35) out.slide = true; // duck under
            else if (o.y < 0.9 && roll < p.dodge * 0.35) out.jump = true; // hop over a low throw
            else if (me.dashCd <= 0 && roll < p.dodge * 0.6) out.dash = true;
          }
          break;
        }
      }
    }

    // Movement goal
    let gx = 0, gz = 0;
    const lowHp = me.hp < me.maxHp * 0.4;
    const pickup = g.pickups
      .filter((pk) => pk.active && (pk.kind !== 'repair' || lowHp))
      .sort((a, b) => Math.hypot(a.x - me.x, a.z - me.z) - Math.hypot(b.x - me.x, b.z - me.z))[0];
    const pkDist = pickup ? Math.hypot(pickup.x - me.x, pickup.z - me.z) : 99;

    if (this.dodgeTimer > 0) {
      gx = this.dodgeX; gz = this.dodgeZ;
    } else if (pickup && (pkDist < 7 || (lowHp && pickup.kind === 'repair' && pkDist < 25))) {
      gx = pickup.x - me.x; gz = pickup.z - me.z;
    } else if (tgt) {
      const dx = tgt.x - me.x, dz = tgt.z - me.z, d = Math.hypot(dx, dz);
      const pref = lowHp ? 18 : 12;
      const nx = dx / d, nz = dz / d;
      const radial = d > pref + 3 ? 1 : d < pref - 3 ? -1 : 0;
      gx = nx * radial + -nz * this.strafe * 0.9;
      gz = nz * radial + nx * this.strafe * 0.9;
      if (!this.canSee(g, me, tgt)) { gx = nx; gz = nz; }
    } else {
      gx = -me.x; gz = -me.z;
    }
    // Tactical navigation: A* around cover when the direct line is blocked, retreat to cover when hurt
    let navGoal: { x: number; z: number } | null = null;
    if (this.dodgeTimer <= 0) {
      if (tgt && lowHp && this.canSee(g, me, tgt) && Math.hypot(tgt.x - me.x, tgt.z - me.z) < 14 && g.time > this.retreatUntil - 4) {
        const c = findCover(g, me.x, me.z, tgt.x, tgt.z, (ax, az, bx, bz) => !g.walls.some((w) => w.h >= 2 && segHitsRect(ax, az, bx, bz, w)));
        if (c) { navGoal = c; this.retreatUntil = g.time + 3; }
      } else if (g.time < this.retreatUntil && this.path.length) {
        navGoal = this.pathGoal;
      } else if (pickup && lowHp && pickup.kind === 'repair' && pkDist >= 7) {
        navGoal = pickup;
      } else if (tgt && !this.canSee(g, me, tgt)) {
        navGoal = tgt;
      }
    }
    if (navGoal) {
      this.pathTimer -= dt;
      const moved = Math.hypot(navGoal.x - this.pathGoal.x, navGoal.z - this.pathGoal.z) > 2.5;
      if (this.pathTimer <= 0 || moved || !this.path.length) {
        this.path = findPath(g, me.x, me.z, navGoal.x, navGoal.z) ?? [];
        this.pathGoal = { x: navGoal.x, z: navGoal.z };
        this.pathTimer = 0.5 + Math.random() * 0.3;
      }
      while (this.path.length > 1 && Math.hypot(this.path[0].x - me.x, this.path[0].z - me.z) < 1.0) this.path.shift();
      if (this.path.length) { gx = this.path[0].x - me.x; gz = this.path[0].z - me.z; }
    } else this.path = [];
    const [mx, mz] = this.steer(g, me, gx, gz);
    out.mx = mx; out.mz = mz;

    // Aim + throw
    if (tgt && tgt.alive) {
      const d = Math.hypot(tgt.x - me.x, tgt.z - me.z);
      const visible = this.canSee(g, me, tgt);
      // Choose charge by distance: quick throws close, charged throws far
      const need = Math.max(0, Math.min(1, (d - 12) / 16));
      if (!this.holding && visible && me.ammo >= 1 && d < 34) {
        this.holding = true;
        this.wantCharge = Math.min(1, need + Math.random() * 0.15);
      }
      const c = me.freeCharges > 0 ? 1 : me.charge;
      const pitch0 = pitchFor(d, c);
      const tf = d / throwRange(c, pitch0).vh;
      const lx = tgt.x + tgt.vx * tf * p.lead, lz = tgt.z + tgt.vz * tf * p.lead;
      const ld = Math.hypot(lx - me.x, lz - me.z);
      // harder to hit fast movers and far targets, like a person would find it
      const tsp = Math.hypot(tgt.vx, tgt.vz);
      const err = this.aimJitter * (1 + tsp / 7 + d / 30) * (tgt.isBot ? 1 : 1.25);
      out.pitch = pitchFor(ld, c) + err * 0.6;
      out.aim = Math.atan2(lz - me.z, lx - me.x) + err;
      if (this.holding) {
        out.fire = true;
        if (me.charging && (me.charge >= this.wantCharge || me.freeCharges > 0)) {
          out.fire = false; // release
          this.holding = false;
        }
        if (!visible) { out.fire = false; this.holding = false; }
      } else out.fire = false;

      // Specials
      if (me.specialCd <= 0 && Math.random() < p.special * dt * 3) {
        
        switch (me.type) {
          case 'bolt': out.special = visible && d < 20; break;
          case 'tanko': out.special = visible && d < 22 && me.hp < me.maxHp * 0.7; break;
          case 'zipp': out.special = lowHp || (d > 16 && visible); break;
          case 'mossbot': out.special = me.hp < me.maxHp * 0.6; break;
          case 'pincer': out.special = d < 5.5; break;
          case 'glimmer': out.special = visible && d < 24; break;
        }
      }
    } else {
      out.fire = false; this.holding = false;
      if (Math.hypot(out.mx, out.mz) > 0.1) out.aim = Math.atan2(out.mz, out.mx);
    }
    return out;
  }
}
