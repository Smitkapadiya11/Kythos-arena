using System;
using System.Collections.Generic;
using UnityEngine;

namespace SnowFight
{
    [Serializable] public class Box { public float x, z, w, d, h; public bool walk; [NonSerialized] public float until; }
    [Serializable] public class Spot { public int kind; public float x, z; [NonSerialized] public float backAt; [NonSerialized] public bool gone; }
    [Serializable] public class MapData { public string id, name, twist; public Box[] walls, ice, lava, bush; public float[] halos; public Spot[] pickups, vents; }

    public struct Cmd { public Vector2 move; public float yaw; public Vector3 aimAt; public bool fire, jump, slide, dash, special, special2; }

    public class Body
    {
        public int id, team, type, trail; public string name; public bool bot;
        public Vector3 pos, vel; public float yaw, radius, speed, hp, maxHp;
        public bool alive, grounded, charging, crouch; public float charge, fullFor, respawnAt, safeUntil, ammoTimer, slideTime, slideCd, dashTime, dashCd, specialCd, slow, down, root, fast, rush, special2Cd, daze, toughUntil, shield, overUntil, regenUntil, seenUntil, downEnd, hurtAt = -99;
        public int ammo, free, kills, deaths, assists, points, streak, lastHitBy; public readonly float[] hurt = new float[10], hurtT = new float[10]; public readonly bool[] hurtR = new bool[10];
        public Cmd cmd, prev;
        public Queue<(uint seq, Cmd cmd)> queue; public uint seq; public int starve; public float pace = 12;       // a friend's phone sends these
        public Hero Hero => Cast.All[type]; public bool Low => slideTime > 0 || dashTime > 0; public float Tall => down > 0 ? .7f : Low ? 1 : crouch ? 1.3f : 1.95f; public float EyeUp => crouch || Low ? 1.05f : Sim.LaunchY;
    }

    public class Ball { public int id, owner, team; public Vector3 pos, prev, vel; public float dmg; public bool big, perfect, dead, rain; }
    /// Things a second power leaves in the arena: 0 a rolling boulder, 1 a cloud of snow, 2 a frost trap, 3 snowballs about to fall.
    public class Thing { public int id, kind, owner, team, left; public Vector3 pos, vel; public float age, until, next; public readonly bool[] met = new bool[10]; public float Size => .55f + .42f * Mathf.Min(1, age / 1.6f); }

    public enum Ev : byte { Throw, Hit, Splash, Kill, Spawn, Jump, Land, Slide, Dash, Special, Pickup, Warn, Erupt, Burn, Down, Drop, Gone }
    public struct SimEvent { public Ev kind; public int a, b, ball; public Vector3 pos, dir; public float power; public bool head, extra; }

    /// Match rules only: no Unity scene objects, fixed steps. On a hotspot the host runs this for everybody; a guest runs it for its own body and draws the rest.
    public class Sim
    {
        public const float Half = 30, Respawn = 4, AmmoRegen = .75f, ChargeTime = .65f, Sweet = .24f, BallG = 9, BodyG = 19, JumpV = 6.2f, Step = .4f, LaunchY = 1.6f, SlideCool = 1.1f, DashCool = 2.2f, RollTime = .52f, RollSpeed = 8.6f, DownTime = 1.5f, RiseTime = .7f, Knock = 58, RushTime = .75f, CloudR = 4.2f, TrapR = 1.15f;
        public const float Quick = 15, Full = 33, HeadX = 1.4f, LegX = .8f;
        public const int AmmoMax = 5;

        public readonly MapData map; public readonly List<Box> walls = new(); public readonly List<Body> bodies = new(); public readonly List<Ball> balls = new(); public readonly List<Thing> things = new();
        public readonly List<SimEvent> events = new(); public readonly int[] score = new int[2];
        public float time, duration, nextVent = 18; public int limit; public bool over, guest, quiet; bool warned;
        int nextBall = 1; readonly System.Random rng;
        const int N = 60; public readonly bool[] solid = new bool[N * N];

        public Sim(MapData m, float duration, int limit, int seed)
        {
            map = m; walls.AddRange(m.walls); this.duration = duration; this.limit = limit; rng = new System.Random(seed); foreach (var p in m.pickups) p.gone = false;
            for (int i = 0; i < N * N; i++) solid[i] = Blocked(CellPos(i), .6f, 0, .3f) || Zone(map.lava, CellPos(i), .7f);
        }

