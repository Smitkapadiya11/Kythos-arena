import { HALF } from './maps';
import type { Game } from './sim';

/**
 * Navigation grid for bots: 1 m cells over the arena, built once per map.
 * - A* with an octile heuristic and corner-cutting prevention
 * - extra cost near lava and in the open, so bots prefer routes along cover
 * - path smoothing by line-of-sight "string pulling"
 * - a cover map (cells next to tall walls) for tactical retreats
 */
const CELL = 1;
const N = Math.round((HALF * 2) / CELL);

export interface NavGrid { walk: Uint8Array; cost: Float32Array; cover: Uint8Array; mapId: string }
const cache = new Map<string, NavGrid>();

const idx = (cx: number, cz: number) => cz * N + cx;
export const toCell = (v: number) => Math.max(0, Math.min(N - 1, Math.floor((v + HALF) / CELL)));
const toWorld = (c: number) => -HALF + (c + 0.5) * CELL;

export function navFor(g: Game): NavGrid {
  const key = g.map.id;
  let nav = cache.get(key);
  if (nav) return nav;
  const walk = new Uint8Array(N * N), cost = new Float32Array(N * N), cover = new Uint8Array(N * N);
  for (let cz = 0; cz < N; cz++) for (let cx = 0; cx < N; cx++) {
    const x = toWorld(cx), z = toWorld(cz);
    const i = idx(cx, cz);
    walk[i] = g.blocked(x, z, 0.55) ? 0 : 1;
    cost[i] = 1;
    if (g.inZone(x, z, 'lava')) cost[i] += 25;
  }
  // cover: walkable cells within 1.5 m of a tall blocker
  for (let cz = 0; cz < N; cz++) for (let cx = 0; cx < N; cx++) {
    const i = idx(cx, cz);
    if (!walk[i]) continue;
    let near = 0;
    for (let dz = -1; dz <= 1; dz++) for (let dx = -1; dx <= 1; dx++) {
      const nx = cx + dx, nz = cz + dz;
      if (nx < 0 || nz < 0 || nx >= N || nz >= N) continue;
      if (!walk[idx(nx, nz)] && g.blocked(toWorld(nx), toWorld(nz), 0.2, 0.9)) near++;
    }
    if (near) { cover[i] = 1; } else cost[i] += 0.35; // open ground costs a bit more
  }
  nav = { walk, cost, cover, mapId: key };
  cache.set(key, nav);
  return nav;
}

/** Binary heap keyed by f-score. */
class Heap {
  a: number[] = []; f: Float32Array;
  constructor(f: Float32Array) { this.f = f; }
  push(i: number) {
    const a = this.a; a.push(i);
    let k = a.length - 1;
    while (k > 0) { const p = (k - 1) >> 1; if (this.f[a[p]] <= this.f[i]) break; a[k] = a[p]; k = p; }
    a[k] = i;
  }
  pop() {
    const a = this.a, f = this.f, top = a[0], last = a.pop()!;
    const n = a.length;
    if (n) {
      const fl = f[last];
      let k = 0;
      for (;;) {
        const l = 2 * k + 1;
        if (l >= n) break;
        const r = l + 1;
        const c = r < n && f[a[r]] < f[a[l]] ? r : l;
        if (f[a[c]] >= fl) break;
        a[k] = a[c]; k = c;
      }
      a[k] = last;
    }
    return top;
  }
  get size() { return this.a.length; }
}

const G = new Float32Array(N * N), F = new Float32Array(N * N), FROM = new Int32Array(N * N), SEEN = new Uint32Array(N * N), CLOSED = new Uint32Array(N * N);
let stamp = 1;
const SQ2 = Math.SQRT2;

function nearestWalkable(nav: NavGrid, cx: number, cz: number) {
  if (nav.walk[idx(cx, cz)]) return idx(cx, cz);
  for (let r = 1; r < 6; r++)
    for (let dz = -r; dz <= r; dz++) for (let dx = -r; dx <= r; dx++) {
      const nx = cx + dx, nz = cz + dz;
      if (nx >= 0 && nz >= 0 && nx < N && nz < N && nav.walk[idx(nx, nz)]) return idx(nx, nz);
    }
  return -1;
}

