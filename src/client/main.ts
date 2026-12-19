import { lsGet, lsSet } from './storage';
import '@fontsource/bebas-neue/400.css';
import '@fontsource/rajdhani/600.css';
import '@fontsource/rajdhani/700.css';
import { BotBrain } from '../shared/bots';
import { MAPS, MAP_IDS } from '../shared/maps';
import { applyRoster, applySnapshot, packInput, type ServerMsg } from '../shared/net';
import { BOT_NAMES, ROBOTS, ROBOT_IDS } from '../shared/robots';
import { AMMO_MAX, Game, MODE_INFO, SPECIAL_CD, DASH_CD, TICK } from '../shared/sim';
import type { Difficulty, GameEvent, Input, MapId, ModeId, Robot, RobotId } from '../shared/types';
import { preloadAudio, sampleUrls, sfx, toggleMute, unlockAudio, muted, getVolume, setVolume, setListener, chargeLevel, startAmbience, stopAmbience, lowHealth, announce } from './audio';
import { Controls } from './input';
import { Renderer } from './render';
import { loadAssets, loadMap } from './assets';

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;

// ---------- settings ----------
const store = {
  get name() { return lsGet('ss_name') || `Pilot${Math.floor(Math.random() * 900 + 100)}`; },
  set name(v: string) { lsSet('ss_name', v); },
  get robot() { return (lsGet('ss_robot') as RobotId) || 'bolt'; },
  set robot(v: RobotId) { lsSet('ss_robot', v); },
  get mode() { return (lsGet('ss_mode') as ModeId) || 'ai'; },
  set mode(v: ModeId) { lsSet('ss_mode', v); },
  get map() { return (lsGet('ss_map') as MapId | 'random') || 'random'; },
  set map(v: MapId | 'random') { lsSet('ss_map', v); },
  get diff() { return (lsGet('ss_diff') as Difficulty) || 'normal'; },
  set diff(v: Difficulty) { lsSet('ss_diff', v); },
};

const SERVER_URL: string =
  new URLSearchParams(location.search).get('server') || (import.meta.env.VITE_SERVER_URL as string | undefined) || '';

// ---------- core objects ----------
const canvas = $<HTMLCanvasElement>('view');
const renderer = new Renderer(canvas, $('labels'));
const controls = new Controls(canvas);

let game: Game | null = null;
let meId = 0;
let brains = new Map<number, BotBrain>();
let online: WebSocket | null = null;
let onlineMode: ModeId = 'ffa';
let acc = 0;
let last = performance.now();
let ended = false;
let ready = false; // map built, match running
let pingMs = 0;
let lastSnapAt = 0;
let lastPingSent = 0;
let showBoard = false;
let lastHpSeen = 0;

// ---------- menu ----------
const ROLE: Record<RobotId, string> = { bolt: 'All-rounder', tanko: 'Tank', zipp: 'Speedster', mossbot: 'Survivor', pincer: 'Brawler', glimmer: 'Sharpshooter' };
const MODE_ICON: Record<ModeId, string> = { tdm: '&#9876;', ffa: '&#9733;', ai: '&#9760;' };
const SPECIAL_TXT: Record<RobotId, string> = {
  bolt: 'throws three snowballs in a fan', tanko: 'raises a wall of packed snow', zipp: 'blinks forward out of danger',
  mossbot: 'heals over a few seconds', pincer: 'knocks back everyone close', glimmer: 'next throws hit much harder',
};
function bar(v: number, max: number) { return `<i><b style="width:${Math.round(Math.min(1, v / max) * 100)}%"></b></i>`; }

function heroInfo() {
  const id = store.robot, r = ROBOTS[id];
  const el = $('hero-info');
  el.innerHTML = `<div class="role">${ROLE[id]}</div><div class="nm">${esc(r.name)}</div><div class="ds">${esc(r.blurb)}</div>
    <div class="stat"><span>HEALTH</span>${bar(r.hp, 140)}</div>
    <div class="stat"><span>SPEED</span>${bar(r.speed, 8.6)}</div>
    <div class="stat"><span>SIZE</span>${bar(r.radius, 0.9)}</div>
    <div class="sp"><b>${esc(r.special.toUpperCase())}</b> · ${SPECIAL_TXT[id]}</div>
    <div class="dots">${ROBOT_IDS.map((x) => `<i class="${x === id ? 'on' : ''}"></i>`).join('')}</div>`;
  el.style.animation = 'none'; void el.offsetWidth; el.style.animation = '';
  renderer.showcaseType = id;
}
function cycleHero(d: number) {
  const i = ROBOT_IDS.indexOf(store.robot);
  store.robot = ROBOT_IDS[(i + d + ROBOT_IDS.length) % ROBOT_IDS.length];
  sfx.click(); heroInfo();
}

