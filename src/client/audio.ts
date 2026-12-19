import { lsGet, lsSet } from './storage';
/**
 * Sound engine.
 * - Sample-based with random variations, pitch jitter and per-sound cooldowns.
 * - 3D positional audio (WebAudio panner + distance air absorption) driven by the game camera.
 * - Mix buses (sfx / ui / ambience / music) into a master compressor, plus a shared reverb send.
 * - Every sound has a synthesized fallback so the game is never silent while samples load.
 */
let ctx: AudioContext | null = null;
let master: GainNode | null = null;
let comp: DynamicsCompressorNode | null = null;
const bus: Record<'sfx' | 'ui' | 'amb' | 'music', GainNode | null> = { sfx: null, ui: null, amb: null, music: null };
let reverbIn: GainNode | null = null;
export let muted = lsGet('ss_muted') === '1';
let volume = lsGet('ss_vol') === null ? 1 : Number(lsGet('ss_vol'));
export const getVolume = () => volume;
export function setVolume(v: number) { volume = v; lsSet('ss_vol', String(v)); applyMaster(); }
function applyMaster() { if (master && ctx) master.gain.setTargetAtTime(muted ? 0 : 0.9 * volume, ctx.currentTime, 0.05); }

const buffers = new Map<string, AudioBuffer[]>();
const lastPlayed = new Map<string, number>();
const listener = { x: 0, y: 0, z: 0 };

/** name -> number of variations, files at ./sfx/<name>_<i>.ogg (or a single <name>.ogg when count is 1) */
const MANIFEST: Record<string, number> = {
  step_snow: 5, step_concrete: 5, step_grass: 5, step_metal: 5, step_rock: 5,
  land: 3, whoosh: 4, throw_big: 2, snow_hit: 5, body_hit: 4, splat: 5, headshot: 1, hitmark: 1,
  kill: 1, death: 2, pickup: 1, dash: 2, special: 1, erupt: 2, click: 1, hover: 1, confirm: 1,
  vo_go: 1, vo_ready: 1, vo_1: 1, vo_2: 1, vo_3: 1, vo_victory: 1, vo_defeat: 1, vo_knockout: 1, vo_double: 1, vo_triple: 1, vo_unstoppable: 1, vo_headshot: 1,
};

export function unlockAudio() {
  if (!ctx) {
    ctx = new AudioContext({ latencyHint: 'interactive' });
    comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -16; comp.knee.value = 12; comp.ratio.value = 4; comp.attack.value = 0.004; comp.release.value = 0.18;
    master = ctx.createGain();
    master.connect(comp).connect(ctx.destination);
    for (const k of Object.keys(bus) as (keyof typeof bus)[]) { const g = ctx.createGain(); g.connect(master); bus[k] = g; }
    bus.sfx!.gain.value = 1; bus.ui!.gain.value = 0.7; bus.amb!.gain.value = 0.5; bus.music!.gain.value = 0.35;
    // short outdoor reverb from a synthesized impulse response
    const conv = ctx.createConvolver();
    conv.buffer = impulse(ctx, 1.4, 3.2);
    reverbIn = ctx.createGain(); reverbIn.gain.value = 0.22;
    reverbIn.connect(conv).connect(master);
    applyMaster();
    void loadSamples();
  }
  if (ctx.state === 'suspended') void ctx.resume();
}

export function toggleMute() {
  muted = !muted;
  lsSet('ss_muted', muted ? '1' : '0');
  applyMaster();
  return muted;
}

function impulse(c: AudioContext, secs: number, decay: number) {
  const len = Math.floor(c.sampleRate * secs), b = c.createBuffer(2, len, c.sampleRate);
  for (let ch = 0; ch < 2; ch++) {
    const d = b.getChannelData(ch);
    for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, decay) * (i < 200 ? i / 200 : 1);
  }
  return b;
}

async function loadSamples() {
  if (!ctx) return;
  const base = import.meta.env.BASE_URL + 'sfx/';
  await Promise.all(Object.entries(MANIFEST).map(async ([name, n]) => {
    const list: AudioBuffer[] = [];
    for (let i = 0; i < n; i++) {
      const url = base + (n === 1 ? `${name}.ogg` : `${name}_${i}.ogg`);
      try {
        const r = await fetch(url);
        if (!r.ok) continue;
        list.push(await ctx!.decodeAudioData(await r.arrayBuffer()));
      } catch { /* missing sample: synthesized fallback is used */ }
    }
    if (list.length) buffers.set(name, list);
  }));
}