        float R(float a, float b) => a + (float)rng.NextDouble() * (b - a);
        public static Vector3 Dir(float yaw) => new(Mathf.Sin(yaw * Mathf.Deg2Rad), 0, Mathf.Cos(yaw * Mathf.Deg2Rad));
        static bool In(Box b, float x, float z, float pad) => Mathf.Abs(x - b.x) < b.w * .5f + pad && Mathf.Abs(z - b.z) < b.d * .5f + pad;
        public static bool Zone(Box[] zs, Vector3 p, float pad = 0) { foreach (var b in zs) if (In(b, p.x, p.z, pad)) return true; return false; }
        public bool OnIce(Vector3 p) => p.y <= .2f && Zone(map.ice, p);
        /// Standing in the holly: enemies cannot see you until you throw or they come close.
        public bool Hidden(Body b) => time > b.seenUntil && (map.bush.Length > 0 && Zone(map.bush, b.pos) || InCloud(b));
        /// Zipp's cloud hides her whole team.
        public bool InCloud(Body b) { foreach (var t in things) if (t.kind == 1 && t.team == b.team && (t.pos - b.pos).sqrMagnitude < CloudR * CloudR) return true; return false; }

        public bool Blocked(Vector3 p, float r, float y, float step = 0)
        {
            if (Mathf.Abs(p.x) > Half - r || Mathf.Abs(p.z) > Half - r) return true;
            foreach (var b in walls) if (b.h > y + (b.walk ? step : .02f) && In(b, p.x, p.z, r)) return true;
            return false;
        }

        public float Floor(Vector3 p, float r)
        {
            float f = 0;
            foreach (var b in walls) if (b.h > f && b.h <= p.y + (b.walk ? Step : .05f) && In(b, p.x, p.z, b.walk ? 0 : r * .5f)) f = b.h;
            return f;
        }

        public bool Clear(Vector3 a, Vector3 b)
        {
            int n = Mathf.CeilToInt((b - a).magnitude / .4f);
            for (int i = 1; i < n; i++) { var p = Vector3.Lerp(a, b, i / (float)n); if (Blocked(p, .1f, p.y)) return false; }
            return true;
        }

        // ---- bot path grid, one-metre cells ----
        public static int Cell(Vector3 p) => Mathf.Clamp((int)(p.x + Half), 0, N - 1) * N + Mathf.Clamp((int)(p.z + Half), 0, N - 1);
        public static Vector3 CellPos(int i) => new(i / N - Half + .5f, 0, i % N - Half + .5f);
        readonly int[] from = new int[N * N]; readonly Queue<int> open = new();
        static readonly int[] Dx = { 1, -1, 0, 0, 1, 1, -1, -1 }, Dz = { 0, 0, 1, -1, 1, -1, 1, -1 };

        public bool Path(Vector3 a, Vector3 b, List<Vector3> path)
        {
            path.Clear(); Array.Fill(from, -1); open.Clear();
            int s = Cell(b), goal = Cell(a); from[s] = s; open.Enqueue(s);       // searched backwards, so following `from` walks forwards
            while (open.Count > 0)
            {
                int c = open.Dequeue(); if (c == goal) break;
                int cx = c / N, cz = c % N;
                for (int k = 0; k < 8; k++)
                {
                    int x = cx + Dx[k], z = cz + Dz[k]; if (x < 0 || z < 0 || x >= N || z >= N) continue;
                    int n = x * N + z; if (from[n] >= 0 || solid[n] && n != goal) continue;
                    if (k > 3 && (solid[cx * N + z] || solid[x * N + cz])) continue;
                    from[n] = c; open.Enqueue(n);
                }
            }
            if (from[goal] < 0) return false;
            for (int c = goal, i = 0; c != s && i < 400; i++) { c = from[c]; path.Add(CellPos(c)); }
            return path.Count > 0;
        }

        // ---- match ----
        public Body Add(string name, int type, int team, bool bot)
        {
            var h = Cast.All[type]; var b = new Body { id = bodies.Count, name = name, type = type, team = team, bot = bot, maxHp = h.hp, speed = h.speed, radius = h.radius, lastHitBy = -1, specialCd = 3, special2Cd = 7 };
            bodies.Add(b); if (!guest) Spawn(b); return b;
        }

        void Spawn(Body b)
        {
            float best = float.MinValue; Vector3 at = default;
            for (int i = 0; i < 30; i++)
            {
                var p = new Vector3((b.team == 0 ? -1 : 1) * R(20, 27), 0, R(-24, 24));
                if (Blocked(p, b.radius + .3f, 0) || Zone(map.lava, p, 1.2f)) continue;
                float d = 60; foreach (var o in bodies) if (o.alive && o != b) d = Mathf.Min(d, (o.pos - p).magnitude * (o.team == b.team ? 4 : 1));
                d += R(0, 3); if (d > best) { best = d; at = p; }
            }
            b.pos = at; b.vel = default; b.hp = b.maxHp; b.alive = true; b.ammo = AmmoMax; b.charge = b.fullFor = 0; b.charging = false; b.slideTime = b.dashTime = b.slow = b.shield = b.down = b.root = b.fast = b.rush = b.daze = 0; b.crouch = false; b.free = 0; b.overUntil = b.regenUntil = 0; Array.Clear(b.hurt, 0, 10); b.hurtAt = -99;
            b.safeUntil = time + 2.5f; b.yaw = b.cmd.yaw = Mathf.Atan2(-at.x, -at.z) * Mathf.Rad2Deg; b.lastHitBy = -1; b.grounded = true;
            events.Add(new SimEvent { kind = Ev.Spawn, a = b.id, pos = at, power = b.yaw });
        }

