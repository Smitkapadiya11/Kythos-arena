import http from 'node:http';
import { WebSocketServer, WebSocket } from 'ws';
import { BotBrain } from '../src/shared/bots';
import { MAP_IDS } from '../src/shared/maps';
import { roster, snapshot, unpackInput, type ClientMsg, type ServerMsg } from '../src/shared/net';
import { BOT_NAMES, ROBOT_IDS, ROBOTS } from '../src/shared/robots';
import { Game, MODE_INFO, TICK } from '../src/shared/sim';
import type { GameEvent, Input, MapId, ModeId, RobotId } from '../src/shared/types';

const PORT = Number(process.env.PORT || 8787);
const SEND_EVERY = 2; // 30 Hz sim, 15 Hz snapshots

interface Player {
  ws: WebSocket;
  name: string;
  robot: RobotId;
  robotId: number;
  input: Input;
  lastMsg: number;
  msgCount: number;
  msgWindow: number;
}

let roomSeq = 1;

class Room {
  id = roomSeq++;
  mode: ModeId;
  game!: Game;
  players = new Set<Player>();
  brains = new Map<number, BotBrain>();
  mapIndex: number;
  tick = 0;
  pendingEvents: GameEvent[] = [];
  restartAt = 0;

  constructor(mode: ModeId) {
    this.mode = mode;
    this.mapIndex = Math.floor(Math.random() * MAP_IDS.length);
    this.newMatch();
  }

  get size() {
    return MODE_INFO[this.mode].size;
  }

  newMatch() {
    const map: MapId = MAP_IDS[this.mapIndex % MAP_IDS.length];
    this.mapIndex++;
    this.game = new Game(this.mode, map);
    this.brains.clear();
    this.pendingEvents = [];
    this.restartAt = 0;
    for (const p of this.players) {
      const r = this.game.addRobot(p.name, p.robot, false);
      p.robotId = r.id;
    }
    this.fillBots();
    for (const p of this.players) this.sendWelcome(p);
  }

  fillBots() {
    const used = new Set([...this.game.robots.values()].map((r) => r.name));
    while (this.game.robots.size < this.size) {
      let name = BOT_NAMES[Math.floor(Math.random() * BOT_NAMES.length)];
      if (used.has(name)) name = name + Math.floor(Math.random() * 90 + 10);
      used.add(name);
      const type = ROBOT_IDS[Math.floor(Math.random() * ROBOT_IDS.length)];
      const r = this.game.addRobot(name, type, true);
      this.brains.set(r.id, new BotBrain(r.id, 'normal'));
    }
  }

  removeOneBot(team?: number) {
    for (const r of this.game.robots.values()) {
      if (r.isBot && (team === undefined || r.team === team)) {
        this.game.removeRobot(r.id);
        this.brains.delete(r.id);
        return true;
      }
    }
    return false;
  }

  humanCount() {
    return this.players.size;
  }

  add(p: Player) {
    this.players.add(p);
    // Make room by removing a bot from the smaller human team
    if (this.mode === 'tdm') {
      const humans = [0, 0];
      for (const q of this.players) { const r = this.game.robots.get(q.robotId); if (r && q !== p) humans[r.team]++; }
      const team = humans[0] <= humans[1] ? 0 : 1;
      if (!this.removeOneBot(team)) this.removeOneBot();
      const r = this.game.addRobot(p.name, p.robot, false, team);
      p.robotId = r.id;
    } else {
      this.removeOneBot();
      const r = this.game.addRobot(p.name, p.robot, false);
      p.robotId = r.id;
    }
    this.sendWelcome(p);
    this.broadcast({ t: 'roster', roster: roster(this.game) });
  }

  remove(p: Player) {
    this.players.delete(p);
    this.game.removeRobot(p.robotId);
    this.fillBots();
    this.broadcast({ t: 'roster', roster: roster(this.game) });
  }

  sendWelcome(p: Player) {
    send(p.ws, { t: 'welcome', you: p.robotId, mode: this.mode, map: this.game.map.id, roster: roster(this.game), duration: this.game.duration });
  }