function buildMenu() {
  const nameIn = $<HTMLInputElement>('name');
  nameIn.value = store.name;
  nameIn.onchange = () => (store.name = nameIn.value.trim().slice(0, 14) || store.name);
  heroInfo();

  const modes = $('modes');
  modes.innerHTML = '';
  for (const id of ['tdm', 'ffa', 'ai'] as ModeId[]) {
    const m = MODE_INFO[id];
    const b = document.createElement('button');
    b.className = 'mode' + (store.mode === id ? ' sel' : '');
    b.innerHTML = `<span class="ic">${MODE_ICON[id]}</span><div class="nm">${m.name}</div><div class="ds">${m.blurb}</div>`;
    b.onclick = () => { store.mode = id; sfx.click(); buildMenu(); };
    modes.appendChild(b);
  }

  const maps = $('maps');
  maps.innerHTML = '';
  for (const id of ['random', ...MAP_IDS] as (MapId | 'random')[]) {
    const b = document.createElement('button');
    b.className = 'map' + (store.map === id ? ' sel' : '') + (id === 'random' ? ' rnd' : '');
    if (id === 'random') b.innerHTML = '<span>? Random</span>';
    else { b.style.backgroundImage = `url(./textures/thumb_${id}.jpg)`; b.innerHTML = `<span>${MAPS[id].name}</span>`; b.title = MAPS[id].twist; }
    b.onclick = () => { store.map = id; sfx.click(); buildMenu(); };
    maps.appendChild(b);
  }

  const diff = $('diff');
  diff.querySelectorAll('button').forEach((b) => {
    b.classList.toggle('sel', b.dataset.v === store.diff);
    b.onclick = () => { store.diff = b.dataset.v as Difficulty; sfx.click(); buildMenu(); };
  });
  $('play-sub').textContent = store.mode === 'ai' ? 'survive 15 bots' : store.mode === 'tdm' ? 'team battle vs bots' : 'free-for-all vs bots';

  const onlineBtn = $<HTMLButtonElement>('play-online');
  const note = $('online-note');
  onlineBtn.disabled = store.mode === 'ai' || !SERVER_URL;
  note.textContent = store.mode === 'ai' ? '' : !SERVER_URL ? 'Online play is coming soon' : '';
}

$('hero-prev').onclick = () => cycleHero(-1);
$('hero-next').onclick = () => cycleHero(1);
addEventListener('keydown', (e) => {
  if ($('menu').classList.contains('hidden') || document.activeElement?.tagName === 'INPUT') return;
  if (e.code === 'ArrowLeft' || e.code === 'KeyA') cycleHero(-1);
  if (e.code === 'ArrowRight' || e.code === 'KeyD') cycleHero(1);
  if (e.code === 'Enter' && !$<HTMLButtonElement>('play-bots').disabled) $('play-bots').click();
});
// swipe on the character to switch
{
  let sx = 0, st = 0;
  canvas.addEventListener('pointerdown', (e) => { sx = e.clientX; st = performance.now(); });
  canvas.addEventListener('pointerup', (e) => {
    if ($('menu').classList.contains('hidden')) return;
    const dx = e.clientX - sx;
    if (Math.abs(dx) > 50 && performance.now() - st < 600) cycleHero(dx < 0 ? 1 : -1);
  });
}
$('btn-settings').onclick = () => { sfx.click(); openSettings(); };
$('settings-close').onclick = () => { sfx.click(); $('settings').classList.add('hidden'); };
function openSettings() {
  const sens = $<HTMLInputElement>('sens'), vol = $<HTMLInputElement>('vol');
  sens.value = String(controls.sens / 0.0024);
  sens.oninput = () => { controls.sens = 0.0024 * Number(sens.value); controls.touchSens = 0.0065 * Number(sens.value); lsSet('ss_sens', String(controls.sens)); };
  vol.value = String(getVolume());
  vol.oninput = () => setVolume(Number(vol.value));
  $('gfx').querySelectorAll('button').forEach((b) => {
    b.classList.toggle('sel', b.dataset.v === renderer.quality);
    b.onclick = () => { renderer.setQuality(b.dataset.v as 'low' | 'high'); lsSet('ss_gfx', renderer.quality); openSettings(); };
  });
  $('settings').classList.remove('hidden');
}
function playClicked() {
  unlockAudio(); sfx.confirm();
  if (!lsGet('ss_howto')) {
    $('howto').classList.remove('hidden');
    $('howto-go').onclick = () => { lsSet('ss_howto', '1'); $('howto').classList.add('hidden'); startOffline(); };
    return;
  }
  startOffline();
}

