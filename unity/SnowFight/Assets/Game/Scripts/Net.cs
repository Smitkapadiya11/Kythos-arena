using System;
using System.Collections.Generic;
using System.Net;
using System.Net.Sockets;
using System.Text;
using UnityEngine;

namespace SnowFight
{
    /// Little-endian packet, bounds-checked both ways: a broken or foreign packet reads as zeros and is thrown away.
    public class Packet
    {
        public readonly byte[] d = new byte[1400]; public int n, end; public bool bad;
        public Packet Start(byte kind) { n = 0; bad = false; B(kind); return this; }
        public void B(int v) { if (n < d.Length) d[n++] = (byte)v; else bad = true; } public void S(int v) { B(v); B(v >> 8); } public void I(uint v) { S((int)(v & 0xffff)); S((int)(v >> 16)); }
        public void F(float v) => I((uint)BitConverter.SingleToInt32Bits(v)); public void Fix(float v, float k) => S(Mathf.Clamp(Mathf.RoundToInt(v * k), -32767, 32767)); public void P(Vector3 v, float k = 100) { Fix(v.x, k); Fix(v.y, k); Fix(v.z, k); } public void V(Vector3 v) { F(v.x); F(v.y); F(v.z); }
        public void T(string s) { var b = Encoding.UTF8.GetBytes(s ?? ""); int k = Mathf.Min(b.Length, 48); B(k); for (int i = 0; i < k; i++) B(b[i]); }
        public int B() { if (n < end) return d[n++]; bad = true; return 0; } public int S() => (short)(B() | B() << 8); public uint I() => (uint)(ushort)S() | (uint)(ushort)S() << 16;
        public float F() { float f = BitConverter.Int32BitsToSingle((int)I()); return float.IsFinite(f) ? f : 0; } public float Fix(float k) => S() / k; public Vector3 P(float k = 100) => new(Fix(k), Fix(k), Fix(k)); public Vector3 V() => new(F(), F(), F());
        public string T() { int k = B(); if (k > 48 || n + k > end) { bad = true; return ""; } var s = Encoding.UTF8.GetString(d, n, k); n += k; return s; }
    }

    /// Play together over one Wi-Fi or a phone's hotspot: no internet, no account, no server.
    /// The host runs the one true match. Everything travels in small packets that are simply sent again until the other side says it has them,
    /// so a lost packet never stalls the game.
    public class Net : MonoBehaviour
    {
        public const int Port = 47830, Proto = 3; public enum Role { None, Host, Guest }
        public class Player { public uint guid; public string name = ""; public int type, trail, team, want, body = -1; public IPEndPoint ep; public float heard; public int match = -1, roster = -1; public uint got, seq; public float startAt; }
        public class Entry { public string name; public int type, trail, team; public uint guid; public bool bot; }
        public class Info { public int match, roster, map, size, level, you; public bool night; public float duration; public int limit; public List<Entry> all = new(); }
        public class Found { public string ip, name; public uint guid; public int n, max, map, size, proto; public bool live; public float seen; }
        struct Snap { public double t; public Vector3[] pos, vel; public float[] yaw; }

        public Role role; public readonly List<Player> players = new(); public readonly List<Found> games = new(); public Info info; public bool live, joining; public string trouble = "";
        public int size = 3, map = -1, sky = 2, level = 1; public bool bots = true;               // what the host picked
        public Action<Info> begin; public Action<string> ended; public Action toLobby, changed; public Action<int> seat; public string myName = "Player"; public int myType, myTrail, myTeam; public uint guid; public float Ping { get; private set; }
        public float Silence => role == Role.Guest ? Now - heard : 0; public bool Online => role != Role.None; static float Now => Time.realtimeSinceStartup;

        Socket sock; readonly Packet o = new(), r = new(); EndPoint from = new IPEndPoint(IPAddress.Any, 0); IPEndPoint host; float heard, tick, ask, joinAt; readonly Queue<string> sweep = new(); bool searching; int sendTurn;
        readonly List<(uint id, SimEvent e)> log = new(); uint nextEvent = 1; double pingAt; uint pingSeq;
        float lag, loss; readonly List<(float at, byte[] d, IPEndPoint to)> late = new(); readonly System.Random rng = new();

