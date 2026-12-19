import type { MapId, PickupKind, Wall, Zone } from './types';

export const HALF = 30; // arena is 60 x 60 m

export interface MapDef {
  id: MapId;
  name: string;
  blurb: string;
  twist: string;
  ground: number;
  groundAlt: number;
  fog: number;
  sky: number;
  light: number;
  ambient: number;
  wallColor: number;
  lowColor: number;
  accent: number;
  walls: Wall[];
  zones: Zone[];
  pickups: { kind: PickupKind; x: number; z: number }[];
  erupts?: { x: number; z: number }[]; // magma vents
}

// Mirror helpers: point symmetry keeps maps fair for both teams.
function sym(list: Wall[]): Wall[] {
  const out: Wall[] = [];
  for (const w of list) {
    out.push(w);
    if (Math.abs(w.x) > 0.01 || Math.abs(w.z) > 0.01) out.push({ ...w, x: -w.x, z: -w.z });
  }
  return out;
}
function symZ(list: Zone[]): Zone[] {
  const out: Zone[] = [];
  for (const z of list) {
    out.push(z);
    if (Math.abs(z.x) > 0.01 || Math.abs(z.z) > 0.01)
      out.push({ ...z, x: -z.x, z: -z.z, px: z.px !== undefined ? -z.px : undefined, pz: z.pz !== undefined ? -z.pz : undefined });
  }
  return out;
}
const W = (x: number, z: number, w: number, d: number, h: number, kind: string): Wall => ({ x, z, w, d, h, kind });
const stdPickups = (): MapDef['pickups'] => [
  { kind: 'overcharge', x: 0, z: 0 },
  { kind: 'repair', x: -14, z: 16 },
  { kind: 'repair', x: 14, z: -16 },
  { kind: 'shield', x: 16, z: 14 },
  { kind: 'shield', x: -16, z: -14 },
];

