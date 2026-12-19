import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from 'three/examples/jsm/postprocessing/ShaderPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';

/** Final grade in display space: filmic contrast, saturation, warm/cool split, vignette, chromatic fringe on impact. */
const GradeShader = {
  uniforms: { tDiffuse: { value: null }, sat: { value: 1.12 }, contrast: { value: 1.08 }, vig: { value: 0.32 }, ca: { value: 0 }, tint: { value: new THREE.Vector3(1.02, 1.0, 0.98) }, hurt: { value: 0 } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
  fragmentShader: `
    uniform sampler2D tDiffuse; uniform float sat, contrast, vig, ca, hurt; uniform vec3 tint; varying vec2 vUv;
    void main(){
      vec2 d = vUv - 0.5;
      vec3 c;
      if (ca > 0.0005) { c.r = texture2D(tDiffuse, vUv + d * ca).r; c.g = texture2D(tDiffuse, vUv).g; c.b = texture2D(tDiffuse, vUv - d * ca).b; }
      else c = texture2D(tDiffuse, vUv).rgb;
      float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
      c = mix(vec3(l), c, sat);
      c = (c - 0.5) * contrast + 0.5;
      // split toning: cool shadows, warm highlights
      c *= mix(vec3(0.97, 1.0, 1.05), tint, smoothstep(0.2, 0.8, l));
      float v = smoothstep(0.85, 0.25, length(d) * (1.0 + vig));
      c *= mix(1.0, v, vig * 1.6);
      c = mix(c, c * vec3(1.25, 0.6, 0.6), hurt * (1.0 - v) );
      gl_FragColor = vec4(clamp(c, 0.0, 1.0), 1.0);
    }`,
};
import { HALF } from '../shared/maps';
import { ROBOTS } from '../shared/robots';
import { type Game, launch, GRAVITY, LAUNCH_Y, inRect, pitchFor, throwRange } from '../shared/sim';
import type { GameEvent, Robot, Wall } from '../shared/types';
import { makeProp, makeRig, mapModels, rigEvents, updateRig, type RobotRig } from './assets';

export const TEAM_COLORS = [0x2ee6ff, 0xff3aa8];
const ME_COLOR = 0x5aff7a;
const FOE_COLOR = 0xff4a3a;

interface Particle { x: number; y: number; z: number; vx: number; vy: number; vz: number; life: number; max: number; grav: number; size: number; color: THREE.Color }
const MAXP = 700;

interface RobotView {
  rig: RobotRig;
  label: HTMLDivElement;
  hpFill: HTMLDivElement;
  dx: number; dz: number; daim: number;
  type: string; team: number;
  deadT: number; // time since death, -1 alive
  windup: number;
  vx: number; vz: number; // smoothed world velocity
  dy: number;
  wasAir?: boolean;
}

const matCache = new Map<string, THREE.MeshStandardMaterial>();
function mat(color: number, emissive = 0, opts: Partial<THREE.MeshStandardMaterialParameters> = {}) {
  const key = `${color}|${emissive}|${JSON.stringify(opts)}`;
  let m = matCache.get(key);
  if (!m) {
    m = new THREE.MeshStandardMaterial({ color, emissive, emissiveIntensity: emissive ? 1.4 : 0, roughness: 0.6, metalness: 0.2, ...opts });
    matCache.set(key, m);
  }
  return m;
}

// Which Blender prop dresses each wall kind.
const PROP_FOR: Record<string, string> = {
  crate: 'crate', barrel: 'barrel', scrap: 'scrap', crystal: 'crystal', icewall: 'icewall', low: 'lowwall',
  vent: 'vent', ac: 'ac', pillar: 'pillar', ruinwall: 'ruinwall', rock: 'rock', temp: 'crate',
};

export class Renderer {
  renderer: THREE.WebGLRenderer;
  scene = new THREE.Scene();
  camera: THREE.PerspectiveCamera;
  mobile: boolean;
  world = new THREE.Group();
  robots = new Map<number, RobotView>();
  orbs = new Map<number, { m: THREE.Mesh; glow: THREE.Sprite; shadow: THREE.Mesh; x: number; y: number; z: number }>();
  pickups: THREE.Object3D[] = [];
  tempWalls: THREE.Object3D[] = [];
  tempKey = '';
  wallMeshes: THREE.Object3D[] = [];
  colBoxes: { x0: number; x1: number; z0: number; z1: number; h: number }[] = [];
  particles: Particle[] = [];
  pmesh = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(0.5, 0), new THREE.MeshBasicMaterial({ toneMapped: false }), MAXP);
  arc: THREE.Line;
  arcMat: THREE.LineBasicMaterial;
  landRing: THREE.Mesh;
  lavaMats: THREE.MeshStandardMaterial[] = [];
  conveyorTex: THREE.Texture[] = [];
  labels: HTMLElement;
  shake = 0;
  meId = 0;
  mode = 'ffa';
  myTeam = -1;
  warnMarks: { m: THREE.Mesh; until: number }[] = [];
  clock = 0;
  sun!: THREE.DirectionalLight;
  freeze = 0; kick = 0;
  splats: { o: THREE.Object3D; born: number }[] = [];
  pmrem!: THREE.PMREMGenerator;
  roomEnv!: THREE.Texture;
  skyEnv = new Map<string, THREE.Texture>();
  aimYaw = 0; aimPitch = 0.3; aimLocked = false;
  camYaw = 0;
  camPitch = -0.18;
  camTarget = new THREE.Vector3();
  camDist = 4.4;
  ray = new THREE.Raycaster();
  glowTex: THREE.Texture;

  constructor(canvas: HTMLCanvasElement, labels: HTMLElement) {
    this.mobile = matchMedia('(pointer: coarse)').matches;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: !this.mobile, powerPreference: 'high-performance' });
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.pmrem = new THREE.PMREMGenerator(this.renderer);
    this.roomEnv = this.pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    this.scene.environment = this.roomEnv;
    this.camera = new THREE.PerspectiveCamera(68, 1, 0.1, 400);
    this.labels = labels;
    this.scene.add(this.world);
    this.pmesh.frustumCulled = false; this.pmesh.count = 0;
    this.pmesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.pmesh.setColorAt(0, new THREE.Color());
    this.scene.add(this.pmesh);
    this.arcMat = new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.5, depthWrite: false });
    this.arc = new THREE.Line(new THREE.BufferGeometry().setFromPoints(Array.from({ length: 48 }, () => new THREE.Vector3())), this.arcMat);
    this.arc.frustumCulled = false;
    this.landRing = new THREE.Mesh(new THREE.RingGeometry(0.45, 0.7, 28), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.7, depthWrite: false }));
    this.landRing.rotation.x = -Math.PI / 2;
    this.glowTex = makeGlowTexture();
    this.setupPost();
    this.resize();
    addEventListener('resize', () => this.resize());
  }

  // ---------- menu showcase: the chosen fighter on a snowy stage ----------
  showcaseType = 'bolt';
  quality: 'low' | 'high' = 'high';
  sc: { scene: THREE.Scene; cam: THREE.PerspectiveCamera; rigs: Map<string, RobotRig>; cur: RobotRig | null; curType: string; t: number; pop: number; nextAct: number; snow: THREE.Points } | null = null;

  setQuality(q: 'low' | 'high') {
    this.quality = q;
    this.renderer.shadowMap.enabled = q === 'high';
    this.applyScale();
    this.composer?.dispose(); this.setupPost();
    this.resize();
  }

  private ensureShowcase() {
    if (this.sc) return this.sc;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0b1220);
    scene.fog = new THREE.Fog(0xc8d4e0, 18, 58);
    scene.environment = this.roomEnv;
    const cam = new THREE.PerspectiveCamera(32, 1, 0.1, 500);
    const hemi = new THREE.HemisphereLight(0xcfe6ff, 0x2a3040, 0.7);
    const key = new THREE.DirectionalLight(0xfff2e0, 2.6); key.position.set(4, 7, 5); key.castShadow = true;
    key.shadow.mapSize.set(1024, 1024); Object.assign(key.shadow.camera, { left: -3, right: 3, top: 3, bottom: -3, near: 1, far: 20 }); key.shadow.bias = -0.0005;
    const rim = new THREE.DirectionalLight(0x8fd8ff, 2.2); rim.position.set(-5, 4, -6);
    scene.add(hemi, key, rim);
    const sm = snowMat();
    const groundMat = new THREE.MeshStandardMaterial({ map: sm.map, normalMap: sm.normalMap, color: 0xeef4ff, roughness: 0.9 });
    groundMat.map = sm.map!.clone(); groundMat.map.wrapS = groundMat.map.wrapT = THREE.RepeatWrapping; groundMat.map.repeat.set(10, 10);
    groundMat.normalMap = sm.normalMap!.clone(); groundMat.normalMap.wrapS = groundMat.normalMap.wrapT = THREE.RepeatWrapping; groundMat.normalMap.repeat.set(10, 10);
    const ground = new THREE.Mesh(new THREE.CircleGeometry(60, 64), groundMat);
    ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; ground.name = 'stage';
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.95, 1.05, 64), new THREE.MeshBasicMaterial({ color: 0xffcf3f, transparent: true, opacity: 0.65, depthWrite: false }));
    ring.rotation.x = -Math.PI / 2; ring.position.y = 0.01; ring.name = 'ring';
    scene.add(ground, ring);
    // drifting snowflakes
    const n = 900, pos = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) { pos[i * 3] = (Math.random() - 0.5) * 24; pos[i * 3 + 1] = Math.random() * 10; pos[i * 3 + 2] = (Math.random() - 0.5) * 20 - 2; }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const snow = new THREE.Points(g, new THREE.PointsMaterial({ color: 0xffffff, size: 0.05, map: this.glowTex, transparent: true, depthWrite: false, opacity: 0.9 }));
    scene.add(snow);
    this.sc = { scene, cam, rigs: new Map(), cur: null, curType: '', t: 0, pop: 1, nextAct: 3, snow };
    return this.sc;
  }

  setShowcaseBackdrop(id: string) {
    const sc = this.ensureShowcase();
    const mm = mapModels.get(id);
    if (mm?.sky) {
      sc.scene.background = mm.sky; sc.scene.backgroundBlurriness = 0.03; sc.scene.backgroundIntensity = 0.9;
      sc.scene.environment = this.skyEnvFor(id, mm.sky);
      sc.scene.environmentIntensity = 0.7;
    }
  }

  /** During the loading screen: build every map's sky lighting and push all textures to the GPU, so matches start without hitches. */
  prewarmShowcase() {
    for (const [id, mm] of mapModels) {
      if (mm.sky) { this.skyEnvFor(id, mm.sky); this.renderer.initTexture(mm.sky); }
      mm.scene.traverse((o) => {
        const m = (o as THREE.Mesh).material as THREE.MeshStandardMaterial | undefined;
        if (!m) return;
        for (const t of [m.map, m.normalMap, m.roughnessMap, m.metalnessMap, m.aoMap, m.emissiveMap]) if (t) this.renderer.initTexture(t);
      });
    }
  }

  skyEnvFor(id: string, sky: THREE.Texture) {
    let e = this.skyEnv.get(id);
    if (!e) { e = this.pmrem.fromEquirectangular(sky).texture; this.skyEnv.set(id, e); }
    return e;
  }

  renderShowcase(dt: number) {
    const sc = this.ensureShowcase();
    sc.t += dt;
    const type = this.showcaseType;
    if (sc.curType !== type) {
      let rig = sc.rigs.get(type);
      if (!rig) {
        try { rig = makeRig(type as never, 0xffcf3f); } catch { rig = undefined; }
        if (rig) { rig.root.traverse((o) => { o.castShadow = true; o.frustumCulled = false; }); sc.rigs.set(type, rig); }
      }
      if (rig) {
        if (sc.cur) sc.scene.remove(sc.cur.root);
        sc.scene.add(rig.root); sc.cur = rig; sc.curType = type; sc.pop = 0; sc.nextAct = sc.t + 2.5;
        rigEvents.respawn(rig);
      }
    }
    const rig = sc.cur;
    if (rig) {
      sc.pop = Math.min(1, sc.pop + dt * 3.5);
      const e = 1 - Math.pow(1 - sc.pop, 3);
      rig.root.scale.setScalar(0.85 + 0.15 * e);
      rig.root.position.y = (1 - e) * 0.25;
      // slow showcase turn that settles facing the camera, plus a gentle look-around
      rig.root.rotation.y = (1 - e) * 1.2 + Math.sin(sc.t * 0.45) * 0.35;
      // now and then show off a wind-up and throw
      let wind = 0;
      const k = sc.t - sc.nextAct;
      if (k > 0 && k < 0.7) wind = k / 0.7;
      else if (k >= 0.7) { rigEvents.throw(rig); sc.nextAct = sc.t + 5 + Math.random() * 3; }
      updateRig(rig, dt, 0, 0, wind);
    }
    const ring = sc.scene.getObjectByName('ring') as THREE.Mesh;
    (ring.material as THREE.MeshBasicMaterial).opacity = 0.45 + 0.25 * Math.sin(sc.t * 2.5);
    const p = sc.snow.geometry.getAttribute('position') as THREE.BufferAttribute;
    for (let i = 0; i < p.count; i++) {
      let y = p.getY(i) - dt * (0.5 + (i % 7) * 0.08);
      if (y < 0) y += 10;
      p.setY(i, y); p.setX(i, p.getX(i) + Math.sin(sc.t + i) * dt * 0.15);
    }
    p.needsUpdate = true;
    // camera frames the fighter in the middle of the screen, slight breathing drift
    const w = innerWidth, h = innerHeight;
    sc.cam.aspect = w / h;
    sc.cam.fov = w < h ? 46 : 30;
    sc.cam.updateProjectionMatrix();
    const d = w < h ? 6.4 : 6.0;
    sc.cam.position.set(Math.sin(sc.t * 0.2) * 0.3, 1.35 + Math.sin(sc.t * 0.3) * 0.05, d);
    sc.cam.lookAt(0, 0.98, 0);
    this.renderer.render(sc.scene, sc.cam);
  }

  composer: EffectComposer | null = null;
  bloom!: UnrealBloomPass;
  grade!: ShaderPass;
  renderPass!: RenderPass;
  setupPost() {
    const w = innerWidth, h = innerHeight;
    const rt = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, samples: this.mobile ? 0 : 2 });
    const c = new EffectComposer(this.renderer, rt);
    this.renderPass = new RenderPass(this.scene, this.camera);
    c.addPass(this.renderPass);
    this.bloom = new UnrealBloomPass(new THREE.Vector2(w / 2, h / 2), 0.32, 0.45, 1.0);
    c.addPass(this.bloom);
    c.addPass(new OutputPass());
    this.grade = new ShaderPass(GradeShader);
    c.addPass(this.grade);
    this.composer = c;
  }

  /** Dynamic resolution: render scale chosen by the frame-time governor, on top of a device cap. */
  scale = 1;
  basePR() { return Math.min(devicePixelRatio, this.quality === 'low' ? 1 : this.mobile ? 1.25 : 1.5); }
  applyScale() {
    const pr = Math.max(0.5, this.basePR() * this.scale);
    if (Math.abs(this.renderer.getPixelRatio() - pr) > 0.01) {
      this.renderer.setPixelRatio(pr);
      this.renderer.setSize(innerWidth, innerHeight, false);
      this.composer?.setPixelRatio(pr);
      this.composer?.setSize(innerWidth, innerHeight);
    }
  }
  private gov = { t: 0, n: 0, good: 0, last: 0 };
  /** Keeps the frame rate up on any GPU: lowers resolution when frames are slow, raises it back when there is headroom. */
  governor() {
    const now = performance.now(), g = this.gov;
    const ms = g.last ? now - g.last : 0; g.last = now;
    if (!ms || ms > 250 || document.hidden) return;
    g.t += ms; g.n++;
    if (g.t < 1000) return;
    const avg = g.t / g.n; g.t = 0; g.n = 0;
    if (avg > 19 && this.scale > 0.55) { this.scale = Math.max(0.55, this.scale - (avg > 30 ? 0.15 : 0.08)); g.good = 0; this.applyScale(); }
    else if (avg > 26 && this.quality === 'high' && this.scale <= 0.56) { this.setQuality('low'); this.scale = 0.8; this.applyScale(); }
    else if (avg < 13.5) { if (++g.good >= 3 && this.scale < 1) { this.scale = Math.min(1, this.scale + 0.05); g.good = 0; this.applyScale(); } }
    else g.good = 0;
  }

  resize() {
    const w = innerWidth, h = innerHeight;
    this.renderer.setPixelRatio(Math.max(0.5, this.basePR() * this.scale));
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.fov = w < h ? 80 : 66;
    this.camera.updateProjectionMatrix();
    this.composer?.setSize(w, h);
    this.composer?.setPixelRatio(this.renderer.getPixelRatio());
  }

  clear() {
    this.scene.remove(this.world);
    this.world = new THREE.Group();
    this.scene.add(this.world);
    this.warm = false;
    this.robots.forEach((r) => r.label.remove());
    this.robots.clear();
    this.orbs.clear();
    this.pickups = [];
    this.tempWalls = [];
    this.tempKey = '';
    this.wallMeshes = [];
    this.particles = [];
    this.splats = [];
    this.lavaMats = [];
    this.conveyorTex = [];
    this.warnMarks = [];
    this.scene.children.filter((c) => (c as THREE.Light).isLight).forEach((l) => this.scene.remove(l));
  }

  buildMap(g: Game) {
    this.clear();
    const m = g.map;
    const real = mapModels.get(m.id);
    if (real?.sky) {
      this.scene.background = real.sky;
      this.scene.backgroundIntensity = m.id === 'magma' ? 0.22 : m.id === 'neon' ? 0.7 : 1;
      this.scene.environmentIntensity = m.id === 'magma' ? 0.5 : 1;
      let env = this.skyEnv.get(m.id);
      if (!env) { env = this.pmrem.fromEquirectangular(real.sky).texture; this.skyEnv.set(m.id, env); }
      this.scene.environment = env;
      this.scene.fog = new THREE.Fog(m.fog, 70, 320);
    } else {
      this.scene.environment = this.roomEnv;
      this.scene.backgroundIntensity = 1; this.scene.environmentIntensity = 1;
      this.scene.background = new THREE.Color(m.sky);
      this.scene.fog = new THREE.Fog(m.fog, 40, 140);
      this.world.add(skyDome(m.sky, m.fog));
    }
    // photo-real maps get light from their HDRI sky; keep direct light neutral so textures keep their colour
    this.scene.add(new THREE.HemisphereLight(real ? 0xffffff : m.light, real ? 0x6a6560 : m.ambient, real ? 0.35 : 1.1));
    this.sun = new THREE.DirectionalLight(real ? new THREE.Color(m.light).lerp(new THREE.Color(0xffffff), 0.6) : m.light, real ? 2.4 : 2.6);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(this.mobile ? 1024 : 2048, this.mobile ? 1024 : 2048);
    const sc = this.sun.shadow.camera as THREE.OrthographicCamera;
    sc.left = -24; sc.right = 24; sc.top = 24; sc.bottom = -24; sc.near = 1; sc.far = 120;
    this.sun.shadow.bias = -0.0006;
    this.sun.shadow.normalBias = 0.03;
    this.scene.add(this.sun, this.sun.target);

    this.realMap = !!real;
    if (real) this.world.add(real.scene.clone());
    // Ground
    if (!real) {
    const tex = groundTexture(m.ground, m.groundAlt, m.accent);
    tex.repeat.set(10, 10);
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(HALF * 2, HALF * 2), new THREE.MeshStandardMaterial({ map: tex, roughness: 0.85, metalness: 0.05 }));
    ground.rotation.x = -Math.PI / 2;
    ground.receiveShadow = true;
    this.world.add(ground);
    const outerTex = groundTexture(m.groundAlt, m.groundAlt, m.groundAlt);
    outerTex.repeat.set(40, 40);
    const outer = new THREE.Mesh(new THREE.PlaneGeometry(500, 500), new THREE.MeshStandardMaterial({ map: outerTex, roughness: 1 }));
    outer.rotation.x = -Math.PI / 2;
    outer.position.y = -0.02;
    outer.receiveShadow = true;
    this.world.add(outer);

    // Arena fence
    const fenceM = mat(m.wallColor, 0, { roughness: 0.7, metalness: 0.4 });
    const glowM = mat(m.accent, m.accent);
    for (const [x, z, w, d] of [[0, HALF + 0.4, HALF * 2 + 1.6, 0.8], [0, -HALF - 0.4, HALF * 2 + 1.6, 0.8], [HALF + 0.4, 0, 0.8, HALF * 2], [-HALF - 0.4, 0, 0.8, HALF * 2]]) {
      const b = new THREE.Mesh(new THREE.BoxGeometry(w, 1.6, d), fenceM);
      b.position.set(x, 0.8, z);
      b.castShadow = b.receiveShadow = true;
      const t = new THREE.Mesh(new THREE.BoxGeometry(w + 0.02, 0.08, d + 0.02), glowM);
      t.position.y = 0.8;
      b.add(t);
      this.world.add(b);
      this.wallMeshes.push(b);
    }
    }

    // Zones
    for (const zn of g.zones) {
      if (zn.kind === 'bush') {
        const grp = new THREE.Group();
        const n = Math.ceil((zn.w * zn.d) / 1.6);
        const leaf = mat(0x2f7a25, 0, { roughness: 0.95, metalness: 0, flatShading: true });
        const leaf2 = mat(0x3f9a30, 0, { roughness: 0.95, metalness: 0, flatShading: true });
        for (let i = 0; i < n; i++) {
          const s = 0.55 + Math.random() * 0.55;
          const b = new THREE.Mesh(new THREE.IcosahedronGeometry(s, 0), i % 2 ? leaf : leaf2);
          b.position.set(zn.x + (Math.random() - 0.5) * zn.w, s * 0.9 + Math.random() * 0.6, zn.z + (Math.random() - 0.5) * zn.d);
          b.rotation.set(Math.random(), Math.random(), Math.random());
          b.castShadow = true;
          grp.add(b);
        }
        this.world.add(grp);
        continue;
      }
      let material: THREE.Material;
      if (zn.kind === 'ice') material = new THREE.MeshStandardMaterial({ color: 0xc8f2ff, roughness: 0.03, metalness: 0.3, transparent: true, opacity: 0.85 });
      else if (zn.kind === 'lava') {
        const lt = lavaTexture();
        const lm = new THREE.MeshStandardMaterial({ map: lt, emissiveMap: lt, color: 0xffffff, emissive: 0xff5010, emissiveIntensity: 1.6 });
        this.lavaMats.push(lm);
        this.conveyorTex.push(lt);
        material = lm;
      } else {
        const t2 = conveyorTexture();
        const along = Math.abs(zn.px ?? 0) >= Math.abs(zn.pz ?? 0);
        t2.repeat.set(along ? zn.w / 2 : zn.d / 2, 1);
        if ((zn.px ?? 0) < 0) t2.repeat.x *= -1;
        this.conveyorTex.push(t2);
        material = new THREE.MeshStandardMaterial({ map: t2, metalness: 0.5, roughness: 0.5 });
      }
      const p = new THREE.Mesh(new THREE.PlaneGeometry(zn.w, zn.d), material);
      p.rotation.x = -Math.PI / 2;
      p.position.set(zn.x, zn.kind === 'lava' ? 0.03 : 0.02, zn.z);
      p.receiveShadow = true;
      this.world.add(p);
      if (zn.kind === 'lava') {
        const light = new THREE.PointLight(0xff5a1a, 12, 9, 1.6);
        light.position.set(zn.x, 1.2, zn.z);
        this.world.add(light);
      }
    }

    if (!real) for (const w of g.walls) { const o = this.wallObject(w, g); this.world.add(o); this.wallMeshes.push(o); }

    // Pickups
    for (const p of g.pickups) {
      const grp = new THREE.Group();
      let o: THREE.Mesh;
      if (p.kind === 'repair') {
        const gm = mat(0x4aff6a, 0x2aaa3a);
        o = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.22, 0.22), gm);
        o.add(new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.7, 0.22), gm));
      } else if (p.kind === 'overcharge') o = new THREE.Mesh(new THREE.OctahedronGeometry(0.45), mat(0xffa02a, 0xff7a00));
      else o = new THREE.Mesh(new THREE.TorusGeometry(0.4, 0.1, 8, 20), mat(0x5ab0ff, 0x2a7aff));
      o.position.y = 1.1;
      grp.add(o);
      const pad = new THREE.Mesh(new THREE.CylinderGeometry(0.9, 1.05, 0.14, 20), mat(0x2a2a36, 0, { metalness: 0.8, roughness: 0.3 }));
      pad.position.y = 0.07;
      pad.receiveShadow = true;
      grp.add(pad);
      const ring = new THREE.Mesh(new THREE.TorusGeometry(0.95, 0.04, 6, 32), mat(0xffffff, 0xffffff));
      ring.rotation.x = Math.PI / 2; ring.position.y = 0.15;
      grp.add(ring);
      grp.position.set(p.x, 0, p.z);
      this.world.add(grp);
      this.pickups.push(grp);
    }

    for (const v of g.map.erupts ?? []) {
      const vent = new THREE.Mesh(new THREE.CylinderGeometry(1.2, 1.7, 0.45, 12), mat(0x2a1a14, 0x501000));
      vent.position.set(v.x, 0.22, v.z);
      vent.receiveShadow = true;
      this.world.add(vent);
    }
    if (!real) this.decorate(g);
    this.colBoxes = g.walls.map((w) => ({ x0: w.x - w.w / 2, x1: w.x + w.w / 2, z0: w.z - w.d / 2, z1: w.z + w.d / 2, h: w.h }));
    const F = HALF + 0.8;
    this.colBoxes.push({ x0: -F, x1: F, z0: HALF, z1: F, h: 1.6 }, { x0: -F, x1: F, z0: -F, z1: -HALF, h: 1.6 }, { x0: HALF, x1: F, z0: -F, z1: F, h: 1.6 }, { x0: -F, x1: -HALF, z0: -F, z1: F, h: 1.6 });
    this.batchStatic();
  }

  /** Distance along a ray to the first wall box, or Infinity. */
  rayWalls(o: THREE.Vector3, d: THREE.Vector3, far: number) {
    let best = far;
    for (const b of this.colBoxes) {
      let t0 = 0, t1 = best;
      const ax: [number, number, number, number][] = [[o.x, d.x, b.x0, b.x1], [o.y, d.y, 0, b.h], [o.z, d.z, b.z0, b.z1]];
      let ok = true;
      for (const [p, v, lo, hi] of ax) {
        if (Math.abs(v) < 1e-8) { if (p < lo || p > hi) { ok = false; break; } continue; }
        let ta = (lo - p) / v, tb = (hi - p) / v;
        if (ta > tb) [ta, tb] = [tb, ta];
        t0 = Math.max(t0, ta); t1 = Math.min(t1, tb);
        if (t0 > t1) { ok = false; break; }
      }
      if (ok && t0 < best) best = t0;
    }
    return best;
  }

  /** Merge every static mesh of the map into one mesh per material (hundreds of draw calls -> a few dozen). */
  batchStatic() {
    const skip = new Set<THREE.Object3D>();
    for (const p of this.pickups) p.traverse((o) => skip.add(o));
    this.world.updateMatrixWorld(true);
    const groups = new Map<string, { mat: THREE.Material; cast: boolean; recv: boolean; geos: THREE.BufferGeometry[]; uv: boolean }>();
    const victims: THREE.Mesh[] = [];
    this.world.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!m.isMesh || skip.has(m) || Array.isArray(m.material) || (m.material as THREE.Material).type === 'ShaderMaterial') return;
      const mat = m.material as THREE.MeshStandardMaterial;
      const uv = !!(mat.map || mat.emissiveMap);
      const key = mat.uuid + (m.castShadow ? 'c' : '') + (m.receiveShadow ? 'r' : '');
      const src = m.geometry.index ? m.geometry.toNonIndexed() : m.geometry;
      const g = new THREE.BufferGeometry();
      for (const name of uv ? ['position', 'normal', 'uv'] : ['position', 'normal']) {
        const a = src.getAttribute(name);
        if (!a) return;
        const n = a.itemSize, arr = new Float32Array(a.count * n);
        for (let i = 0; i < a.count; i++) for (let k = 0; k < n; k++) arr[i * n + k] = a.getComponent(i, k);
        g.setAttribute(name, new THREE.BufferAttribute(arr, n));
      }
      g.applyMatrix4(m.matrixWorld);
      let e = groups.get(key);
      if (!e) { e = { mat, cast: m.castShadow, recv: m.receiveShadow, geos: [], uv }; groups.set(key, e); }
      e.geos.push(g);
      victims.push(m);
    });
    for (const m of victims) m.parent?.remove(m);
    for (const { mat, cast, recv, geos } of groups.values()) {
      for (let i = 0; i < geos.length; i += 400) {
        const merged = mergeGeometries(geos.slice(i, i + 400), false);
        if (!merged) continue;
        merged.computeBoundingSphere();
        const mesh = new THREE.Mesh(merged, mat);
        mesh.castShadow = cast; mesh.receiveShadow = recv;
        mesh.matrixAutoUpdate = false;
        this.world.add(mesh);
      }
    }
  }

  /** Build a wall from Blender props, scaled to the collision box; long walls are tiled. */
  wallObject(w: Wall, g: Game): THREE.Object3D {
    const name = PROP_FOR[w.kind] ?? 'crate';
    const grp = new THREE.Group();
    const long = Math.max(w.w, w.d), short = Math.min(w.w, w.d);
    const n = long / short > 2.2 ? Math.round(long / Math.max(short, 1.4)) : 1;
    const alongX = w.w >= w.d;
    for (let i = 0; i < n; i++) {
      const p = makeProp(name);
      if (!p) break;
      const segW = alongX ? w.w / n : w.w, segD = alongX ? w.d : w.d / n;
      p.scale.set(segW, w.h, segD); // props are 1x1x1, base at y=0 (Blender z-up -> y-up)
      const off = (i + 0.5) / n - 0.5;
      p.position.set(alongX ? off * w.w : 0, 0, alongX ? 0 : off * w.d);
      if (name === 'barrel' || name === 'pillar' || name === 'crystal' || name === 'rock') p.rotation.y = Math.random() * Math.PI * 2;
      grp.add(p);
    }
    if (!grp.children.length) {
      const b = new THREE.Mesh(new THREE.BoxGeometry(w.w, w.h, w.d), mat(g.map.wallColor));
      b.position.y = w.h / 2;
      grp.add(b);
    }
    grp.position.set(w.x, 0, w.z);
    grp.traverse((o) => { if ((o as THREE.Mesh).isMesh) { o.castShadow = true; o.receiveShadow = true; } });
    return grp;
  }

  decorate(g: Game) {
    const m = g.map;
    const rand = mulberry(m.id.length * 999 + m.id.charCodeAt(0));
    const place = (n: number, minD: number, maxD: number, f: (i: number) => THREE.Object3D | null) => {
      for (let i = 0; i < n; i++) {
        const a = rand() * Math.PI * 2;
        const d = HALF + minD + rand() * (maxD - minD);
        const o = f(i);
        if (!o) continue;
        o.position.x += Math.cos(a) * d;
        o.position.z += Math.sin(a) * d;
        o.rotation.y = rand() * Math.PI * 2;
        this.world.add(o);
      }
    };
    const prop = (name: string, sx: number, sy: number, sz = sx) => { const p = makeProp(name); if (p) p.scale.set(sx, sy, sz); return p; };
    switch (m.id) {
      case 'rustyard':
        place(26, 4, 30, () => prop('scrap', 3 + rand() * 4, 2 + rand() * 4));
        place(14, 6, 30, () => prop('crate', 2.5, 2.5));
        place(12, 15, 45, () => { const h = 10 + rand() * 18; const o = new THREE.Mesh(new THREE.CylinderGeometry(1.2, 1.8, h, 10), mat(0x5a3a2a, 0, { metalness: 0.6 })); o.position.y = h / 2; return o; });
        break;
      case 'frostbyte':
        place(40, 3, 40, () => prop('crystal', 2 + rand() * 4, 3 + rand() * 7));
        place(14, 8, 40, () => prop('icewall', 4 + rand() * 4, 2 + rand() * 3));
        break;
      case 'neon': {
        const win = windowTexture();
        place(40, 6, 45, (i) => {
          const h = 14 + rand() * 40, w = 6 + rand() * 6;
          const o = new THREE.Mesh(new THREE.BoxGeometry(w, h, w), new THREE.MeshStandardMaterial({ color: 0x1a1a2e, emissive: 0xffffff, emissiveMap: win, emissiveIntensity: 0.9, roughness: 0.6, metalness: 0.4 }));
          o.position.y = h / 2 - 12;
          const sign = new THREE.Mesh(new THREE.BoxGeometry(w + 0.2, 0.6, w + 0.2), mat(i % 2 ? 0xff3ad0 : 0x3ad0ff, i % 2 ? 0xff3ad0 : 0x3ad0ff));
          sign.position.y = h / 2 - 2 - rand() * 6;
          o.add(sign);
          return o;
        });
        place(12, 2, 8, () => prop('vent', 2, 1.6));
        break;
      }
      case 'ruins':
        place(50, 3, 40, () => prop('tree', 3 + rand() * 3, 4 + rand() * 5));
        place(10, 3, 20, () => prop('pillar', 1.6, 3 + rand() * 3));
        place(8, 4, 20, () => prop('ruinwall', 5, 2.5, 1.2));
        break;
      case 'magma':
        place(30, 3, 40, () => prop('basalt', 2 + rand() * 4, 4 + rand() * 10));
        place(24, 3, 40, () => prop('rock', 2 + rand() * 4, 1.5 + rand() * 3));
        break;
    }
  }

  teamColor(r: Robot): number {
    if (this.mode === 'tdm') return TEAM_COLORS[r.team] ?? 0xffffff;
    return r.id === this.meId ? ME_COLOR : FOE_COLOR;
  }

  ensureRobot(r: Robot) {
    let v = this.robots.get(r.id);
    if (v && (v.type !== r.type || v.team !== r.team)) {
      this.world.remove(v.rig.root);
      v.label.remove();
      this.robots.delete(r.id);
      v = undefined;
    }
    if (v) return v;
    const color = this.teamColor(r);
    const rig = makeRig(r.type, color);
    this.world.add(rig.root);
    const label = document.createElement('div');
    label.className = 'nametag' + (r.id === this.meId ? ' me' : '');
    label.innerHTML = `<span></span><div class="hpbar"><div></div></div>`;
    (label.firstChild as HTMLElement).textContent = r.name;
    label.style.setProperty('--c', '#' + color.toString(16).padStart(6, '0'));
    this.labels.appendChild(label);
    v = { rig, label, hpFill: label.querySelector('.hpbar div') as HTMLDivElement, dx: r.x, dz: r.z, daim: r.aim, type: r.type, team: r.team, deadT: r.alive ? -1 : 9, windup: 0, vx: 0, vz: 0, dy: r.y };
    if (!r.alive) rigEvents.death(rig);
    this.robots.set(r.id, v);
    return v;
  }

  handleEvents(events: GameEvent[], g: Game) {
    for (const e of events) {
      switch (e.kind) {
        case 'throw': {
          const v = this.robots.get(e.a!); if (v) rigEvents.throw(v.rig);
          if (e.a === this.meId) { this.shake = Math.max(this.shake, e.s === 'big' ? 0.12 : 0.06); this.fovPunch = e.s === 'big' ? 3 : 1.6; }
          break;
        }
        case 'splash': this.snowBurst(e.x, e.y ?? 0.1, e.z, e.s === 'big' ? 1.5 : 1); this.splat(g, e.x, e.y ?? 0, e.z, e.s === 'big' ? 1.4 : 1); break;
        case 'hit': {
          const t = g.robots.get(e.b!);
          this.snowBurst(e.x, (t?.y ?? 0) + 1.3, e.z, 1.2);
          const v = this.robots.get(e.b!); if (v) { rigEvents.hit(v.rig); v.rig.flash = 1; }
          const heavy = Number((e.s ?? '').split(' ')[0]) >= 45 || (e.s ?? '').includes('head');
          if (e.b === this.meId) { this.shake = heavy ? 0.45 : 0.3; this.freeze = heavy ? 0.09 : 0.05; }
          if (e.a === this.meId) { this.freeze = heavy ? 0.08 : 0.04; this.kick = heavy ? 1 : 0.5; }
          break;
        }
        case 'kill': {
          this.burst(e.x, 1.2, e.z, 0xffc040, 40, 9);
          const v = this.robots.get(e.b!);
          if (v) {
            v.deadT = 0;
            const k = g.robots.get(e.a!), t = g.robots.get(e.b!);
            let dx = 0, dz = 0;
            if (k && t) { dx = t.x - k.x; dz = t.z - k.z; const l = Math.hypot(dx, dz) || 1; dx /= l; dz /= l; }
            rigEvents.death(v.rig, dx, dz, k && t ? 5.5 + Math.random() * 2.5 : 0);
          }
          if (e.b === this.meId) this.shake = 0.5;
          break;
        }
        case 'pickup': this.burst(e.x, 1, e.z, e.s === 'repair' ? 0x4aff6a : e.s === 'shield' ? 0x5ab0ff : 0xffa02a, 18, 5); break;
        case 'dash': { this.burst(e.x, 0.4, e.z, 0xcccccc, 8, 3); const v = this.robots.get(e.a!); if (v) rigEvents.dash(v.rig); break; }
        case 'special': this.burst(e.x, 1.2, e.z, 0xffffff, 22, 6); break;
        case 'erupt':
          if (e.s === 'warn') {
            const mk = new THREE.Mesh(new THREE.RingGeometry(3.2, 3.5, 36), new THREE.MeshBasicMaterial({ color: 0xff3a00, transparent: true, opacity: 0.8 }));
            mk.rotation.x = -Math.PI / 2; mk.position.set(e.x, 0.1, e.z);
            this.world.add(mk);
            this.warnMarks.push({ m: mk, until: this.clock + 1.6 });
          } else this.burst(e.x, 0.5, e.z, 0xff5a10, 50, 12);
          break;
      }
    }
  }

  burst(x: number, y: number, z: number, color: number, n: number, sp: number, grav = 18) {
    if (this.particles.length > MAXP - 20) return;
    const col = new THREE.Color(color).multiplyScalar(1.6);
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2, sv = sp * (0.4 + Math.random() * 0.6);
      const life = 0.4 + Math.random() * 0.4;
      this.particles.push({ x, y, z, vx: Math.cos(a) * sv, vy: Math.random() * sp, vz: Math.sin(a) * sv, life, max: life, grav, size: 0.18, color: col });
    }
  }

  /** Puff of snow: chunks that fall plus fine powder that hangs. */
  snowBurst(x: number, y: number, z: number, k = 1) {
    if (this.particles.length > MAXP - 40) return;
    for (let i = 0; i < 10 * k; i++) {
      const a = Math.random() * Math.PI * 2, sv = 2 + Math.random() * 4 * k;
      this.particles.push({ x, y, z, vx: Math.cos(a) * sv, vy: 1 + Math.random() * 4, vz: Math.sin(a) * sv, life: 0.5 + Math.random() * 0.4, max: 0.9, grav: 16, size: 0.09 + Math.random() * 0.09, color: CHUNK });
    }
    for (let i = 0; i < 12 * k; i++) {
      const a = Math.random() * Math.PI * 2, sv = 0.5 + Math.random() * 1.5;
      this.particles.push({ x, y, z, vx: Math.cos(a) * sv, vy: Math.random() * 1.2, vz: Math.sin(a) * sv, life: 0.6 + Math.random() * 0.5, max: 1.1, grav: 0.5, size: 0.22 + Math.random() * 0.2, color: POWDER });
    }
  }

  /** Snow splat left on the ground or on a wall face; fades out after a few seconds. */
  splat(g: Game, x: number, y: number, z: number, k = 1) {
    const m = new THREE.Mesh(SPLAT_GEO, splatMat());
    m.scale.setScalar((0.6 + Math.random() * 0.5) * k);
    m.rotation.z = Math.random() * Math.PI * 2;
    let placed = false;
    // photo-real maps: collision boxes don't match the rock/prop meshes, so never stick splats to them (they'd float)
    if (y > 0.15 && this.realMap) return;
    if (y > 0.15) {
      for (const w of g.walls) {
        const hx = w.w / 2 + 0.2, hz = w.d / 2 + 0.2;
        if (Math.abs(x - w.x) <= hx && Math.abs(z - w.z) <= hz && y <= w.h + 0.2) {
          const dxp = hx - Math.abs(x - w.x), dzp = hz - Math.abs(z - w.z);
          const top = w.h + 0.2 - y;
          const grp = new THREE.Group();
          if (top < Math.min(dxp, dzp)) { grp.position.set(x, w.h + 0.02, z); grp.rotation.x = -Math.PI / 2; }
          else if (dxp < dzp) { const sx = Math.sign(x - w.x) || 1; grp.position.set(w.x + sx * (w.w / 2 + 0.02), y, z); grp.rotation.y = sx * Math.PI / 2; }
          else { const sz = Math.sign(z - w.z) || 1; grp.position.set(x, y, w.z + sz * (w.d / 2 + 0.02)); grp.rotation.y = sz > 0 ? 0 : Math.PI; }
          grp.add(m); this.world.add(grp); this.splats.push({ o: grp, born: this.clock });
          placed = true; break;
        }
      }
    }
    if (!placed) {
      const grp = new THREE.Group(); grp.position.set(x, 0.03 + Math.random() * 0.01, z); grp.rotation.x = -Math.PI / 2;
      grp.add(m); this.world.add(grp); this.splats.push({ o: grp, born: this.clock });
    }
    while (this.splats.length > 40) { const s0 = this.splats.shift()!; this.world.remove(s0.o); }
  }

  animate(v: RobotView, r: Robot, dt: number, g: Game) {
    v.windup += ((r.charging && r.alive ? 1 : 0) - v.windup) * Math.min(1, dt * 12);
    if (v.deadT >= 0) v.deadT += dt;
    // velocity relative to facing: forward = (cos aim, sin aim), left = (sin aim, -cos aim)
    const ca = Math.cos(v.daim), sa = Math.sin(v.daim);
    const fwd = v.vx * ca + v.vz * sa;
    const left = v.vx * sa - v.vz * ca;
    const air = r.y - g.floorAt(r.x, r.z, 0.6, r.y) > 0.25;
    updateRig(v.rig, dt, fwd, left, v.windup, air, r.slideTime > 0, Math.PI / 2 - v.daim);
    // footsteps exactly when a foot plants in the run cycle; a thud on landing
    const rg = v.rig, a = rg.prevPhase, b = rg.phase;
    if (!air && r.alive && rg.moveW > 0.35 && r.slideTime <= 0) {
      for (const c of rg.contacts) {
        const crossed = b >= a ? (c > a && c <= b) : (c > a || c <= b);
        const crossedBack = b < a && a - b < 0.5 ? (c <= a && c > b) : false;
        if ((crossed && Math.abs(b - a) < 0.5) || crossedBack) this.onStep?.(r, rg.moveW);
      }
    }
    if (v.wasAir && !air && r.alive) this.onLand?.(r);
    v.wasAir = air;
  }
  hurt = 0;
  /** Positions at the previous sim tick, for interpolating between fixed 30 Hz steps. */
  realMap = false;
  fovPunch = 0;
  /** Aim assist state for the input layer: id of the locked enemy, and 0..1 slowdown near targets. */
  aimTargetId = 0;
  aimFriction = 0;
  touchAim = false;
  prevPos = new Map<number, [number, number, number]>();
  alpha = 1;
  interp = false;
  snapPrev(g: Game) {
    for (const r of g.robots.values()) {
      const p = this.prevPos.get(r.id);
      if (p) { p[0] = r.x; p[1] = r.z; p[2] = r.y; } else this.prevPos.set(r.id, [r.x, r.z, r.y]);
    }
  }
  private glowMats = new Map<number, THREE.SpriteMaterial>();
  glowMat(color: number) {
    let m = this.glowMats.get(color);
    if (!m) { m = new THREE.SpriteMaterial({ map: this.glowTex, color, transparent: true, opacity: 0.22, depthWrite: false, blending: THREE.AdditiveBlending }); this.glowMats.set(color, m); }
    return m;
  }
  /** Compile every shader the match will need up front, so the first throw/splat/hit never stalls a frame. */
  warm = false;
  prewarm() {
    this.warm = true;
    const tmp = new THREE.Group();
    const a = new THREE.Mesh(SNOW_GEO, snowMat()); a.castShadow = true;
    const b = new THREE.Mesh(SNOW_BIG, snowMat());
    const sp = new THREE.Mesh(SPLAT_GEO, splatMat());
    const sh = new THREE.Mesh(SHADOW_GEO, SHADOW_MAT);
    tmp.add(a, b, sp, sh, new THREE.Sprite(this.glowMat(0xffffff)));
    tmp.position.copy(this.camera.position);
    this.world.add(tmp);
    try { this.renderer.compile(this.scene, this.camera); } catch { /* best effort */ }
    this.world.remove(tmp);
  }
  postRender(dt: number) {
    this.governor();
    if (!this.composer || this.quality === 'low') { this.renderer.render(this.scene, this.camera); return; }
    const u = this.grade.uniforms;
    u.ca.value = Math.max(0, u.ca.value - dt * 0.08) ;
    if (this.freeze > 0) u.ca.value = Math.max(u.ca.value, 0.012);
    u.hurt.value += (this.hurt - u.hurt.value) * Math.min(1, dt * 4);
    this.composer.render(dt);
  }
  private _pv = new THREE.Vector3();
  project(x: number, y: number, z: number) {
    const v = this._pv.set(x, y, z).project(this.camera);
    if (v.z > 1) return null;
    return { x: (v.x * 0.5 + 0.5) * innerWidth, y: (-v.y * 0.5 + 0.5) * innerHeight };
  }
  onStep?: (r: Robot, k: number) => void;
  onLand?: (r: Robot) => void;

  /**
   * What you aim at is what you hit: cast a ray through the crosshair, find the enemy,
   * wall or ground under it, then pick the throw direction and lob angle that land there.
   */
  stick: { manual: boolean; dx: number; dy: number; frac: number } | null = null;
  /** Lead a moving target: iterate flight time -> predicted spot -> pitch. */
  leadAim(me: Robot, mv: RobotView, target: RobotView) {
    const c = me.freeCharges > 0 ? 1 : me.charging ? me.charge : 0;
    const launchOff = ROBOTS[me.type].radius + 0.3;
    const sx = mv.dx, sz = mv.dz;
    let px = target.dx, pz = target.dz;
    for (let i = 0; i < 3; i++) {
      const dd = Math.max(0.5, Math.hypot(px - sx, pz - sz) - launchOff);
      const p = pitchFor(dd, c);
      const ft = throwRange(c, p).time * 0.9;
      px = target.dx + target.vx * ft * 0.6; pz = target.dz + target.vz * ft * 0.6;
      this.aimPitch = p;
    }
    this.aimYaw = Math.atan2(pz - sz, px - sx);
  }
  /** Touch throw stick: tap = best target automatically; drag = direction + distance, snapped onto enemies near that line. */
  stickAim(g: Game, me: Robot, mv: RobotView) {
    const st = this.stick!;
    const sx = mv.dx, sz = mv.dz;
    let yaw = this.camYaw, dist = 14;
    if (st.manual) { yaw = this.camYaw + Math.atan2(st.dx, -st.dy); dist = 3 + st.frac * 27; }
    let best: RobotView | null = null, bid = 0, bs = 1e9;
    for (const r of g.robots.values()) {
      if (!r.alive || r.id === me.id || !g.isEnemy(me, r)) continue;
      const v = this.robots.get(r.id);
      if (!v || !v.rig.root.visible) continue;
      const dx = v.dx - sx, dz = v.dz - sz, d = Math.hypot(dx, dz);
      if (d > 32 || d < 0.5) continue;
      const ang = Math.abs(Math.atan2(Math.sin(Math.atan2(dz, dx) - yaw), Math.cos(Math.atan2(dz, dx) - yaw)));
      const o = new THREE.Vector3(sx, 1.4, sz), n = new THREE.Vector3(dx / d, 0, dz / d);
      if (this.rayWalls(o, n, d) < d - 0.8) continue;
      let score: number;
      if (st.manual) { if (ang > 0.12 + Math.atan(0.6 / d)) continue; score = ang * 30 + Math.abs(d - dist) * 0.3; }
      else { if (ang > 0.9 || d > 22) continue; score = d + ang * 12; }
      if (score < bs) { bs = score; best = v; bid = r.id; }
    }
    this.aimTargetId = bid; this.aimLocked = !!best; this.aimFriction = 0;
    if (best) { this.leadAim(me, mv, best); return; }
    const c = me.freeCharges > 0 ? 1 : me.charging ? me.charge : 0;
    this.aimYaw = yaw;
    this.aimPitch = pitchFor(Math.max(0.5, dist - ROBOTS[me.type].radius - 0.3), c);
  }

  computeAim(g: Game, me: Robot | undefined, mv: RobotView | undefined) {
    if (!me || !mv) return;
    if (this.stick) { this.stickAim(g, me, mv); return; }
    const o = this.camera.position;
    const dir = new THREE.Vector3();
    this.camera.getWorldDirection(dir);
    let best = 80, locked = false, target: RobotView | null = null, tid = 0;
    // enemies as upright cylinders (radius 0.7, height 2.1)
    for (const r of g.robots.values()) {
      if (!r.alive || r.id === me.id || !g.isEnemy(me, r)) continue;
      const v = this.robots.get(r.id);
      if (!v || !v.rig.root.visible) continue;
      const px = o.x - v.dx, pz = o.z - v.dz;
      const a = dir.x * dir.x + dir.z * dir.z, b = 2 * (px * dir.x + pz * dir.z), c = px * px + pz * pz - 0.7 * 0.7;
      const disc = b * b - 4 * a * c;
      if (disc < 0 || a < 1e-6) continue;
      const t = (-b - Math.sqrt(disc)) / (2 * a);
      const y = o.y + dir.y * t;
      if (t > 0 && t < best && y > v.dy && y < v.dy + 2.3) { best = t; locked = true; target = v; tid = r.id; }
    }
    const wd = this.rayWalls(o, dir, best);
    if (wd < best) { best = wd; locked = false; target = null; tid = 0; }
    // Aim assist (magnetism): no direct hit -> lock the visible enemy closest to the crosshair inside a cone.
    // Cone is wider on touch and for far targets (they're small on screen).
    this.aimFriction = 0;
    {
      let bestAng = 1e9, bv: RobotView | null = null, bid = 0, bdist = 0;
      const _t = new THREE.Vector3();
      for (const r of g.robots.values()) {
        if (!r.alive || r.id === me.id || !g.isEnemy(me, r)) continue;
        const v = this.robots.get(r.id);
        if (!v || !v.rig.root.visible) continue;
        _t.set(v.dx - o.x, v.dy + 1.2 - o.y, v.dz - o.z);
        const dist = _t.length();
        if (dist > 45 || dist < 1) continue;
        const ang = _t.angleTo(dir);
        const cone = (this.touchAim ? 0.07 : 0.015) + Math.atan(0.45 / dist);
        if (ang < cone * 1.6 && ang < bestAng) {
          const n = _t.clone().normalize();
          if (this.rayWalls(o, n, dist) < dist - 0.8) continue; // hidden behind cover
          bestAng = ang; bv = v; bid = r.id; bdist = dist;
          this.aimFriction = Math.max(this.aimFriction, 1 - ang / (cone * 1.6));
          if (ang > cone) bv = null; // close enough for friction, not for lock
        }
      }
      if (!target && bv) { target = bv; tid = bid; locked = true; best = bdist; }
    }
    this.aimTargetId = tid;
    if (dir.y < -1e-3) { const tg = -o.y / dir.y; if (tg < best) { best = tg; locked = false; target = null; } }
    let px = o.x + dir.x * best, pz = o.z + dir.z * best;
    const sx = mv.dx, sz = mv.dz;
    const d = Math.hypot(px - sx, pz - sz);
    if (d < 1.2) { this.aimYaw = this.camYaw; this.aimPitch = -0.1; this.aimLocked = false; return; }
    this.aimYaw = Math.atan2(pz - sz, px - sx);
    const c = me.freeCharges > 0 ? 1 : me.charging ? me.charge : 0;
    const launchOff = ROBOTS[me.type].radius + 0.3;
    // sky or beyond reach: lob as far as the camera pitch suggests
    if (best >= 80) this.aimPitch = Math.max(-0.3, Math.min(0.9, this.camPitch + 0.42));
    else this.aimPitch = pitchFor(Math.max(0.5, d - launchOff), c);
    // Locked on an enemy: lead the shot by its velocity over the flight time (arcade aim help).
    if (target) {
      px = target.dx; pz = target.dz;
      for (let i = 0; i < 3; i++) {
        const dd = Math.max(0.5, Math.hypot(px - sx, pz - sz) - launchOff);
        const p = pitchFor(dd, c);
        const ft = throwRange(c, p).time * 0.9;
        px = target.dx + target.vx * ft * 0.6; pz = target.dz + target.vz * ft * 0.6;
        this.aimPitch = p;
      }
      this.aimYaw = Math.atan2(pz - sz, px - sx);
    }
    this.aimLocked = locked;
  }

  render(g: Game, dtReal: number, yaw: number, pitch: number) {
    // hit-stop: visuals nearly freeze for a few frames on a solid hit (the sim keeps running)
    this.freeze = Math.max(0, this.freeze - dtReal);
    const dt = this.freeze > 0 ? dtReal * 0.06 : dtReal;
    this.clock += dt;
    const me = g.robots.get(this.meId);
    this.myTeam = me ? me.team : -1;
    const k = 1 - Math.exp(-dt * 16);

    const seen = new Set<number>();
    for (const r of g.robots.values()) {
      seen.add(r.id);
      const v = this.ensureRobot(r);
      const ox = v.dx, oz = v.dz;
      const pv = this.interp ? this.prevPos.get(r.id) : undefined;
      if (pv && Math.hypot(r.x - pv[0], r.z - pv[1]) < 3) {
        // fixed-timestep interpolation: exact, smooth motion at any frame rate with no added lag
        const a = this.alpha;
        v.dx = pv[0] + (r.x - pv[0]) * a; v.dz = pv[1] + (r.z - pv[1]) * a;
      } else {
        if (Math.hypot(r.x - v.dx, r.z - v.dz) > 5) { v.dx = r.x; v.dz = r.z; }
        v.dx += (r.x - v.dx) * k;
        v.dz += (r.z - v.dz) * k;
      }
      const kv = Math.min(1, dt * 10), idt = 1 / Math.max(dt, 1e-3);
      v.vx += ((v.dx - ox) * idt - v.vx) * kv;
      v.vz += ((v.dz - oz) * idt - v.vz) * kv;
      // Facing: run toward where you're going; square up to the target only while winding up / throwing
      // (orient-to-movement vs. strafe mode, the standard third-person split). No more crab-walking.
      const aiming = r.charging || v.rig.throwT > 0 || v.windup > 0.05;
      const spd = Math.hypot(v.vx, v.vz);
      const aimDir = r.id === this.meId ? this.aimYaw : r.aim;
      const face = aiming || !r.alive ? aimDir : spd > 1.0 ? Math.atan2(v.vz, v.vx) : v.daim;
      let da = face - v.daim;
      da = Math.atan2(Math.sin(da), Math.cos(da));
      v.daim += da * (1 - Math.exp(-dt * (aiming ? 22 : 11)));
      void yaw;
      if (r.alive && v.deadT >= 0) { v.deadT = -1; rigEvents.respawn(v.rig); } // respawned
      const hiddenFromMe = g.hidden(r) && me && g.isEnemy(me, r) && Math.hypot(me.x - r.x, me.z - r.z) > 4;
      const show = (r.alive || (v.deadT >= 0 && v.deadT < 2.6)) && !hiddenFromMe;
      v.rig.root.visible = show;
      v.label.style.display = show && r.alive && r.id !== this.meId ? '' : 'none';
      if (!show) continue;
      v.rig.root.position.x = v.dx; v.rig.root.position.z = v.dz;
      v.rig.root.rotation.y = Math.PI / 2 - v.daim;
      { const pv2 = this.interp ? this.prevPos.get(r.id) : undefined; v.dy = pv2 && Math.abs(r.y - pv2[2]) < 3 ? pv2[2] + (r.y - pv2[2]) * this.alpha : v.dy + (r.y - v.dy) * Math.min(1, dt * 25); }
      v.rig.root.position.y = v.dy;
      this.animate(v, r, dt, g);
      v.rig.teamMat.emissiveIntensity = (g.time < r.overchargeUntil ? 3.5 : 1.6) + (r.shield > 0 ? Math.sin(this.clock * 8) * 0.6 : 0);
      v.hpFill.style.width = `${Math.max(0, (r.hp / r.maxHp) * 100)}%`;
      v.label.classList.toggle('over', g.time < r.overchargeUntil);
      v.label.classList.toggle('shield', r.shield > 0);
    }
    for (const [id, v] of this.robots) if (!seen.has(id)) { this.world.remove(v.rig.root); v.label.remove(); this.robots.delete(id); }

    // Orbs
    const oseen = new Set<number>();
    for (const o of g.orbs) {
      oseen.add(o.id);
      let ov = this.orbs.get(o.id);
      if (!ov) {
        const color = this.mode === 'tdm' ? TEAM_COLORS[o.team] ?? 0xffffff : o.team === this.myTeam ? ME_COLOR : 0xffa040;
        // packed snowball: lumpy sphere with a photo snow texture
        const m = new THREE.Mesh(o.big ? SNOW_BIG : SNOW_GEO, snowMat());
        m.castShadow = true;
        m.rotation.set(Math.random() * 6, Math.random() * 6, 0);
        // faint team-coloured halo so you can still read who threw it
        const glow = new THREE.Sprite(this.glowMat(color));
        glow.scale.setScalar(o.big ? 1.3 : 0.9);
        const shadow = new THREE.Mesh(SHADOW_GEO, SHADOW_MAT);
        shadow.rotation.x = -Math.PI / 2;
        this.world.add(m, glow, shadow);
        ov = { m, glow, shadow, x: o.x, y: o.y, z: o.z };
        this.orbs.set(o.id, ov);
      }
      const ko = 1 - Math.exp(-dt * 30);
      ov.x += (o.x - ov.x) * ko; ov.y += (o.y - ov.y) * ko; ov.z += (o.z - ov.z) * ko;
      ov.m.position.set(ov.x, ov.y, ov.z);
      ov.m.rotation.x += dt * 9; ov.m.rotation.z += dt * 5;
      ov.glow.position.copy(ov.m.position);
      ov.shadow.position.set(ov.x, 0.04, ov.z);
      ov.shadow.scale.setScalar(Math.max(0.4, 1 - ov.y * 0.12));
      if (this.particles.length < MAXP - 60) {
        for (let i = 0; i < 2; i++) this.particles.push({ x: ov.x + (Math.random() - 0.5) * 0.15, y: ov.y + (Math.random() - 0.5) * 0.15, z: ov.z + (Math.random() - 0.5) * 0.15,
          vx: (Math.random() - 0.5) * 0.6, vy: Math.random() * 0.4, vz: (Math.random() - 0.5) * 0.6, life: 0.35, max: 0.35, grav: 2, size: 0.1 + Math.random() * 0.08, color: POWDER });
      }
    }
    for (const [id, ov] of this.orbs) if (!oseen.has(id)) { this.world.remove(ov.m, ov.glow, ov.shadow); this.orbs.delete(id); }

    // Temp walls (rebuild only when they change)
    const temps = g.walls.filter((w) => w.expires !== undefined);
    const key = temps.map((w) => `${w.x.toFixed(1)},${w.z.toFixed(1)}`).join('|');
    if (key !== this.tempKey) {
      for (const tw of this.tempWalls) { this.world.remove(tw); this.wallMeshes.splice(this.wallMeshes.indexOf(tw), 1); }
      this.tempWalls = temps.map((w) => { const o = this.wallObject(w, g); this.world.add(o); this.wallMeshes.push(o); return o; });
      this.tempKey = key;
    }

    g.pickups.forEach((p, i) => {
      const o = this.pickups[i];
      if (!o) return;
      o.children[0].visible = p.active;
      o.children[2].visible = p.active;
      o.children[0].rotation.y += dt * 2;
      o.children[0].position.y = 1.1 + Math.sin(this.clock * 3 + i) * 0.15;
    });

    for (const lm of this.lavaMats) lm.emissiveIntensity = 1.3 + Math.sin(this.clock * 2.5) * 0.4;
    for (const t of this.conveyorTex) t.offset.x -= dt * (t.repeat.x === 0 ? 0 : 1.2) * Math.sign(t.repeat.x);
    this.warnMarks = this.warnMarks.filter((w) => {
      (w.m.material as THREE.MeshBasicMaterial).opacity = 0.4 + Math.abs(Math.sin(this.clock * 12)) * 0.6;
      if (this.clock > w.until) { this.world.remove(w.m); return false; }
      return true;
    });

    this.particles = this.particles.filter((p) => {
      p.life -= dt;
      if (p.life <= 0) return false;
      p.vy -= p.grav * dt;
      p.x += p.vx * dt; p.y = Math.max(0.05, p.y + p.vy * dt); p.z += p.vz * dt;
      return true;
    });
    {
      const mtx = new THREE.Matrix4();
      const n = Math.min(MAXP, this.particles.length);
      for (let i = 0; i < n; i++) {
        const p = this.particles[i], sc = p.size * (p.life / p.max);
        mtx.makeScale(sc, sc, sc).setPosition(p.x, p.y, p.z);
        this.pmesh.setMatrixAt(i, mtx);
        this.pmesh.setColorAt(i, p.color);
      }
      this.pmesh.count = n;
      this.pmesh.instanceMatrix.needsUpdate = true;
      if (this.pmesh.instanceColor) this.pmesh.instanceColor.needsUpdate = true;
    }

    this.splats = this.splats.filter((sp) => {
      const age = this.clock - sp.born;
      if (age > 9) { this.world.remove(sp.o); return false; }
      if (age > 6) sp.o.scale.setScalar(1 - (age - 6) / 3);
      return true;
    });

    // Throw arc preview
    const mv = me ? this.robots.get(me.id) : undefined;
    if (me && me.alive && mv) {
      const c = me.freeCharges > 0 ? 1 : me.charging ? me.charge : 0;
      const l = launch(c, this.aimPitch);
      const ca = Math.cos(this.aimYaw), sa = Math.sin(this.aimYaw);
      const sx = mv.dx + ca * 0.9, sz = mv.dz + sa * 0.9;
      const pos = this.arc.geometry.attributes.position as THREE.BufferAttribute;
      let lx = sx, lz = sz, landed = false;
      for (let i = 0; i < 48; i++) {
        const t = i * 0.06;
        let x = sx + ca * l.vh * t, z = sz + sa * l.vh * t, y = LAUNCH_Y + me.y + l.vy * t - 0.5 * GRAVITY * t * t;
        if (!landed && (y <= 0 || g.walls.some((w) => y < w.h && inRect(x, z, w, 0.15)))) landed = true;
        if (landed) { x = lx; z = lz; y = Math.max(0.05, Math.min(y, 0.05)); } else { lx = x; lz = z; }
        pos.setXYZ(i, x, Math.max(0.05, y), z);
      }
      pos.needsUpdate = true;
      this.arcMat.opacity = me.charging ? 0.85 : 0.28;
      this.arcMat.color.setHex(me.charging ? 0xffd04a : 0xffffff);
      this.landRing.position.set(lx, 0.08, lz);
      this.landRing.visible = true;
      (this.landRing.material as THREE.MeshBasicMaterial).opacity = me.charging ? 0.9 : 0.35;
      if (!this.arc.parent) this.world.add(this.arc, this.landRing);
      this.arc.visible = true;
    } else { this.arc.visible = false; this.landRing.visible = false; }

    // Third-person camera
    if (mv) this.camTarget.lerp(new THREE.Vector3(mv.dx, 1.75 + mv.dy * 0.7, mv.dz), 1 - Math.exp(-dt * 20));
    this.camYaw = yaw; this.camPitch = pitch;
    const cp = Math.cos(pitch);
    const fwd = new THREE.Vector3(Math.cos(yaw) * cp, Math.sin(pitch), Math.sin(yaw) * cp);
    const right = new THREE.Vector3(-Math.sin(yaw), 0, Math.cos(yaw));
    const pivot = this.camTarget.clone().addScaledVector(right, 0.85);
    let dist = 4.4;
    const back = fwd.clone().negate();
    this.ray.set(pivot, back);
    this.ray.far = dist + 0.3;
    const hd = this.rayWalls(pivot, back, dist + 0.3);
    if (hd < dist + 0.3) dist = Math.max(0.8, hd - 0.3);
    this.camDist += (dist - this.camDist) * Math.min(1, dt * (dist < this.camDist ? 30 : 5));
    const camPos = pivot.clone().addScaledVector(back, this.camDist);
    camPos.y = Math.max(0.4, camPos.y + 0.35);
    this.shake = Math.max(0, this.shake - dt);
    camPos.x += (Math.random() - 0.5) * this.shake * 0.4;
    camPos.y += (Math.random() - 0.5) * this.shake * 0.4;
    this.kick = Math.max(0, this.kick - dtReal * 5);
    this.fovPunch = Math.max(0, this.fovPunch - dtReal * 12);
    const fov0 = (innerWidth < innerHeight ? 80 : 66) + this.fovPunch;
    if (Math.abs(this.camera.fov - (fov0 - this.kick * 4)) > 0.01) { this.camera.fov = fov0 - this.kick * 4; this.camera.updateProjectionMatrix(); }
    this.camera.position.copy(camPos);
    this.camera.lookAt(pivot.clone().addScaledVector(fwd, 12));
    this.computeAim(g, me, mv);

    // Shadow camera follows the player
    this.sun.position.set(this.camTarget.x - 18, 40, this.camTarget.z + 12);
    this.sun.target.position.set(this.camTarget.x, 0, this.camTarget.z);

    if (!this.warm) this.prewarm();
    this.postRender(dtReal);

    // Labels
    const w = innerWidth, h = innerHeight;
    const vec = new THREE.Vector3();
    for (const [id, v] of this.robots) {
      if (v.label.style.display === 'none') continue;
      vec.set(v.dx, 2.55, v.dz);
      const d = vec.distanceTo(this.camera.position);
      vec.project(this.camera);
      const r = g.robots.get(id);
      const friend = r && me && !g.isEnemy(me, r);
      if (vec.z > 1 || d > (friend ? 60 : 32)) { v.label.style.visibility = 'hidden'; continue; }
      v.label.style.visibility = '';
      v.label.style.transform = `translate(${(vec.x * 0.5 + 0.5) * w}px, ${(-vec.y * 0.5 + 0.5) * h}px) translate(-50%, -100%) scale(${Math.max(0.6, Math.min(1.1, 9 / d))})`;
    }
  }

  /** Top-down minimap onto a 2D canvas. */
  drawMinimap(ctx: CanvasRenderingContext2D, g: Game, yaw: number) {
    const S = ctx.canvas.width, sc = S / (HALF * 2);
    const me = g.robots.get(this.meId);
    ctx.clearRect(0, 0, S, S);
    ctx.fillStyle = 'rgba(10,8,24,0.65)';
    ctx.fillRect(0, 0, S, S);
    const tx = (x: number) => (x + HALF) * sc, tz = (z: number) => (z + HALF) * sc;
    ctx.fillStyle = 'rgba(255,255,255,0.35)';
    for (const w of g.walls) ctx.fillRect(tx(w.x - w.w / 2), tz(w.z - w.d / 2), w.w * sc, w.d * sc);
    for (const zn of g.zones) {
      if (zn.kind !== 'lava') continue;
      ctx.fillStyle = 'rgba(255,90,20,0.6)';
      ctx.fillRect(tx(zn.x - zn.w / 2), tz(zn.z - zn.d / 2), zn.w * sc, zn.d * sc);
    }
    for (const r of g.robots.values()) {
      if (!r.alive || r.id === this.meId) continue;
      const enemy = me ? g.isEnemy(me, r) : true;
      if (enemy && (g.hidden(r) || (me && Math.hypot(me.x - r.x, me.z - r.z) > 22 && g.time > r.revealUntil - 0.5))) continue;
      ctx.fillStyle = '#' + this.teamColor(r).toString(16).padStart(6, '0');
      ctx.beginPath(); ctx.arc(tx(r.x), tz(r.z), 3, 0, Math.PI * 2); ctx.fill();
    }
    if (me) {
      const x = tx(me.x), z = tz(me.z);
      ctx.save(); ctx.translate(x, z); ctx.rotate(yaw);
      ctx.fillStyle = '#fff';
      ctx.beginPath(); ctx.moveTo(7, 0); ctx.lineTo(-4, 4.5); ctx.lineTo(-4, -4.5); ctx.closePath(); ctx.fill();
      ctx.restore();
    }
  }
}