        void Awake()
        {
            var a = Environment.GetCommandLineArgs(); int i = Array.IndexOf(a, "-netlag"); if (i >= 0) lag = int.Parse(a[i + 1]) / 1000f; i = Array.IndexOf(a, "-netloss"); if (i >= 0) loss = int.Parse(a[i + 1]) / 100f;
            guid = (uint)PlayerPrefs.GetInt("guid", 0); if (guid == 0) { guid = (uint)rng.Next(1, int.MaxValue); PlayerPrefs.SetInt("guid", (int)guid); } i = Array.IndexOf(a, "-guid"); if (i >= 0) guid = uint.Parse(a[i + 1]);
        }
        bool Open(int port)
        {
            Close(); try
            {
                sock = new Socket(AddressFamily.InterNetwork, SocketType.Dgram, ProtocolType.Udp) { Blocking = false, EnableBroadcast = true, ReceiveBufferSize = 1 << 18, SendBufferSize = 1 << 18 };
#if UNITY_STANDALONE_WIN || UNITY_EDITOR_WIN
                sock.IOControl(-1744830452, new byte[] { 0 }, null);                      // Windows only: ignore "nobody listens there" replies
#endif
                sock.Bind(new IPEndPoint(IPAddress.Any, port)); Radio(true); return true;
            }
            catch (Exception e) when (e is SocketException or ObjectDisposedException) { Close(); return false; }
        }
        void Close() { if (sock == null) return; try { sock.Close(); } catch (SocketException) { } sock = null; Radio(false); }
        void OnDestroy() => Leave();

        // ---- host, find, join, leave ----
        public string Host()
        {
            Leave(); if (!Open(Port)) return "This phone is already hosting a game. Close the other copy and try again."; role = Role.Host; live = false; players.Clear(); players.Add(new Player { guid = guid, name = myName, type = myType, trail = myTrail, team = 0 }); changed?.Invoke(); return "";
        }
        public void Search() { Leave(); searching = Open(0); games.Clear(); ask = 0; sweep.Clear(); }
        public bool Searching => searching;
        public string Join(string ip)
        {
            if (!IPAddress.TryParse(ip.Trim(), out var ad) || ad.AddressFamily != AddressFamily.InterNetwork) return "That does not look like an address. It should look like 192.168.43.1"; Leave(); if (!Open(0)) return "The network is not available.";
            host = new IPEndPoint(ad, Port); role = Role.Guest; joining = true; joinAt = heard = Now; live = false; info = null; players.Clear(); return "";
        }
        public void Leave(string why = "")
        {
            if (role != Role.None && sock != null) for (int i = 0; i < 3; i++) { o.Start(8); o.I(guid); o.T(why); if (role == Role.Guest) Send(host, true); else foreach (var p in players) if (p.ep != null) Send(p.ep, true); }
            searching = false; role = Role.None; live = joining = false; info = null; players.Clear(); late.Clear(); log.Clear(); nextEvent = 1; snaps.Clear(); pending.Clear(); lastEvent = 0; trouble = ""; Close();
        }
        void End(string why) { Leave(); ended?.Invoke(why); }

        void Send(IPEndPoint to, bool now = false)
        {
            if (sock == null || o.bad) return; if (!now && loss > 0 && rng.NextDouble() < loss) return;
            if (!now && lag > 0) { var c = new byte[o.n]; Buffer.BlockCopy(o.d, 0, c, 0, o.n); late.Add((Now + lag * (.6f + .8f * (float)rng.NextDouble()), c, to)); return; }
            try { sock.SendTo(o.d, 0, o.n, SocketFlags.None, to); } catch (SocketException) { }              // a full buffer or a phone changing network: the next packet says it all again
        }

        void Update()
        {
            if (sock == null) return; for (int i = 0; i < late.Count; i++) if (late[i].at <= Now) { try { sock.SendTo(late[i].d, late[i].to); } catch (SocketException) { } late.RemoveAt(i--); }
            for (int k = 0; k < 400 && sock != null; k++)
            {
                try { if (sock.Available <= 0) break; r.end = sock.ReceiveFrom(r.d, ref from); } catch (SocketException) { continue; }
                r.n = 0; r.bad = false; Read((IPEndPoint)from);
            }
            if (sock == null) return; if (searching) Find(); if (role == Role.None) return;
            if (role == Role.Guest)
            {
                if (joining && Now - joinAt > 9) { End("No answer from that game. Both phones must be on the same Wi-Fi or hotspot."); return; } if (!joining && Now - heard > 20) { End("Lost the connection to the host."); return; }
                if (Now >= tick) { tick = Now + (live ? .6f : .25f); o.Start(3); o.B(Proto); o.I(guid); o.T(myName); o.B(myType | myTrail << 3); o.B(myTeam); Send(host); }
                return;
            }
            for (int i = players.Count - 1; i > 0; i--) if (Now - players[i].heard > 7) Drop(players[i]);
            if (Now >= tick) { tick = Now + .3f; players[0].name = myName; players[0].type = myType; players[0].trail = myTrail; if (!live) Team(players[0], myTeam); foreach (var p in players) if (p.ep != null) { Lobby(); Send(p.ep); } }
        }