export const MAPS: Record<MapId, MapDef> = {
  rustyard: {
    id: 'rustyard', name: 'Rustyard Foundry', blurb: 'Junkyard factory at dusk', twist: 'Conveyor belts push you sideways',
    ground: 0x6b5442, groundAlt: 0x5a4636, fog: 0x3a2a22, sky: 0xd9864a, light: 0xffc08a, ambient: 0x7a5a4a,
    wallColor: 0x7c6a5a, lowColor: 0xa0643a, accent: 0xff9a3a,
    walls: sym([
      W(-8, 8, 3, 3, 2.6, 'crate'), W(-20, 0, 2, 10, 3, 'scrap'), W(-12, -10, 6, 1.2, 1, 'low'),
      W(-4, 20, 8, 1.2, 1, 'low'), W(-22, 20, 4, 4, 3, 'crate'), W(-6, -2, 1.2, 5, 1, 'low'),
      W(-14, 4, 2.5, 2.5, 2.4, 'barrel'),
    ]),
    zones: symZ([
      { kind: 'conveyor', x: 0, z: 12, w: 20, d: 3, px: 4, pz: 0 },
    ]),
    pickups: stdPickups(),
  },
  frostbyte: {
    id: 'frostbyte', name: 'Frostbyte Glacier', blurb: 'Ice field with crystal pillars', twist: 'Ice patches make you slide',
    ground: 0xdfeaf4, groundAlt: 0xc4d8ea, fog: 0xbcd4ee, sky: 0x9cc6f0, light: 0xeaf4ff, ambient: 0x8aa8cc,
    wallColor: 0x9ad4f2, lowColor: 0xd6eefa, accent: 0x5ad0ff,
    walls: sym([
      W(-10, 10, 2, 2, 3.5, 'crystal'), W(-18, -6, 2, 2, 3.5, 'crystal'), W(-6, -14, 10, 1.4, 2.5, 'icewall'),
      W(-22, 14, 1.4, 10, 2.5, 'icewall'), W(-4, 4, 4, 1.2, 1, 'low'), W(-14, 22, 6, 1.2, 1, 'low'),
    ]),
    zones: symZ([
      { kind: 'ice', x: 0, z: 0, w: 14, d: 14 },
      { kind: 'ice', x: -16, z: 6, w: 8, d: 10 },
    ]),
    pickups: stdPickups(),
  },
  neon: {
    id: 'neon', name: 'Neon Rooftops', blurb: 'Night city rooftop under neon signs', twist: 'Low walls everywhere, arc your throws',
    ground: 0x2a2a3a, groundAlt: 0x23233a, fog: 0x14102a, sky: 0x1a1030, light: 0xb0a0ff, ambient: 0x4a3a7a,
    wallColor: 0x3a3a5a, lowColor: 0x5a4a8a, accent: 0xff3ad0,
    walls: sym([
      W(-6, 6, 4, 1.2, 1, 'low'), W(-6, -6, 1.2, 4, 1, 'low'), W(-14, 0, 1.2, 8, 1, 'low'),
      W(-14, 14, 5, 1.2, 1, 'low'), W(-22, 6, 3, 3, 2.6, 'vent'), W(-4, 18, 3, 3, 2.6, 'vent'),
      W(-22, -16, 6, 1.2, 1, 'low'), W(-10, -20, 1.2, 6, 1, 'low'), W(0, 10, 2, 2, 2.6, 'ac'),
    ]),
    zones: [],
    pickups: stdPickups(),
  },
  ruins: {
    id: 'ruins', name: 'Overgrown Ruins', blurb: 'Jungle temple swallowed by vines', twist: 'Bushes hide you until you throw',
    ground: 0x4a6a34, groundAlt: 0x3e5a2c, fog: 0x2a4a2a, sky: 0x8ac07a, light: 0xfff0c0, ambient: 0x4a6a4a,
    wallColor: 0x8a8a6a, lowColor: 0x7a7a5a, accent: 0xa0ff6a,
    walls: sym([
      W(-8, 0, 2, 2, 3, 'pillar'), W(0, 8, 2, 2, 3, 'pillar'), W(-16, 10, 2, 2, 3, 'pillar'),
      W(-20, -8, 8, 1.4, 2.6, 'ruinwall'), W(-6, -16, 1.4, 6, 1, 'low'), W(-24, 22, 4, 4, 3, 'pillar'),
    ]),
    zones: symZ([
      { kind: 'bush', x: -12, z: 0, w: 4, d: 6 },
      { kind: 'bush', x: -4, z: 14, w: 6, d: 3 },
      { kind: 'bush', x: -22, z: 8, w: 4, d: 4 },
      { kind: 'bush', x: 8, z: -6, w: 3, d: 3 },
    ]),
    pickups: stdPickups(),
  },
  magma: {
    id: 'magma', name: 'Magma Core', blurb: 'Volcanic chamber with lava channels', twist: 'Lava burns, vents erupt every 20 s',
    ground: 0x3a2a26, groundAlt: 0x2e2220, fog: 0x2a0a06, sky: 0x401008, light: 0xff9a6a, ambient: 0x6a2a1a,
    wallColor: 0x4a3a36, lowColor: 0x5a4036, accent: 0xff5a1a,
    walls: sym([
      W(-10, 6, 3, 3, 3, 'rock'), W(-18, -10, 3, 3, 3, 'rock'), W(-4, -12, 6, 1.4, 1, 'low'),
      W(-20, 14, 1.4, 6, 1, 'low'), W(-6, 22, 3, 3, 3, 'rock'),
    ]),
    zones: symZ([
      { kind: 'lava', x: -12, z: -2, w: 4, d: 8 },
      { kind: 'lava', x: 4, z: 6, w: 6, d: 3 },
      { kind: 'lava', x: -22, z: 0, w: 6, d: 3 },
    ]),
    erupts: [{ x: 0, z: 0 }, { x: -18, z: 20 }, { x: 18, z: -20 }],
    pickups: stdPickups(),
  },
};

export const MAP_IDS = Object.keys(MAPS) as MapId[];
