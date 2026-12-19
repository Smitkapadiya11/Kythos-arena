import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { clone as cloneSkinned } from 'three/examples/jsm/utils/SkeletonUtils.js';
import type { RobotId } from '../shared/types';
import { ROBOT_IDS } from '../shared/robots';

// Models are built and animated in Blender, then compressed with meshoptimizer (gltfpack).
const BASE = (import.meta.env.BASE_URL || './') + 'models/';

interface Template { scene: THREE.Object3D; clips: THREE.AnimationClip[] }
export const templates = new Map<RobotId, Template>();
export const props = new Map<string, THREE.Object3D>();
export let loaded = false;

/** Copy position/normal into plain float attributes (gltfpack stores them quantized). */
function floatGeo(src: THREE.BufferGeometry): THREE.BufferGeometry {
  const g0 = src.index ? src.toNonIndexed() : src;
  const g = new THREE.BufferGeometry();
  for (const name of ['position', 'normal'] as const) {
    const a = g0.getAttribute(name);
    if (!a) continue;
    const arr = new Float32Array(a.count * 3);
    for (let i = 0; i < a.count; i++) { arr[i * 3] = a.getX(i); arr[i * 3 + 1] = a.getY(i); arr[i * 3 + 2] = a.getZ(i); }
    g.setAttribute(name, new THREE.BufferAttribute(arr, 3));
  }
  if (!g.getAttribute('normal')) g.computeVertexNormals();
  return g;
}

/** Props: merge every node's meshes by material, to cut draw calls. */
function mergeProp(root: THREE.Object3D) {
  root.updateMatrixWorld(true);
  const inv = root.matrixWorld.clone().invert();
  const meshes: THREE.Mesh[] = [];
  root.traverse((o) => { if ((o as THREE.Mesh).isMesh) meshes.push(o as THREE.Mesh); });
  const groups = new Map<string, { mat: THREE.Material; geos: THREE.BufferGeometry[] }>();
  for (const m of meshes) {
    const mat = m.material as THREE.Material;
    const g = floatGeo(m.geometry);
    g.applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv, m.matrixWorld));
    let e = groups.get(mat.name);
    if (!e) { e = { mat, geos: [] }; groups.set(mat.name, e); }
    e.geos.push(g);
  }
  for (const c of [...root.children]) root.remove(c);
  for (const { mat, geos } of groups.values()) {
    const merged = mergeGeometries(geos, false);
    if (!merged) continue;
    const mesh = new THREE.Mesh(merged, mat);
    mesh.castShadow = true; mesh.receiveShadow = true;
    root.add(mesh);
  }
}

/**
 * Robots: Blender exports rigid shells parented to bones (one draw call per piece).
 * Bake them into one skinned mesh per material, each vertex bound 100% to its bone,
 * so a whole android is ~5 draw calls and animates on the GPU.
 */