        void Lobby() { o.Start(4); o.I(guid); o.B(live ? 1 : 0); o.B(size); o.B(map + 1); o.B(sky); o.B(level); o.B(bots ? 1 : 0); o.B(players.Count); foreach (var p in players) { o.I(p.guid); o.T(p.name); o.B(p.type); o.B(p.team); } }
        int On(int team) { int n = 0; foreach (var p in players) if (p.team == team) n++; return n; }
        void Team(Player p, int want) { if (want != p.team && want is 0 or 1 && On(want) < size) { p.team = want; changed?.Invoke(); } }
        public bool Resize(int s) { if (players.Count > s * 2) return false; size = s; foreach (var p in players) if (On(p.team) > size) p.team = 1 - p.team; myTeam = players[0].team; changed?.Invoke(); return true; }
        void Drop(Player p)
        {
            players.Remove(p); if (live && p.body > 0) { var e = info.all[p.body]; e.bot = true; info.roster++; seat?.Invoke(p.body); } changed?.Invoke();
        }

        // ---- reading ----
        void Read(IPEndPoint ep)
        {
            int kind = r.B(); if (r.bad) return;
            if (role == Role.Host)
            {
                if (kind == 1) { if (r.B() != Proto) { } o.Start(2); o.B(Proto); o.I(guid); o.T(myName); o.B(players.Count); o.B(size * 2); o.B(map + 1); o.B(size); o.B(live ? 1 : 0); Send(new IPEndPoint(ep.Address, ep.Port), true); return; }
                if (kind == 3)
                {
                    int ver = r.B(); uint g = r.I(); var name = Clean(r.T()); int type = r.B(), team = r.B(), trail = type >> 3 & 7; type &= 7; if (r.bad || g == guid) return; if (ver != Proto) { o.Start(9); o.T("Your versions are different. Install the same app on both phones."); Send(new IPEndPoint(ep.Address, ep.Port), true); return; }
                    var p = players.Find(x => x.guid == g);
                    if (p == null)
                    {
                        if (players.Count >= size * 2) { o.Start(9); o.T("That game is full."); Send(new IPEndPoint(ep.Address, ep.Port), true); return; }
                        p = new Player { guid = g, team = On(0) <= On(1) ? 0 : 1, heard = Now }; p.want = -1; players.Add(p); if (live) TakeSeat(p, name); 
                    }
                    p.ep = new IPEndPoint(ep.Address, ep.Port); p.heard = Now; bool news = p.name != name || p.type != type; p.name = name; p.trail = trail; if (type < Cast.All.Length) p.type = type;
                    if (team != p.want) { if (p.want >= 0 && !live) Team(p, team); p.want = team; } if (news) changed?.Invoke(); return;
                }
                if (kind == 7) { ReadInput(ep); return; }
                if (kind == 8) { uint g = r.I(); var p = players.Find(x => x.guid == g); if (p != null && p.ep != null) Drop(p); }
                return;
            }
            if (kind == 2 && searching)
            {
                int ver = r.B(); uint g = r.I(); var f = new Found { ip = ep.Address.ToString(), guid = g, proto = ver, name = Clean(r.T()), n = r.B(), max = r.B(), map = r.B() - 1, size = r.B(), live = r.B() == 1, seen = Now }; if (r.bad || g == guid) return; int at = games.FindIndex(x => x.guid == g); if (at < 0) { games.Add(f); changed?.Invoke(); } else { f.ip = games[at].ip; bool news = games[at].n != f.n || games[at].live != f.live || games[at].map != f.map || games[at].size != f.size; games[at] = f; if (news) changed?.Invoke(); } return;
            }
            if (role != Role.Guest || !ep.Address.Equals(host.Address)) return;
            if (kind == 9) { var why = Clean(r.T(), 90); if (joining) End(why); return; }
            if (kind == 8) { End("The host closed the game."); return; }
            heard = Now;
            if (kind == 4)
            {
                r.I(); bool on = r.B() == 1; size = r.B(); map = r.B() - 1; sky = r.B(); level = r.B(); bots = r.B() == 1; int n = Mathf.Min(r.B(), 10); var got = new List<Player>(); for (int i = 0; i < n; i++) got.Add(new Player { guid = r.I(), name = Clean(r.T()), type = Mathf.Min(r.B(), 5), team = r.B() & 1 }); if (r.bad) return;
                var me = got.Find(x => x.guid == guid); if (me == null) return; if (joining) { joining = false; myTeam = me.team; } players.Clear(); players.AddRange(got); if (live && !on) { live = false; info = null; toLobby?.Invoke(); } changed?.Invoke(); return;
            }
            if (kind == 5) { ReadStart(); return; }
            if (kind == 6 && live) ReadSnap();
        }
        public static string Clean(string s, int max = 12) { var b = new StringBuilder(); foreach (char c in s) if (b.Length < max && !char.IsControl(c) && c != '<' && c != '>') b.Append(c); s = b.ToString().Trim(); return s == "" ? "Player" : s; }

