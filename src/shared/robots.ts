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
  bolt: { id: 'bolt', name: 'Bolt', blurb: 'Pearl-white scout android, quick hands', hp: 100, speed: 7, radius: 0.7, special: 'Triple Shot', color: 0xff8a2a },
  tanko: { id: 'tanko', name: 'Tanko', blurb: 'Heavy gunmetal android with a visor', hp: 140, speed: 5.6, radius: 0.9, special: 'Scrap Wall', color: 0x8a9aa8 },
  zipp: { id: 'zipp', name: 'Zipp', blurb: 'Racer android with a back jet, very fast', hp: 75, speed: 8.6, radius: 0.55, special: 'Blink', color: 0xffe04a },
  mossbot: { id: 'mossbot', name: 'Mossbot', blurb: 'Grey-green android grown over with moss', hp: 110, speed: 6.2, radius: 0.8, special: 'Regrow', color: 0x6aa84f },
  pincer: { id: 'pincer', name: 'Pincer', blurb: 'Red brawler android with crusher gauntlets', hp: 100, speed: 6.8, radius: 0.75, special: 'Shockwave', color: 0xe0503a },
  glimmer: { id: 'glimmer', name: 'Glimmer', blurb: 'Crystal-crowned android with a halo', hp: 85, speed: 7.6, radius: 0.6, special: 'Overcharge', color: 0xb98cff },
};

export const ROBOT_IDS = Object.keys(ROBOTS) as RobotId[];

export const BOT_NAMES = [
  'Rivet', 'Sprocket', 'Gizmo', 'Cog', 'Widget', 'Ratchet', 'Piston', 'Diode', 'Ohm', 'Servo',
  'Tinker', 'Gasket', 'Flux', 'Spark', 'Torque', 'Nibbler', 'Clank', 'Fuse', 'Axle', 'Byte',
  'Pixel', 'Boltz', 'Crank', 'Socket', 'Dynamo', 'Circuit', 'Volt', 'Rusty', 'Chrome', 'Gear',
];