function skinify(scene: THREE.Object3D) {
  scene.updateMatrixWorld(true);
  const bones: THREE.Bone[] = [];
  scene.traverse((o) => { if ((o as THREE.Bone).isBone) bones.push(o as THREE.Bone); });
  const boneIndex = new Map(bones.map((b, i) => [b, i]));
  const meshes: THREE.Mesh[] = [];
  scene.traverse((o) => { if ((o as THREE.Mesh).isMesh) meshes.push(o as THREE.Mesh); });
  const groups = new Map<string, { mat: THREE.Material; geos: THREE.BufferGeometry[] }>();
  for (const m of meshes) {
    let p: THREE.Object3D | null = m.parent;
    while (p && !boneIndex.has(p as THREE.Bone)) p = p.parent;
    const bi = p ? boneIndex.get(p as THREE.Bone)! : 0;
    const g = floatGeo(m.geometry);
    g.applyMatrix4(m.matrixWorld);
    const n = g.getAttribute('position').count;
    const si = new Uint16Array(n * 4), sw = new Float32Array(n * 4);
    for (let i = 0; i < n; i++) { si[i * 4] = bi; sw[i * 4] = 1; }
    g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(si, 4));
    g.setAttribute('skinWeight', new THREE.Float32BufferAttribute(sw, 4));
    const mat = m.material as THREE.Material;
    let e = groups.get(mat.name);
    if (!e) { e = { mat, geos: [] }; groups.set(mat.name, e); }
    e.geos.push(g);
  }
  for (const m of meshes) m.parent?.remove(m);
  // drop gltfpack's empty helper nodes
  const empties: THREE.Object3D[] = [];
  scene.traverse((o) => { if (!(o as THREE.Bone).isBone && o !== scene && o.children.length === 0 && !(o as THREE.Mesh).isMesh) empties.push(o); });
  for (const e of empties) e.parent?.remove(e);
  const skeleton = new THREE.Skeleton(bones);
  for (const { mat, geos } of groups.values()) {
    const merged = mergeGeometries(geos, false);
    if (!merged) continue;
    const sm = new THREE.SkinnedMesh(merged, mat);
    sm.name = 'skin_' + mat.name;
    sm.castShadow = true; sm.receiveShadow = false;
    sm.frustumCulled = false;
    scene.add(sm);
    sm.bind(skeleton, new THREE.Matrix4());
  }
}

function tuneMaterials(root: THREE.Object3D) {
  root.traverse((o) => {
    const m = (o as THREE.Mesh).material as THREE.MeshStandardMaterial | undefined;
    if (!m || !m.isMeshStandardMaterial) return;
    m.envMapIntensity = 1.0;
    if (m.name.startsWith('Ice') || m.name === 'Crystal' || m.name === 'IceCrystal') { m.transparent = true; m.opacity = Math.min(m.opacity, 0.88); }
  });
}

export async function loadAssets(onProgress?: (p: number) => void) {
  if (loaded) return;
  const loader = new GLTFLoader();
  loader.setMeshoptDecoder(MeshoptDecoder);
  const files = [...ROBOT_IDS.map((id) => id as string), 'props'];
  let done = 0;
  await Promise.all(files.map(async (f) => {
    const gltf = await loader.loadAsync(BASE + (f === 'props' ? 'props' : 'h_' + f) + '.glb');
    const scene = gltf.scene;
    if (f === 'props') {
      for (const c of [...scene.children]) { mergeProp(c); props.set(c.name, c); }
    } else {
      let skinned = false;
      scene.traverse((o) => { if ((o as THREE.SkinnedMesh).isSkinnedMesh) skinned = true; });
      if (!skinned) skinify(scene);
      scene.traverse((o) => {
        const m = o as THREE.Mesh;
        if (!m.isMesh) return;
        m.castShadow = true; m.frustumCulled = false;
        const mat = m.material as THREE.MeshStandardMaterial;
        // hair, brows and lashes: cut-out alpha instead of sorted transparency
        if (mat.transparent || /eyebrow|eyelash|short|long|bob|pony|afro|braid/i.test(m.name + mat.name)) {
          mat.transparent = false; mat.alphaTest = 0.5; mat.side = THREE.DoubleSide; mat.depthWrite = true;
        }
      });
      templates.set(f as RobotId, { scene, clips: gltf.animations });
    }
    tuneMaterials(scene);
    done++;
    onProgress?.(done / files.length);
  }));
  loaded = true;
}

// ---------- animation ----------
const LOWER = new Set(['pelvis', 'Root', 'thigh_l', 'thigh_r', 'calf_l', 'calf_r', 'foot_l', 'foot_r', 'ball_l', 'ball_r', 'Hips', 'ThighL', 'ThighR', 'ShinL', 'ShinR', 'FootL', 'FootR']);
const boneOf = (track: THREE.KeyframeTrack) => track.name.slice(0, track.name.lastIndexOf('.'));
function sub(clip: THREE.AnimationClip, lower: boolean, suffix: string) {
  return new THREE.AnimationClip(clip.name + suffix, clip.duration, clip.tracks.filter((t) => LOWER.has(boneOf(t)) === lower));
}
const LOCO = ['Idle', 'Run', 'Backpedal', 'StrafeL', 'StrafeR'] as const;
type Loco = (typeof LOCO)[number];