        public void Tick(float dt)
        {
            if (over) return;
            time += dt; Walls();
            foreach (var b in bodies)
            {
                if (b.queue != null) b.pace = Mathf.Min(24, b.pace + 1.1f);       // a friend's phone gets sixty steps a second, with a little saved up for catching up
                if (!b.alive) { if (b.queue != null) while (b.queue.Count > 0) { var q = b.queue.Dequeue(); b.seq = q.seq; b.prev = q.cmd; } if (time >= b.respawnAt) Spawn(b); }
                else if (b.queue == null) Move(b, dt);
                else if (b.queue.Count == 0) { if (++b.starve > 12) { b.cmd = new Cmd { yaw = b.yaw, aimAt = b.cmd.aimAt }; Move(b, dt); } }
                else { b.starve = 0; for (int k = b.queue.Count > 5 ? 3 : b.queue.Count > 2 ? 2 : 1; k > 0 && b.alive && b.queue.Count > 0 && b.pace >= 1; k--) { b.pace--; var q = b.queue.Dequeue(); b.cmd = q.cmd; b.seq = q.seq; Move(b, dt); } }
                if (b.alive) Health(b, dt);
            }
            for (int i = balls.Count - 1; i >= 0; i--) if (Fly(balls[i], dt)) balls.RemoveAt(i);
            Things(dt); Pickups(); Vents();
            if (time >= duration || score[0] >= limit || score[1] >= limit) over = true;
        }

        public void Walls() { for (int i = walls.Count - 1; i >= 0 && walls[i].until > 0; i--) if (time > walls[i].until) walls.RemoveAt(i); }

        /// Out of trouble for five seconds you catch your breath, but only back to two thirds: the rest has to be found.
        void Health(Body b, float dt)
        {
            if (time < b.regenUntil) b.hp = Mathf.Min(b.maxHp, b.hp + 15 * dt); else if (time - b.hurtAt > 5 && b.hp < b.maxHp * .67f) b.hp += 8 * dt;
            if (map.lava.Length > 0 && time > b.safeUntil && b.pos.y < .25f && Zone(map.lava, b.pos, -.35f)) { if (time - b.hurtAt > .45f) { events.Add(new SimEvent { kind = Ev.Burn, a = b.id, b = b.id, pos = b.pos, power = 9 }); Hurt(b, null, 9, Vector3.up, false, -1); } }
        }

        void Pickups()
        {
            for (int i = 0; i < map.pickups.Length; i++)
            {
                var p = map.pickups[i]; if (p.gone) { if (time >= p.backAt) p.gone = false; continue; }
                foreach (var b in bodies)
                {
                    if (!b.alive || (b.pos.x - p.x) * (b.pos.x - p.x) + (b.pos.z - p.z) * (b.pos.z - p.z) > 1.7f || p.kind == 0 && b.hp >= b.maxHp) continue;
                    if (p.kind == 0) b.hp = Mathf.Min(b.maxHp, b.hp + 50); else if (p.kind == 1) b.overUntil = time + 8; else b.shield = 50;
                    p.gone = true; p.backAt = time + 16; events.Add(new SimEvent { kind = Ev.Pickup, a = b.id, b = i, pos = new Vector3(p.x, b.pos.y, p.z), power = p.kind }); break;
                }
            }
        }

        void Vents()
        {
            if (map.vents.Length == 0) return;
            if (!warned && time > nextVent - 1.8f) { warned = true; foreach (var v in map.vents) events.Add(new SimEvent { kind = Ev.Warn, pos = new Vector3(v.x, 0, v.z) }); }
            if (time < nextVent) return; nextVent += 18; warned = false;
            foreach (var v in map.vents)
            {
                var p = new Vector3(v.x, 0, v.z); events.Add(new SimEvent { kind = Ev.Erupt, pos = p });
                foreach (var b in bodies) if (b.alive && (b.pos - p).magnitude < 3.4f) { Down(b, (b.pos - p).normalized, 6, 8); Hurt(b, null, 35, (b.pos - p).normalized, false, -1); }
            }
        }