$('play-bots').onclick = () => playClicked();
$('play-online').onclick = () => { unlockAudio(); startOnline(); };
$('again').onclick = () => { unlockAudio(); online ? hideResults() : startOffline(); };
$('to-menu').onclick = () => toMenu();
$('btn-menu').onclick = () => pause(true);
let paused = false, wasLocked = false;
function pause(on: boolean) {
  if (on && (!game || ended)) return;
  paused = on;
  $('pause').classList.toggle('hidden', !on);
  if (on) { controls.releaseLock(); chargeLevel(0); }
  else if (!controls.touch) controls.requestLock();
}
$('pause-resume').onclick = () => { sfx.click(); pause(false); };
$('pause-settings').onclick = () => { sfx.click(); openSettings(); };
$('pause-leave').onclick = () => { sfx.click(); pause(false); controls.releaseLock(); toMenu(); };
addEventListener('keydown', (e) => { if (e.code === 'Escape' && game && !ended && !controls.locked) pause(!paused); });
$('btn-mute').onclick = () => { $('btn-mute').innerHTML = toggleMute() ? '&#128263;' : '&#128266;'; };
$('btn-mute').innerHTML = muted ? '&#128263;' : '&#128266;';
$('score').onclick = () => { showBoard = !showBoard; };
addEventListener('keydown', (e) => { if (e.code === 'Tab') { e.preventDefault(); showBoard = true; } });
addEventListener('keyup', (e) => { if (e.code === 'Tab') showBoard = false; });

function pickMap(): MapId {
  return store.map === 'random' ? MAP_IDS[Math.floor(Math.random() * MAP_IDS.length)] : store.map;
}

// ---------- offline ----------
function startOffline() {
  closeOnline();
  ready = false;
  store.name = $<HTMLInputElement>('name').value.trim().slice(0, 14) || store.name;
  const mode = store.mode;
  game = new Game(mode, pickMap());
  const me = game.addRobot(store.name, store.robot, false, mode === 'tdm' ? 0 : undefined);
  meId = me.id;
  brains = new Map();
  const total = MODE_INFO[mode].size;
  const names = [...BOT_NAMES].sort(() => Math.random() - 0.5);
  const diff: Difficulty = mode === 'ai' ? 'hard' : store.diff;
  for (let i = 1; i < total; i++) {
    const type = ROBOT_IDS[Math.floor(Math.random() * ROBOT_IDS.length)];
    const bot = game.addRobot(names[i % names.length], type, true);
    const brain = new BotBrain(bot.id, diff);
    if (mode === 'ai' && i % 5 === 0) brain.focusId = meId; // a few gauntlet bots prefer the player
    brains.set(bot.id, brain);
  }
  const g0 = game;
  flash('Loading map…', 8000);
  void loadMap(game.map.id).then(() => { if (game === g0) beginMatch(); });
}

function beginMatch() {
  if (!game) return;
  ready = true;
  renderer.mode = game.mode;
  renderer.meId = meId;
  renderer.buildMap(game);
  const me = game.robots.get(meId);
  if (me) {
    renderer.camTarget.set(me.x, 1.75, me.z);
    controls.yaw = me.aim; controls.pitch = -0.15;
    lastHpSeen = me.hp;
  }
  if (!controls.touch && !renderer.mobile) controls.requestLock();
  ended = false;
  acc = 0;
  hideResults();
  $('menu').classList.add('hidden');
  $('hud').classList.remove('hidden');
  controls.enabled = true;
  flash(`${MAPS[game.map.id].name}`, 1800);
  startAmbience(game.map.id);
  if (!online) countdown();
}

// ---------- online ----------
function wsUrl(base: string) {
  if (base.startsWith('ws')) return base;
  return base.replace(/^http/, 'ws');
}