/** Grid line of sight (supercover walk), for path smoothing. */
export function gridLos(nav: NavGrid, x0: number, z0: number, x1: number, z1: number) {
  const d = Math.hypot(x1 - x0, z1 - z0), steps = Math.ceil(d / (CELL * 0.4));
  for (let s = 1; s < steps; s++) {
    const t = s / steps, x = x0 + (x1 - x0) * t, z = z0 + (z1 - z0) * t;
    if (!nav.walk[idx(toCell(x), toCell(z))]) return false;
  }
  return true;
}

/** A* from (x0,z0) to (x1,z1). Returns smoothed world waypoints (excluding the start), or null. */
export function findPath(g: Game, x0: number, z0: number, x1: number, z1: number, maxNodes = 2500): { x: number; z: number }[] | null {
  const nav = navFor(g);
  const s = nearestWalkable(nav, toCell(x0), toCell(z0)), e = nearestWalkable(nav, toCell(x1), toCell(z1));
  if (s < 0 || e < 0) return null;
  stamp++;
  const ex = e % N, ez = (e / N) | 0;
  const h = (i: number) => { const dx = Math.abs(i % N - ex), dz = Math.abs(((i / N) | 0) - ez); return (dx + dz) + (SQ2 - 2) * Math.min(dx, dz); };
  const open = new Heap(F);
  G[s] = 0; F[s] = h(s); FROM[s] = -1; SEEN[s] = stamp; open.push(s);
  let expanded = 0, found = false;
  while (open.size && expanded < maxNodes) {
    const c = open.pop();
    if (CLOSED[c] === stamp) continue;
    CLOSED[c] = stamp; expanded++;
    if (c === e) { found = true; break; }
    const cx = c % N, cz = (c / N) | 0;
    for (let dz = -1; dz <= 1; dz++) for (let dx = -1; dx <= 1; dx++) {
      if (!dx && !dz) continue;
      const nx = cx + dx, nz = cz + dz;
      if (nx < 0 || nz < 0 || nx >= N || nz >= N) continue;
      const n = idx(nx, nz);
      if (!nav.walk[n] || CLOSED[n] === stamp) continue;
      if (dx && dz && (!nav.walk[idx(cx + dx, cz)] || !nav.walk[idx(cx, cz + dz)])) continue; // no corner cutting
      const ng = G[c] + (dx && dz ? SQ2 : 1) * nav.cost[n];
      if (SEEN[n] !== stamp || ng < G[n]) {
        SEEN[n] = stamp; G[n] = ng; F[n] = ng + h(n); FROM[n] = c; open.push(n);
      }
    }
  }
  if (!found) return null;
  const cells: number[] = [];
  for (let c = e; c !== -1; c = FROM[c]) cells.push(c);
  cells.reverse();
  // string pulling
  const pts = cells.map((c) => ({ x: toWorld(c % N), z: toWorld((c / N) | 0) }));
  pts[pts.length - 1] = { x: x1, z: z1 };
  const out: { x: number; z: number }[] = [];
  let ax = x0, az = z0, i = 0;
  while (i < pts.length - 1) {
    let j = pts.length - 1;
    while (j > i + 1 && !gridLos(nav, ax, az, pts[j].x, pts[j].z)) j--;
    out.push(pts[j]); ax = pts[j].x; az = pts[j].z; i = j;
  }
  if (!out.length) out.push(pts[pts.length - 1]);
  return out;
}

/** A nearby cover cell that the threat cannot see, for retreating. */
export function findCover(g: Game, x: number, z: number, tx: number, tz: number, see: (ax: number, az: number, bx: number, bz: number) => boolean) {
  const nav = navFor(g);
  const cx = toCell(x), cz = toCell(z);
  let best: { x: number; z: number } | null = null, bd = 1e9;
  for (let r = 2; r <= 10; r += 2)
    for (let dz = -r; dz <= r; dz++) for (let dx = -r; dx <= r; dx++) {
      if (Math.max(Math.abs(dx), Math.abs(dz)) !== r) continue;
      const nx = cx + dx, nz = cz + dz;
      if (nx < 0 || nz < 0 || nx >= N || nz >= N) continue;
      const i = idx(nx, nz);
      if (!nav.cover[i] || !nav.walk[i]) continue;
      const wx = toWorld(nx), wz = toWorld(nz);
      if (see(tx, tz, wx, wz)) continue;
      const d = Math.hypot(wx - x, wz - z) - Math.hypot(wx - tx, wz - tz) * 0.3;
      if (d < bd) { bd = d; best = { x: wx, z: wz }; }
    }
  return best;
}