export interface RobotRig {
  root: THREE.Group; // positioned/rotated by renderer
  model: THREE.Object3D;
  teamMat: THREE.MeshStandardMaterial;
  mixer: THREE.AnimationMixer;
  lower: Record<Loco, THREE.AnimationAction>;
  upper: Record<Loco, THREE.AnimationAction>;
  charge: THREE.AnimationAction;
  throwA: THREE.AnimationAction;
  dash: THREE.AnimationAction;
  hit: THREE.AnimationAction;
  death: THREE.AnimationAction;
  jumpLo: THREE.AnimationAction; jumpUp: THREE.AnimationAction;
  slideLo: THREE.AnimationAction; slideUp: THREE.AnimationAction;
  air: number; slideW: number;
  throwT: number; hitT: number; dashT: number; dead: boolean;
  // procedural layer
  bones: { pelvis?: THREE.Object3D; spine: THREE.Object3D[]; head?: THREE.Object3D };
  twist: number; lean: number; roll: number; back: number; prevYaw: number;
  phase: number; prevPhase: number; contacts: [number, number]; moveW: number; stepped: number;
  rag: Ragdoll | null;
  /** Hit flash: per-rig material copies get a white emissive pulse when struck. */
  flash: number; mats: THREE.MeshStandardMaterial[];
}

/** Phases (0..1) of the Run cycle where each foot is planted, found by sampling foot height. */
const contactCache = new Map<string, [number, number]>();
function footContacts(type: RobotId, tpl: Template): [number, number] {
  const hit = contactCache.get(type);
  if (hit) return hit;
  const m = cloneSkinned(tpl.scene);
  const mixer = new THREE.AnimationMixer(m);
  const clip = tpl.clips.find((c) => c.name === 'Run');
  const fl = m.getObjectByName('foot_l'), fr = m.getObjectByName('foot_r');
  let res: [number, number] = [0, 0.5];
  if (clip && fl && fr) {
    const a = mixer.clipAction(clip); a.play();
    const N = 48, yl: number[] = [], yr: number[] = [];
    const v = new THREE.Vector3();
    for (let i = 0; i < N; i++) {
      a.time = (i / N) * clip.duration; mixer.update(0);
      m.updateMatrixWorld(true);
      yl.push(fl.getWorldPosition(v).y); yr.push(fr.getWorldPosition(v).y);
    }
    // planted = first sample after the foot reaches its lowest point (heel strike just before)
    const strike = (y: number[]) => {
      const lo = Math.min(...y), hi = Math.max(...y), th = lo + (hi - lo) * 0.12;
      for (let i = 0; i < N; i++) if (y[i] <= th && y[(i - 1 + N) % N] > th) return i / N;
      return y.indexOf(lo) / N;
    };
    res = [strike(yl), strike(yr)];
  }
  contactCache.set(type, res);
  return res;
}