function startOnline() {
  closeOnline();
  store.name = $<HTMLInputElement>('name').value.trim().slice(0, 14) || store.name;
  onlineMode = store.mode === 'tdm' ? 'tdm' : 'ffa';
  $('online-note').textContent = 'Connecting… (a sleeping free server can take up to a minute to wake)';
  const ws = new WebSocket(wsUrl(SERVER_URL));
  online = ws;
  ws.onopen = () => ws.send(JSON.stringify({ t: 'join', name: store.name, robot: store.robot, mode: onlineMode }));
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data) as ServerMsg;
    if (m.t === 'welcome') {
      ready = false;
      game = new Game(m.mode, m.map);
      game.duration = m.duration;
      applyRoster(game, m.roster);
      meId = m.you;
      brains = new Map();
      const g0 = game;
      void loadMap(m.map).then(() => { if (game === g0) beginMatch(); });
    } else if (m.t === 'roster' && game) {
      applyRoster(game, m.roster);
    } else if (m.t === 's' && game) {
      applySnapshot(game, m.d);
      lastSnapAt = performance.now();
      handleEvents(m.d.e);
    } else if (m.t === 'pong') {
      pingMs = Math.round(performance.now() - m.c);
    }
  };
  ws.onclose = () => {
    if (online !== ws) return;
    online = null;
    if (!$('hud').classList.contains('hidden')) flash('Disconnected from server', 3000);
    setTimeout(() => { if (!online) toMenu(); }, 2500);
  };
  ws.onerror = () => { $('online-note').textContent = 'Could not reach the game server.'; };
}

function closeOnline() {
  if (online) { const ws = online; online = null; ws.close(); }
}

function toMenu() {
  paused = false; $('pause').classList.add('hidden'); wasLocked = false;
  stopAmbience(); chargeLevel(0);
  closeOnline();
  ready = false;
  controls.releaseLock();
  game = null;
  controls.enabled = false;
  renderer.clear();
  $('hud').classList.add('hidden');
  hideResults();
  $('scoreboard').classList.add('hidden');
  $('menu').classList.remove('hidden');
  buildMenu();
}

// ---------- events / feedback ----------
const SURFACE: Record<string, string> = { rustyard: 'concrete', frostbyte: 'snow', neon: 'concrete', ruins: 'grass', magma: 'rock' };
function posOf(id: number | undefined, e?: GameEvent) {
  const r = id !== undefined ? game?.robots.get(id) : undefined;
  if (r) return { x: r.x, y: r.y + 1.2, z: r.z };
  return e ? { x: e.x, y: (e.y ?? 0) + 0.5, z: e.z } : undefined;
}
renderer.onStep = (r, k) => { if (game) sfx.step(SURFACE[game.map.id] ?? 'concrete', { x: r.x, y: r.y, z: r.z }, r.id === meId, k); };
renderer.onLand = (r) => sfx.land({ x: r.x, y: r.y, z: r.z });

function handleEvents(events: GameEvent[]) {
  if (!game) return;
  renderer.handleEvents(events, game);
  for (const e of events) {
    switch (e.kind) {
      case 'throw': sfx.throw(e.s === 'big', posOf(e.a, e)); break;
      case 'splash': sfx.splat({ x: e.x, y: e.y ?? 0, z: e.z }); break;
      case 'hit': {
        const tag = e.s ?? '';
        sfx.hit(e.a === meId, e.b === meId, posOf(e.b, e), tag);
        if (e.a === meId) {
          const hm = $('hitmark');
          hm.textContent = tag.includes('head') ? 'HEADSHOT' : tag.includes('air') ? 'AIR HIT' : '✕';
          hm.classList.toggle('big', tag.includes('head') || tag.includes('air'));
          hm.classList.add('on'); clearTimeout(hmTimer); hmTimer = window.setTimeout(() => hm.classList.remove('on'), tag.length > 3 ? 600 : 140);
          damageNumber(e, tag);
        }
        break;
      }
      case 'kill':
        if (e.a === meId) {
          const me = game.robots.get(meId);
          const st = me?.streak ?? 1;
          sfx.kill(st);
          banner(st >= 5 ? 'UNSTOPPABLE' : st === 4 ? 'RAMPAGE' : st === 3 ? 'TRIPLE KNOCKOUT' : st === 2 ? 'DOUBLE KNOCKOUT' : 'KNOCKOUT', st >= 3 ? 'gold' : '');
        }
        if (e.b === meId) sfx.death();
        break;
      case 'pickup': sfx.pickup(posOf(e.a, e)); break;
      case 'dash': sfx.dash(posOf(e.a, e)); break;
      case 'jump': sfx.jump(posOf(e.a, e)); break;
      case 'special': sfx.special(posOf(e.a, e)); break;
      case 'erupt': if (e.s === 'boom') sfx.erupt({ x: e.x, z: e.z }); break;
    }
  }
}

