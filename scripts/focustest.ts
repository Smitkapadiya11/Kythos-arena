// How many bots aim at the (idle, non-bot) player vs other bots?
import { BotBrain } from '../src/shared/bots';
import { Game, MODE_INFO, TICK } from '../src/shared/sim';
import { ROBOT_IDS } from '../src/shared/robots';
import type { Input, ModeId } from '../src/shared/types';
for (const mode of ['ffa', 'tdm', 'ai'] as ModeId[]) {
  const g = new Game(mode, 'rustyard');
  const me = g.addRobot('you', 'bolt', false, mode === 'tdm' ? 0 : undefined);
  const brains = new Map<number, BotBrain>();
  for (let i = 1; i < MODE_INFO[mode].size; i++) { const r = g.addRobot('b' + i, ROBOT_IDS[i % 6], true); const b = new BotBrain(r.id, mode === 'ai' ? 'hard' : 'normal'); if (mode === 'ai' && i % 5 === 0) b.focusId = me.id; brains.set(r.id, b); }
  let onMe = 0, samples = 0, dmg = 0, hp = me.hp, deaths = 0;
  for (let s = 0; s < 120 / TICK; s++) {
    const m = new Map<number, Input>(); m.set(me.id, { mx: Math.sin(s * 0.05), mz: Math.cos(s * 0.03), aim: 0, pitch: 0.2, fire: false, dash: false, special: false });
    for (const [id, b] of brains) m.set(id, b.think(g, g.robots.get(id)!, TICK));
    g.step(TICK, m);
    if (s % 30 === 0) { for (const b of brains.values()) if (g.robots.get(b.id)!.alive && g.isEnemy(g.robots.get(b.id)!, me)) { samples++; if (b.target === me.id) onMe++; } }
  }
  const enemies = [...g.robots.values()].filter(r => g.isEnemy(r, me)).length;
  console.log(mode, `bots targeting player ${(100 * onMe / samples).toFixed(0)}% (fair share ${(100 / enemies).toFixed(0)}%+)`, `player deaths in 2 min: ${me.deaths}`, 'top bot kills', Math.max(...[...g.robots.values()].filter(r=>r.isBot).map(r=>r.kills)));
}
