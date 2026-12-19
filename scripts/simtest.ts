import { BotBrain } from '../src/shared/bots';
import { MAP_IDS } from '../src/shared/maps';
import { ROBOT_IDS } from '../src/shared/robots';
import { Game, MODE_INFO, TICK } from '../src/shared/sim';
import type { Input, ModeId } from '../src/shared/types';
for (const mode of ['tdm','ffa','ai'] as ModeId[]) for (const map of MAP_IDS) {
  const g = new Game(mode, map);
  const brains = new Map<number, BotBrain>();
  for (let i=0;i<MODE_INFO[mode].size;i++){ const r=g.addRobot('b'+i, ROBOT_IDS[i%6], true); brains.set(r.id,new BotBrain(r.id, mode==='ai'?'hard':'normal')); }
  let steps=0, throws=0, specials=0; const t0=Date.now();
  while(!g.over && steps< 300/TICK){ const m=new Map<number,Input>(); for(const [id,b] of brains) m.set(id,b.think(g,g.robots.get(id)!,TICK)); g.step(TICK,m); steps++; for(const e of g.events){ if(e.kind==='throw')throws++; if(e.kind==='special')specials++; } }
  const bad=[...g.robots.values()].some(r=>!isFinite(r.x)||!isFinite(r.z));
  const top=g.standings()[0];
  console.log(mode.padEnd(4), map.padEnd(10), `t=${g.time.toFixed(0)}s`, `score=${g.teamScore}`, `top=${top.kills}`, `kills=${[...g.robots.values()].reduce((a,r)=>a+r.kills,0)}`, `throws=${throws}`, `specials=${specials}`, bad?'NaN!':'', `${Date.now()-t0}ms`, g.winner);
}