// ---------- live match feel: banners, damage numbers, countdown ----------
let bannerTimer = 0;
function banner(text: string, cls = '') {
  const el = $('banner');
  el.className = cls; el.textContent = text;
  void el.offsetWidth; el.classList.add('show');
  clearTimeout(bannerTimer); bannerTimer = window.setTimeout(() => el.classList.remove('show'), 1400);
}
function damageNumber(e: GameEvent, tag: string) {
  const t = game?.robots.get(e.b!);
  if (!t) return;
  const p = renderer.project(t.x, t.y + 2.1, t.z);
  if (!p) return;
  const d = document.createElement('div');
  d.className = 'dmg' + (tag.includes('head') ? ' head' : tag.includes('air') ? ' air' : '');
  d.textContent = String(Math.round(Number(tag.split(' ')[0]) || 0));
  d.style.left = `${p.x + (Math.random() * 30 - 15)}px`; d.style.top = `${p.y}px`;
  $('labels').appendChild(d);
  setTimeout(() => d.remove(), 900);
}
let countdownUntil = 0;
function countdown() {
  countdownUntil = performance.now() + 3200;
  const el = $('countdown');
  const steps = ['3', '2', '1', 'FIGHT!'];
  steps.forEach((s, i) => setTimeout(() => {
    el.textContent = s; el.classList.remove('pop'); void el.offsetWidth; el.classList.add('pop');
    if (i < 3) { sfx.tick(); announce(String(3 - i), String(3 - i)); } else { sfx.go(); announce('go', 'Fight!'); }
    if (i === 3) setTimeout(() => (el.textContent = ''), 700);
  }, i * 800));
}

let flashTimer = 0;
let hmTimer = 0;
function flash(text: string, ms: number) {
  const el = $('center-msg');
  el.textContent = text;
  clearTimeout(flashTimer);
  flashTimer = window.setTimeout(() => (el.textContent = ''), ms);
}

/** Touch aim assist: the enemy closest to the crosshair direction, within 14 degrees and 28 m. */
function assistTarget(yaw: number): number | null {
  if (!game) return null;
  const me = game.robots.get(meId);
  if (!me) return null;
  let best: number | null = null, bd = 0.25;
  for (const r of game.robots.values()) {
    if (!r.alive || !game.isEnemy(me, r) || game.hidden(r)) continue;
    const d = Math.hypot(r.x - me.x, r.z - me.z);
    if (d > 28) continue;
    const a = Math.atan2(r.z - me.z, r.x - me.x);
    const diff = Math.abs(Math.atan2(Math.sin(a - yaw), Math.cos(a - yaw)));
    if (diff < bd) { bd = diff; best = a; }
  }
  return best;
}

// ---------- HUD ----------
function fmtTime(s: number) {
  s = Math.max(0, Math.ceil(s));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}
function esc(s: string) {
  return s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!);
}

function boardHtml(g: Game) {
  const row = (r: Robot, i: number) =>
    `<tr class="${r.id === meId ? 'me' : ''}"><td>${i + 1}</td><td>${esc(r.name)}<span class="tag">${ROBOTS[r.type].name}${r.isBot ? ' · bot' : ''}</span></td><td>${r.kills}</td><td>${r.deaths}</td></tr>`;
  const head = '<tr><th>#</th><th>Robot</th><th>KOs</th><th>Downs</th></tr>';
  const all = g.standings();
  if (g.mode === 'tdm') {
    return [0, 1].map((t) => `<div class="team-h t${t}">${t === 0 ? 'Cyan' : 'Magenta'} team · ${g.teamScore[t]}</div><table class="sb">${head}${all.filter((r) => r.team === t).map(row).join('')}</table>`).join('');
  }
  return `<table class="sb">${head}${all.map(row).join('')}</table>`;
}