export function setListener(x: number, y: number, z: number, fx: number, fz: number) {
  listener.x = x; listener.y = y; listener.z = z;
  if (!ctx) return;
  const l = ctx.listener, t = ctx.currentTime;
  if (l.positionX) {
    l.positionX.setTargetAtTime(x, t, 0.02); l.positionY.setTargetAtTime(y, t, 0.02); l.positionZ.setTargetAtTime(z, t, 0.02);
    l.forwardX.setTargetAtTime(fx, t, 0.02); l.forwardY.setTargetAtTime(0, t, 0.02); l.forwardZ.setTargetAtTime(fz, t, 0.02);
    l.upX.value = 0; l.upY.value = 1; l.upZ.value = 0;
  } else {
    (l as unknown as { setPosition(a: number, b: number, c: number): void }).setPosition(x, y, z);
    (l as unknown as { setOrientation(a: number, b: number, c: number, d: number, e: number, f: number): void }).setOrientation(fx, 0, fz, 0, 1, 0);
  }
}

interface PlayOpts { pos?: { x: number; y?: number; z: number }; vol?: number; rate?: number; jitter?: number; bus?: keyof typeof bus; reverb?: number; cooldown?: number; delay?: number }

/** Route a source node through gain, optional 3D panner and air absorption into a bus. */
function route(src: AudioNode, o: PlayOpts, t: number) {
  const c = ctx!;
  const g = c.createGain();
  g.gain.value = o.vol ?? 1;
  let node: AudioNode = src;
  node.connect(g); node = g;
  if (o.pos) {
    const dx = o.pos.x - listener.x, dz = o.pos.z - listener.z, d = Math.hypot(dx, dz);
    if (d > 70) return null;
    const lp = c.createBiquadFilter();
    lp.type = 'lowpass'; lp.frequency.value = Math.max(1800, 20000 - d * 420); // air absorption
    const p = c.createPanner();
    p.panningModel = matchMedia('(pointer: coarse)').matches ? 'equalpower' : 'HRTF';
    p.distanceModel = 'inverse'; p.refDistance = 3; p.maxDistance = 80; p.rolloffFactor = 1.15;
    if (p.positionX) { p.positionX.setValueAtTime(o.pos.x, t); p.positionY.setValueAtTime(o.pos.y ?? 1, t); p.positionZ.setValueAtTime(o.pos.z, t); }
    else (p as unknown as { setPosition(a: number, b: number, c: number): void }).setPosition(o.pos.x, o.pos.y ?? 1, o.pos.z);
    node.connect(lp).connect(p); node = p;
  }
  node.connect(bus[o.bus ?? 'sfx']!);
  const rv = o.reverb ?? (o.pos ? 0.6 : 0.25);
  if (rv > 0 && reverbIn) { const s = c.createGain(); s.gain.value = rv; node.connect(s).connect(reverbIn); }
  return g;
}

/** Play a sample by name. Returns false if no sample is loaded (caller may synthesize). */
function sample(name: string, o: PlayOpts = {}) {
  if (!ctx || muted) return true;
  const list = buffers.get(name);
  if (!list) return false;
  const now = performance.now();
  if (o.cooldown && now - (lastPlayed.get(name) ?? 0) < o.cooldown) return true;
  lastPlayed.set(name, now);
  const t = ctx.currentTime + (o.delay ?? 0);
  const s = ctx.createBufferSource();
  s.buffer = list[Math.floor(Math.random() * list.length)];
  const j = o.jitter ?? 0.08;
  s.playbackRate.value = (o.rate ?? 1) * (1 + (Math.random() * 2 - 1) * j);
  if (!route(s, o, t)) return true;
  s.start(t);
  return true;
}