        // ---- match start: repeated until the guest plays in it ----
        public void Begin(Info i) { info = i; i.match = (matchNo = (matchNo + 1) & 127); live = true; log.Clear(); foreach (var p in players) { p.body = i.all.FindIndex(e => e.guid == p.guid); p.match = p.roster = -1; p.got = nextEvent - 1; p.seq = 0; } changed?.Invoke(); }
        int matchNo = Environment.TickCount & 63;
        public void Finish() { live = false; info = null; foreach (var p in players) p.body = -1; tick = 0; changed?.Invoke(); }
        void TakeSeat(Player p, string name)
        {
            int at = info.all.FindIndex(e => e.guid == p.guid); if (at < 0) { int best = -1; for (int i = 1; i < info.all.Count; i++) if (info.all[i].bot && info.all[i].guid == 0 && (best < 0 || On(info.all[i].team) < On(info.all[best].team))) best = i; at = best; } if (at < 0) return;       // no free place: they play from the next match on
            var e = info.all[at]; e.bot = false; e.guid = p.guid; e.name = name; e.trail = p.trail; p.body = at; p.team = e.team; p.got = nextEvent - 1; info.roster++; seat?.Invoke(at);
        }
        void WriteStart(Player p) { o.Start(5); o.B(info.match); o.S(info.roster); o.B(info.map); o.B(info.size); o.B(info.level); o.B(info.night ? 1 : 0); o.F(info.duration); o.S(info.limit); o.B(p.body); o.I(p.got); o.B(info.all.Count); foreach (var e in info.all) { o.T(e.name); o.B(e.type | e.trail << 3); o.B(e.team | (e.bot ? 2 : 0)); } }
        void ReadStart()
        {
            var i = new Info { match = r.B(), roster = r.S(), map = r.B(), size = r.B(), level = r.B(), night = r.B() == 1, duration = r.F(), limit = r.S(), you = r.B() }; uint ev = r.I(); int n = r.B(); if (n > 10) return; for (int k = 0; k < n; k++) { var e = new Entry { name = Clean(r.T()), type = r.B() }; e.trail = e.type >> 3 & 7; e.type = Mathf.Min(e.type & 7, 5); int f = r.B(); e.team = f & 1; e.bot = (f & 2) != 0; i.all.Add(e); }
            if (r.bad || i.you >= n || i.map >= Cast.Maps.Length) return; bool fresh = !live || info == null || info.match != i.match || info.you != i.you; if (!fresh && info.roster == i.roster) return; info = i; if (fresh) { live = true; joining = false; snaps.Clear(); pending.Clear(); lastEvent = ev; seqNo = 0; clockSet = false; newest = -1; myTeam = i.all[i.you].team; begin?.Invoke(i); } else seat?.Invoke(-1);
        }

