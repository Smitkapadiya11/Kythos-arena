// How often does a throw aimed straight at a target (crosshair on its chest) hit?
import { Game, TICK, pitchFor, throwRange } from '../src/shared/sim';
import { ROBOTS } from '../src/shared/robots';
import type { Input } from '../src/shared/types';
for (const moving of [false, true]) for (const d of [6, 10, 15, 20, 25]) for (const hold of [0.1, 0.6]) {
  let hits = 0; const N = 40;
  for (let k = 0; k < N; k++) {
    const g = new Game('ffa', 'neon'); g.walls.length = 0; g.zones.length = 0; g.pickups.length = 0;
    const a = g.addRobot('a', 'bolt', false), b = g.addRobot('b', 'tanko', false);
    a.x = -d / 2; a.z = 0; b.x = d / 2; b.z = 0; a.spawnProtectUntil = b.spawnProtectUntil = 0;
    const hp0 = b.hp; let t = 0; let dir = Math.random() < 0.5 ? 1 : -1; let fired = false;
    while (t < 4) {
      const c = Math.min(1, a.charging ? a.charge : 0);
      const dd = Math.hypot(b.x - a.x, b.z - a.z);
      let px = b.x, pz = b.z, pp = 0;
      for (let i = 0; i < 3; i++) { const q = Math.max(0.5, Math.hypot(px - a.x, pz - a.z) - ROBOTS.bolt.radius - 0.3); pp = pitchFor(q, c); const ft = throwRange(c, pp).time * 0.9; px = b.x + b.vx * ft; pz = b.z + b.vz * ft; }
      void dd;
      const ia: Input = { mx: 0, mz: 0, aim: Math.atan2(pz - a.z, px - a.x), pitch: pp, fire: !fired && t < hold, dash: false, special: false };
      if (t >= hold) fired = true;
      if (moving && Math.random() < 0.02) dir = -dir;
      const ib: Input = { mx: 0, mz: moving ? dir : 0, aim: Math.PI, pitch: 0.2, fire: false, dash: false, special: false };
      g.step(TICK, new Map([[a.id, ia], [b.id, ib]])); t += TICK;
    }
    if (b.hp < hp0 || !b.alive) hits++;
  }
  console.log(moving ? 'strafing' : 'still   ', `d=${d}`.padEnd(5), `hold=${hold}`, `hit ${Math.round(100 * hits / N)}%`);
}