let hudTick = 0;
let overAt = 0, hurried = false;
function updateHud(g: Game) {
  const me = g.robots.get(meId);
  $('timer').textContent = fmtTime(g.duration - g.time);
  if (g.mode === 'tdm') {
    $('score').innerHTML = `<span class="t0">${g.teamScore[0]}</span><span style="opacity:.5;font-size:12px">/ ${g.limit}</span><span class="t1">${g.teamScore[1]}</span>`;
  } else {
    const top = g.standings()[0];
    $('score').innerHTML = `<span>You ${me?.kills ?? 0}</span><span style="opacity:.5;font-size:12px">lead ${top?.kills ?? 0} / ${g.limit}</span>`;
  }
  if (me) {
    $('hp-fill').style.width = `${(me.hp / me.maxHp) * 100}%`;
    $('vignette').style.opacity = me.alive ? String(Math.max(0, (0.45 - me.hp / me.maxHp) * 2)) : '0';
    renderer.hurt = me.alive ? Math.max(0, (0.5 - me.hp / me.maxHp) * 2) : 0;
    $('shield-fill').style.width = `${(me.shield / me.maxHp) * 100}%`;
    $('hp-text').textContent = `${Math.ceil(me.hp)} / ${me.maxHp}${me.shield > 0 ? ` +${Math.ceil(me.shield)}` : ''}`;
    let pips = '';
    for (let i = 0; i < AMMO_MAX; i++) pips += `<i class="${i < me.freeCharges ? 'free' : i < me.ammo ? 'on' : ''}"></i>`;
    $('ammo').innerHTML = pips;
    const sp = $('btn-special'), da = $('btn-dash');
    (sp.querySelector('.cd') as HTMLElement).style.height = `${(me.specialCd / SPECIAL_CD) * 100}%`;
    (da.querySelector('.cd') as HTMLElement).style.height = `${(me.dashCd / DASH_CD) * 100}%`;
    sp.classList.toggle('ready', me.specialCd <= 0);
    da.classList.toggle('ready', me.dashCd <= 0);
    (sp.querySelector('.lbl') as HTMLElement).textContent = ROBOTS[me.type].special.toUpperCase().replace('OVERCHARGE', 'OVER CHARGE');
    if (!me.alive && !ended) $('center-msg').textContent = `Respawning in ${Math.max(0, me.respawnAt - g.time).toFixed(1)}s`;
    else if ($('center-msg').textContent?.startsWith('Respawning')) $('center-msg').textContent = '';
    const ringC = me.freeCharges > 0 ? 1 : me.charging ? me.charge : 0;
    ($('charge-ring') as unknown as SVGCircleElement).style.strokeDashoffset = String(100.5 * (1 - ringC));
    if (me.hp < lastHpSeen - 0.5 && navigator.vibrate) navigator.vibrate(25);
    lastHpSeen = me.hp;
  }
  if (hudTick++ % 6 === 0) {
    $('feed').innerHTML = g.feed.slice(-5).map((f) => {
      const col = (t: number) => (g.mode === 'tdm' ? (t === 0 ? '#2ee6ff' : t === 1 ? '#ff3aa8' : '#ccc') : '#fff');
      return `<div><span style="color:${col(f.kTeam)}">${esc(f.killer)}</span> ✦ <span style="color:${col(f.vTeam)}">${esc(f.victim)}</span>${f.note ? `<b class="note">${esc(f.note)}</b>` : ''}</div>`;
    }).join('');
    const sb = $('scoreboard');
    sb.classList.toggle('hidden', !showBoard);
    if (showBoard) sb.innerHTML = boardHtml(g);
    $('ping').textContent = online ? `${pingMs} ms` : '';
  }
}

function showResults(g: Game) {
  ended = true;
  controls.releaseLock();
  controls.enabled = false;
  const me = g.robots.get(meId);
  let title = g.winner;
  if (g.mode === 'tdm' && me) {
    const won = g.teamScore[me.team] > g.teamScore[1 - me.team];
    title = g.teamScore[0] === g.teamScore[1] ? 'Draw' : won ? 'Victory!' : 'Defeat';
  } else if (me && g.standings()[0]?.id === meId) title = 'You win!';
  $('results-title').textContent = title;
  if (/draw/i.test(title)) announce('draw', "It's a tie");
  else if (/victory|win/i.test(title)) announce('victory', 'You win');
  else announce('defeat', 'You lose');
  $('results-table').innerHTML = boardHtml(g);
  $('results-note').textContent = online ? 'Next match starts automatically in a few seconds…' : '';
  $('again').textContent = online ? 'Keep playing' : 'Play again';
  $('results').classList.remove('hidden');
}
function hideResults() {
  $('results').classList.add('hidden');
}