        public void Move(Body b, float dt)
        {
            var c = b.cmd; b.yaw = c.yaw;
            b.dashCd = Mathf.Max(0, b.dashCd - dt); b.slideCd = Mathf.Max(0, b.slideCd - dt); b.specialCd = Mathf.Max(0, b.specialCd - dt); b.special2Cd = Mathf.Max(0, b.special2Cd - dt); b.slow = Mathf.Max(0, b.slow - dt); b.root = Mathf.Max(0, b.root - dt); b.fast = Mathf.Max(0, b.fast - dt); b.daze = Mathf.Max(0, b.daze - 16 * dt);
            float quick = b.fast > 0 ? 1.6f : 1; if (b.ammo < AmmoMax) { b.ammoTimer += dt * quick * (b.crouch && !b.charging ? 2.2f : 1); if (b.ammoTimer >= AmmoRegen) { b.ammo++; b.ammoTimer = 0; } } else b.ammoTimer = 0;
            if (b.down > 0)
            {   // knocked over: you slide on your back, then get up; a roll gets you out of it sooner
                b.down -= dt; b.charging = false; b.charge = b.fullFor = 0; b.crouch = false; b.slideTime = b.dashTime = b.rush = 0;
                if (b.down < RiseTime && c.dash && !b.prev.dash && b.grounded) b.down = 0; else { if (b.down < 0) b.down = 0; var s = new Vector3(b.vel.x, 0, b.vel.z); if (b.grounded) s *= Mathf.Exp(-3.2f * dt); Travel(b, ref s, dt); b.prev = c; return; }
            }
            var mv = Vector2.ClampMagnitude(c.move, 1); var dir = new Vector3(mv.x, 0, mv.y); if (b.root > 0) dir = default;
            var go = dir.sqrMagnitude > .04f ? dir.normalized : Dir(b.yaw); float back = Vector3.Dot(dir, Dir(b.yaw)); var flat = new Vector3(b.vel.x, 0, b.vel.z); float pace = flat.magnitude;
            var want = dir * (b.speed * (b.crouch ? .45f : 1) * (b.charging ? .8f : 1) * (back < -.3f ? .8f : 1) * (b.slow > 0 ? .6f : 1) * (b.fast > 0 ? 1.32f : 1));      // a body runs forwards faster than backwards, and a hit costs a step
            bool free = b.slideTime <= 0 && b.dashTime <= 0 && b.rush <= 0 && b.root <= 0;
            if (c.jump && !b.prev.jump && b.grounded && free) { if (b.crouch) b.crouch = false; else { b.vel.y = JumpV; b.grounded = false; Emit(Ev.Jump, b); } }
            // one button: at a run it is a slide, otherwise you go down on your knees and stay there
            if (c.slide && !b.prev.slide && b.grounded && free)
            {
                if (!b.crouch && pace > b.speed * .72f && b.slideCd <= 0) { flat = go * Mathf.Max(b.speed * 1.45f, pace); b.slideTime = .7f; b.slideCd = SlideCool; Emit(Ev.Slide, b); }
                else b.crouch = !b.crouch;
            }
            if (c.dash && !b.prev.dash && b.dashCd <= 0 && b.dashTime <= 0 && b.rush <= 0 && b.root <= 0) { flat = go * (RollSpeed * (b.speed / 6.4f * .5f + .5f)); b.dashTime = RollTime; b.slideTime = 0; b.crouch = false; b.dashCd = DashCool; b.charging = false; b.charge = b.fullFor = 0; Emit(Ev.Dash, b); }
            if (b.rush > 0) { b.rush -= dt; flat = Vector3.Lerp(flat, Dir(b.yaw) * 13, 1 - Mathf.Exp(-12 * dt)); if (!guest) Rush(b); }
            else if (b.slideTime > 0) { b.slideTime -= dt; flat *= Mathf.Exp(-1.5f * dt); if (b.slideTime <= 0 && c.slide) b.crouch = true; }
            else if (b.dashTime > 0) { b.dashTime -= dt; flat *= Mathf.Exp(-.9f * dt); }
            else
            {   // weight: getting up to speed takes a few steps, stopping and turning round takes one hard one
                float turn = Vector3.Dot(want, flat), grip = !b.grounded ? 1.6f : OnIce(b.pos) ? 1.9f : want.sqrMagnitude < .1f ? 9 : turn < 0 ? 7 : want.sqrMagnitude > flat.sqrMagnitude ? 5.2f + 3 * Mathf.Clamp01(1 - pace / 2.5f) : 7;
                flat = Vector3.Lerp(flat, want, 1 - Mathf.Exp(-grip * dt)); flat = Vector3.MoveTowards(flat, want, (b.grounded && !OnIce(b.pos) ? 5 : .5f) * dt);
            }
            Travel(b, ref flat, dt);

            if (c.special && !b.prev.special && b.specialCd <= 0 && b.dashTime <= 0) Special(b, c.aimAt); if (c.special2 && !b.prev.special2 && b.special2Cd <= 0 && b.dashTime <= 0) Second(b, c.aimAt);
            if (c.fire && b.ammo > 0 && b.dashTime <= 0 && b.rush <= 0) { b.charging = true; b.charge = b.free > 0 ? 1 : Mathf.Min(1, b.charge + dt * quick / ChargeTime); b.fullFor = b.charge >= 1 && b.free == 0 ? b.fullFor + dt : 0; }
            else { if (b.charging && !c.fire) Throw(b, c.aimAt, b.charge, 0, true); b.charging = false; b.charge = b.fullFor = 0; }
            b.prev = c;
        }