        // ---- host: 30 pictures of the match a second, with every event the guest has not confirmed ----
        public void Log(SimEvent e) { if (e.kind != Ev.Splash) log.Add((nextEvent++, e)); }
        public void HostSend(Sim s)
        {
            if (++sendTurn % 2 != 0) return; uint least = nextEvent; foreach (var p in players) if (p.ep != null && p.body >= 0) least = Math.Min(least, p.got); log.RemoveAll(x => x.id <= least || log.Count > 400 && x.id < nextEvent - 300);
            foreach (var p in players)
            {
                if (p.ep == null || p.body < 0) continue; if (p.match != info.match || p.roster != info.roster) { if (Now > p.startAt) { p.startAt = Now + .1f; WriteStart(p); Send(p.ep); } if (p.match != info.match) continue; }
                o.Start(6); o.B(info.match); o.F(s.time); o.I(s.bodies[p.body].seq); o.S(s.score[0]); o.S(s.score[1]); o.B(s.over ? 1 : 0); int pk = 0; for (int i = 0; i < s.map.pickups.Length; i++) if (s.map.pickups[i].gone) pk |= 1 << i; o.B(pk); o.B(s.bodies.Count);
                foreach (var b in s.bodies)
                {
                    int f = (b.alive ? 1 : 0) | (b.grounded ? 2 : 0) | (b.charging ? 4 : 0) | (s.time < b.safeUntil ? 8 : 0) | (s.time < b.regenUntil ? 16 : 0) | (s.time < b.overUntil ? 32 : 0) | (s.Hidden(b) ? 64 : 0) | (b.slideTime > 0 ? 128 : 0);
                    o.B(f); o.B((b.crouch ? 1 : 0) | (b.down > 0 ? 2 : 0) | (b.dashTime > 0 ? 4 : 0) | (b.root > 0 ? 8 : 0) | (b.fast > 0 ? 16 : 0) | (b.rush > 0 ? 32 : 0)); o.P(b.pos); o.P(b.vel); o.S(Mathf.RoundToInt(Mathf.Repeat(b.yaw, 360) * 91)); var d = b.cmd.aimAt - b.pos - Vector3.up * 1.5f; o.B(Mathf.RoundToInt(Mathf.Atan2(d.y, new Vector2(d.x, d.z).magnitude) * 80) + 128); o.B(Mathf.CeilToInt(b.hp)); o.B(Mathf.CeilToInt(b.shield)); o.B((int)(b.charge * 255)); o.B(b.ammo | b.free << 4); o.B(b.kills); o.B(b.deaths); o.B(b.assists); o.S(b.points);
                }
                var m = s.bodies[p.body]; o.V(m.pos); o.V(m.vel); foreach (float v in new[] { m.charge, m.fullFor, m.ammoTimer, m.slideTime, m.slideCd, m.dashTime, m.dashCd, m.specialCd, m.slow, m.special2Cd, m.down, m.root, m.fast, m.rush, m.daze }) o.F(v); o.B((m.crouch ? 1 : 0) | (m.grounded ? 2 : 0));
                int first = log.FindIndex(x => x.id > p.got), many = first < 0 ? 0 : Mathf.Min(log.Count - first, 24); o.B(many); if (many > 0) o.I(log[first].id); for (int i = 0; i < many; i++) { var e = log[first + i].e; o.B((int)e.kind | (e.head ? 64 : 0) | (e.extra ? 128 : 0)); o.B(e.a); o.S(e.b); o.S(e.ball); o.P(e.pos); o.P(e.dir); o.Fix(e.power, 80); }
                Send(p.ep);
            }
        }
        void ReadInput(IPEndPoint ep)
        {
            uint g = r.I(); int match = r.B(), roster = r.S(); uint got = r.I(), last = r.I(); int n = r.B(); var p = players.Find(x => x.guid == g); if (p == null || r.bad || !live || info == null || n > 14) return; p.heard = Now; p.ep = new IPEndPoint(ep.Address, ep.Port); p.match = match; p.roster = roster; if (match != info.match || p.body < 0) return; if (got > p.got && got < nextEvent) p.got = got;
            var q = bodies?[p.body].queue; if (q == null) return;
            for (int i = 0; i < n; i++)
            {
                var c = new Cmd { move = new Vector2((sbyte)r.B(), (sbyte)r.B()) / 127f, yaw = (ushort)r.S() / 91f, aimAt = r.P() }; int k = r.B(); if (r.bad) return; c.fire = (k & 1) != 0; c.jump = (k & 2) != 0; c.slide = (k & 4) != 0; c.dash = (k & 8) != 0; c.special = (k & 16) != 0; c.special2 = (k & 32) != 0; uint s = last - (uint)(n - 1 - i); if (s > p.seq && s <= last) { p.seq = s; q.Enqueue((s, c)); }
            }
            while (q.Count > 14) q.Dequeue();
        }
        public List<Body> bodies;       // of the running match, on the host