// ---------- loop ----------
function frame(now: number) {
  requestAnimationFrame(frame);
  let dt = (now - last) / 1000;
  last = now;
  if (dt > 0.25) dt = 0.25;
  if (!game || !ready) { if (!$('menu').classList.contains('hidden')) renderer.renderShowcase(dt); return; }

  if ((!online && performance.now() < countdownUntil) || (paused && !online)) acc = 0;
  acc += dt;
  while (acc >= TICK && !(!online && (paused || performance.now() < countdownUntil))) {
    acc -= TICK;
    const input: Input = controls.enabled && !ended ? controls.read(assistTarget) : { mx: 0, mz: 0, aim: controls.yaw, pitch: 0.2, fire: false, dash: false, special: false };
    // throw toward whatever is under the crosshair (computed by the renderer each frame)
    input.aim = renderer.aimYaw; input.pitch = renderer.aimPitch; input.tgt = renderer.aimTargetId;
    if (online) {
      if (online.readyState === WebSocket.OPEN) {
        online.send(JSON.stringify({ t: 'in', i: packInput(input) }));
        if (now - lastPingSent > 2000) { lastPingSent = now; online.send(JSON.stringify({ t: 'ping', c: now })); }
      }
    } else if (!game.over) {
      const inputs = new Map<number, Input>([[meId, input]]);
      for (const [id, b] of brains) {
        const r = game.robots.get(id);
        if (r) inputs.set(id, b.think(game, r, TICK));
      }
      renderer.snapPrev(game);
      game.step(TICK, inputs);
      handleEvents(game.events);
    }
  }
  if (game.over && !ended) {
    // final moments in slow motion, then the results
    if (!overAt) { overAt = now; if (game.duration - game.time <= 0.1) announce('timeover', 'Time over'); }
    if (now - overAt > 1800) { overAt = 0; showResults(game); }
  }
  const left = game.duration - game.time;
  if (!game.over && left < 30 && left > 29 && !hurried) { hurried = true; announce('hurry', 'Hurry up'); }
  if (left > 31) hurried = false;
  if (online && game.over === false && ended) { ended = false; hideResults(); controls.enabled = true; }
  void lastSnapAt;
  renderer.interp = !online;
  renderer.touchAim = controls.touch;
  renderer.stick = controls.touch ? controls.stick() : null;
  controls.friction = renderer.aimFriction;
  renderer.alpha = Math.max(0, Math.min(1, acc / TICK));
  renderer.render(game, overAt ? dt * 0.25 : dt, controls.yaw, controls.pitch);
  {
    const c = renderer.camera, me = game.robots.get(meId);
    setListener(c.position.x, c.position.y, c.position.z, Math.cos(renderer.camYaw), Math.sin(renderer.camYaw));
    chargeLevel(me && me.alive && me.charging && !ended ? me.charge : 0);
    if (me && me.alive) lowHealth(me.hp / me.maxHp);
  }
  renderer.drawMinimap(minimapCtx, game, controls.yaw);
  $('crosshair').classList.toggle('lock', renderer.aimLocked);
  updateHud(game);
}

const minimapCtx = $<HTMLCanvasElement>('minimap').getContext('2d')!;
controls.onLockChange = (l) => {
  document.body.classList.toggle('unlocked', !l);
  // losing the mouse mid-match (Esc, alt-tab) pauses instead of leaving the player stranded
  if (!l && wasLocked && game && !ended && !paused && $('settings').classList.contains('hidden')) pause(true);
  wasLocked = l;
  if (l && paused) pause(false);
};
document.body.classList.add('unlocked');
if (renderer.mobile) document.documentElement.classList.add('coarse');
if (lsGet('ss_gfx') === 'low') renderer.setQuality('low');

buildMenu();
requestAnimationFrame(frame);
const playBtns = [$<HTMLButtonElement>('play-bots')];
playBtns.forEach((b) => (b.disabled = true));