        void Travel(Body b, ref Vector3 flat, float dt)
        {
            bool wasGround = b.grounded; float fall = b.vel.y; var d = flat * dt; int n = Mathf.Max(1, Mathf.CeilToInt(d.magnitude / .3f));
            for (int i = 0; i < n; i++) { b.pos += d / n; PushOut(b, ref flat); }
            float vy = b.vel.y - BodyG * dt; b.pos.y += vy * dt;
            float fl = Floor(b.pos + Vector3.up * (wasGround ? .05f : 0), b.radius);
            if (b.pos.y <= fl || wasGround && vy <= 0 && b.pos.y - fl < Step) { b.pos.y = fl; vy = 0; b.grounded = true; } else b.grounded = false;
            if (b.grounded && !wasGround) Emit(Ev.Land, b, -fall);
            b.vel = new Vector3(flat.x, vy, flat.z);
        }

        /// Off your feet and through the air. Afterwards you cannot be knocked over again for a while, so nobody gets kept on the ground.
        void Down(Body f, Vector3 dir, float push, float up)
        {
            f.daze = 0; if (!f.alive) return; dir.y = 0; dir = dir.sqrMagnitude > .01f ? dir.normalized : -Dir(f.yaw); f.vel = dir * push + Vector3.up * up; f.grounded = false; if (time < f.toughUntil || time < f.safeUntil) return;
            f.down = DownTime; f.toughUntil = time + DownTime + 2.6f; f.charging = false; f.charge = f.fullFor = 0; f.crouch = false; f.slideTime = f.dashTime = f.rush = f.root = 0; events.Add(new SimEvent { kind = Ev.Down, a = f.id, b = f.id, pos = f.pos, dir = f.vel });
        }

        void PushOut(Body b, ref Vector3 v)
        {
            float r = b.radius * .85f;
            for (int pass = 0; pass < 2; pass++)
                foreach (var w in walls)
                {
                    if (w.h <= b.pos.y + (w.walk ? Step : .05f) || !In(w, b.pos.x, b.pos.z, r)) continue;
                    float hx = w.w * .5f, hz = w.d * .5f, lx = b.pos.x - w.x, lz = b.pos.z - w.z;
                    var o = new Vector3(lx - Mathf.Clamp(lx, -hx, hx), 0, lz - Mathf.Clamp(lz, -hz, hz)); float m = o.magnitude, depth = r - m;
                    if (depth <= 0) continue;
                    if (m > .0001f) o /= m;
                    else if (hx - Mathf.Abs(lx) < hz - Mathf.Abs(lz)) { o = new Vector3(Mathf.Sign(lx), 0, 0); depth = r + hx - Mathf.Abs(lx); }
                    else { o = new Vector3(0, 0, Mathf.Sign(lz)); depth = r + hz - Mathf.Abs(lz); }
                    b.pos += o * depth; float into = Vector3.Dot(v, o); if (into < 0) v -= o * into;
                }
            float lim = Half - r; b.pos.x = Mathf.Clamp(b.pos.x, -lim, lim); b.pos.z = Mathf.Clamp(b.pos.z, -lim, lim);
        }

        // ---- throwing ----
        public static float BallSpeed(float charge) => 24 + 13 * charge;
        public static bool Perfect(Body b) => b.charge >= 1 && b.fullFor <= Sweet && b.free == 0;
        /// Velocity that carries a snowball from a to b at this charge.
        public static Vector3 Launch(Vector3 a, Vector3 b, float charge)
        {
            var to = b - a; float dist = Mathf.Max(.5f, new Vector2(to.x, to.z).magnitude), s = BallSpeed(charge), t = dist / s;
            float vy = Mathf.Clamp(to.y / t + .5f * BallG * t, -s * .8f, s * .8f);
            var h = new Vector3(to.x, 0, to.z).normalized * s; h.y = vy; return h;
        }
        public static Vector3 Hand(Body b, Vector3 at) { var d = at - b.pos; d.y = 0; d = d.sqrMagnitude > .3f ? d.normalized : Dir(b.yaw); return b.pos + Vector3.up * b.EyeUp + d * (b.radius + .1f); }