export function makeRig(type: RobotId, teamColor: number): RobotRig {
  const tpl = templates.get(type)!;
  const model = cloneSkinned(tpl.scene);
  const teamMat = new THREE.MeshStandardMaterial({ color: teamColor, emissive: teamColor, emissiveIntensity: 1.6, roughness: 0.4 });
  const mats: THREE.MeshStandardMaterial[] = [];
  const copies = new Map<THREE.Material, THREE.MeshStandardMaterial>();
  model.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    if ((m.material as THREE.Material).name === 'Team') { m.material = teamMat; return; }
    const src = m.material as THREE.MeshStandardMaterial;
    if (!src.isMeshStandardMaterial || src.alphaTest > 0) return;
    let c = copies.get(src);
    if (!c) { c = src.clone(); c.emissive = new THREE.Color(0xffffff); c.emissiveIntensity = 0; copies.set(src, c); mats.push(c); }
    m.material = c;
  });
  const root = new THREE.Group();
  root.add(model);
  const mixer = new THREE.AnimationMixer(model);
  const clip = (n: string) => tpl.clips.find((c) => c.name === n)!;
  const lower = {} as Record<Loco, THREE.AnimationAction>;
  const upper = {} as Record<Loco, THREE.AnimationAction>;
  for (const n of LOCO) {
    lower[n] = mixer.clipAction(sub(clip(n), true, '_lo'));
    upper[n] = mixer.clipAction(sub(clip(n), false, '_up'));
    for (const a of [lower[n], upper[n]]) { a.play(); a.setEffectiveWeight(n === 'Idle' ? 1 : 0); }
  }
  const once = (a: THREE.AnimationAction) => { a.setLoop(THREE.LoopOnce, 1); a.clampWhenFinished = true; return a; };
  const charge = mixer.clipAction(sub(clip('Charge'), false, '_up'));
  charge.play(); charge.setEffectiveWeight(0);
  const throwA = once(mixer.clipAction(sub(clip('Throw'), false, '_up')));
  // upper-body only: legs keep their locomotion, so a flinch or dash never makes the feet pop
  const dash = once(mixer.clipAction(sub(clip('Dash'), false, '_up')));
  const hit = once(mixer.clipAction(sub(clip('Hit'), false, '_up')));
  const death = once(mixer.clipAction(clip('Death')));
  const jumpLo = once(mixer.clipAction(sub(clip('Jump'), true, '_lo'))), jumpUp = once(mixer.clipAction(sub(clip('Jump'), false, '_up')));
  const slideLo = once(mixer.clipAction(sub(clip('Slide'), true, '_lo'))), slideUp = once(mixer.clipAction(sub(clip('Slide'), false, '_up')));
  mixer.update(Math.random() * 2);
  const spine = ['spine_01', 'spine_02', 'spine_03'].map((n) => model.getObjectByName(n)).filter(Boolean) as THREE.Object3D[];
  return {
    root, model, teamMat, mixer, lower, upper, charge, throwA, dash, hit, death, jumpLo, jumpUp, slideLo, slideUp,
    air: 0, slideW: 0, throwT: 0, hitT: 0, dashT: 0, dead: false,
    bones: { pelvis: model.getObjectByName('pelvis') ?? undefined, spine, head: model.getObjectByName('head') ?? undefined },
    twist: 0, lean: 0, roll: 0, back: 0, prevYaw: 0, phase: 0, prevPhase: 0, contacts: footContacts(type, tpl), moveW: 0, stepped: 0, rag: null, flash: 0, mats,
  };
}

function trigger(a: THREE.AnimationAction, speed = 1) {
  a.reset(); a.timeScale = speed; a.setEffectiveWeight(1); a.play();
}

export const rigEvents = {
  throw(r: RobotRig) { trigger(r.throwA, 1.6); r.throwT = r.throwA.getClip().duration / 1.6; },
  hit(r: RobotRig) { trigger(r.hit, 1.4); r.hitT = r.hit.getClip().duration / 1.4; },
  dash(r: RobotRig) { trigger(r.dash, 1.5); r.dashT = 0.34; },
  death(r: RobotRig, dirX = 0, dirZ = 0, power = 0) {
    r.dead = true;
    if (power > 0) { r.mixer.update(0); r.rag = new Ragdoll(r.model, dirX, dirZ, power); }
    else trigger(r.death, 1.15);
  },
  respawn(r: RobotRig) { r.rag = null; r.dead = false; r.death.stop(); r.hit.stop(); r.dash.stop(); r.throwA.stop(); },
};


