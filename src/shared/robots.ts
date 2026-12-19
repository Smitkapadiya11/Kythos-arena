import type { RobotId } from './types';

export interface RobotDef {
  id: RobotId;
  name: string;
  blurb: string;
  hp: number;
  speed: number; // m/s
  radius: number;
  special: string;
  color: number; // body color
}

export const ROBOTS: Record<RobotId, RobotDef> = {
  bolt: { id: 'bolt', name: 'Bolt', blurb: 'Street runner, quick hands, balanced', hp: 100, speed: 7, radius: 0.7, special: 'Triple Shot', color: 0xff8a2a },
  tanko: { id: 'tanko', name: 'Tanko', blurb: 'Big dockworker, slow but very tough', hp: 140, speed: 5.6, radius: 0.9, special: 'Scrap Wall', color: 0x8a9aa8 },
  zipp: { id: 'zipp', name: 'Zipp', blurb: 'Sprinter, fastest on the field, fragile', hp: 75, speed: 8.6, radius: 0.55, special: 'Blink', color: 0xffe04a },
  mossbot: { id: 'mossbot', name: 'Mossbot', blurb: 'Steady brawler who heals himself', hp: 110, speed: 6.2, radius: 0.8, special: 'Regrow', color: 0x6aa84f },
  pincer: { id: 'pincer', name: 'Pincer', blurb: 'Close-range powerhouse with a shockwave', hp: 100, speed: 6.8, radius: 0.75, special: 'Shockwave', color: 0xe0503a },
  glimmer: { id: 'glimmer', name: 'Glimmer', blurb: 'Sharpshooter who supercharges throws', hp: 85, speed: 7.6, radius: 0.6, special: 'Overcharge', color: 0xb98cff },
};

export const ROBOT_IDS = Object.keys(ROBOTS) as RobotId[];

export const BOT_NAMES = [
  'Rivet', 'Sprocket', 'Gizmo', 'Cog', 'Widget', 'Ratchet', 'Piston', 'Diode', 'Ohm', 'Servo',
  'Tinker', 'Gasket', 'Flux', 'Spark', 'Torque', 'Nibbler', 'Clank', 'Fuse', 'Axle', 'Byte',
  'Pixel', 'Boltz', 'Crank', 'Socket', 'Dynamo', 'Circuit', 'Volt', 'Rusty', 'Chrome', 'Gear',
];
