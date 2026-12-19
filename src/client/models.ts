import * as THREE from 'three';
import type { RobotId } from '../shared/types';
import { ROBOTS } from '../shared/robots';

// Low-poly robots built from primitives. Each faces +x (aim angle 0).
const matCache = new Map<string, THREE.Material>();
export function mat(color: number, opts: { emissive?: number; metal?: number; rough?: number; transparent?: boolean; opacity?: number } = {}) {
  const key = `${color}|${opts.emissive ?? 0}|${opts.metal ?? 0.3}|${opts.rough ?? 0.6}|${opts.opacity ?? 1}`;
  let m = matCache.get(key);
  if (!m) {
    m = new THREE.MeshStandardMaterial({
      color, emissive: opts.emissive ?? 0, emissiveIntensity: opts.emissive ? 1.2 : 0, metalness: opts.metal ?? 0.3, roughness: opts.rough ?? 0.6,
      transparent: opts.transparent ?? (opts.opacity !== undefined && opts.opacity < 1), opacity: opts.opacity ?? 1, flatShading: true,
    });
    matCache.set(key, m);
  }
  return m;
}

function mesh(geo: THREE.BufferGeometry, m: THREE.Material, x = 0, y = 0, z = 0) {
  const o = new THREE.Mesh(geo, m);
  o.position.set(x, y, z);
  o.castShadow = true;
  return o;
}

export interface RobotModel {
  root: THREE.Group; // positioned at robot x/z
  body: THREE.Group; // rotated to aim
  bob: THREE.Object3D; // animated bounce
  legs: THREE.Object3D[];
  spin?: THREE.Object3D;
  eye: THREE.Mesh;
  accent: THREE.Mesh[];
}

