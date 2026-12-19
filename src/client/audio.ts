import { lsGet, lsSet } from './storage';
// Tiny synthesized sound effects (no audio files needed).
let ctx: AudioContext | null = null;
let master: GainNode | null = null;
export let muted = lsGet('ss_muted') === '1';
let volume = Number(lsGet('ss_vol') ?? '1') || (lsGet('ss_vol') === '0' ? 0 : 1);
export const getVolume = () => volume;
export function setVolume(v: number) { volume = v; lsSet('ss_vol', String(v)); if (master) master.gain.value = 0.35 * v; }

export function unlockAudio() {
  if (!ctx) {
    ctx = new AudioContext();
    master = ctx.createGain();
    master.gain.value = 0.35 * volume;
    master.connect(ctx.destination);
  }
  if (ctx.state === 'suspended') ctx.resume();
}

export function toggleMute() {
  muted = !muted;
  lsSet('ss_muted', muted ? '1' : '0');
  return muted;
}

function tone(freq: number, dur: number, type: OscillatorType, vol: number, slide = 0) {
  if (!ctx || !master || muted) return;
  const t = ctx.currentTime;
  const o = ctx.createOscillator();
  const g = ctx.createGain();
  o.type = type;
  o.frequency.setValueAtTime(freq, t);
  if (slide) o.frequency.exponentialRampToValueAtTime(Math.max(30, freq * slide), t + dur);
  g.gain.setValueAtTime(vol, t);
  g.gain.exponentialRampToValueAtTime(0.001, t + dur);
  o.connect(g).connect(master);
  o.start(t);
  o.stop(t + dur);
}

function noise(dur: number, vol: number, freq = 800) {
  if (!ctx || !master || muted) return;
  const t = ctx.currentTime;
  const buf = ctx.createBuffer(1, Math.floor(ctx.sampleRate * dur), ctx.sampleRate);
  const d = buf.getChannelData(0);
  for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / d.length);
  const s = ctx.createBufferSource();
  s.buffer = buf;
  const f = ctx.createBiquadFilter();
  f.type = 'lowpass';
  f.frequency.value = freq;
  const g = ctx.createGain();
  g.gain.value = vol;
  s.connect(f).connect(g).connect(master);
  s.start(t);
}

export const sfx = {
  throw: (big: boolean) => tone(big ? 300 : 520, 0.12, 'triangle', 0.25, big ? 0.4 : 0.6),
  hit: (mine: boolean) => { tone(mine ? 880 : 180, 0.1, 'square', mine ? 0.18 : 0.25, 0.5); noise(0.08, 0.2, 2000); },
  kill: () => { tone(660, 0.1, 'square', 0.2); setTimeout(() => tone(990, 0.18, 'square', 0.2), 90); },
  death: () => { tone(300, 0.5, 'sawtooth', 0.25, 0.2); noise(0.4, 0.3, 600); },
  pickup: () => { tone(700, 0.08, 'sine', 0.25); setTimeout(() => tone(1050, 0.12, 'sine', 0.25), 70); },
  dash: () => noise(0.15, 0.2, 1200),
  special: () => tone(200, 0.35, 'sawtooth', 0.2, 3),
  splash: () => noise(0.06, 0.08, 1500),
  erupt: () => noise(0.7, 0.4, 300),
  click: () => tone(600, 0.05, 'sine', 0.15),
};