// ---------- synthesized fallbacks / procedural layers ----------
function tone(freq: number, dur: number, type: OscillatorType, vol: number, slide = 0, o: PlayOpts = {}) {
  if (!ctx || muted) return;
  const t = ctx.currentTime + (o.delay ?? 0);
  const osc = ctx.createOscillator(), env = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, t);
  if (slide) osc.frequency.exponentialRampToValueAtTime(Math.max(30, freq * slide), t + dur);
  env.gain.setValueAtTime(0.0001, t);
  env.gain.exponentialRampToValueAtTime(vol, t + 0.008);
  env.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  osc.connect(env);
  if (!route(env, { ...o, vol: 1 }, t)) return;
  osc.start(t); osc.stop(t + dur + 0.02);
}

let noiseBuf: AudioBuffer | null = null;
function noiseSrc() {
  if (!noiseBuf) {
    noiseBuf = ctx!.createBuffer(1, ctx!.sampleRate * 2, ctx!.sampleRate);
    const d = noiseBuf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  }
  const s = ctx!.createBufferSource(); s.buffer = noiseBuf; s.loop = true;
  s.loopStart = Math.random(); return s;
}
/** Filtered noise burst with a frequency sweep: whooshes, crunches, thumps. */
function noise(dur: number, vol: number, f0: number, f1 = f0, type: BiquadFilterType = 'bandpass', q = 1, o: PlayOpts = {}) {
  if (!ctx || muted) return;
  const t = ctx.currentTime + (o.delay ?? 0);
  const s = noiseSrc(), f = ctx.createBiquadFilter(), env = ctx.createGain();
  f.type = type; f.Q.value = q;
  f.frequency.setValueAtTime(f0, t); f.frequency.exponentialRampToValueAtTime(Math.max(40, f1), t + dur);
  env.gain.setValueAtTime(0.0001, t);
  env.gain.exponentialRampToValueAtTime(vol, t + Math.min(0.02, dur * 0.2));
  env.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  s.connect(f).connect(env);
  if (!route(env, { ...o, vol: 1 }, t)) return;
  s.start(t); s.stop(t + dur + 0.05);
}

// ---------- charge riser (held throw) ----------
let riser: { osc: OscillatorNode; n: AudioBufferSourceNode; f: BiquadFilterNode; g: GainNode } | null = null;
export function chargeLevel(c: number) {
  if (!ctx || muted) { stopRiser(); return; }
  if (c <= 0.02) { stopRiser(); return; }
  if (!riser) {
    const osc = ctx.createOscillator(), n = noiseSrc(), f = ctx.createBiquadFilter(), g = ctx.createGain();
    osc.type = 'sawtooth'; f.type = 'bandpass'; f.Q.value = 6; g.gain.value = 0;
    const og = ctx.createGain(); og.gain.value = 0.05;
    osc.connect(og).connect(f); n.connect(f); f.connect(g).connect(bus.sfx!);
    osc.start(); n.start();
    riser = { osc, n, f, g };
  }
  const t = ctx.currentTime;
  riser.osc.frequency.setTargetAtTime(90 + c * 160, t, 0.05);
  riser.f.frequency.setTargetAtTime(500 + c * 2600, t, 0.05);
  riser.g.gain.setTargetAtTime(0.05 + c * 0.12, t, 0.05);
}
function stopRiser() {
  if (!riser || !ctx) return;
  const r = riser; riser = null;
  r.g.gain.setTargetAtTime(0, ctx.currentTime, 0.03);
  setTimeout(() => { r.osc.stop(); r.n.stop(); }, 200);
}