        // ---- guest: own body at once, everybody else a tenth of a second behind, always between two known pictures ----
        readonly List<Snap> snaps = new(); readonly List<(uint seq, Cmd c)> pending = new(); uint seqNo, lastEvent; double clock, newest = -1; bool clockSet; public Sim sim; public Vector3 smooth, shift; Cmd acked; float errSum, errMax; int errN; public const float Delay = .1f; public float jitter = .02f;
        public Cmd Round(Cmd c)        // exactly what the host will read, so both sides work out the same step
        {
            c.move = new Vector2(Mathf.Round(Mathf.Clamp(c.move.x, -1, 1) * 127) / 127f, Mathf.Round(Mathf.Clamp(c.move.y, -1, 1) * 127) / 127f); c.yaw = Mathf.RoundToInt(Mathf.Repeat(c.yaw, 360) * 91) / 91f; return c;
        }
        public void Sent(Cmd c)
        {
            pending.Add((++seqNo, c)); if (pending.Count > 90) pending.RemoveAt(0); if (seqNo % 2 != 0) return; if (pingAt == 0) { pingAt = Time.realtimeSinceStartupAsDouble; pingSeq = seqNo; }
            int n = Mathf.Min(pending.Count, 10); o.Start(7); o.I(guid); o.B(info.match); o.S(info.roster); o.I(lastEvent); o.I(seqNo); o.B(n);
            for (int i = pending.Count - n; i < pending.Count; i++) { var q = pending[i].c; o.B(Mathf.RoundToInt(q.move.x * 127)); o.B(Mathf.RoundToInt(q.move.y * 127)); o.S(Mathf.RoundToInt(q.yaw * 91)); o.P(q.aimAt); o.B((q.fire ? 1 : 0) | (q.jump ? 2 : 0) | (q.slide ? 4 : 0) | (q.dash ? 8 : 0) | (q.special ? 16 : 0) | (q.special2 ? 32 : 0)); }
            Send(host);
        }
        void ReadSnap()
        {
            if (sim == null || r.B() != info.match) return; float t = r.F(); uint ack = r.I(); int a = r.S(), b_ = r.S(); bool over = r.B() == 1; int pk = r.B(), n = r.B(); if (n != sim.bodies.Count) return; bool fresh = t > newest;
            var sn = new Snap { t = t, pos = new Vector3[n], vel = new Vector3[n], yaw = new float[n] }; var me = sim.bodies[info.you];
            for (int i = 0; i < n; i++)
            {
                int f = r.B(), g = r.B(); sn.pos[i] = r.P(); sn.vel[i] = r.P(); sn.yaw[i] = (ushort)r.S() / 91f; float pitch = (r.B() - 128) / 80f; int hp = r.B(), sh = r.B(); float ch = r.B() / 255f; int am = r.B(), k = r.B(), de = r.B(), ass = r.B(), pts = r.S(); if (r.bad) return; if (!fresh) continue;
                var b = sim.bodies[i]; b.alive = (f & 1) != 0; b.hp = hp; b.shield = sh; b.kills = k; b.deaths = de; b.assists = ass; b.points = pts; b.ammo = am & 15; b.free = am >> 4; b.safeUntil = (f & 8) != 0 ? t + 1 : 0; b.regenUntil = (f & 16) != 0 ? t + .5f : 0; b.overUntil = (f & 32) != 0 ? t + .5f : 0; b.seenUntil = (f & 64) != 0 ? 0 : t + 1;
                if (b != me) { b.grounded = (f & 2) != 0; b.charging = (f & 4) != 0; b.charge = ch; b.slideTime = (f & 128) != 0 ? .2f : 0; b.crouch = (g & 1) != 0; b.down = (g & 2) != 0 ? .2f : 0; b.dashTime = (g & 4) != 0 ? .2f : 0; b.root = (g & 8) != 0 ? .2f : 0; b.fast = (g & 16) != 0 ? .2f : 0; b.rush = (g & 32) != 0 ? .2f : 0; b.cmd.aimAt = sn.pos[i] + Vector3.up * 1.5f + Quaternion.Euler(-pitch * Mathf.Rad2Deg, sn.yaw[i], 0) * Vector3.forward * 12; }
            }
            var mp = r.V(); var mv = r.V(); Span<float> q = stackalloc float[15]; for (int i = 0; i < 15; i++) q[i] = r.F(); int mf = r.B(); if (r.bad) return;
            if (fresh)
            {
                newest = t; double now = Time.realtimeSinceStartupAsDouble, off = t - now; if (!clockSet || Math.Abs(off - clock) > .5) { clock = off; clockSet = true; } else { jitter = Mathf.Lerp(jitter, Mathf.Abs((float)(off - clock)), .05f); clock += (off - clock) * (off > clock ? .2 : .03); }
                snaps.Add(sn); if (snaps.Count > 30) snaps.RemoveAt(0); sim.score[0] = a; sim.score[1] = b_; sim.over = over; if (Mathf.Abs(sim.time - t) > .3f) sim.time = t; else sim.time += (t - sim.time) * .1f; for (int i = 0; i < sim.map.pickups.Length; i++) { bool gone = (pk & 1 << i) != 0; sim.map.pickups[i].gone = gone; }
                if (pingAt > 0 && ack >= pingSeq) { Ping = Mathf.Lerp(Ping, (float)(now - pingAt) * 1000, Ping == 0 ? 1 : .15f); pingAt = 0; }
                // own body: take the host's truth for the last step it knows, then repeat the steps it has not seen yet
                while (pending.Count > 0 && pending[0].seq <= ack) { acked = pending[0].c; pending.RemoveAt(0); }
                var was = me.pos; me.pos = mp; me.vel = mv; me.charge = q[0]; me.fullFor = q[1]; me.charging = me.charge > 0; me.ammoTimer = q[2]; me.slideTime = q[3]; me.slideCd = q[4]; me.dashTime = q[5]; me.dashCd = q[6]; me.specialCd = q[7]; me.slow = q[8]; me.special2Cd = q[9]; me.down = q[10]; me.root = q[11]; me.fast = q[12]; me.rush = q[13]; me.daze = q[14]; me.crouch = (mf & 1) != 0; me.grounded = (mf & 2) != 0; me.prev = acked;
                if (me.alive) { var keep = me.cmd; sim.quiet = true; foreach (var p in pending) { me.cmd = p.c; sim.Move(me, Sim60); } sim.quiet = false; me.cmd = keep; }
                var err = was - me.pos; shift -= err; errSum += err.magnitude; errMax = Mathf.Max(errMax, err.magnitude); if (++errN == 150) { Debug.Log($"NET ping {Ping:0} ms  jitter {jitter * 1000:0} ms  correction {errSum / errN * 100:0.0} cm  worst {errMax * 100:0} cm  waiting {pending.Count}  behind {Behind * 1000:0} ms"); errN = 0; errSum = errMax = 0; } smooth = err.sqrMagnitude > 6 ? default : Vector3.ClampMagnitude(smooth + err, 1.5f);
            }
            int m = r.B(); if (m == 0) return; uint id = r.I(); for (int i = 0; i < m; i++, id++)
            {
                int k = r.B(); var e = new SimEvent { kind = (Ev)(k & 63), head = (k & 64) != 0, extra = (k & 128) != 0, a = r.B(), b = r.S(), ball = r.S(), pos = r.P(), dir = r.P(), power = r.Fix(80) }; if (r.bad) return; if (id != lastEvent + 1 || e.a >= n) continue; lastEvent = id; Happen(e, me);
            }
        }
        const float Sim60 = 1 / 60f;
        void Happen(SimEvent e, Body me)
        {
            if (e.a == me.id && e.kind is Ev.Jump or Ev.Land or Ev.Slide or Ev.Dash && e.a == me.id) return;       // already shown the moment you pressed it
            switch (e.kind)
            {
                case Ev.Throw: sim.balls.Add(new Ball { id = e.b, owner = e.a, team = sim.bodies[e.a].team, pos = e.pos, prev = e.pos, vel = e.dir, big = e.power > .95f, perfect = e.extra }); break;
                case Ev.Hit: sim.balls.RemoveAll(x => x.id == e.ball); break;
                case Ev.Special: if (e.b == 1) sim.AddWall(new Box { x = e.pos.x, z = e.pos.z, w = e.dir.x, h = e.dir.y, d = e.dir.z, until = sim.time + e.power }); else sim.Place(e); break;
                case Ev.Drop: sim.balls.Add(new Ball { id = e.b, owner = e.a, team = sim.bodies[e.a].team, pos = e.pos, prev = e.pos, vel = e.dir, big = true, rain = true }); break;
                case Ev.Gone: sim.things.RemoveAll(x => x.id == e.ball); break;
                case Ev.Spawn: sim.bodies[e.a].pos = e.pos; sim.bodies[e.a].yaw = e.power; if (e.a == me.id) { pending.Clear(); smooth = default; } break;
            }
            sim.events.Add(e);
        }
        /// Puts everybody else where they were a tenth of a second ago.
        public void Place(float dt)
        {
            smooth = Vector3.Lerp(smooth, default, 1 - Mathf.Exp(-12 * dt)); if (snaps.Count == 0) return; double t = Time.realtimeSinceStartupAsDouble + clock - Mathf.Clamp(.055f + jitter * 2.5f, .07f, .2f); int k = snaps.Count - 1; while (k > 0 && snaps[k].t > t) k--; var a = snaps[k]; var b = snaps[Mathf.Min(k + 1, snaps.Count - 1)]; float f = b.t > a.t ? Mathf.Clamp01((float)((t - a.t) / (b.t - a.t))) : 0, more = k == snaps.Count - 1 ? Mathf.Clamp((float)(t - a.t), 0, .12f) : 0;
            for (int i = 0; i < sim.bodies.Count; i++) { if (i == info.you) continue; var q = sim.bodies[i]; bool jump = (a.pos[i] - b.pos[i]).sqrMagnitude > 9; q.pos = jump ? b.pos[i] : Vector3.Lerp(a.pos[i], b.pos[i], f) + a.vel[i] * more; q.vel = Vector3.Lerp(a.vel[i], b.vel[i], f); q.yaw = Mathf.LerpAngle(a.yaw[i], b.yaw[i], f); }
        }
        /// How far the others are behind on this screen: throws lead by this much more.
        public float Behind => role == Role.Guest ? Mathf.Clamp(.055f + jitter * 2.5f, .07f, .2f) + Mathf.Min(Ping, 200) / 1000 : 0;