        void Throw(Body b, Vector3 at, float charge, float turn, bool own)
        {
            if (own) { if (b.ammo < 1) return; b.ammo--; }
            bool perfect = own && Perfect(b), over = time < b.overUntil; if (own && b.free > 0) b.free--; b.safeUntil = 0; b.seenUntil = time + 1.5f;
            if (guest) { if (!quiet) events.Add(new SimEvent { kind = Ev.Throw, a = b.id, b = -1, pos = b.pos, power = charge, extra = perfect }); return; }
            var o = Hand(b, at); var v = Quaternion.Euler(0, turn, 0) * Launch(o, at, charge);
            var s = new Ball { id = nextBall++ & 0x7fff, owner = b.id, team = b.team, pos = o, prev = o, vel = v, dmg = Mathf.Lerp(Quick, Full, charge) * (perfect ? 1.2f : 1) * (over ? 1.5f : 1), big = charge > .95f || over, perfect = perfect || over };
            balls.Add(s); events.Add(new SimEvent { kind = Ev.Throw, a = b.id, b = s.id, pos = o, dir = v, power = charge, extra = s.perfect, head = !own });
        }

        bool Fly(Ball o, float dt)
        {
            if (o.dead) return false;
            o.prev = o.pos; o.vel.y -= BallG * dt; o.pos += o.vel * dt;
            if (!guest) foreach (var f in bodies)
            {
                if (!f.alive || f.team == o.team) continue;
                float top = f.Tall;                       // nearest point of this step's flight to the body
                var seg = o.pos - o.prev; var rel = f.pos - o.prev; float l2 = seg.x * seg.x + seg.z * seg.z;
                float k = l2 > 0 ? Mathf.Clamp01((rel.x * seg.x + rel.z * seg.z) / l2) : 0; var p = o.prev + seg * k; float y = p.y - f.pos.y;
                if (y < -.2f || y > top || new Vector2(p.x - f.pos.x, p.z - f.pos.z).magnitude > f.radius * .6f + .22f) continue;
                if (Blocked(p, .02f, p.y)) continue;
                bool low = f.Low || f.down > 0, head = !low && y > top - .43f; float dmg = o.dmg * (f.down > 0 ? .5f : head ? HeadX : !low && y < top * .3f ? LegX : 1); var dir = o.vel.normalized;
                if (time < f.safeUntil) dmg = 0;
                float push = 1.6f + 3.4f * Mathf.Clamp01(o.dmg / Full); bool air = !f.grounded && f.down <= 0; if (f.down <= 0) f.vel += new Vector3(dir.x, 0, dir.z) * push; f.slow = Mathf.Max(f.slow, dmg > 0 ? .25f + dmg * .008f : 0); if (dmg > 0) f.daze += dmg * (o.perfect ? 1.35f : 1) * (air ? 1.5f : 1);
                events.Add(new SimEvent { kind = Ev.Hit, a = o.owner, b = f.id, ball = o.id, pos = p, dir = dir, power = dmg, head = head, extra = o.perfect }); if (dmg > 0) Hurt(f, bodies[o.owner], dmg, dir, head, o.id); if (f.alive && f.down <= 0 && f.daze >= Knock) Down(f, dir, 5.5f + push * .4f, 3.6f);
                return true;
            }
            for (int i = 1; i <= 3; i++)
            {
                var p = Vector3.Lerp(o.prev, o.pos, i / 3f);
                if (p.y > 0 && !Blocked(p, .08f, p.y)) continue;
                events.Add(new SimEvent { kind = Ev.Splash, a = o.owner, pos = new Vector3(p.x, Mathf.Max(.02f, p.y), p.z), dir = o.vel.normalized, power = o.big ? 1 : .5f });
                return true;
            }
            return o.pos.y < -5;
        }

        void Hurt(Body f, Body by, float dmg, Vector3 dir, bool head, int ball)
        {
            if (time < f.safeUntil || !f.alive) return;
            f.hurtAt = time; f.seenUntil = time + 1; float a = Mathf.Min(f.shield, dmg); f.shield -= a; f.hp -= dmg - a;
            if (by != null) { f.lastHitBy = by.id; if (time - f.hurtT[by.id] > 9) f.hurt[by.id] = 0; f.hurt[by.id] += dmg; f.hurtT[by.id] = time; }
            if (f.hp > .5f) return;
            by ??= f.lastHitBy >= 0 ? bodies[f.lastHitBy] : null;
            f.alive = false; f.hp = 0; f.down = f.root = f.rush = 0; f.crouch = false; f.deaths++; f.streak = 0; f.respawnAt = time + Respawn; f.charging = false; f.charge = 0; int pts = head ? 15 : 10;
            if (by != null)
            {
                by.kills++; by.streak++; by.points += pts; score[by.team] += pts;
                foreach (var h in bodies) if (h != by && h.team == by.team && f.hurt[h.id] >= 20 && time - f.hurtT[h.id] < 9) { h.assists++; h.points += 5; score[h.team] += 5; }
            }
            else { score[1 - f.team] += pts; }
            events.Add(new SimEvent { kind = Ev.Kill, a = by?.id ?? f.id, b = f.id, ball = ball, pos = f.pos, dir = dir, power = pts, head = head });
        }