// ---------- ambience beds per map ----------
let amb: { nodes: AudioScheduledSourceNode[]; g: GainNode } | null = null;
export function startAmbience(map: string) {
  stopAmbience();
  if (!ctx) return;
  const t = ctx.currentTime, g = ctx.createGain(); g.gain.value = 0; g.gain.setTargetAtTime(1, t, 1.2);
  g.connect(bus.amb!);
  const nodes: AudioScheduledSourceNode[] = [];
  const bed = (f: number, q: number, vol: number, lfoHz: number, type: BiquadFilterType = 'lowpass') => {
    const n = noiseSrc(), fl = ctx!.createBiquadFilter(), vg = ctx!.createGain(), lfo = ctx!.createOscillator(), lg = ctx!.createGain();
    fl.type = type; fl.frequency.value = f; fl.Q.value = q; vg.gain.value = vol;
    lfo.frequency.value = lfoHz; lg.gain.value = vol * 0.6; lfo.connect(lg).connect(vg.gain);
    n.connect(fl).connect(vg).connect(g); n.start(); lfo.start(); nodes.push(n, lfo);
  };
  switch (map) {
    case 'frostbyte': bed(500, 0.7, 0.16, 0.07); bed(1800, 4, 0.03, 0.13, 'bandpass'); break; // wind gusts + whistle
    case 'magma': bed(120, 0.8, 0.3, 0.05); bed(900, 1, 0.03, 0.4, 'bandpass'); break; // rumble + hiss
    case 'neon': bed(200, 0.5, 0.12, 0.03); bed(3200, 8, 0.012, 0.02, 'bandpass'); break; // city hum + neon buzz
    case 'ruins': bed(700, 0.6, 0.08, 0.09); bed(4200, 3, 0.012, 0.6, 'bandpass'); break; // breeze + leaves
    default: bed(300, 0.6, 0.12, 0.06); bed(2400, 5, 0.01, 0.2, 'bandpass'); // yard wind + metal ring
  }
  amb = { nodes, g };
}
export function stopAmbience() {
  if (!amb || !ctx) return;
  const a = amb; amb = null;
  a.g.gain.setTargetAtTime(0, ctx.currentTime, 0.4);
  setTimeout(() => a.nodes.forEach((n) => { try { n.stop(); } catch { /* already stopped */ } }), 1500);
}

// ---------- heartbeat at low health ----------
let beatAt = 0;
export function lowHealth(frac: number) {
  if (!ctx || muted || frac > 0.3 || frac <= 0) return;
  const now = performance.now();
  if (now - beatAt < 520 + frac * 1400) return;
  beatAt = now;
  tone(55, 0.12, 'sine', 0.35, 0.7, { bus: 'ui', reverb: 0 });
  tone(50, 0.14, 'sine', 0.25, 0.7, { bus: 'ui', reverb: 0, delay: 0.16 });
}

/** Announcer: samples if present, otherwise the browser's speech voice. */
export function announce(key: string, text: string) {
  if (!ctx || muted) return;
  if (sample('vo_' + key, { bus: 'ui', jitter: 0, reverb: 0.15, vol: 1.1 })) return;
  try {
    const u = new SpeechSynthesisUtterance(text);
    u.rate = 1.05; u.pitch = 0.7; u.volume = Math.min(1, volume);
    speechSynthesis.cancel(); speechSynthesis.speak(u);
  } catch { /* no speech */ }
}