  broadcast(m: ServerMsg) {
    const s = JSON.stringify(m);
    for (const p of this.players) if (p.ws.readyState === WebSocket.OPEN) p.ws.send(s);
  }

  step() {
    const g = this.game;
    if (g.over) {
      if (!this.restartAt) this.restartAt = Date.now() + 10000;
      if (Date.now() >= this.restartAt) this.newMatch();
      return;
    }
    const inputs = new Map<number, Input>();
    for (const p of this.players) inputs.set(p.robotId, p.input);
    for (const [id, b] of this.brains) {
      const r = g.robots.get(id);
      if (r) inputs.set(id, b.think(g, r, TICK));
    }
    g.step(TICK, inputs);
    this.pendingEvents.push(...g.events);
    this.tick++;
    if (this.tick % SEND_EVERY === 0 || g.over) {
      this.broadcast({ t: 's', d: snapshot(g, this.pendingEvents) });
      this.pendingEvents = [];
    }
  }
}

const rooms: Room[] = [];

function findRoom(mode: ModeId): Room {
  let best: Room | undefined;
  for (const r of rooms) {
    if (r.mode !== mode || r.humanCount() >= r.size) continue;
    if (!best || r.humanCount() > best.humanCount()) best = r;
  }
  if (!best) { best = new Room(mode); rooms.push(best); }
  return best;
}

function send(ws: WebSocket, m: ServerMsg) {
  if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(m));
}

const server = http.createServer((req, res) => {
  res.setHeader('Access-Control-Allow-Origin', '*');
  if (req.url === '/health' || req.url === '/') {
    const humans = rooms.reduce((n, r) => n + r.humanCount(), 0);
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ ok: true, rooms: rooms.length, players: humans }));
    return;
  }
  res.writeHead(404);
  res.end();
});

const wss = new WebSocketServer({ server, maxPayload: 4096 });
const playerRoom = new Map<Player, Room>();

wss.on('connection', (ws) => {
  let player: Player | null = null;
  ws.on('message', (raw) => {
    let msg: ClientMsg;
    try { msg = JSON.parse(String(raw)); } catch { return; }
    if (!msg || typeof msg !== 'object') return;
    if (player) {
      const now = Date.now();
      if (now - player.msgWindow > 1000) { player.msgWindow = now; player.msgCount = 0; }
      if (++player.msgCount > 90) return; // flood guard
      player.lastMsg = now;
    }
    if (msg.t === 'join' && !player) {
      const mode: ModeId = msg.mode === 'tdm' ? 'tdm' : 'ffa';
      const robot: RobotId = ROBOTS[msg.robot] ? msg.robot : 'bolt';
      const name = String(msg.name || 'Player').replace(/[^\w \-]/g, '').slice(0, 14) || 'Player';
      player = { ws, name, robot, robotId: 0, input: { mx: 0, mz: 0, aim: 0, pitch: 0.2, fire: false, dash: false, special: false }, lastMsg: Date.now(), msgCount: 0, msgWindow: Date.now() };
      const room = findRoom(mode);
      playerRoom.set(player, room);
      room.add(player);
    } else if (msg.t === 'in' && player && Array.isArray(msg.i)) {
      player.input = unpackInput(msg.i);
    } else if (msg.t === 'ping') {
      send(ws, { t: 'pong', c: Number(msg.c) || 0 });
    }
  });
  ws.on('close', () => {
    if (!player) return;
    const room = playerRoom.get(player);
    playerRoom.delete(player);
    if (room) {
      room.remove(player);
      if (room.humanCount() === 0) rooms.splice(rooms.indexOf(room), 1);
    }
  });
});

setInterval(() => {
  const now = Date.now();
  for (const [p] of playerRoom) if (now - p.lastMsg > 20000) p.ws.terminate(); // idle kick
  for (const r of rooms) r.step();
}, TICK * 1000);

server.listen(PORT, () => console.log(`Scrapstorm game server on :${PORT}`));