        // ---- finding games: ask everybody at once, and knock on every address too, because many hotspots swallow broadcasts ----
        void Find()
        {
            if (Now >= ask) { ask = Now + 1.5f; Knock("255.255.255.255"); Knock("127.0.0.1"); foreach (var ip in Mine()) { var net = ip[..(ip.LastIndexOf('.') + 1)]; Knock(net + "255"); if (sweep.Count < 600) for (int i = 1; i < 255; i++) sweep.Enqueue(net + i); } if (games.RemoveAll(g => Now - g.seen > 6) > 0) changed?.Invoke(); }
            for (int i = 0; i < 6 && sweep.Count > 0; i++) Knock(sweep.Dequeue());
        }
        void Knock(string ip) { o.Start(1); o.B(Proto); try { sock.SendTo(o.d, 0, o.n, SocketFlags.None, new IPEndPoint(IPAddress.Parse(ip), Port)); } catch (SocketException) { } }
        static List<string> mine; static float mineAt = -99;
        public static List<string> Mine()
        {
            if (mine != null && Now - mineAt < 4) return mine; mineAt = Now; var l = mine = new List<string>(); void Try(string s) { if (s != null && s.Split('.').Length == 4 && (s.StartsWith("192.168.") || s.StartsWith("10.") || s.StartsWith("172.") && int.TryParse(s.Split('.')[1], out int k) && k is >= 16 and < 32) && !l.Contains(s)) l.Add(s); }
#if UNITY_ANDROID && !UNITY_EDITOR
            try
            {
                using var c = new AndroidJavaClass("java.net.NetworkInterface"); using var all = c.CallStatic<AndroidJavaObject>("getNetworkInterfaces");
                while (all != null && all.Call<bool>("hasMoreElements")) { using var ni = all.Call<AndroidJavaObject>("nextElement"); var nm = ni.Call<string>("getName"); if (nm.StartsWith("rmnet") || nm.StartsWith("ccmni") || nm.StartsWith("tun")) continue; using var ads = ni.Call<AndroidJavaObject>("getInetAddresses"); while (ads.Call<bool>("hasMoreElements")) { using var ad = ads.Call<AndroidJavaObject>("nextElement"); Try(ad.Call<string>("getHostAddress")); } }
            }
            catch (AndroidJavaException) { }
#else
            foreach (var ni in System.Net.NetworkInformation.NetworkInterface.GetAllNetworkInterfaces()) if (ni.OperationalStatus == System.Net.NetworkInformation.OperationalStatus.Up) foreach (var u in ni.GetIPProperties().UnicastAddresses) if (u.Address.AddressFamily == AddressFamily.InterNetwork) Try(u.Address.ToString());
#endif
            l.Sort((x, y) => (x.StartsWith("192.168.") ? 0 : 1) - (y.StartsWith("192.168.") ? 0 : 1)); return l;
        }

        // ---- Android: stop the Wi-Fi chip dozing between packets, the main cause of lag on a hotspot ----
#if UNITY_ANDROID && !UNITY_EDITOR
        readonly List<AndroidJavaObject> locks = new();
        void Radio(bool on)
        {
            try
            {
                if (!on) { foreach (var l in locks) { l.Call("release"); l.Dispose(); } locks.Clear(); return; } if (locks.Count > 0) return;
                using var up = new AndroidJavaClass("com.unity3d.player.UnityPlayer"); using var act = up.GetStatic<AndroidJavaObject>("currentActivity"); using var app = act.Call<AndroidJavaObject>("getApplicationContext"); using var wifi = app.Call<AndroidJavaObject>("getSystemService", "wifi");
                foreach (var l in new[] { wifi.Call<AndroidJavaObject>("createWifiLock", 4, "snowfight:play"), wifi.Call<AndroidJavaObject>("createMulticastLock", "snowfight:find") }) { l.Call("setReferenceCounted", false); l.Call("acquire"); locks.Add(l); }
            }
            catch (AndroidJavaException e) { Debug.LogWarning("wifi lock: " + e.Message); }
        }
#else
        void Radio(bool on) { }
#endif
    }
}