// ---------- physics ragdoll (Verlet particles + distance constraints) ----------
const RD = ['pelvis', 'spine_03', 'neck_01', 'head', 'upperarm_l', 'lowerarm_l', 'hand_l', 'upperarm_r', 'lowerarm_r', 'hand_r', 'thigh_l', 'calf_l', 'foot_l', 'thigh_r', 'calf_r', 'foot_r'] as const;
type RdName = (typeof RD)[number];
const LINKS: [RdName, RdName, number][] = [
  ['pelvis', 'spine_03', 1], ['spine_03', 'neck_01', 1], ['neck_01', 'head', 1],
  ['spine_03', 'upperarm_l', 1], ['upperarm_l', 'lowerarm_l', 1], ['lowerarm_l', 'hand_l', 1],
  ['spine_03', 'upperarm_r', 1], ['upperarm_r', 'lowerarm_r', 1], ['lowerarm_r', 'hand_r', 1],
  ['pelvis', 'thigh_l', 1], ['thigh_l', 'calf_l', 1], ['calf_l', 'foot_l', 1],
  ['pelvis', 'thigh_r', 1], ['thigh_r', 'calf_r', 1], ['calf_r', 'foot_r', 1],
  // stiffeners keep the torso a solid block
  ['upperarm_l', 'upperarm_r', 1], ['thigh_l', 'thigh_r', 1], ['upperarm_l', 'thigh_l', 0.6], ['upperarm_r', 'thigh_r', 0.6],
  ['upperarm_l', 'thigh_r', 0.4], ['upperarm_r', 'thigh_l', 0.4], ['pelvis', 'neck_01', 0.8], ['neck_01', 'upperarm_l', 1], ['neck_01', 'upperarm_r', 1],
];
// which particle each bone points at
const AIM: [string, RdName][] = [
  ['spine_01', 'neck_01'], ['neck_01', 'head'],
  ['upperarm_l', 'lowerarm_l'], ['lowerarm_l', 'hand_l'], ['upperarm_r', 'lowerarm_r'], ['lowerarm_r', 'hand_r'],
  ['thigh_l', 'calf_l'], ['calf_l', 'foot_l'], ['thigh_r', 'calf_r'], ['calf_r', 'foot_r'],
];
const CHILD: Record<string, string> = { spine_01: 'spine_02', neck_01: 'head', upperarm_l: 'lowerarm_l', lowerarm_l: 'hand_l', upperarm_r: 'lowerarm_r', lowerarm_r: 'hand_r', thigh_l: 'calf_l', calf_l: 'foot_l', thigh_r: 'calf_r', calf_r: 'foot_r' };

