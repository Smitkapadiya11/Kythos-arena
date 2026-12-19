export type ModeId = 'tdm' | 'ffa' | 'ai';
export type RobotId = 'bolt' | 'tanko' | 'zipp' | 'mossbot' | 'pincer' | 'glimmer';
export type MapId = 'rustyard' | 'frostbyte' | 'neon' | 'ruins' | 'magma';
export type PickupKind = 'repair' | 'overcharge' | 'shield';
export type Difficulty = 'easy' | 'normal' | 'hard';

export interface Input {
  mx: number; // -1..1
  mz: number; // -1..1
  aim: number; // radians, 0 = +x, angle in x/z plane
  pitch: number; // throw launch angle, radians (-0.3..0.9)
  fire: boolean; // held = charging, release = throw
  dash: boolean; // edge-triggered by sim (only acts on rising edge)
  special: boolean;
  jump?: boolean; // rising edge
  slide?: boolean; // rising edge
  tgt?: number; // robot id the player's aim is locked on (0 = none): enables gentle projectile homing
}

export const emptyInput = (): Input => ({ mx: 0, mz: 0, aim: 0, pitch: 0.2, fire: false, dash: false, special: false, jump: false, slide: false });

export interface Robot {
  id: number;
  name: string;
  type: RobotId;
  team: number; // 0/1 in TDM, unique id in FFA
  isBot: boolean;
  x: number;
  z: number;
  y: number; // feet height (jumping / standing on low walls)
  vy: number;
  vx: number;
  vz: number;
  aim: number;
  pitch: number;
  slideTime: number;
  slideCd: number;
  prevJump: boolean;
  prevSlide: boolean;
  hp: number;
  maxHp: number;
  alive: boolean;
  respawnAt: number;
  ammo: number;
  ammoTimer: number;
  charge: number; // 0..1
  charging: boolean;
  dashCd: number;
  dashTime: number;
  specialCd: number;
  shield: number;
  overchargeUntil: number;
  regenUntil: number;
  freeCharges: number;
  revealUntil: number; // visible even in bush
  kills: number;
  deaths: number;
  streak: number;
  lastHitBy: number;
  spawnProtectUntil: number;
  prevFire: boolean;
  prevDash: boolean;
  prevSpecial: boolean;
}

export interface Orb {
  id: number;
  owner: number;
  team: number;
  x: number;
  y: number;
  z: number;
  vx: number;
  vy: number;
  vz: number;
  dmg: number;
  big: boolean;
  home?: number; // homing target (aim-assist magnetism)
}

export interface Pickup {
  id: number;
  kind: PickupKind;
  x: number;
  z: number;
  active: boolean;
  respawnAt: number;
}

export interface Wall {
  x: number; // center
  z: number;
  w: number; // size along x
  d: number; // size along z
  h: number; // height; >= 2 blocks orbs fully
  kind: string; // visual hint
  expires?: number;
}

export interface Zone {
  kind: 'ice' | 'conveyor' | 'lava' | 'bush';
  x: number;
  z: number;
  w: number;
  d: number;
  px?: number; // conveyor push
  pz?: number;
}

export interface FeedItem {
  t: number;
  killer: string;
  victim: string;
  kTeam: number;
  vTeam: number;
  note?: string;
}

export interface GameEvent {
  kind: 'throw' | 'hit' | 'kill' | 'pickup' | 'dash' | 'special' | 'splash' | 'erupt' | 'jump' | 'slide';
  x: number;
  z: number;
  y?: number;
  a?: number; // actor id
  b?: number; // target id
  s?: string;
}
