import * as THREE from 'three';
import { HALF } from '../shared/maps';
import { ROBOTS } from '../shared/robots';
import { type Game, orbParams, GRAVITY } from '../shared/sim';
import type { GameEvent, Robot } from '../shared/types';
import { buildRobot, mat, setAccent, type RobotModel } from './models';

export const TEAM_COLORS = [0x2ee6ff, 0xff3aa8];
const ME_COLOR = 0x5aff7a;
const FOE_COLOR = 0xff5a4a;

interface Particle {
  m: THREE.Mesh;
  vx: number;
  vy: number;
  vz: number;
  life: number;
  max: number;
}

interface RobotView {
  model: RobotModel;
  ring: THREE.Mesh;
  label: HTMLDivElement;
  hpFill: HTMLDivElement;
  dx: number;
  dz: number;
  daim: number;
  type: string;
  team: number;
}

export class Renderer {
  renderer: THREE.WebGLRenderer;
  scene = new THREE.Scene();
  camera: THREE.PerspectiveCamera;
  mobile: boolean;
  world = new THREE.Group();
  robots = new Map<number, RobotView>();
  orbs = new Map<number, { m: THREE.Mesh; shadow: THREE.Mesh; x: number; y: number; z: number }>();
  pickups: THREE.Object3D[] = [];
  tempWalls: THREE.Mesh[] = [];
  particles: Particle[] = [];
  aimLine: THREE.Mesh;
  aimDot: THREE.Mesh;
  lavaMats: THREE.MeshStandardMaterial[] = [];
  conveyorTex: THREE.Texture[] = [];
  labels: HTMLElement;
  shake = 0;
  camX = 0;
  camZ = 0;
  meId = 0;
  mode = 'ffa';
  myTeam = -1;
  ground!: THREE.Mesh;
  warnMarks: { m: THREE.Mesh; until: number }[] = [];
  clock = 0;