export class Ragdoll {
  p: THREE.Vector3[] = []; o: THREE.Vector3[] = []; rest: number[] = [];
  bones = new Map<string, THREE.Object3D>();
  floor = 0; t = 0; asleep = false;
  constructor(model: THREE.Object3D, dirX: number, dirZ: number, power: number) {
    model.updateMatrixWorld(true);
    for (const n of new Set([...RD, ...AIM.map((a) => a[0]), ...Object.values(CHILD), 'spine_02'])) {
      const b = model.getObjectByName(n); if (b) this.bones.set(n, b);
    }
    const v = new THREE.Vector3();
    let minY = 1e9;
    for (const n of RD) {
      const b = this.bones.get(n);
      const w = b ? b.getWorldPosition(v).clone() : new THREE.Vector3();
      this.p.push(w);
      minY = Math.min(minY, w.y);
    }
    this.floor = minY - 0.06;
    // initial velocity: shove along the hit direction, more on the upper body, a little lift and spin
    for (let i = 0; i < RD.length; i++) {
      const n = RD[i], upper = /spine|neck|head|arm|hand/.test(n) ? 1 : 0.45;
      const k = power * upper;
      const vel = new THREE.Vector3(dirX * k, (n === 'head' ? 1.2 : 0.6) * power * 0.35, dirZ * k);
      vel.x += (Math.random() - 0.5) * 0.8; vel.z += (Math.random() - 0.5) * 0.8;
      this.o.push(this.p[i].clone().addScaledVector(vel, -1 / 60));
    }
    for (const [a, b] of LINKS) this.rest.push(this.p[RD.indexOf(a)].distanceTo(this.p[RD.indexOf(b)]));
  }
  step(dt: number) {
    if (this.asleep) return;
    this.t += dt;
    const sub = 3, h = Math.min(dt, 1 / 30) / sub;
    for (let s = 0; s < sub; s++) {
      for (let i = 0; i < this.p.length; i++) {
        const p = this.p[i], o = this.o[i];
        const vx = (p.x - o.x) * 0.992, vy = (p.y - o.y) * 0.992, vz = (p.z - o.z) * 0.992;
        o.copy(p);
        p.x += vx; p.y += vy - 18 * h * h; p.z += vz;
        const r = RD[i] === 'head' ? 0.1 : 0.07;
        if (p.y < this.floor + r) { p.y = this.floor + r; p.x -= vx * 0.35; p.z -= vz * 0.35; } // ground contact + friction
      }
      for (let it = 0; it < 6; it++) {
        for (let k = 0; k < LINKS.length; k++) {
          const [a, b, stiff] = LINKS[k];
          const pa = this.p[RD.indexOf(a)], pb = this.p[RD.indexOf(b)];
          const dx = pb.x - pa.x, dy = pb.y - pa.y, dz = pb.z - pa.z;
          const d = Math.sqrt(dx * dx + dy * dy + dz * dz) || 1e-6;
          const f = ((d - this.rest[k]) / d) * 0.5 * stiff;
          pa.x += dx * f; pa.y += dy * f; pa.z += dz * f;
          pb.x -= dx * f; pb.y -= dy * f; pb.z -= dz * f;
        }
      }
    }
    if (this.t > 3.5) this.asleep = true;
  }
  /** Pose the skeleton from the particles. */
  apply() {
    const pel = this.bones.get('pelvis');
    if (!pel || !pel.parent) return;
    const pp = this.p[0];
    pel.parent.updateWorldMatrix(true, false);
    pel.position.copy(pel.parent.worldToLocal(pp.clone()));
    pel.updateMatrixWorld(true);
    this.aim(pel, this.bones.get('spine_02'), this.p[RD.indexOf('spine_03')]);
    for (const [bn, target] of AIM) {
      const b = this.bones.get(bn), c = this.bones.get(CHILD[bn]);
      if (b && c) this.aim(b, c, this.p[RD.indexOf(target)]);
    }
  }
  private aim(b: THREE.Object3D, c: THREE.Object3D | undefined, target: THREE.Vector3) {
    if (!c || !b.parent) return;
    b.updateWorldMatrix(true, false);
    const bw = new THREE.Vector3().setFromMatrixPosition(b.matrixWorld);
    const cw = c.getWorldPosition(new THREE.Vector3());
    const cur = cw.sub(bw).normalize(), tgt = target.clone().sub(bw).normalize();
    if (cur.lengthSq() < 1e-6 || tgt.lengthSq() < 1e-6) return;
    const dq = new THREE.Quaternion().setFromUnitVectors(cur, tgt);
    const wq = b.getWorldQuaternion(new THREE.Quaternion());
    const pq = b.parent.getWorldQuaternion(new THREE.Quaternion());
    b.quaternion.copy(pq.invert().multiply(dq.multiply(wq)));
    b.updateMatrixWorld(true);
  }
}

const RUN_STRIDE = 1.93; // metres covered by one mocap Run cycle
const _q = new THREE.Quaternion(), _q2 = new THREE.Quaternion(), _up = new THREE.Vector3(), _ax = new THREE.Vector3();
/** Rotate a bone about an axis given in world space, around its own pivot. */
function turnBone(b: THREE.Object3D, worldAxis: THREE.Vector3, ang: number) {
  if (!b.parent || Math.abs(ang) < 1e-4) return;
  b.parent.getWorldQuaternion(_q2);
  _ax.copy(worldAxis).applyQuaternion(_q2.invert()).normalize();
  b.quaternion.premultiply(_q.setFromAxisAngle(_ax, ang));
  b.updateMatrixWorld(true);
}