function lumpy(r: number) {
  const g = new THREE.IcosahedronGeometry(r, 3);
  const p = g.attributes.position as THREE.BufferAttribute;
  const v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    const n = Math.sin(v.x * 31) * Math.cos(v.y * 27) * Math.sin(v.z * 23);
    v.multiplyScalar(1 + n * 0.07);
    p.setXYZ(i, v.x, v.y, v.z);
  }
  g.computeVertexNormals();
  return g;
}
const SNOW_GEO = lumpy(0.15);
const SNOW_BIG = lumpy(0.22);
const POWDER = new THREE.Color(0xf2f6ff);
const CHUNK = new THREE.Color(0xdfe8f2);
let _snowMat: THREE.MeshStandardMaterial | null = null;
function snowMat() {
  if (!_snowMat) {
    const tl = new THREE.TextureLoader(), base = (import.meta.env.BASE_URL || './') + 'textures/';
    const map = tl.load(base + 'snow_diff.jpg'); map.colorSpace = THREE.SRGBColorSpace;
    const nor = tl.load(base + 'snow_nor.jpg');
    _snowMat = new THREE.MeshStandardMaterial({ map, normalMap: nor, normalScale: new THREE.Vector2(1.2, 1.2), color: 0xffffff, roughness: 0.75, metalness: 0, emissive: 0xdde8ff, emissiveIntensity: 0.35 });
  }
  return _snowMat;
}
const SPLAT_GEO = new THREE.PlaneGeometry(0.9, 0.9);
let _splatMat: THREE.MeshStandardMaterial | null = null;
/** Soft powdery snow splat drawn procedurally: dense core, ragged edge, scattered flecks, alpha falloff. */
function splatTexture() {
  const c = document.createElement('canvas'); c.width = c.height = 256;
  const x = c.getContext('2d')!;
  const blob = (cx: number, cy: number, r: number, a: number) => {
    const g = x.createRadialGradient(cx, cy, 0, cx, cy, r);
    g.addColorStop(0, `rgba(255,255,255,${a})`); g.addColorStop(0.55, `rgba(250,252,255,${a * 0.85})`); g.addColorStop(1, 'rgba(255,255,255,0)');
    x.fillStyle = g; x.beginPath(); x.arc(cx, cy, r, 0, Math.PI * 2); x.fill();
  };
  blob(128, 128, 70, 1);
  for (let i = 0; i < 14; i++) { const a = Math.random() * Math.PI * 2, d = 30 + Math.random() * 45; blob(128 + Math.cos(a) * d, 128 + Math.sin(a) * d, 18 + Math.random() * 26, 0.9); }
  for (let i = 0; i < 90; i++) { const a = Math.random() * Math.PI * 2, d = 60 + Math.random() * 62; blob(128 + Math.cos(a) * d, 128 + Math.sin(a) * d, 2 + Math.random() * 5, 0.8); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
function splatMat() {
  if (!_splatMat) { const sm = snowMat(); _splatMat = new THREE.MeshStandardMaterial({ map: splatTexture(), normalMap: sm.normalMap, normalScale: new THREE.Vector2(0.6, 0.6), color: 0xffffff, emissive: 0xdde8ff, emissiveIntensity: 0.25, roughness: 0.95, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 }); }
  return _splatMat;
}
const SHADOW_GEO = new THREE.CircleGeometry(0.35, 14);
const SHADOW_MAT = new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.35, depthWrite: false });