type P = { x: number; y?: number; z: number } | undefined;
export const sfx = {
  step(surface: string, pos: P, me: boolean, run: number) {
    const v = (me ? 0.35 : 0.5) * (0.6 + run * 0.4);
    if (!sample('step_' + surface, { pos, vol: v, jitter: 0.12, reverb: 0.15 })) {
      const f = surface === 'snow' ? 900 : surface === 'metal' ? 2400 : surface === 'grass' ? 1400 : 1100;
      noise(0.09, v * 0.5, f, f * 0.5, 'bandpass', 1.2, { pos, reverb: 0.1 });
    }
  },
  land(pos: P) { if (!sample('land', { pos, vol: 0.7 })) noise(0.16, 0.4, 600, 120, 'lowpass', 0.8, { pos }); },
  throw(big: boolean, pos: P) {
    if (!sample(big ? 'throw_big' : 'whoosh', { pos, vol: big ? 0.9 : 0.6, rate: big ? 0.85 : 1.1 }))
      noise(big ? 0.3 : 0.2, big ? 0.5 : 0.35, big ? 600 : 900, big ? 2400 : 3200, 'bandpass', 2.5, { pos });
    if (big) tone(160, 0.25, 'triangle', 0.15, 0.5, { pos });
  },
  splat(pos: P) {
    if (!sample('splat', { pos, vol: 0.5, cooldown: 25 })) { noise(0.18, 0.35, 1600, 400, 'bandpass', 0.9, { pos }); noise(0.08, 0.25, 300, 120, 'lowpass', 1, { pos }); }
  },
  hit(mine: boolean, onMe: boolean, pos: P, tag = '') {
    // world layer: snow burst + body thump at the victim
    if (!sample('snow_hit', { pos, vol: 0.8 })) noise(0.22, 0.5, 2200, 500, 'bandpass', 0.8, { pos });
    if (!sample('body_hit', { pos, vol: 0.7 })) noise(0.12, 0.6, 220, 80, 'lowpass', 1, { pos });
    // feedback layer for the shooter / victim
    if (mine) {
      if (tag.includes('head')) { if (!sample('headshot', { bus: 'ui', jitter: 0 })) { tone(1320, 0.12, 'sine', 0.3, 1.0, { bus: 'ui', reverb: 0.2 }); tone(1980, 0.18, 'sine', 0.2, 1.0, { bus: 'ui', delay: 0.05 }); } }
      else if (!sample('hitmark', { bus: 'ui', jitter: 0.03 })) tone(1700, 0.05, 'square', 0.12, 0.8, { bus: 'ui', reverb: 0 });
    }
    if (onMe) { noise(0.25, 0.6, 400, 90, 'lowpass', 0.7, { bus: 'ui', reverb: 0 }); tone(90, 0.2, 'sine', 0.4, 0.5, { bus: 'ui', reverb: 0 }); }
  },
  kill(streak: number) {
    if (!sample('kill', { bus: 'ui', jitter: 0 })) { tone(660, 0.12, 'triangle', 0.25, 1, { bus: 'ui' }); tone(990, 0.22, 'triangle', 0.25, 1, { bus: 'ui', delay: 0.09 }); tone(1320, 0.3, 'sine', 0.15, 1, { bus: 'ui', delay: 0.18 }); }
    if (streak === 2) announce('double', 'Double knockout');
    else if (streak === 3) announce('triple', 'Triple knockout');
    else if (streak >= 5 && streak % 5 === 0) announce('unstoppable', 'Unstoppable');
  },
  death() { if (!sample('death', { bus: 'ui' })) { tone(300, 0.6, 'sawtooth', 0.15, 0.25, { bus: 'ui' }); noise(0.5, 0.4, 800, 100, 'lowpass', 0.7, { bus: 'ui' }); } },
  pickup(pos: P) { if (!sample('pickup', { pos, vol: 0.8 })) { tone(700, 0.08, 'sine', 0.25, 1, { pos }); tone(1050, 0.14, 'sine', 0.25, 1, { pos, delay: 0.07 }); } },
  dash(pos: P) { if (!sample('dash', { pos, vol: 0.7 })) noise(0.22, 0.4, 500, 2600, 'bandpass', 1.5, { pos }); },
  jump(pos: P) { noise(0.14, 0.18, 700, 1800, 'bandpass', 1.2, { pos }); },
  special(pos: P) { if (!sample('special', { pos })) { tone(200, 0.4, 'sawtooth', 0.15, 3, { pos }); noise(0.4, 0.3, 300, 3000, 'bandpass', 2, { pos }); } },
  erupt(pos: P) { if (!sample('erupt', { pos, vol: 1 })) noise(0.9, 0.6, 400, 60, 'lowpass', 0.8, { pos }); },
  click() { if (!sample('click', { bus: 'ui', jitter: 0.04 })) tone(600, 0.05, 'sine', 0.15, 1, { bus: 'ui', reverb: 0 }); },
  hover() { if (!sample('hover', { bus: 'ui', jitter: 0.05, vol: 0.4, cooldown: 40 })) tone(900, 0.03, 'sine', 0.05, 1, { bus: 'ui', reverb: 0 }); },
  confirm() { if (!sample('confirm', { bus: 'ui', jitter: 0 })) { tone(520, 0.1, 'triangle', 0.2, 1, { bus: 'ui' }); tone(780, 0.18, 'triangle', 0.2, 1, { bus: 'ui', delay: 0.08 }); } },
  tick() { tone(880, 0.08, 'square', 0.12, 1, { bus: 'ui', reverb: 0.1 }); },
  go() { tone(440, 0.3, 'sawtooth', 0.12, 2, { bus: 'ui' }); noise(0.5, 0.25, 300, 4000, 'bandpass', 1, { bus: 'ui' }); },
};