/**
 * Drive the rig: fwd/side are velocity in m/s relative to where the fighter faces
 * (side > 0 = moving to its left), windup 0..1 while charging a throw.
 *
 * Locomotion is one motion-captured run cycle steered procedurally: the hips turn toward
 * the direction of travel (or the cycle plays in reverse when backing up) while the spine
 * counter-rotates so the chest and head keep facing the aim. That gives a natural run at
 * any angle with no foot-sliding blends between separate strafe clips. On top: lean into
 * acceleration, bank into turns, and keep the head stabilised on the target.
 */
export function updateRig(r: RobotRig, dt: number, fwd: number, side: number, windup: number, airborne = false, sliding = false, yaw = 0) {
  if (r.rag) { r.rag.step(dt); r.rag.apply(); return; }
  const airT = airborne ? 1 : 0, slT = sliding ? 1 : 0;
  if (airT && r.air < 0.05) { r.jumpLo.reset().play(); r.jumpUp.reset().play(); }
  if (slT && r.slideW < 0.05) { r.slideLo.reset().play(); r.slideUp.reset().play(); }
  r.air += (airT - r.air) * Math.min(1, dt * (airT ? 18 : 10));
  r.slideW += (slT - r.slideW) * Math.min(1, dt * (slT ? 20 : 8));
  const special = Math.max(r.air, r.slideW);
  const sp = Math.hypot(fwd, side);
  const move = THREE.MathUtils.smoothstep(sp, 0.15, 2.2);
  r.moveW = move;
  // direction of travel relative to facing: 0 = forward, +pi/2 = left
  let theta = sp > 0.3 ? Math.atan2(side, fwd) : 0;
  const backing = Math.abs(theta) > 1.95 ? 1 : 0; // beyond ~112 degrees: run backwards
  r.back += (backing - r.back) * Math.min(1, dt * 8);
  if (backing) theta = theta > 0 ? theta - Math.PI : theta + Math.PI;
  const twistTarget = THREE.MathUtils.clamp(theta, -1.25, 1.25) * move * (1 - special);
  r.twist += (twistTarget - r.twist) * Math.min(1, dt * 10);
  const w: Record<Loco, number> = { Idle: 1 - move, Run: move, Backpedal: 0, StrafeL: 0, StrafeR: 0 };
  // cadence: follow ground speed, compressed a little so sprinting legs don't blur
  const runDur = r.lower.Run.getClip().duration;
  const ts = THREE.MathUtils.clamp(Math.pow(Math.max(0.01, sp) / RUN_STRIDE * runDur, 0.8), 0.55, 1.85);
  r.throwT = Math.max(0, r.throwT - dt);
  r.hitT = Math.max(0, r.hitT - dt);
  r.dashT = Math.max(0, r.dashT - dt);
  const dead = r.dead ? 1 : 0;
  const upperBusy = Math.max(windup, r.throwT > 0 ? 1 : 0);
  for (const n of LOCO) {
    const lw = w[n] * (1 - dead) * (1 - special);
    r.lower[n].setEffectiveWeight(lw);
    r.upper[n].setEffectiveWeight(lw * (1 - upperBusy));
  }
  const dir = r.back > 0.5 ? -1 : 1;
  r.lower.Run.timeScale = r.upper.Run.timeScale = ts * dir;
  r.charge.setEffectiveWeight(r.throwT > 0 ? 0 : windup * (1 - dead));
  r.throwA.setEffectiveWeight(r.throwT > 0 ? 1 - dead : 0);
  r.dash.setEffectiveWeight(r.dashT > 0 ? Math.min(1, r.dashT / 0.1) * 0.8 * (1 - dead) : 0);
  r.hit.setEffectiveWeight(r.hitT > 0 ? 0.8 * (1 - dead) : 0);
  r.death.setEffectiveWeight(dead);
  const sw = (1 - dead);
  r.jumpLo.setEffectiveWeight(r.air * (1 - r.slideW) * sw);
  r.jumpUp.setEffectiveWeight(r.air * (1 - r.slideW) * (1 - upperBusy) * sw);
  r.slideLo.setEffectiveWeight(r.slideW * sw);
  r.slideUp.setEffectiveWeight(r.slideW * (1 - upperBusy) * sw);
  if (r.flash > 0 || r.mats[0]?.emissiveIntensity) {
    r.flash = Math.max(0, r.flash - dt * 7);
    const f = r.flash * r.flash * 0.9;
    for (const m of r.mats) m.emissiveIntensity = f;
  }
  r.mixer.update(dt);
  r.prevPhase = r.phase;
  r.phase = (r.lower.Run.time / runDur) % 1;

  // ----- procedural layer on top of the mocap -----
  if (dead || !r.bones.pelvis) return;
  // bank into turns (yaw rate) and lean with speed / acceleration
  let dYaw = yaw - r.prevYaw; r.prevYaw = yaw;
  dYaw = Math.atan2(Math.sin(dYaw), Math.cos(dYaw));
  const rollT = THREE.MathUtils.clamp(-dYaw / Math.max(dt, 1e-3) * 0.04, -0.22, 0.22) * move;
  r.roll += (rollT - r.roll) * Math.min(1, dt * 6);
  const leanT = (0.1 * move * (1 - r.back) - 0.05 * r.back * move) * (1 - special) + (r.dashT > 0 ? 0.25 : 0) - (r.hitT > 0 ? 0.12 : 0);
  r.lean += (leanT - r.lean) * Math.min(1, dt * 5);
  r.root.updateMatrixWorld(true);
  _up.set(0, 1, 0);
  const spines = r.bones.spine;
  turnBone(r.bones.pelvis, _up, r.twist);
  const per = -r.twist / Math.max(1, spines.length);
  for (const b of spines) turnBone(b, _up, per);
  // lean forward / bank sideways in the character's own frame
  const fwdAx = new THREE.Vector3(0, 0, 1).applyQuaternion(r.root.getWorldQuaternion(_q2));
  const rightAx = new THREE.Vector3().crossVectors(_up, fwdAx).normalize();
  if (spines[0]) { turnBone(spines[0], rightAx, r.lean); turnBone(spines[0], fwdAx, r.roll); }
}