        // ---- the six powers ----
        void Special(Body b, Vector3 at)
        {
            b.specialCd = b.Hero.cool; if (guest) return; b.seenUntil = time + 1.5f; var f = Dir(b.yaw); var e = new SimEvent { kind = Ev.Special, a = b.id, b = b.type, pos = b.pos, dir = f };
            switch (b.type)
            {
                case 0: events.Add(e); foreach (int k in new[] { -7, 0, 7 }) Throw(b, at, .55f, k, false); return;
                case 1:
                    { bool alongX = Mathf.Abs(f.x) > Mathf.Abs(f.z); var p = b.pos + f * 2.3f; var w = new Box { x = p.x, z = p.z, w = alongX ? 1 : 3.8f, d = alongX ? 3.8f : 1, h = 2.3f + Floor(p + Vector3.up, .1f), until = time + 7 }; AddWall(w); e.pos = new Vector3(p.x, b.pos.y, p.z); e.dir = new Vector3(w.w, w.h, w.d); e.power = 7; }
                    break;
                case 2:
                    { var to = b.pos; var d = new Vector3(b.cmd.move.x, 0, b.cmd.move.y); if (d.sqrMagnitude > .1f) f = d.normalized; for (float s = .4f; s <= 7; s += .2f) { var p = b.pos + f * s; if (Blocked(p, b.radius, b.pos.y + .3f, Step)) break; if (!Zone(map.lava, p, .4f)) to = p; } to.y = Floor(to + Vector3.up * .5f, b.radius); e.dir = to; b.pos = to; b.crouch = false; b.vel = f * b.speed; b.safeUntil = Mathf.Max(b.safeUntil, time + .25f); }
                    break;
                case 3: foreach (var o in bodies) if (o.alive && o.team == b.team && (o == b || (o.pos - b.pos).magnitude < 6)) { o.regenUntil = time + (o == b ? 3.5f : 2); } break;
                case 4:
                    events.Add(e);
                    foreach (var o in bodies)
                    {
                        var to = o.pos - b.pos; to.y = 0; float m = to.magnitude; if (!o.alive || o.team == b.team || m > 6.2f) continue; to = m > .1f ? to / m : f; float dmg = time < o.safeUntil ? 0 : Mathf.Lerp(38, 20, m / 6.2f);
                        Down(o, to, Mathf.Lerp(9, 6, m / 6.2f), 4.6f); o.slow = .7f; events.Add(new SimEvent { kind = Ev.Hit, a = b.id, b = o.id, pos = o.pos + Vector3.up, dir = to, power = dmg, extra = true }); if (dmg > 0) Hurt(o, b, dmg, to, false, -1);
                    }
                    return;
                case 5: b.free = 3; b.ammo = AmmoMax; break;
            }
            events.Add(e);
        }
        // ---- the six second powers ----
        void Second(Body b, Vector3 at)
        {
            b.special2Cd = b.Hero.cool2; if (b.type == 0) { b.fast = 4; b.ammo = AmmoMax; } if (b.type == 4) { b.rush = RushTime; b.crouch = false; b.slideTime = 0; b.charging = false; b.charge = b.fullFor = 0; }
            if (guest) return; if (b.type != 2) b.seenUntil = time + 1.5f; var f = Dir(b.yaw); var e = new SimEvent { kind = Ev.Special, a = b.id, b = 6 + b.type, pos = b.pos, dir = f }; int id = nextBall++ & 0x7fff; e.ball = id;
            switch (b.type)
            {
                case 1: { var to = at - b.pos; to.y = 0; to = to.sqrMagnitude > 4 ? to.normalized : f; e.pos = b.pos + to * (b.radius + .7f); e.dir = to * 9.5f; e.power = 3.4f; } break;
                case 2: e.power = 5; break;
                case 3: { var p = b.pos + f * 1.3f; if (Blocked(p, .5f, b.pos.y, Step)) p = b.pos; p.y = Floor(p + Vector3.up * .3f, .2f); e.pos = p; e.power = 28; Thing old = null; int mine = 0; foreach (var t in things) if (t.kind == 2 && t.owner == b.id) { mine++; old ??= t; } if (mine > 1) Drop(old, false); } break;
                case 4: for (int i = 0; i < 10; i++) b.hurtR[i] = false; break;
                case 5: { var to = at - b.pos; float m = new Vector2(to.x, to.z).magnitude; if (m > 26) to *= 26 / m; var p = b.pos + to; p.y = 0; e.pos = p; e.power = 2.6f; } break;
            }
            events.Add(e); Place(e);
        }
        /// Host and guests both build the thing from its event.
        public void Place(SimEvent e)
        {
            int k = e.b switch { 7 => 0, 8 => 1, 9 => 2, 11 => 3, _ => -1 }; if (k < 0) return; var t = new Thing { id = e.ball, kind = k, owner = e.a, team = bodies[e.a].team, pos = e.pos, vel = k == 0 ? e.dir : default, until = time + e.power, left = 13, next = time + .75f }; things.Add(t);
        }
        void Drop(Thing t, bool worked) { things.Remove(t); events.Add(new SimEvent { kind = Ev.Gone, a = t.owner, b = t.kind, ball = t.id, pos = t.pos, dir = t.vel, power = t.Size, extra = worked }); }