export function buildRobot(type: RobotId, teamColor: number): RobotModel {
  const root = new THREE.Group();
  const body = new THREE.Group();
  const bob = new THREE.Group();
  root.add(body);
  body.add(bob);
  const c = ROBOTS[type].color;
  const main = mat(c, { metal: 0.4, rough: 0.5 });
  const dark = mat(0x2a2a33, { metal: 0.6, rough: 0.4 });
  const team = mat(teamColor, { emissive: teamColor });
  const eyeM = mat(0xffffff, { emissive: 0xaaf6ff });
  const legs: THREE.Object3D[] = [];
  const accent: THREE.Mesh[] = [];
  let eye: THREE.Mesh;
  let spin: THREE.Object3D | undefined;

  switch (type) {
    case 'bolt': {
      bob.add(mesh(new THREE.IcosahedronGeometry(0.7, 1), main, 0, 1.0, 0));
      eye = mesh(new THREE.SphereGeometry(0.3, 12, 8), eyeM, 0.55, 1.1, 0);
      bob.add(eye);
      bob.add(mesh(new THREE.TorusGeometry(0.34, 0.06, 6, 16), dark, 0.62, 1.1, 0).rotateY(Math.PI / 2));
      const ant = mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.5), dark, -0.1, 1.85, 0);
      bob.add(ant);
      const tip = mesh(new THREE.SphereGeometry(0.1), team, -0.1, 2.1, 0);
      bob.add(tip); accent.push(tip);
      for (const s of [-1, 1]) {
        const l = mesh(new THREE.CylinderGeometry(0.12, 0.16, 0.5), dark, 0, 0.25, s * 0.35);
        root.add(l); legs.push(l);
      }
      break;
    }
    case 'tanko': {
      bob.add(mesh(new THREE.BoxGeometry(1.5, 0.9, 1.2), main, 0, 0.95, 0));
      bob.add(mesh(new THREE.BoxGeometry(0.5, 0.5, 1.0), dark, 0.85, 0.75, 0)); // scoop jaw
      eye = mesh(new THREE.BoxGeometry(0.1, 0.18, 0.7), eyeM, 0.76, 1.25, 0);
      bob.add(eye);
      const stripe = mesh(new THREE.BoxGeometry(1.52, 0.12, 1.22), team, 0, 1.3, 0);
      bob.add(stripe); accent.push(stripe);
      for (const s of [-1, 1]) {
        const tr = mesh(new THREE.BoxGeometry(1.7, 0.5, 0.35), dark, 0, 0.25, s * 0.7);
        body.add(tr); legs.push(tr);
      }
      break;
    }
    case 'zipp': {
      bob.add(mesh(new THREE.OctahedronGeometry(0.5, 0), main, 0, 1.3, 0));
      eye = mesh(new THREE.SphereGeometry(0.18, 10, 8), eyeM, 0.38, 1.3, 0);
      bob.add(eye);
      const mast = mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.4), dark, 0, 1.85, 0);
      bob.add(mast);
      spin = new THREE.Group();
      spin.position.set(0, 2.05, 0);
      spin.add(mesh(new THREE.BoxGeometry(1.4, 0.04, 0.16), team));
      spin.add(mesh(new THREE.BoxGeometry(0.16, 0.04, 1.4), team));
      bob.add(spin);
      accent.push(spin.children[0] as THREE.Mesh);
      break;
    }
    case 'mossbot': {
      bob.add(mesh(new THREE.DodecahedronGeometry(0.75, 0), mat(0x8a8a7a, { rough: 0.9, metal: 0 }), 0, 1.05, 0));
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2;
        bob.add(mesh(new THREE.IcosahedronGeometry(0.22, 0), main, Math.cos(a) * 0.45, 1.55 + (i % 2) * 0.1, Math.sin(a) * 0.45));
      }
      eye = mesh(new THREE.BoxGeometry(0.1, 0.12, 0.5), eyeM, 0.68, 1.15, 0);
      bob.add(eye);
      const gem = mesh(new THREE.OctahedronGeometry(0.16), team, 0, 1.85, 0);
      bob.add(gem); accent.push(gem);
      for (const s of [-1, 1]) {
        const l = mesh(new THREE.BoxGeometry(0.35, 0.5, 0.35), mat(0x6a6a5a, { rough: 0.9 }), 0, 0.25, s * 0.38);
        root.add(l); legs.push(l);
      }
      break;
    }
    case 'pincer': {
      bob.add(mesh(new THREE.SphereGeometry(0.7, 10, 6).scale(1, 0.55, 1.2), main, 0, 0.9, 0));
      eye = mesh(new THREE.SphereGeometry(0.12), eyeM, 0.5, 1.25, 0.18);
      bob.add(eye);
      bob.add(mesh(new THREE.SphereGeometry(0.12), eyeM, 0.5, 1.25, -0.18));
      for (const s of [-1, 1]) {
        const claw = mesh(new THREE.ConeGeometry(0.2, 0.7, 5), team, 0.85, 0.95, s * 0.55);
        claw.rotation.z = -Math.PI / 2;
        bob.add(claw); accent.push(claw);
        for (let i = -1; i <= 1; i++) {
          const l = mesh(new THREE.BoxGeometry(0.08, 0.7, 0.08), dark, i * 0.35, 0.4, s * 0.75);
          l.rotation.x = s * 0.5;
          body.add(l); legs.push(l);
        }
      }
      break;
    }
    case 'glimmer':
    default: {
      const bell = mesh(new THREE.SphereGeometry(0.65, 12, 8, 0, Math.PI * 2, 0, Math.PI / 2), mat(c, { emissive: 0x3a1a6a, opacity: 0.85 }), 0, 1.2, 0);
      bob.add(bell);
      eye = mesh(new THREE.SphereGeometry(0.16), eyeM, 0.45, 1.4, 0);
      bob.add(eye);
      for (let i = 0; i < 5; i++) {
        const a = (i / 5) * Math.PI * 2;
        const t = mesh(new THREE.CylinderGeometry(0.05, 0.02, 0.9), team, Math.cos(a) * 0.35, 0.75, Math.sin(a) * 0.35);
        bob.add(t); legs.push(t); accent.push(t);
      }
      break;
    }
  }
  return { root, body, bob, legs, spin, eye: eye!, accent };
}

export function setAccent(m: RobotModel, color: number) {
  const t = mat(color, { emissive: color });
  for (const a of m.accent) a.material = t;
}