function mulberry(a: number) {
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const hex = (n: number) => '#' + n.toString(16).padStart(6, '0');

function groundTexture(a: number, b: number, accent: number) {
  const cv = document.createElement('canvas');
  cv.width = cv.height = 256;
  const x = cv.getContext('2d')!;
  x.fillStyle = hex(a); x.fillRect(0, 0, 256, 256);
  const img = x.getImageData(0, 0, 256, 256);
  for (let i = 0; i < img.data.length; i += 4) {
    const n = (Math.random() - 0.5) * 18;
    img.data[i] += n; img.data[i + 1] += n; img.data[i + 2] += n;
  }
  x.putImageData(img, 0, 0);
  x.fillStyle = hex(b);
  x.globalAlpha = 0.5;
  x.fillRect(0, 0, 128, 128); x.fillRect(128, 128, 128, 128);
  x.globalAlpha = 0.25;
  x.strokeStyle = hex(accent);
  x.lineWidth = 2;
  x.strokeRect(1, 1, 254, 254);
  x.globalAlpha = 1;
  const t = new THREE.CanvasTexture(cv);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

function conveyorTexture() {
  const c = document.createElement('canvas');
  c.width = 64; c.height = 64;
  const x = c.getContext('2d')!;
  x.fillStyle = '#2a2a2a'; x.fillRect(0, 0, 64, 64);
  x.fillStyle = '#ffb020';
  x.beginPath(); x.moveTo(10, 8); x.lineTo(40, 32); x.lineTo(10, 56); x.lineTo(24, 56); x.lineTo(54, 32); x.lineTo(24, 8); x.fill();
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function lavaTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const x = c.getContext('2d')!;
  x.fillStyle = '#ff4a00'; x.fillRect(0, 0, 128, 128);
  for (let i = 0; i < 60; i++) {
    x.fillStyle = Math.random() < 0.5 ? '#ffb030' : '#a01800';
    x.beginPath(); x.arc(Math.random() * 128, Math.random() * 128, 3 + Math.random() * 10, 0, Math.PI * 2); x.fill();
  }
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(1, 1);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function windowTexture() {
  const c = document.createElement('canvas');
  c.width = 64; c.height = 128;
  const x = c.getContext('2d')!;
  x.fillStyle = '#000'; x.fillRect(0, 0, 64, 128);
  for (let i = 0; i < 8; i++) for (let j = 0; j < 16; j++) {
    if (Math.random() < 0.45) { x.fillStyle = Math.random() < 0.5 ? '#ffd890' : '#90d8ff'; x.fillRect(4 + i * 7.5, 4 + j * 7.8, 4, 4); }
  }
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(2, 3);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function makeGlowTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const x = c.getContext('2d')!;
  const g = x.createRadialGradient(32, 32, 0, 32, 32, 32);
  g.addColorStop(0, 'rgba(255,255,255,1)');
  g.addColorStop(0.3, 'rgba(255,255,255,0.45)');
  g.addColorStop(1, 'rgba(255,255,255,0)');
  x.fillStyle = g; x.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
}

function skyDome(top: number, horizon: number) {
  const geo = new THREE.SphereGeometry(300, 24, 12);
  const m = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { top: { value: new THREE.Color(top) }, bottom: { value: new THREE.Color(horizon) } },
    vertexShader: 'varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
    fragmentShader: 'uniform vec3 top; uniform vec3 bottom; varying vec3 vP; void main(){ float h = clamp(vP.y*1.6+0.1,0.0,1.0); gl_FragColor = vec4(mix(bottom, top, h),1.0); }',
  });
  return new THREE.Mesh(geo, m);
}