        void Things(float dt)
        {
            for (int i = things.Count - 1; i >= 0; i--)
            {
                var t = things[i]; t.age += dt; bool late = time > t.until; var by = bodies[t.owner];
                if (t.kind == 0)
                {   // rolls on, grows, knocks everybody over it meets and bursts on the first wall
                    t.pos += t.vel * dt; t.pos.y = Mathf.MoveTowards(t.pos.y, Floor(t.pos + Vector3.up * .5f, .3f), 9 * dt); if (guest) { if (late) things.RemoveAt(i); continue; } float r = t.Size;
                    foreach (var f in bodies) { if (!f.alive || f.team == t.team || t.met[f.id] || Mathf.Abs(f.pos.y - t.pos.y) > r * 1.7f) continue; var to = f.pos - t.pos; to.y = 0; if (to.magnitude > r + f.radius * .7f) continue; t.met[f.id] = true; var dir = (t.vel.normalized + to.normalized * .5f).normalized; float dmg = time < f.safeUntil ? 0 : 34; events.Add(new SimEvent { kind = Ev.Hit, a = t.owner, b = f.id, pos = f.pos + Vector3.up, dir = dir, power = dmg, extra = true }); if (dmg > 0) Hurt(f, by, dmg, dir, false, -1); Down(f, dir, 8, 4.4f); }
                    if (late || Blocked(t.pos, r * .8f, t.pos.y + .35f, Step)) Drop(t, true);
                }
                else if (guest) { if (late && t.kind != 2) things.RemoveAt(i); }
                else if (t.kind == 1) { if (late) things.RemoveAt(i); }
                else if (t.kind == 2)
                {
                    if (late) { Drop(t, false); continue; } if (t.age < .7f) continue;
                    foreach (var f in bodies) { if (!f.alive || f.team == t.team || time < f.safeUntil || f.pos.y - t.pos.y > .5f || (f.pos - t.pos).magnitude > TrapR) continue; f.root = 1.7f; f.slideTime = f.dashTime = f.rush = 0; f.vel = new Vector3(0, f.vel.y, 0); events.Add(new SimEvent { kind = Ev.Hit, a = t.owner, b = f.id, pos = f.pos + Vector3.up * .3f, dir = Vector3.up, power = 18, extra = true }); Hurt(f, by, 18, Vector3.up, false, -1); Drop(t, true); break; }
                }
                else
                {
                    while (time > t.next && t.left > 0)
                    {
                        t.left--; t.next += .14f; float a = R(0, 6.28f), r = Mathf.Sqrt(R(0, 1)) * 3.4f; var p = t.pos + new Vector3(Mathf.Cos(a) * r, 15, Mathf.Sin(a) * r); var s = new Ball { id = nextBall++ & 0x7fff, owner = t.owner, team = t.team, pos = p, prev = p, vel = new Vector3(R(-1, 1), -17, R(-1, 1)), dmg = 19, big = true, rain = true };
                        balls.Add(s); events.Add(new SimEvent { kind = Ev.Drop, a = t.owner, b = s.id, pos = p, dir = s.vel, power = 1 });
                    }
                    if (t.left <= 0) things.RemoveAt(i);
                }
            }
        }

        /// Pike's charge: whoever is in the way goes flying.
        void Rush(Body b)
        {
            foreach (var f in bodies)
            {
                if (!f.alive || f.team == b.team || b.hurtR[f.id] || Mathf.Abs(f.pos.y - b.pos.y) > 1.3f) continue; var to = f.pos - b.pos; to.y = 0; if (to.magnitude > b.radius + f.radius + .25f) continue;
                b.hurtR[f.id] = true; var dir = (Dir(b.yaw) + to.normalized * .4f).normalized; float dmg = time < f.safeUntil ? 0 : 32; events.Add(new SimEvent { kind = Ev.Hit, a = b.id, b = f.id, pos = f.pos + Vector3.up * 1.1f, dir = dir, power = dmg, extra = true }); if (dmg > 0) Hurt(f, b, dmg, dir, false, -1); Down(f, dir, 9, 4.2f);
            }
        }
        public void AddWall(Box w) => walls.Add(w);         // always last, so old ones run out first

        void Emit(Ev k, Body b, float power = 0) { if (!quiet) events.Add(new SimEvent { kind = k, a = b.id, pos = b.pos, dir = b.vel, power = power }); }
        /// A guest moves its own body at once and lets every other snowball fly; the host decides what they hit.
        public void Predict(Body me, float dt) { time += dt; Walls(); if (me.alive) Move(me, dt); for (int i = balls.Count - 1; i >= 0; i--) if (Fly(balls[i], dt)) balls.RemoveAt(i); Things(dt); }
    }
}
