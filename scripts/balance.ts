import { BotBrain } from '../src/shared/bots';
import { MAP_IDS } from '../src/shared/maps';
import { ROBOT_IDS } from '../src/shared/robots';
import { Game, TICK } from '../src/shared/sim';
import type { Input } from '../src/shared/types';
const wins=[0,0]; const typeK:Record<string,[number,number]>={};
for (let n=0;n<20;n++){ const g=new Game('tdm', MAP_IDS[n%5]); const brains=new Map<number,BotBrain>();
  for(let i=0;i<10;i++){const t=ROBOT_IDS[Math.floor(Math.random()*6)]; const r=g.addRobot('b'+i,t,true); brains.set(r.id,new BotBrain(r.id,'normal'));}
  while(!g.over){const m=new Map<number,Input>(); for(const [id,b] of brains) m.set(id,b.think(g,g.robots.get(id)!,TICK)); g.step(TICK,m);}
  if(g.teamScore[0]!==g.teamScore[1]) wins[g.teamScore[0]>g.teamScore[1]?0:1]++;
  for(const r of g.robots.values()){ typeK[r.type]??=[0,0]; typeK[r.type][0]+=r.kills; typeK[r.type][1]+=r.deaths; }
}
console.log('team wins',wins); for(const [k,v] of Object.entries(typeK)) console.log(k, 'K/D', (v[0]/v[1]).toFixed(2), v);