export function makeProp(name: string): THREE.Object3D | null {
  const p = props.get(name);
  return p ? p.clone(true) : null;
}

// ---------- realistic maps (Blender + Poly Haven CC0 textures) ----------
const MAP_MODELS = new Set(['rustyard', 'frostbyte', 'neon', 'ruins', 'magma']);
export const mapModels = new Map<string, { scene: THREE.Object3D; sky: THREE.Texture | null }>();
export async function loadMap(id: string): Promise<void> {
  if (!MAP_MODELS.has(id) || mapModels.has(id)) return;
  try {
    const loader = new GLTFLoader();
    loader.setMeshoptDecoder(MeshoptDecoder);
    const [gltf, sky] = await Promise.all([
      loader.loadAsync(BASE + 'map_' + id + '.glb'),
      new THREE.TextureLoader().loadAsync(BASE + 'sky_' + id + '.jpg').catch(() => null),
    ]);
    if (sky) { sky.mapping = THREE.EquirectangularReflectionMapping; sky.colorSpace = THREE.SRGBColorSpace; }
    gltf.scene.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!m.isMesh) return;
      const big = /ground|asphalt|floor|yard/i.test(m.name + ((m.material as THREE.Material).name ?? ''));
      m.receiveShadow = true;
      m.castShadow = !big;
      const mat = m.material as THREE.MeshStandardMaterial;
      if (mat.isMeshStandardMaterial) {
        mat.envMapIntensity = 0.8;
        for (const t of [mat.map, mat.normalMap, mat.roughnessMap]) if (t) t.anisotropy = 8;
      }
    });
    mapModels.set(id, { scene: gltf.scene, sky });
  } catch (e) {
    console.warn('map model failed, using fallback', e);
  }
}