  constructor(canvas: HTMLCanvasElement, labels: HTMLElement) {
    this.mobile = matchMedia('(pointer: coarse)').matches;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: !this.mobile, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, this.mobile ? 1.5 : 2));
    this.renderer.shadowMap.enabled = !this.mobile;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;
    this.camera = new THREE.PerspectiveCamera(50, 1, 0.5, 300);
    this.labels = labels;
    this.scene.add(this.world);
    this.aimLine = new THREE.Mesh(new THREE.PlaneGeometry(1, 0.12), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.45, depthWrite: false }));
    this.aimLine.rotation.x = -Math.PI / 2;
    this.aimDot = new THREE.Mesh(new THREE.RingGeometry(0.35, 0.55, 20), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.7, depthWrite: false }));
    this.aimDot.rotation.x = -Math.PI / 2;
    this.resize();
    addEventListener('resize', () => this.resize());
  }

  resize() {
    const w = innerWidth, h = innerHeight;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.fov = w < h ? 68 : 50; // portrait phones see more
    this.camera.updateProjectionMatrix();
  }

  clear() {
    this.scene.remove(this.world);
    this.world = new THREE.Group();
    this.scene.add(this.world);
    this.robots.forEach((r) => r.label.remove());
    this.robots.clear();
    this.orbs.clear();
    this.pickups = [];
    this.tempWalls = [];
    this.particles = [];
    this.lavaMats = [];
    this.conveyorTex = [];
    this.warnMarks = [];
    this.scene.children.filter((c) => c instanceof THREE.Light).forEach((l) => this.scene.remove(l));
  }

  buildMap(g: Game) {
    this.clear();
    const m = g.map;
    this.scene.background = new THREE.Color(m.sky);
    this.scene.fog = new THREE.Fog(m.fog, 45, 110);
    const hemi = new THREE.HemisphereLight(m.light, m.ambient, 1.4);
    this.scene.add(hemi);
    const sun = new THREE.DirectionalLight(m.light, 2.2);
    sun.position.set(-20, 40, 15);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    const sc = sun.shadow.camera as THREE.OrthographicCamera;
    sc.left = -HALF - 2; sc.right = HALF + 2; sc.top = HALF + 2; sc.bottom = -HALF - 2; sc.far = 120;
    this.scene.add(sun);

    // Ground with checker texture
    const cv = document.createElement('canvas');
    cv.width = cv.height = 256;
    const cx = cv.getContext('2d')!;
    const hex = (n: number) => '#' + n.toString(16).padStart(6, '0');
    for (let i = 0; i < 8; i++) for (let j = 0; j < 8; j++) {
      cx.fillStyle = hex((i + j) % 2 ? m.ground : m.groundAlt);
      cx.fillRect(i * 32, j * 32, 32, 32);
    }
    const tex = new THREE.CanvasTexture(cv);
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(4, 4);
    tex.colorSpace = THREE.SRGBColorSpace;
    this.ground = new THREE.Mesh(new THREE.PlaneGeometry(HALF * 2, HALF * 2), new THREE.MeshStandardMaterial({ map: tex, roughness: 0.9 }));
    this.ground.rotation.x = -Math.PI / 2;
    this.ground.receiveShadow = true;
    this.world.add(this.ground);
    // Outer floor
    const outer = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), new THREE.MeshStandardMaterial({ color: m.groundAlt, roughness: 1 }));
    outer.rotation.x = -Math.PI / 2;
    outer.position.y = -0.6;
    this.world.add(outer);
    // Rim
    const rimM = mat(m.wallColor);
    for (const [x, z, w, d] of [[0, HALF + 0.5, HALF * 2 + 2, 1], [0, -HALF - 0.5, HALF * 2 + 2, 1], [HALF + 0.5, 0, 1, HALF * 2], [-HALF - 0.5, 0, 1, HALF * 2]]) {
      const b = new THREE.Mesh(new THREE.BoxGeometry(w, 1.4, d), rimM);
      b.position.set(x, 0.1, z);
      b.receiveShadow = true;
      this.world.add(b);
    }

    // Zones
    for (const zn of g.zones) {
      if (zn.kind === 'bush') {
        const grp = new THREE.Group();
        const n = Math.ceil((zn.w * zn.d) / 2.5);
        for (let i = 0; i < n; i++) {
          const s = 0.6 + Math.random() * 0.5;
          const b = new THREE.Mesh(new THREE.IcosahedronGeometry(s, 0), mat(0x3a8a2a, { rough: 1, metal: 0, opacity: 0.92 }));
          b.position.set(zn.x + (Math.random() - 0.5) * zn.w, s * 0.8, zn.z + (Math.random() - 0.5) * zn.d);
          b.castShadow = true;
          grp.add(b);
        }
        this.world.add(grp);
        continue;
      }
      let material: THREE.Material;
      if (zn.kind === 'ice') material = new THREE.MeshStandardMaterial({ color: 0xbfefff, roughness: 0.05, metalness: 0.2, transparent: true, opacity: 0.8 });
      else if (zn.kind === 'lava') {
        const lm = new THREE.MeshStandardMaterial({ color: 0xff5a10, emissive: 0xff3a00, emissiveIntensity: 1.5 });
        this.lavaMats.push(lm);
        material = lm;
      } else {
        const c2 = document.createElement('canvas');
        c2.width = 64; c2.height = 64;
        const x2 = c2.getContext('2d')!;
        x2.fillStyle = '#333'; x2.fillRect(0, 0, 64, 64);
        x2.fillStyle = '#ffb020';
        x2.beginPath(); x2.moveTo(10, 8); x2.lineTo(40, 32); x2.lineTo(10, 56); x2.lineTo(24, 56); x2.lineTo(54, 32); x2.lineTo(24, 8); x2.fill();
        const t2 = new THREE.CanvasTexture(c2);
        t2.wrapS = t2.wrapT = THREE.RepeatWrapping;
        const along = Math.abs(zn.px ?? 0) >= Math.abs(zn.pz ?? 0);
        t2.repeat.set(along ? zn.w / 2 : zn.d / 2, 1);
        if ((zn.px ?? 0) < 0) t2.repeat.x *= -1;
        this.conveyorTex.push(t2);
        material = new THREE.MeshStandardMaterial({ map: t2 });
      }
      const p = new THREE.Mesh(new THREE.PlaneGeometry(zn.w, zn.d), material);
      p.rotation.x = -Math.PI / 2;
      p.position.set(zn.x, zn.kind === 'lava' ? 0.03 : 0.02, zn.z);
      p.receiveShadow = true;
      this.world.add(p);
    }

    // Walls
    for (const w of g.walls) this.world.add(this.wallMesh(w, g));

    // Pickups
    for (const p of g.pickups) {
      const grp = new THREE.Group();
      let o: THREE.Mesh;
      if (p.kind === 'repair') {
        const gm = mat(0x4aff6a, { emissive: 0x2aaa3a });
        o = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.22, 0.22), gm);
        o.add(new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.7, 0.22), gm));
      } else if (p.kind === 'overcharge') o = new THREE.Mesh(new THREE.OctahedronGeometry(0.45), mat(0xffa02a, { emissive: 0xff7a00 }));
      else o = new THREE.Mesh(new THREE.TorusGeometry(0.4, 0.1, 8, 20), mat(0x5ab0ff, { emissive: 0x2a7aff }));
      o.position.y = 1;
      grp.add(o);
      const pad = new THREE.Mesh(new THREE.CylinderGeometry(0.9, 1, 0.12, 16), mat(0x333344));
      pad.position.y = 0.06;
      grp.add(pad);
      grp.position.set(p.x, 0, p.z);
      this.world.add(grp);
      this.pickups.push(grp);
    }

    // Erupt vents
    for (const v of g.map.erupts ?? []) {
      const vent = new THREE.Mesh(new THREE.CylinderGeometry(1.2, 1.6, 0.4, 10), mat(0x2a1a14, { emissive: 0x401000 }));
      vent.position.set(v.x, 0.2, v.z);
      this.world.add(vent);
    }

    this.decorate(g);
  }

  wallMesh(w: { x: number; z: number; w: number; d: number; h: number; kind: string }, g: Game) {
    const m = g.map;
    let geo: THREE.BufferGeometry;
    let material: THREE.Material;
    const low = w.h < 2;
    if (w.kind === 'barrel' || w.kind === 'pillar') geo = new THREE.CylinderGeometry(Math.min(w.w, w.d) / 2, Math.min(w.w, w.d) / 2, w.h, 10);
    else geo = new THREE.BoxGeometry(w.w, w.h, w.d);
    if (w.kind === 'crystal') material = mat(0x9ae8ff, { emissive: 0x2a6a9a, opacity: 0.85, metal: 0.1, rough: 0.1 });
    else if (w.kind === 'icewall') material = mat(0xcdeefa, { opacity: 0.9, rough: 0.2 });
    else if (w.kind === 'temp') material = mat(0x9aa0a8, { emissive: 0x202830 });
    else if (w.kind === 'vent' || w.kind === 'ac') material = mat(0x5a5a7a, { emissive: 0x2a0a3a });
    else material = mat(low ? m.lowColor : m.wallColor, { rough: 0.8 });
    const b = new THREE.Mesh(geo, material);
    b.position.set(w.x, w.h / 2, w.z);
    b.castShadow = true;
    b.receiveShadow = true;
    if (low || w.kind === 'vent') {
      // neon trim
      const trim = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(w.w + 0.02, w.h + 0.02, w.d + 0.02)), new THREE.LineBasicMaterial({ color: m.accent }));
      b.add(trim);
    }
    return b;
  }

  decorate(g: Game) {
    const m = g.map;
    const rand = mulberry(m.id.length * 999 + m.id.charCodeAt(0));
    const ring = (n: number, f: (x: number, z: number, i: number) => THREE.Object3D) => {
      for (let i = 0; i < n; i++) {
        const a = rand() * Math.PI * 2;
        const d = HALF + 12 + rand() * 30;
        const o = f(Math.cos(a) * d, Math.sin(a) * d, i);
        this.world.add(o);
      }
    };
    switch (m.id) {
      case 'rustyard':
        ring(26, (x, z) => {
          const h = 6 + rand() * 14;
          const o = new THREE.Mesh(new THREE.CylinderGeometry(1.2, 1.6, h, 8), mat(0x6a4a3a));
          o.position.set(x, h / 2, z);
          return o;
        });
        ring(30, (x, z) => {
          const s = 2 + rand() * 4;
          const o = new THREE.Mesh(new THREE.DodecahedronGeometry(s, 0), mat(0x7a5a3a, { rough: 1 }));
          o.position.set(x, 0, z);
          return o;
        });
        break;
      case 'frostbyte':
        ring(40, (x, z) => {
          const h = 4 + rand() * 12;
          const o = new THREE.Mesh(new THREE.ConeGeometry(2 + rand() * 3, h, 5), mat(0xe8f6ff, { rough: 0.3 }));
          o.position.set(x, h / 2 - 0.6, z);
          return o;
        });
        break;
      case 'neon':
        ring(40, (x, z, i) => {
          const h = 10 + rand() * 30;
          const o = new THREE.Mesh(new THREE.BoxGeometry(6, h, 6), mat(0x1a1a2e));
          o.position.set(x, h / 2 - 8, z);
          const sign = new THREE.Mesh(new THREE.BoxGeometry(6.2, 0.6, 6.2), mat(i % 2 ? 0xff3ad0 : 0x3ad0ff, { emissive: i % 2 ? 0xff3ad0 : 0x3ad0ff }));
          sign.position.y = h / 2 - 2 - rand() * 6;
          o.add(sign);
          return o;
        });
        break;
      case 'ruins':
        ring(45, (x, z) => {
          const grp = new THREE.Group();
          const h = 4 + rand() * 5;
          const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.4, 0.6, h, 6), mat(0x5a3a22));
          trunk.position.y = h / 2;
          const top = new THREE.Mesh(new THREE.IcosahedronGeometry(2 + rand() * 1.5, 0), mat(0x2a7a2a, { rough: 1 }));
          top.position.y = h + 1;
          grp.add(trunk, top);
          grp.position.set(x, 0, z);
          return grp;
        });
        break;
      case 'magma':
        ring(36, (x, z) => {
          const h = 5 + rand() * 15;
          const o = new THREE.Mesh(new THREE.ConeGeometry(2 + rand() * 2, h, 6), mat(0x2a1a16, { emissive: 0x200800 }));
          o.position.set(x, h / 2 - 0.6, z);
          return o;
        });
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
      this.world.remove(v.model.root);
      v.label.remove();
      this.robots.delete(r.id);
      v = undefined;
    }
    if (v) return v;
    const color = this.teamColor(r);
    const model = buildRobot(r.type, color);
    setAccent(model, color);
    const ring = new THREE.Mesh(new THREE.RingGeometry(ROBOTS[r.type].radius + 0.1, ROBOTS[r.type].radius + 0.3, 24), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.8, depthWrite: false }));
    ring.rotation.x = -Math.PI / 2;
    ring.position.y = 0.05;
    model.root.add(ring);
    model.body.scale.setScalar(1.2);
    this.world.add(model.root);
    const label = document.createElement('div');
    label.className = 'nametag' + (r.id === this.meId ? ' me' : '');
    label.innerHTML = `<span></span><div class="hpbar"><div></div></div>`;
    (label.firstChild as HTMLElement).textContent = r.name;
    label.style.setProperty('--c', '#' + color.toString(16).padStart(6, '0'));
    this.labels.appendChild(label);
    v = { model, ring, label, hpFill: label.querySelector('.hpbar div') as HTMLDivElement, dx: r.x, dz: r.z, daim: r.aim, type: r.type, team: r.team };
    this.robots.set(r.id, v);
    return v;
  }

  handleEvents(events: GameEvent[], g: Game) {
    for (const e of events) {
      switch (e.kind) {
        case 'splash': this.burst(e.x, 0.3, e.z, 0xffffff, e.s === 'big' ? 14 : 7, 4); break;
        case 'hit': {
          const t = g.robots.get(e.b!);
          this.burst(e.x, 1.2, e.z, t ? this.teamColor(t) : 0xffffff, 12, 6);
          if (e.b === this.meId) this.shake = 0.35;
          break;
        }
        case 'kill': this.burst(e.x, 1, e.z, 0xffc040, 30, 9); if (e.b === this.meId) this.shake = 0.6; break;
        case 'pickup': this.burst(e.x, 1, e.z, e.s === 'repair' ? 0x4aff6a : e.s === 'shield' ? 0x5ab0ff : 0xffa02a, 16, 5); break;
        case 'dash': this.burst(e.x, 0.5, e.z, 0xcccccc, 6, 3); break;
        case 'special': this.burst(e.x, 1, e.z, 0xffffff, 18, 6); break;
        case 'erupt':
          if (e.s === 'warn') {
            const mk = new THREE.Mesh(new THREE.RingGeometry(3.2, 3.5, 32), new THREE.MeshBasicMaterial({ color: 0xff3a00, transparent: true, opacity: 0.8 }));
            mk.rotation.x = -Math.PI / 2; mk.position.set(e.x, 0.1, e.z);
            this.world.add(mk);
            this.warnMarks.push({ m: mk, until: this.clock + 1.6 });
          } else this.burst(e.x, 0.5, e.z, 0xff5a10, 40, 12);
          break;
      }
    }
  }

  burst(x: number, y: number, z: number, color: number, n: number, sp: number) {
    if (this.particles.length > 400) return;
    const m = mat(color, { emissive: color });
    for (let i = 0; i < n; i++) {
      const p = new THREE.Mesh(PGEO, m);
      p.position.set(x, y, z);
      const a = Math.random() * Math.PI * 2, s = sp * (0.4 + Math.random() * 0.6);
      const life = 0.4 + Math.random() * 0.4;
      this.world.add(p);
      this.particles.push({ m: p, vx: Math.cos(a) * s, vy: Math.random() * sp, vz: Math.sin(a) * s, life, max: life });
    }
  }

  /** Project a ground aim from the mouse position. */
  groundPoint(nx: number, ny: number): THREE.Vector3 | null {
    const ray = new THREE.Raycaster();
    ray.setFromCamera(new THREE.Vector2(nx, ny), this.camera);
    const pt = new THREE.Vector3();
    return ray.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0, 1, 0), -1), pt) ? pt : null;
  }

  render(g: Game, dt: number) {
    this.clock += dt;
    const me = g.robots.get(this.meId);
    this.myTeam = me ? me.team : -1;
    const k = 1 - Math.exp(-dt * 18);

    // Robots
    const seen = new Set<number>();
    for (const r of g.robots.values()) {
      seen.add(r.id);
      const v = this.ensureRobot(r);
      if (Math.hypot(r.x - v.dx, r.z - v.dz) > 5) { v.dx = r.x; v.dz = r.z; }
      v.dx += (r.x - v.dx) * k;
      v.dz += (r.z - v.dz) * k;
      let da = r.aim - v.daim;
      da = Math.atan2(Math.sin(da), Math.cos(da));
      v.daim += da * k;
      const hiddenFromMe = g.hidden(r) && me && g.isEnemy(me, r) && Math.hypot(me.x - r.x, me.z - r.z) > 4;
      const show = r.alive && !hiddenFromMe;
      v.model.root.visible = show;
      v.label.style.display = show ? '' : 'none';
      if (!show) continue;
      v.model.root.position.set(v.dx, 0, v.dz);
      v.model.body.rotation.y = -v.daim;
      const moving = Math.hypot(r.vx, r.vz) > 0.5;
      const t = this.clock * (moving ? 14 : 3) + r.id;
      v.model.bob.position.y = Math.sin(t) * (moving ? 0.08 : 0.04) + (r.type === 'zipp' || r.type === 'glimmer' ? Math.sin(this.clock * 2 + r.id) * 0.15 : 0);
      v.model.legs.forEach((l, i) => { l.rotation.z = moving ? Math.sin(t + i * Math.PI) * 0.4 : 0; });
      if (v.model.spin) v.model.spin.rotation.y += dt * 30;
      v.model.bob.scale.setScalar(r.charging ? 1 + r.charge * 0.12 : 1);
      v.model.bob.visible = !(g.hidden(r) && Math.floor(this.clock * 4) % 2 === 0);
      (v.ring.material as THREE.MeshBasicMaterial).opacity = r.shield > 0 ? 1 : 0.7;
      v.ring.scale.setScalar(r.shield > 0 ? 1.25 : 1);
      v.hpFill.style.width = `${Math.max(0, (r.hp / r.maxHp) * 100)}%`;
      v.label.classList.toggle('over', g.time < r.overchargeUntil);
      v.label.classList.toggle('shield', r.shield > 0);
    }
    for (const [id, v] of this.robots) if (!seen.has(id)) { this.world.remove(v.model.root); v.label.remove(); this.robots.delete(id); }

    // Orbs
    const oseen = new Set<number>();
    for (const o of g.orbs) {
      oseen.add(o.id);
      let ov = this.orbs.get(o.id);
      if (!ov) {
        const color = this.mode === 'tdm' ? TEAM_COLORS[o.team] ?? 0xffffff : o.team === this.myTeam ? ME_COLOR : 0xffb040;
        const m = new THREE.Mesh(o.big ? ORB_BIG : ORB_GEO, mat(color, { emissive: color }));
        const shadow = new THREE.Mesh(SHADOW_GEO, SHADOW_MAT);
        shadow.rotation.x = -Math.PI / 2;
        this.world.add(m, shadow);
        ov = { m, shadow, x: o.x, y: o.y, z: o.z };
        this.orbs.set(o.id, ov);
      }
      const ko = 1 - Math.exp(-dt * 30);
      ov.x += (o.x - ov.x) * ko; ov.y += (o.y - ov.y) * ko; ov.z += (o.z - ov.z) * ko;
      ov.m.position.set(ov.x, ov.y, ov.z);
      ov.shadow.position.set(ov.x, 0.04, ov.z);
      ov.shadow.scale.setScalar(Math.max(0.4, 1 - ov.y * 0.15));
    }
    for (const [id, ov] of this.orbs) if (!oseen.has(id)) { this.world.remove(ov.m, ov.shadow); this.orbs.delete(id); }

    // Temp walls
    for (const tw of this.tempWalls) this.world.remove(tw);
    this.tempWalls = g.walls.filter((w) => w.expires !== undefined).map((w) => { const m = this.wallMesh(w, g); this.world.add(m); return m; });

    // Pickups
    g.pickups.forEach((p, i) => {
      const o = this.pickups[i];
      if (!o) return;
      o.children[0].visible = p.active;
      o.children[0].rotation.y += dt * 2;
      o.children[0].position.y = 1 + Math.sin(this.clock * 3 + i) * 0.15;
    });

    // Animated zones
    for (const lm of this.lavaMats) lm.emissiveIntensity = 1.2 + Math.sin(this.clock * 3) * 0.4;
    for (const t of this.conveyorTex) t.offset.x -= dt * 2 * Math.sign(t.repeat.x);
    this.warnMarks = this.warnMarks.filter((w) => {
      (w.m.material as THREE.MeshBasicMaterial).opacity = 0.4 + Math.abs(Math.sin(this.clock * 12)) * 0.6;
      if (this.clock > w.until) { this.world.remove(w.m); return false; }
      return true;
    });

    // Particles
    this.particles = this.particles.filter((p) => {
      p.life -= dt;
      if (p.life <= 0) { this.world.remove(p.m); return false; }
      p.vy -= 18 * dt;
      p.m.position.x += p.vx * dt; p.m.position.y = Math.max(0.05, p.m.position.y + p.vy * dt); p.m.position.z += p.vz * dt;
      p.m.scale.setScalar(p.life / p.max);
      return true;
    });

    // Aim guide for local robot
    if (me && me.alive) {
      const v = this.robots.get(me.id);
      const px = v ? v.dx : me.x, pz = v ? v.dz : me.z;
      const c = me.freeCharges > 0 ? 1 : me.charging ? me.charge : 0;
      const p = orbParams(c, false);
      const tf = (p.vy + Math.sqrt(p.vy * p.vy + 2 * GRAVITY * 1.2)) / GRAVITY;
      const range = p.speed * tf;
      const len = me.charging ? range : 3.5;
      const ca = Math.cos(me.aim), sa = Math.sin(me.aim);
      this.aimLine.scale.x = len;
      this.aimLine.position.set(px + ca * len / 2, 0.08, pz + sa * len / 2);
      this.aimLine.rotation.z = -me.aim;
      this.aimDot.position.set(px + ca * range, 0.09, pz + sa * range);
      this.aimDot.visible = me.charging;
      if (!this.aimLine.parent) this.world.add(this.aimLine, this.aimDot);
      this.aimLine.visible = true;
      this.camX += (px - this.camX) * (1 - Math.exp(-dt * 6));
      this.camZ += (pz - this.camZ) * (1 - Math.exp(-dt * 6));
    } else {
      this.aimLine.visible = false;
      this.aimDot.visible = false;
    }

    // Camera
    const portrait = innerWidth < innerHeight;
    const hgt = portrait ? 34 : 28, back = portrait ? 15 : 17;
    this.shake = Math.max(0, this.shake - dt);
    const sx = (Math.random() - 0.5) * this.shake, sz = (Math.random() - 0.5) * this.shake;
    this.camera.position.set(this.camX + sx, hgt, this.camZ + back + sz);
    this.camera.lookAt(this.camX, 0, this.camZ + 1);
    this.renderer.render(this.scene, this.camera);

    // Labels
    const w = innerWidth, h = innerHeight;
    const vec = new THREE.Vector3();
    for (const v of this.robots.values()) {
      if (v.label.style.display === 'none') continue;
      vec.set(v.dx, 2.6, v.dz).project(this.camera);
      v.label.style.transform = `translate(${(vec.x * 0.5 + 0.5) * w}px, ${(-vec.y * 0.5 + 0.5) * h}px) translate(-50%, -100%)`;
    }
  }
}

const PGEO = new THREE.BoxGeometry(0.18, 0.18, 0.18);
const ORB_GEO = new THREE.SphereGeometry(0.28, 12, 8);
const ORB_BIG = new THREE.SphereGeometry(0.42, 12, 8);
const SHADOW_GEO = new THREE.CircleGeometry(0.35, 12);
const SHADOW_MAT = new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.35, depthWrite: false });

function mulberry(a: number) {
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
