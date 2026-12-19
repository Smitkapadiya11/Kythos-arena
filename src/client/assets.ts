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
}

export function makeRig(type: RobotId, teamColor: number): RobotRig {
  const tpl = templates.get(type)!;
  const model = cloneSkinned(tpl.scene);
  const teamMat = new THREE.MeshStandardMaterial({ color: teamColor, emissive: teamColor, emissiveIntensity: 1.6, roughness: 0.4 });
  model.traverse((o) => {
    const m = o as THREE.Mesh;
    if (m.isMesh && (m.material as THREE.Material).name === 'Team') m.material = teamMat;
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
  const dash = once(mixer.clipAction(clip('Dash')));
  const hit = once(mixer.clipAction(clip('Hit')));
  const death = once(mixer.clipAction(clip('Death')));
  const jumpLo = once(mixer.clipAction(sub(clip('Jump'), true, '_lo'))), jumpUp = once(mixer.clipAction(sub(clip('Jump'), false, '_up')));
  const slideLo = once(mixer.clipAction(sub(clip('Slide'), true, '_lo'))), slideUp = once(mixer.clipAction(sub(clip('Slide'), false, '_up')));
  mixer.update(Math.random() * 2);
  return { root, model, teamMat, mixer, lower, upper, charge, throwA, dash, hit, death, jumpLo, jumpUp, slideLo, slideUp, air: 0, slideW: 0, throwT: 0, hitT: 0, dashT: 0, dead: false };
}

function trigger(a: THREE.AnimationAction, speed = 1) {
  a.reset(); a.timeScale = speed; a.setEffectiveWeight(1); a.play();
}

export const rigEvents = {
  throw(r: RobotRig) { trigger(r.throwA, 1.6); r.throwT = r.throwA.getClip().duration / 1.6; },
  hit(r: RobotRig) { trigger(r.hit, 1.4); r.hitT = r.hit.getClip().duration / 1.4; },
  dash(r: RobotRig) { trigger(r.dash, 1); r.dashT = 0.32; },
  death(r: RobotRig) { r.dead = true; trigger(r.death, 1.1); },
  respawn(r: RobotRig) { r.dead = false; r.death.stop(); r.hit.stop(); r.dash.stop(); r.throwA.stop(); },
};

/**
 * Drive the rig: fwd/side are velocity in m/s relative to where the robot faces
 * (side > 0 = moving to its left), windup 0..1 while charging a throw.
 */
export function updateRig(r: RobotRig, dt: number, fwd: number, side: number, windup: number, airborne = false, sliding = false) {
  // jump / slide fade in fast, out a bit slower
  const airT = airborne ? 1 : 0, slT = sliding ? 1 : 0;
  if (airT && r.air < 0.05) { r.jumpLo.reset().play(); r.jumpUp.reset().play(); }
  if (slT && r.slideW < 0.05) { r.slideLo.reset().play(); r.slideUp.reset().play(); }
  r.air += (airT - r.air) * Math.min(1, dt * (airT ? 18 : 10));
  r.slideW += (slT - r.slideW) * Math.min(1, dt * (slT ? 20 : 8));
  const special = Math.max(r.air, r.slideW);
  const sp = Math.hypot(fwd, side);
  const move = Math.min(1, sp / 1.6);
  const w: Record<Loco, number> = { Idle: 1 - move, Run: 0, Backpedal: 0, StrafeL: 0, StrafeR: 0 };
  if (sp > 0.01) {
    const f = fwd / sp, s = side / sp;
    w.Run = Math.max(0, f) ** 2 * move;
    w.Backpedal = Math.max(0, -f) ** 2 * move;
    w.StrafeL = Math.max(0, s) ** 2 * move;
    w.StrafeR = Math.max(0, -s) ** 2 * move;
  }
  // stride: one Run cycle covers ~4.4 m
  const ts = THREE.MathUtils.clamp(sp / 4.4 / (1 / r.lower.Run.getClip().duration), 0.55, 1.9);
  r.throwT = Math.max(0, r.throwT - dt);
  r.hitT = Math.max(0, r.hitT - dt);
  r.dashT = Math.max(0, r.dashT - dt);
  const dead = r.dead ? 1 : 0;
  const upperBusy = Math.max(windup, r.throwT > 0 ? 1 : 0);
  for (const n of LOCO) {
    const lw = w[n] * (1 - dead) * (1 - special);
    r.lower[n].setEffectiveWeight(lw);
    r.upper[n].setEffectiveWeight(lw * (1 - upperBusy));
    r.lower[n].timeScale = r.upper[n].timeScale = n === 'Idle' ? 1 : ts;
  }
  // keep all locomotion cycles in phase so blends don't scissor the legs
  const runT = r.lower.Run.time / r.lower.Run.getClip().duration;
  for (const n of ['Backpedal', 'StrafeL', 'StrafeR'] as const) {
    const d = r.lower[n].getClip().duration;
    r.lower[n].time = r.upper[n].time = runT * d;
  }
  r.charge.setEffectiveWeight(r.throwT > 0 ? 0 : windup * (1 - dead));
  r.throwA.setEffectiveWeight(r.throwT > 0 ? 1 - dead : 0);
  r.dash.setEffectiveWeight(r.dashT > 0 ? Math.min(1, r.dashT / 0.12) * 0.85 * (1 - dead) : 0);
  r.hit.setEffectiveWeight(r.hitT > 0 ? 0.8 * (1 - dead) : 0);
  r.death.setEffectiveWeight(dead);
  const sw = (1 - dead);
  r.jumpLo.setEffectiveWeight(r.air * (1 - r.slideW) * sw);
  r.jumpUp.setEffectiveWeight(r.air * (1 - r.slideW) * (1 - upperBusy) * sw);
  r.slideLo.setEffectiveWeight(r.slideW * sw);
  r.slideUp.setEffectiveWeight(r.slideW * (1 - upperBusy) * sw);
  r.mixer.update(dt);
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
