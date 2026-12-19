import { Game } from './sim';
import type { GameEvent, Input, MapId, ModeId, RobotId } from './types';

// ---- Client -> server ----
export type ClientMsg =
  | { t: 'join'; name: string; robot: RobotId; mode: ModeId }
  | { t: 'in'; i: [number, number, number, number, number, number?] } // mx, mz, aim, buttons bitmask, pitch, aim-lock target
  | { t: 'ping'; c: number };

// ---- Server -> client ----
export type RosterEntry = [number, string, RobotId, number, number]; // id, name, type, team, isBot
export type ServerMsg =
  | { t: 'welcome'; you: number; mode: ModeId; map: MapId; roster: RosterEntry[]; duration: number }
  | { t: 'roster'; roster: RosterEntry[] }
  | { t: 's'; d: SnapData }
  | { t: 'pong'; c: number }
  | { t: 'wait'; players: number; need: number; secs: number };

export interface SnapData {
  tm: number;
  ts: [number, number];
  ov: number;
  wn: string;
  r: number[][];
  o: number[][];
  p: number[];
  w: number[][];
  f: [number, string, string, number, number, string][];
  e: GameEvent[];
}

const r2 = (v: number) => Math.round(v * 100) / 100;

export function packInput(i: Input): [number, number, number, number, number, number] {
  const b = (i.fire ? 1 : 0) | (i.dash ? 2 : 0) | (i.special ? 4 : 0) | (i.jump ? 8 : 0) | (i.slide ? 16 : 0);
  return [r2(i.mx), r2(i.mz), r2(i.aim), b, r2(i.pitch), i.tgt ?? 0];
}
export function unpackInput(a: [number, number, number, number, number, number?]): Input {
  const n = (v: unknown, lo: number, hi: number) => (typeof v === 'number' && isFinite(v) ? Math.max(lo, Math.min(hi, v)) : 0);
  const b = n(a[3], 0, 31);
  return { mx: n(a[0], -1, 1), mz: n(a[1], -1, 1), aim: n(a[2], -10, 10), pitch: a[4] === undefined ? 0.2 : n(a[4], -0.3, 0.9), fire: !!(b & 1), dash: !!(b & 2), special: !!(b & 4), jump: !!(b & 8), slide: !!(b & 16), tgt: Math.floor(n(a[5], 0, 1e6)) };
}

export function roster(g: Game): RosterEntry[] {
  return [...g.robots.values()].map((r) => [r.id, r.name, r.type, r.team, r.isBot ? 1 : 0]);
}

export function snapshot(g: Game, events: GameEvent[]): SnapData {
  const r: number[][] = [];
  for (const x of g.robots.values()) {
    const flags = (x.alive ? 1 : 0) | (x.charging ? 2 : 0) | (g.time < x.overchargeUntil ? 4 : 0) | (g.time < x.regenUntil ? 8 : 0) | (g.hidden(x) ? 16 : 0) | (x.slideTime > 0 ? 32 : 0);
    r.push([x.id, r2(x.x), r2(x.z), r2(x.aim), Math.ceil(x.hp), flags, r2(x.charge), Math.ceil(x.shield), x.ammo, x.kills, x.deaths,
      r2(x.specialCd), r2(x.dashCd), r2(x.vx), r2(x.vz), r2(Math.max(0, x.respawnAt - g.time)), x.freeCharges, x.maxHp, r2(x.pitch), r2(x.y)]);
  }
  return {
    tm: r2(g.time),
    ts: [g.teamScore[0], g.teamScore[1]],
    ov: g.over ? 1 : 0,
    wn: g.winner,
    r,
    o: g.orbs.map((o) => [o.id, r2(o.x), r2(o.y), r2(o.z), o.big ? 1 : 0, o.team]),
    p: g.pickups.map((p) => (p.active ? 1 : 0)),
    w: g.walls.filter((w) => w.expires !== undefined).map((w) => [r2(w.x), r2(w.z), w.w, w.d, r2(w.expires! - g.time)]),
    f: g.feed.map((f) => [r2(g.time - f.t), f.killer, f.victim, f.kTeam, f.vTeam, f.note ?? '']),
    e: events,
  };
}

/** Apply a server snapshot onto a client-side mirror Game (no simulation runs on it). */
export function applySnapshot(g: Game, s: SnapData) {
  g.time = s.tm;
  g.teamScore = [s.ts[0], s.ts[1]];
  g.over = !!s.ov;
  g.winner = s.wn;
  for (const a of s.r) {
    const x = g.robots.get(a[0]);
    if (!x) continue;
    x.x = a[1]; x.z = a[2]; x.aim = a[3]; x.hp = a[4];
    const fl = a[5];
    x.alive = !!(fl & 1); x.charging = !!(fl & 2);
    x.overchargeUntil = fl & 4 ? g.time + 1 : 0;
    x.regenUntil = fl & 8 ? g.time + 1 : 0;
    x.revealUntil = fl & 16 ? -1 : g.time + 1;
    x.charge = a[6]; x.shield = a[7]; x.ammo = a[8]; x.kills = a[9]; x.deaths = a[10];
    x.specialCd = a[11]; x.dashCd = a[12]; x.vx = a[13]; x.vz = a[14]; x.respawnAt = g.time + a[15]; x.freeCharges = a[16];
    x.maxHp = a[17];
    if (a[18] !== undefined) x.pitch = a[18];
    x.y = a[19] ?? 0;
    x.slideTime = fl & 32 ? 0.1 : 0;
  }
  g.orbs = s.o.map((o) => ({ id: o[0], x: o[1], y: o[2], z: o[3], big: !!o[4], team: o[5], owner: 0, vx: 0, vy: 0, vz: 0, dmg: 0 }));
  s.p.forEach((v, i) => { if (g.pickups[i]) g.pickups[i].active = !!v; });
  g.walls = g.map.walls.map((w) => ({ ...w })).concat(s.w.map((w) => ({ x: w[0], z: w[1], w: w[2], d: w[3], h: 2.2, kind: 'temp', expires: g.time + w[4] })));
  g.feed = s.f.map((f) => ({ t: g.time - f[0], killer: f[1], victim: f[2], kTeam: f[3], vTeam: f[4], note: f[5] || undefined }));
  g.events = s.e;
}

export function applyRoster(g: Game, list: RosterEntry[]) {
  const ids = new Set(list.map((e) => e[0]));
  for (const id of [...g.robots.keys()]) if (!ids.has(id)) g.robots.delete(id);
  for (const [id, name, type, team, isBot] of list) {
    let r = g.robots.get(id);
    if (!r) {
      r = g.addRobot(name, type, !!isBot, team);
      g.robots.delete(r.id);
      r.id = id;
      g.robots.set(id, r);
    }
    r.name = name; r.type = type; r.team = team; r.isBot = !!isBot;
  }
}