// ---------- loading screen: download everything up front, then one tap starts audio + fullscreen ----------
const TIPS = [
  'Hold to charge a harder, faster throw. Tap for a quick one.',
  'Hits in the air and to the head do extra damage.',
  'Snowballs arc: aim a little higher at long range.',
  'Dash sideways to dodge an incoming snowball.',
  'Duck behind walls to break line of sight, then pop out and throw.',
  'On phones: tap THROW to auto-aim at the nearest enemy, or drag it to aim yourself.',
  'Pick up the green crosses to heal.',
];
let tipI = Math.floor(Math.random() * TIPS.length);
const showTip = () => { $('ld-tip').textContent = 'TIP: ' + TIPS[tipI++ % TIPS.length]; };
showTip();
const tipTimer = setInterval(showTip, 3500);
(async () => {
  // weights roughly match download sizes (MB)
  const parts = { fighters: 0, maps: 0, sounds: 0 };
  const W = { fighters: 7.2, maps: 9.8, sounds: 0.8 };
  const upd = () => {
    const tot = W.fighters + W.maps + W.sounds;
    const p = (parts.fighters * W.fighters + parts.maps * W.maps + parts.sounds * W.sounds) / tot;
    $('ld-fill').style.width = `${Math.round(p * 100)}%`;
    $('ld-text').textContent = `Loading… ${Math.round(p * 100)}%`;
  };
  const urls = sampleUrls().length;
  let snd = 0, mapsDone = 0;
  try {
    await Promise.all([
      loadAssets((p) => { parts.fighters = p; upd(); }),
      ...MAP_IDS.map((id) => loadMap(id).then(() => { parts.maps = ++mapsDone / MAP_IDS.length; upd(); })),
      preloadAudio(() => { parts.sounds = ++snd / urls; upd(); }),
    ]);
  } catch (e) {
    console.error(e);
    $('ld-text').textContent = 'Could not load the game. Check your connection and reload.';
    return;
  }
  playBtns.forEach((b) => (b.disabled = false));
  buildMenu();
  renderer.setShowcaseBackdrop(store.map === 'random' ? 'frostbyte' : store.map);
  renderer.prewarmShowcase();
  $('ld-text').textContent = 'Ready';
  $('ld-fill').style.width = '100%';
  $('ld-go').classList.remove('hidden');
})();
$('ld-go').onclick = () => {
  unlockAudio(); sfx.confirm(); goImmersive();
  clearInterval(tipTimer);
  $('loader').classList.add('out');
  setTimeout(() => $('loader').remove(), 500);
};

if ('serviceWorker' in navigator && import.meta.env.PROD) {
  addEventListener('load', () => navigator.serviceWorker.register('./sw.js').catch(() => {}));
}
if (location.search.includes('debug')) {
  (window as unknown as Record<string, unknown>).__dbg = { get game() { return game; }, get meId() { return meId; }, renderer, controls };
}
// menu hover ticks
for (const id of ['menu', 'settings', 'howto']) {
  $(id).addEventListener('pointerover', (e) => {
    const b = (e.target as HTMLElement).closest('button');
    if (b && b !== lastHover) { lastHover = b; sfx.hover(); }
  });
}
let lastHover: Element | null = null;
addEventListener('pointerdown', () => unlockAudio(), { once: true });

// ---------- phones: always full screen + landscape ----------
const isPhone = matchMedia('(pointer: coarse)').matches;
function goImmersive() {
  if (!isPhone) return;
  const d = document as Document & { webkitFullscreenElement?: Element };
  const el = document.documentElement as HTMLElement & { webkitRequestFullscreen?: () => Promise<void> };
  const lock = () => { const o = screen.orientation as ScreenOrientation & { lock?: (o: string) => Promise<void> }; o?.lock?.('landscape').catch(() => {}); };
  if (!document.fullscreenElement && !d.webkitFullscreenElement) {
    const p = el.requestFullscreen ? el.requestFullscreen({ navigationUI: 'hide' }) : el.webkitRequestFullscreen?.();
    Promise.resolve(p).then(lock).catch(() => {});
  } else lock();
}
// browsers only allow full screen from a tap, so ask on every tap until we have it
addEventListener('pointerup', goImmersive);
addEventListener('touchend', goImmersive);
function checkOrientation() {
  $('rotate').classList.toggle('hidden', !(isPhone && innerWidth < innerHeight));
}
addEventListener('resize', checkOrientation);
screen.orientation?.addEventListener?.('change', checkOrientation);
checkOrientation();
