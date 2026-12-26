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
        public const int Port = 47830, Proto = 4; public enum Role { None, Host, Guest }
        public class Player { public Session line; public uint guid; public string name = ""; public int type, trail, team, want, body = -1; public IPEndPoint ep; public float heard; public int match = -1, roster = -1; public uint got, seq; public float startAt; }
        public class Entry { public string name; public int type, trail, team; public uint guid; public bool bot; }
        public class Info { public int match, roster, map, size, level, you; public bool night; public float duration; public int limit; public List<Entry> all = new(); }
        public class Found { public readonly Dictionary<string, float> at = new(); public string ip, name; public uint guid; public ulong line; public int n, max, map, size, proto; public bool live; public float seen; }
        struct Snap { public double t; public Vector3[] pos, vel; public float[] yaw; }

        public Role role; public readonly List<Player> players = new(); public readonly List<Found> games = new(); public Info info; public bool live, joining; public string trouble = "";
        public int size = 3, map = -1, sky = 2, level = 1; public bool bots = true;               // what the host picked
        public Action<Info> begin; public Action<string> ended; public Action toLobby, changed; public Action<int> seat; public string myName = "Player"; public int myType, myTrail, myTeam; public uint guid; public float Ping { get; private set; }
        public float Silence => role == Role.Guest ? Now - heard : 0; public bool Online => role != Role.None; static float Now => Time.realtimeSinceStartup;

        Socket sock; readonly Packet o = new(), r = new(); EndPoint from = new IPEndPoint(IPAddress.Any, 0); IPEndPoint host; float heard, tick, ask, joinAt; readonly Queue<string> sweep = new(); bool searching; int sendTurn;
        readonly List<(uint id, SimEvent e)> log = new(); uint nextEvent = 1; double pingAt; uint pingSeq;
        float lag, loss; readonly List<(float at, byte[] d, IPEndPoint to)> late = new(); readonly System.Random rng = new();
        Keys keys; Session line; uint game; readonly byte[] wire = new byte[1500], inbox = new byte[1500]; readonly Dictionary<ulong, Session> lines = new(); readonly Dictionary<string, ulong> asked = new(); readonly HashSet<uint> outGuid = new(); readonly HashSet<string> outIp = new(); readonly Dictionary<string, (float at, int n)> answers = new(); float made; int madeN; int inN;

        void Awake()
        {
            var a = Switches.All; int i = Array.IndexOf(a, "-netlag"); if (i >= 0) lag = int.Parse(a[i + 1]) / 1000f; i = Array.IndexOf(a, "-netcut"); if (i >= 0) { cutA = int.Parse(a[i + 1]); cutB = int.Parse(a[i + 2]); } i = Array.IndexOf(a, "-netloss"); if (i >= 0) loss = int.Parse(a[i + 1]) / 100f;
            guid = (uint)PlayerPrefs.GetInt("guid", 0); if (guid == 0) { guid = (uint)rng.Next(1, int.MaxValue); PlayerPrefs.SetInt("guid", (int)guid); } i = Array.IndexOf(a, "-guid"); if (i >= 0) guid = uint.Parse(a[i + 1]);
        }
        bool Open(int port) { Close(); if (!Plug(port)) return false; keys = new Keys(); return true; }
        bool Plug(int port)
        {
            Wifi(true, port != 0); try
            {
                sock = new Socket(AddressFamily.InterNetwork, SocketType.Dgram, ProtocolType.Udp) { Blocking = false, EnableBroadcast = true, ReceiveBufferSize = 1 << 18, SendBufferSize = 1 << 18 };
#if UNITY_STANDALONE_WIN || UNITY_EDITOR_WIN
                sock.IOControl(-1744830452, new byte[] { 0 }, null);                      // Windows only: ignore "nobody listens there" replies
#endif
                try { sock.SetSocketOption(SocketOptionLevel.IP, SocketOptionName.TypeOfService, 0xB8); } catch (SocketException) { }      // Wi-Fi sends these before downloads and videos
                sock.Bind(new IPEndPoint(IPAddress.Any, port)); Radio(true); return true;
            }
            catch (Exception e) when (e is SocketException or ObjectDisposedException) { Close(); return false; }
        }
        void Close() { if (sock == null) return; try { sock.Close(); } catch (SocketException) { } sock = null; keys = null; line = null; lines.Clear(); asked.Clear(); answers.Clear(); Radio(false); Wifi(false, false); }
        void OnDestroy() => Leave();

        // ---- host, find, join, leave ----
        public string Host()
        {
            Leave(); if (!Open(Port)) return "This phone is already hosting a game. Close the other copy and try again."; role = Role.Host; live = false; outGuid.Clear(); outIp.Clear(); game = BitConverter.ToUInt32(Keys.Random(4), 0); players.Clear(); players.Add(new Player { guid = guid, name = myName, type = myType, trail = myTrail, team = 0 }); changed?.Invoke(); return "";
        }
        public void Search() { Leave(); searching = Open(0); games.Clear(); ask = 0; sweep.Clear(); }
        public bool Searching => searching;
        public string Join(string ip)
        {
            if (!IPAddress.TryParse(ip.Trim(), out var ad) || ad.AddressFamily != AddressFamily.InterNetwork) return "That does not look like an address. It should look like 192.168.43.1"; if (!Near(ad)) return "That address is not on this Wi-Fi or hotspot. Join the host's hotspot first."; doors.Clear(); doors.Add(new IPEndPoint(ad, Port)); var g = games.Find(x => x.ip == ad.ToString()); if (g != null) foreach (var k in g.at) if (k.Key != g.ip && doors.Count < 4) doors.Add(new IPEndPoint(IPAddress.Parse(k.Key), Port)); door = 0; Leave(); if (!Open(0)) return "The network is not available.";
            host = new IPEndPoint(ad, Port); role = Role.Guest; joining = true; joinAt = heard = Now; live = false; info = null; players.Clear(); return "";
        }
        readonly List<IPEndPoint> doors = new(); int door;      // a host on a hotspot and a Wi-Fi at once has two addresses: knock on each in turn, the first answer wins
        public void Leave(string why = "")
        {
            if (role != Role.None && sock != null) for (int i = 0; i < 3; i++) { o.Start(8); o.I(guid); o.T(why); if (role == Role.Guest) Send(line, host, true); else foreach (var p in players) if (p.ep != null) Send(p.line, p.ep, true); }
            searching = false; role = Role.None; live = joining = false; info = null; players.Clear(); late.Clear(); log.Clear(); nextEvent = 1; snaps.Clear(); pending.Clear(); lastEvent = 0; trouble = ""; Close();
        }
        void End(string why) { Leave(); ended?.Invoke(why); }

        float cutA = 1e9f, cutB; bool Cut => Now > cutA && Now < cutB;      // for testing: nothing gets through between these two moments
        /// Seals what is in `o` for one friend and sends it. Only the two hellos below ever travel open, and they hold no name.
        void Send(Session s, IPEndPoint to, bool now = false) { if (s == null || o.bad) return; Post(wire, s.Seal(o.d, o.n, wire, 0), to, now); }
        void Post(byte[] d, int n, IPEndPoint to, bool now = false)
        {
            if (sock == null || to == null || Cut) return; if (!now && loss > 0 && rng.NextDouble() < loss) return;
            if (!now && lag > 0) { var c = new byte[n]; Buffer.BlockCopy(d, 0, c, 0, n); late.Add((Now + lag * (.6f + .8f * (float)rng.NextDouble()), c, to)); return; }
            try { sock.SendTo(d, 0, n, SocketFlags.None, to); } catch (SocketException) { }              // a full buffer or a phone changing network: the next packet says it all again
        }
        void Hello(IPEndPoint to) { o.Start(1); o.B(Proto); foreach (var b in keys.pub) o.B(b); try { sock.SendTo(o.d, 0, o.n, SocketFlags.None, to); } catch (SocketException) { } }

        void Update()
        {
            if (sock == null) return; for (int i = 0; i < late.Count; i++) if (late[i].at <= Now) { try { sock.SendTo(late[i].d, late[i].to); } catch (SocketException) { } late.RemoveAt(i--); }
            for (int k = 0; k < 400 && sock != null; k++)
            {
                try { if (sock.Available <= 0) break; inN = sock.ReceiveFrom(inbox, ref from); } catch (SocketException) { continue; }
                var ep = (IPEndPoint)from; if (Cut || inN < 2 || !Near(ep.Address)) continue; if (inbox[0] == Session.Mark) Sealed(ep); else { r.end = Mathf.Min(inN, r.d.Length); Buffer.BlockCopy(inbox, 0, r.d, 0, r.end); r.n = 0; r.bad = false; Greet(ep); }
            }
            if (sock == null) return; if (searching) Find(); if (role == Role.None) return;
            if (role == Role.Guest)
            {
                if (joining && Now - joinAt > 12) { End("No answer from that game. Both phones must be on the same Wi-Fi or hotspot."); return; } if (!joining && Now - heard > 30) { End("Lost the connection to the host."); return; }
                if (line == null) { if (Now >= tick) { tick = Now + .15f; Hello(doors[door++ % doors.Count]); } return; }
                if (Now >= tick) { tick = Now + (live ? .6f : .25f); o.Start(3); o.B(Proto); o.I(guid); o.T(myName); o.B(myType | myTrail << 3); o.B(myTeam); Send(line, host); if (!joining && Now - heard > 2.5f) Seek(); }
                if (!joining && Now - heard > 4 && Now > plugAt) { plugAt = Now + 5; try { sock?.Close(); } catch (SocketException) { } sock = null; if (!Plug(0)) End("The network is not available."); }      // the Wi-Fi went away and came back: same line, new plug
                return;
            }
            for (int i = players.Count - 1; i > 0; i--) if (Now - players[i].heard > 7) Drop(players[i]);
            if (Now >= tick) { tick = Now + .3f; players[0].name = myName; players[0].type = myType; players[0].trail = myTrail; if (!live) Team(players[0], myTeam); foreach (var p in players) if (p.ep != null) { Lobby(p); Send(p.line, p.ep); } }
        }

        /// The host is quiet: its phone may have a new address after the hotspot blinked. Only the real host can open this, so asking everybody is safe.
        void Seek() { int n = line.Seal(o.d, o.n, wire, 0); foreach (var ip in Mine()) { var net = ip[..(ip.LastIndexOf('.') + 1)]; for (int i = 0; i < 32; i++) { seek = seek % 254 + 1; try { sock.SendTo(wire, 0, n, SocketFlags.None, new IPEndPoint(IPAddress.Parse(net + seek), Port)); } catch (SocketException) { } } } }
        int seek; float plugAt;

        void Lobby(Player to) { o.Start(4); o.B(players.IndexOf(to)); o.B(live ? 1 : 0); o.B(size); o.B(map + 1); o.B(sky); o.B(level); o.B(bots ? 1 : 0); o.B(players.Count); foreach (var p in players) { o.T(p.name); o.B(p.type); o.B(p.team); } }
        int On(int team) { int n = 0; foreach (var p in players) if (p.team == team) n++; return n; }
        void Team(Player p, int want) { if (want != p.team && want is 0 or 1 && On(want) < size) { p.team = want; changed?.Invoke(); } }
        public bool Resize(int s) { if (players.Count > s * 2) return false; size = s; foreach (var p in players) if (On(p.team) > size) p.team = 1 - p.team; myTeam = players[0].team; changed?.Invoke(); return true; }
        void Drop(Player p)
        {
            players.Remove(p); if (live && p.body > 0) { var e = info.all[p.body]; e.bot = true; info.roster++; seat?.Invoke(p.body); } changed?.Invoke();
        }

        /// The host sends somebody away. That phone, and whoever uses its address, cannot come back to this game.
        public void Remove(Player p)
        {
            if (role != Role.Host || p == players[0] || !players.Contains(p)) return; for (int i = 0; i < 3; i++) { o.Start(9); o.T("The host removed you from this game."); Send(p.line, p.ep, true); } outGuid.Add(p.guid); if (p.ep != null) outIp.Add(p.ep.Address.ToString()); if (p.line != null) lines.Remove(p.line.id); Drop(p);
        }

        // ---- reading: the open hellos ----
        void Greet(IPEndPoint ep)
        {
            int kind = r.B(); if (r.bad) return; ep = new IPEndPoint(ep.Address, ep.Port);
            if (role == Role.Host)
            {
                if (kind is not (1 or 3) || !Allowed(ep.Address)) return; int ver = r.B(); if (r.bad) return;
                if (ver != Proto) { if (kind == 1) { o.Start(2); o.B(Proto); o.I(game); o.T("Another version"); for (int i = 0; i < 5; i++) o.B(1); } else { o.Start(9); o.T("Your versions are different. Install the same app"); } Post(o.d, o.n, ep, true); return; }
                if (kind != 1) return; var pub = new byte[32]; for (int i = 0; i < 32; i++) pub[i] = (byte)r.B(); if (r.bad) return; var key = Convert.ToBase64String(pub); Session s = null; if (asked.TryGetValue(key, out var known)) lines.TryGetValue(known, out s);
                if (s == null) { if (!Fresh()) return; Tidy(); ulong id; do id = Session.Get(Keys.Random(8), 0); while (lines.ContainsKey(id)); s = keys.Open(pub, id, true); if (s == null) return; lines[id] = s; asked[key] = id; s.from = key; }
                s.used = Now; o.Start(2); o.I(game); o.T(myName); o.B(players.Count); o.B(size * 2); o.B(map + 1); o.B(size); o.B(live ? 1 : 0); wire[0] = 2; wire[1] = Proto; Buffer.BlockCopy(keys.pub, 0, wire, 2, 32); Post(wire, 34 + s.Seal(o.d, o.n, wire, 34), ep, true); return;
            }
            if (kind != 2 || !(searching || role == Role.Guest && line == null && doors.Exists(d => d.Address.Equals(ep.Address)))) return; int v = r.B(); if (r.bad) return; var ip = ep.Address.ToString();
            if (v != Proto) { if (role == Role.Guest) { End("Your versions are different. Install the same app on both phones."); return; } if (games.Count < 20 && !games.Exists(x => x.ip == ip)) { games.Add(new Found { ip = ip, guid = 0, proto = v, name = "Another version", max = 1, map = -1, seen = Now }); changed?.Invoke(); } else { var g = games.Find(x => x.ip == ip); if (g != null) g.seen = Now; } return; }
            if (inN < 34 + Session.Extra) return; ulong at = Session.Get(inbox, 35); if (!lines.TryGetValue(at, out var l)) { if (!Fresh()) return; Tidy(); var pub = new byte[32]; Buffer.BlockCopy(inbox, 2, pub, 0, 32); l = keys.Open(pub, at, false); if (l == null) return; }
            int len = l.Open(inbox, 34, inN - 34, r.d); if (len < 0) return; lines[at] = l; l.used = Now; r.end = len; r.n = 0; r.bad = false; if (r.B() != 2) return;
            if (role == Role.Guest) { line = l; host = ep; heard = Now; tick = 0; return; }
            var f = new Found { ip = ip, guid = r.I(), proto = v, name = Clean(r.T()), n = r.B(), max = r.B(), map = r.B() - 1, size = r.B(), live = r.B() == 1, seen = Now }; if (r.bad || f.max > 10 || f.n > 10 || f.map >= Cast.Maps.Length) return;
            int k = games.FindIndex(x => x.guid == f.guid && x.proto == Proto); if (k < 0) { if (games.Count >= 20) return; f.at[ip] = Now; games.Add(f); changed?.Invoke(); } else { bool news = games[k].n != f.n || games[k].live != f.live || games[k].map != f.map || games[k].size != f.size; var old = games[k]; foreach (var a in old.at) if (Now - a.Value < 3) f.at[a.Key] = a.Value; if (f.at.Count < 4) f.at[ip] = Now; if (f.at.ContainsKey(old.ip) && !old.ip.StartsWith("127.") || ip.StartsWith("127.")) f.ip = old.ip; games[k] = f; if (news) changed?.Invoke(); }
        }
        /// A few answers a second to one address, a few new lines a second in all: nobody can keep this phone busy.
        bool Allowed(IPAddress a) { var k = a.ToString(); if (outIp.Contains(k) && !k.StartsWith("127.")) return false; if (answers.Count > 256) answers.Clear(); answers.TryGetValue(k, out var w); if (Now - w.at > 1) w = (Now, 0); w.n++; answers[k] = w; return w.n <= (k.StartsWith("127.") ? 80 : 12); }
        bool Fresh() { if (Now - made > 1) { made = Now; madeN = 0; } return ++madeN <= 20; }
        void Tidy() { if (lines.Count < 60) return; Session old = null; foreach (var s in lines.Values) if (s != line && !players.Exists(p => p.line == s) && (old == null || s.used < old.used)) old = s; if (old != null) { lines.Remove(old.id); asked.Remove(old.from); } }

        /// Sealed packets: the line says who it is, wherever it comes from. Anything that does not open is dropped without a word.
        void Sealed(IPEndPoint ep)
        {
            if (role == Role.None || inN < Session.Extra) return; ulong id = Session.Get(inbox, 1); var s = role == Role.Guest ? line : lines.TryGetValue(id, out var x) ? x : null; if (s == null || s.id != id) return; int n = s.Open(inbox, 0, inN, r.d); if (n < 1) return;
            r.end = n; r.n = 0; r.bad = false; s.used = Now; ep = new IPEndPoint(ep.Address, ep.Port); if (role == Role.Guest) host = ep; Read(ep, s);
        }
        void Read(IPEndPoint ep, Session s)
        {
            int kind = r.B(); if (r.bad) return;
            if (role == Role.Host)
            {
                if (kind == 3)
                {
                    int ver = r.B(); uint g = r.I(); var name = Clean(r.T()); int type = r.B(), team = r.B(), trail = type >> 3 & 7; type &= 7; if (r.bad || ver != Proto || g == guid || outGuid.Contains(g)) return; var p = Who(s);
                    if (p == null)
                    {
                        if (players.Count >= size * 2) { o.Start(9); o.T("That game is full."); Send(s, ep, true); return; } if (players.Exists(x => x.guid == g)) return;       // that place is still taken; it is free once its old line has been silent for a while
                        p = new Player { line = s, guid = g, team = On(0) <= On(1) ? 0 : 1, heard = Now }; p.want = -1; players.Add(p); if (live) TakeSeat(p, name); 
                    }
                    p.ep = ep; p.heard = Now; bool news = p.name != name || p.type != type; p.name = name; p.trail = trail; if (type < Cast.All.Length) p.type = type;
                    if (team != p.want) { if (p.want >= 0 && !live) Team(p, team); p.want = team; } if (news) changed?.Invoke(); return;
                }
                if (kind == 7) { ReadInput(ep, s); return; }
                if (kind == 8) { var p = Who(s); if (p != null) Drop(p); }
                return;
            }
            if (role != Role.Guest) return;
            if (kind == 9) { End(Clean(r.T(), 90)); return; }
            if (kind == 8) { End("The host closed the game."); return; }
            heard = Now;
            if (kind == 4)
            {
                int at = r.B(); bool on = r.B() == 1; int sz = r.B(), mp = r.B() - 1, sk = r.B(), lv = r.B(); bool bt = r.B() == 1; int n = r.B(); if (r.bad || sz is < 1 or > 5 || mp >= Cast.Maps.Length || sk > 2 || lv > 2 || n < 1 || n > sz * 2 || at >= n) return; var got = new List<Player>(); for (int i = 0; i < n; i++) got.Add(new Player { guid = i == at ? guid : 0, name = Clean(r.T()), type = Mathf.Min(r.B(), 5), team = r.B() & 1 }); if (r.bad) return;
                size = sz; map = mp; sky = sk; level = lv; bots = bt; var me = got[at]; if (joining) { joining = false; myTeam = me.team; } players.Clear(); players.AddRange(got); if (live && !on) { live = false; info = null; toLobby?.Invoke(); } changed?.Invoke(); return;
            }
            if (kind == 5) { ReadStart(); return; }
            if (kind == 6 && live) ReadSnap();
        }
        Player Who(Session s) { for (int i = 1; i < players.Count; i++) if (players[i].line == s) return players[i]; return null; }      // never the host itself
        public static string Clean(string s, int max = 12) { var b = new StringBuilder(); foreach (char c in s) if (b.Length < max && !char.IsControl(c) && c != '<' && c != '>') b.Append(c); s = b.ToString().Trim(); return s == "" || max <= 12 && Names.Rude(s) ? "Player" : s; }

        // ---- match start: repeated until the guest plays in it ----
        public void Begin(Info i) { info = i; i.match = (matchNo = (matchNo + 1) & 127); live = true; log.Clear(); foreach (var p in players) { p.body = i.all.FindIndex(e => e.guid == p.guid); p.match = p.roster = -1; p.got = nextEvent - 1; p.seq = 0; } changed?.Invoke(); }
        int matchNo = Environment.TickCount & 63;
        public void Finish() { live = false; info = null; foreach (var p in players) p.body = -1; tick = 0; changed?.Invoke(); }
        void TakeSeat(Player p, string name)
        {
            int at = info.all.FindIndex(e => e.guid == p.guid); if (at < 0) { int best = -1; for (int i = 1; i < info.all.Count; i++) if (info.all[i].bot && (info.all[i].guid == 0 || !players.Exists(q => q.guid == info.all[i].guid)) && (best < 0 || On(info.all[i].team) < On(info.all[best].team))) best = i; at = best; } if (at < 0) return;       // no free place: they play from the next match on
            var e = info.all[at]; e.bot = false; e.guid = p.guid; e.name = name; e.trail = p.trail; p.body = at; p.team = e.team; p.got = nextEvent - 1; info.roster++; seat?.Invoke(at);
        }
        void WriteStart(Player p) { o.Start(5); o.B(info.match); o.S(info.roster); o.B(info.map); o.B(info.size); o.B(info.level); o.B(info.night ? 1 : 0); o.F(info.duration); o.S(info.limit); o.B(p.body); o.I(p.got); o.B(info.all.Count); foreach (var e in info.all) { o.T(e.name); o.B(e.type | e.trail << 3); o.B(e.team | (e.bot ? 2 : 0)); } }
        void ReadStart()
        {
            var i = new Info { match = r.B(), roster = r.S(), map = r.B(), size = r.B(), level = r.B(), night = r.B() == 1, duration = r.F(), limit = r.S(), you = r.B() }; uint ev = r.I(); int n = r.B(); if (r.bad || i.size is < 1 or > 5 || i.level > 2 || n < 1 || n > i.size * 2 || !(i.duration is >= 10 and <= 3600) || i.limit < 1) return; for (int k = 0; k < n; k++) { var e = new Entry { name = Clean(r.T()), type = r.B() }; e.trail = e.type >> 3 & 7; e.type = Mathf.Min(e.type & 7, 5); int f = r.B(); e.team = f & 1; e.bot = (f & 2) != 0; i.all.Add(e); }
            if (r.bad || i.you >= n || i.map >= Cast.Maps.Length) return; bool fresh = !live || info == null || info.match != i.match || info.you != i.you; if (!fresh && info.roster == i.roster) return; info = i; if (fresh) { live = true; joining = false; snaps.Clear(); pending.Clear(); lastEvent = ev; seqNo = 0; clockSet = false; newest = -1; myTeam = i.all[i.you].team; begin?.Invoke(i); } else seat?.Invoke(-1);
        }

        // ---- host: 30 pictures of the match a second, with every event the guest has not confirmed ----
        public void Log(SimEvent e) { if (e.kind != Ev.Splash) log.Add((nextEvent++, e)); }
        public void HostSend(Sim s)
        {
            if (++sendTurn % (players.Count > 5 ? 2 : 1) != 0) return; uint least = nextEvent; foreach (var p in players) if (p.ep != null && p.body >= 0) least = Math.Min(least, p.got); log.RemoveAll(x => x.id <= least || log.Count > 400 && x.id < nextEvent - 300);
            foreach (var p in players)
            {
                if (p.ep == null || p.body < 0) continue; if (p.match != info.match || p.roster != info.roster) { if (Now > p.startAt) { p.startAt = Now + .1f; WriteStart(p); Send(p.line, p.ep); } if (p.match != info.match) continue; }
                o.Start(6); o.B(info.match); o.F(s.time); o.I(s.bodies[p.body].seq); o.S(s.score[0]); o.S(s.score[1]); o.B(s.over ? 1 : 0); int pk = 0; for (int i = 0; i < s.map.pickups.Length; i++) if (s.map.pickups[i].gone) pk |= 1 << i; o.B(pk); o.B(s.bodies.Count);
                foreach (var b in s.bodies)
                {
                    int f = (b.alive ? 1 : 0) | (b.grounded ? 2 : 0) | (b.charging ? 4 : 0) | (s.time < b.safeUntil ? 8 : 0) | (s.time < b.regenUntil ? 16 : 0) | (s.time < b.overUntil ? 32 : 0) | (s.Hidden(b) ? 64 : 0) | (b.slideTime > 0 ? 128 : 0);
                    o.B(f); o.B((b.crouch ? 1 : 0) | (b.down > 0 ? 2 : 0) | (b.dashTime > 0 ? 4 : 0) | (b.root > 0 ? 8 : 0) | (b.fast > 0 ? 16 : 0) | (b.rush > 0 ? 32 : 0)); o.P(b.pos); o.P(b.vel); o.S(Mathf.RoundToInt(Mathf.Repeat(b.yaw, 360) * 91)); var d = b.cmd.aimAt - b.pos - Vector3.up * 1.5f; o.B(Mathf.RoundToInt(Mathf.Atan2(d.y, new Vector2(d.x, d.z).magnitude) * 80) + 128); o.B(Mathf.CeilToInt(b.hp)); o.B(Mathf.CeilToInt(b.shield)); o.B((int)(b.charge * 255)); o.B(b.ammo | b.free << 4); o.B(b.kills); o.B(b.deaths); o.B(b.assists); o.S(b.points);
                }
                var m = s.bodies[p.body]; o.V(m.pos); o.V(m.vel); foreach (float v in new[] { m.charge, m.fullFor, m.ammoTimer, m.slideTime, m.slideCd, m.dashTime, m.dashCd, m.specialCd, m.slow, m.special2Cd, m.down, m.root, m.fast, m.rush, m.daze }) o.F(v); o.B((m.crouch ? 1 : 0) | (m.grounded ? 2 : 0));
                int first = log.FindIndex(x => x.id > p.got), many = first < 0 ? 0 : Mathf.Min(log.Count - first, 24); o.B(many); if (many > 0) o.I(log[first].id); for (int i = 0; i < many; i++) { var e = log[first + i].e; o.B((int)e.kind | (e.head ? 64 : 0) | (e.extra ? 128 : 0)); o.B(e.a); o.S(e.b); o.S(e.ball); o.P(e.pos); o.P(e.dir); o.Fix(e.power, 80); }
                Send(p.line, p.ep);
            }
        }
        void ReadInput(IPEndPoint ep, Session line)
        {
            int match = r.B(), roster = r.S(); uint got = r.I(), last = r.I(); int n = r.B(); var p = Who(line); if (p == null || r.bad || !live || info == null || n > 14) return; p.heard = Now; p.ep = ep; p.match = match; p.roster = roster; if (match != info.match || p.body < 0) return; if (got > p.got && got < nextEvent) p.got = got;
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
            pending.Add((++seqNo, c)); if (pending.Count > 90) pending.RemoveAt(0); if (seqNo % (players.Count > 5 ? 2 : 1) != 0) return; if (pingAt == 0) { pingAt = Time.realtimeSinceStartupAsDouble; pingSeq = seqNo; }
            int n = Mathf.Min(pending.Count, 10); o.Start(7); o.B(info.match); o.S(info.roster); o.I(lastEvent); o.I(seqNo); o.B(n);
            for (int i = pending.Count - n; i < pending.Count; i++) { var q = pending[i].c; o.B(Mathf.RoundToInt(q.move.x * 127)); o.B(Mathf.RoundToInt(q.move.y * 127)); o.S(Mathf.RoundToInt(q.yaw * 91)); o.P(q.aimAt); o.B((q.fire ? 1 : 0) | (q.jump ? 2 : 0) | (q.slide ? 4 : 0) | (q.dash ? 8 : 0) | (q.special ? 16 : 0) | (q.special2 ? 32 : 0)); }
            Send(line, host);
        }
        void ReadSnap()
        {
            if (sim == null || r.B() != info.match) return; float t = r.F(); uint ack = r.I(); int a = r.S(), b_ = r.S(); bool over = r.B() == 1; int pk = r.B(), n = r.B(); if (r.bad || n != sim.bodies.Count || t < 0 || t > sim.duration + 60) return; bool fresh = t > newest;
            var sn = new Snap { t = t, pos = new Vector3[n], vel = new Vector3[n], yaw = new float[n] }; var me = sim.bodies[info.you];
            for (int i = 0; i < n; i++)
            {
                int f = r.B(), g = r.B(); sn.pos[i] = Inside(r.P()); sn.vel[i] = Vector3.ClampMagnitude(r.P(), 40); sn.yaw[i] = (ushort)r.S() / 91f; float pitch = (r.B() - 128) / 80f; int hp = r.B(), sh = r.B(); float ch = r.B() / 255f; int am = r.B(), k = r.B(), de = r.B(), ass = r.B(), pts = r.S(); if (r.bad) return; if (!fresh) continue;
                var b = sim.bodies[i]; b.alive = (f & 1) != 0; b.hp = hp; b.shield = sh; b.kills = k; b.deaths = de; b.assists = ass; b.points = pts; b.ammo = am & 15; b.free = am >> 4; b.safeUntil = (f & 8) != 0 ? t + 1 : 0; b.regenUntil = (f & 16) != 0 ? t + .5f : 0; b.overUntil = (f & 32) != 0 ? t + .5f : 0; b.seenUntil = (f & 64) != 0 ? 0 : t + 1;
                if (b != me) { b.grounded = (f & 2) != 0; b.charging = (f & 4) != 0; b.charge = ch; b.slideTime = (f & 128) != 0 ? .2f : 0; b.crouch = (g & 1) != 0; b.down = (g & 2) != 0 ? Mathf.Max(.2f, b.downEnd - t) : 0; b.dashTime = (g & 4) != 0 ? .2f : 0; b.root = (g & 8) != 0 ? .2f : 0; b.fast = (g & 16) != 0 ? .2f : 0; b.rush = (g & 32) != 0 ? .2f : 0; b.cmd.aimAt = sn.pos[i] + Vector3.up * 1.5f + Quaternion.Euler(-pitch * Mathf.Rad2Deg, sn.yaw[i], 0) * Vector3.forward * 12; }
            }
            var mp = Inside(r.V()); var mv = Vector3.ClampMagnitude(r.V(), 40); Span<float> q = stackalloc float[15]; for (int i = 0; i < 15; i++) q[i] = Mathf.Clamp(r.F(), 0, 60); int mf = r.B(); if (r.bad) return;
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
        static Vector3 Inside(Vector3 p) => new(Mathf.Clamp(p.x, -Sim.Half, Sim.Half), Mathf.Clamp(p.y, -10, 40), Mathf.Clamp(p.z, -Sim.Half, Sim.Half));
        const float Sim60 = 1 / 60f;
        void Happen(SimEvent e, Body me)
        {
            if (e.a == me.id && e.kind is Ev.Jump or Ev.Land or Ev.Slide or Ev.Dash && e.a == me.id) return;       // already shown the moment you pressed it
            if (e.kind > Ev.Gone || e.kind is (Ev.Hit or Ev.Kill) && (e.b < 0 || e.b >= sim.bodies.Count) || e.kind == Ev.Special && (e.b < 0 || e.b > 11) || e.kind == Ev.Pickup && (e.b < 0 || e.b > 30)) return; if (sim.balls.Count > 250 && e.kind is (Ev.Throw or Ev.Drop) || sim.walls.Count > sim.map.walls.Length + 24 || sim.things.Count > 40 || sim.events.Count > 500) return; e.power = Mathf.Clamp(e.power, -400, 400);
            switch (e.kind)
            {
                case Ev.Throw: sim.balls.Add(new Ball { id = e.b, owner = e.a, team = sim.bodies[e.a].team, pos = e.pos, prev = e.pos, vel = e.dir, big = e.power > .95f, perfect = e.extra }); break;
                case Ev.Hit: sim.balls.RemoveAll(x => x.id == e.ball); break;
                case Ev.Special: e.power = Mathf.Clamp(e.power, 0, 30); if (e.b == 1) sim.AddWall(new Box { x = e.pos.x, z = e.pos.z, w = Mathf.Clamp(e.dir.x, .5f, 5), h = Mathf.Clamp(e.dir.y, .5f, 8), d = Mathf.Clamp(e.dir.z, .5f, 5), until = sim.time + e.power }); else sim.Place(e); break;
                case Ev.Down: sim.bodies[e.a].downEnd = sim.time + Sim.DownTime; break;
                case Ev.Drop: sim.balls.Add(new Ball { id = e.b, owner = e.a, team = sim.bodies[e.a].team, pos = e.pos, prev = e.pos, vel = e.dir, big = true, rain = true }); break;
                case Ev.Gone: sim.things.RemoveAll(x => x.id == e.ball); break;
                case Ev.Spawn: sim.bodies[e.a].pos = Inside(e.pos); sim.bodies[e.a].yaw = e.power; if (e.a == me.id) { pending.Clear(); smooth = default; } break;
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
            if (Now >= ask) { ask = Now + 1; Knock("255.255.255.255"); Knock("127.0.0.1"); foreach (var ip in Mine()) { var net = ip[..(ip.LastIndexOf('.') + 1)]; Knock(net + "255"); if (sweep.Count < 600) for (int i = 1; i < 255; i++) sweep.Enqueue(net + i); } if (games.RemoveAll(g => Now - g.seen > 6) > 0) changed?.Invoke(); }
            for (int i = 0; i < 8 && sweep.Count > 0; i++) Knock(sweep.Dequeue());
        }
        void Knock(string ip) => Hello(new IPEndPoint(IPAddress.Parse(ip), Port));
        /// This phone's own local networks, read from its connections: address and how many bits belong to the network. Mobile data is left out.
        static readonly List<(string ip, uint net, uint mask, string on)> near = new(); static float nearAt = -99;
        static uint Num(IPAddress a) { var b = a.GetAddressBytes(); return (uint)(b[0] << 24 | b[1] << 16 | b[2] << 8 | b[3]); }
        static void Look()
        {
            nearAt = Now; near.Clear(); void Add(string s, int bits, string on) { if (s == null || !IPAddress.TryParse(s, out var a) || a.AddressFamily != AddressFamily.InterNetwork) return; uint v = Num(a); if (!(v >> 24 == 10 || v >> 20 == 0xAC1 || v >> 16 == 0xC0A8 || v >> 16 == 0xA9FE)) return; if (bits is < 16 or > 30) bits = 24; uint m = ~0u << 32 - bits; if (!near.Exists(x => x.ip == s)) near.Add((s, v & m, m, on)); }
#if UNITY_ANDROID && !UNITY_EDITOR
            try
            {
                using var c = new AndroidJavaClass("java.net.NetworkInterface"); using var all = c.CallStatic<AndroidJavaObject>("getNetworkInterfaces");
                while (all != null && all.Call<bool>("hasMoreElements"))
                {
                    using var ni = all.Call<AndroidJavaObject>("nextElement"); var nm = ni.Call<string>("getName"); if (nm.StartsWith("rmnet") || nm.StartsWith("ccmni") || nm.StartsWith("tun") || nm.StartsWith("ppp") || nm.StartsWith("lo") || nm.StartsWith("dummy")) continue; using var ads = ni.Call<AndroidJavaObject>("getInterfaceAddresses"); int n = ads.Call<int>("size");
                    for (int i = 0; i < n; i++) { using var ia = ads.Call<AndroidJavaObject>("get", i); using var ad = ia.Call<AndroidJavaObject>("getAddress"); if (ad != null) Add(ad.Call<string>("getHostAddress"), ia.Call<short>("getNetworkPrefixLength"), nm); }
                }
            }
            catch (AndroidJavaException) { }
#else
            foreach (var ni in System.Net.NetworkInformation.NetworkInterface.GetAllNetworkInterfaces()) if (ni.OperationalStatus == System.Net.NetworkInformation.OperationalStatus.Up) foreach (var u in ni.GetIPProperties().UnicastAddresses) if (u.Address.AddressFamily == AddressFamily.InterNetwork) { int bits = 0; for (uint m = Num(u.IPv4Mask); m != 0; m <<= 1) bits++; Add(u.Address.ToString(), bits, ni.Name); }
#endif
            near.Sort((x, y) => (x.ip.StartsWith("192.168.") ? 0 : 1) - (y.ip.StartsWith("192.168.") ? 0 : 1));
        }
        /// Is this phone on the same Wi-Fi or hotspot? Everything else is ignored.
        static bool Near(IPAddress a) { if (IPAddress.IsLoopback(a)) return true; uint v = Num(a); for (int k = 0; k < 2; k++) { foreach (var q in near) if ((v & q.mask) == q.net) return true; if (k > 0 || Now - nearAt < 2) return false; Look(); } return false; }
        public static List<string> Mine() { if (Now - nearAt > 4) Look(); var l = new List<string>(); foreach (var q in near) l.Add(q.ip); return l; }

        // ---- Android: stop the Wi-Fi chip dozing between packets, the main cause of lag on a hotspot ----
#if UNITY_ANDROID && !UNITY_EDITOR
        readonly List<AndroidJavaObject> locks = new();
        void Radio(bool on)
        {
            try
            {
                if (!on) { foreach (var l in locks) { l.Call("release"); l.Dispose(); } locks.Clear(); return; } if (locks.Count > 0) return;
                using var up = new AndroidJavaClass("com.unity3d.player.UnityPlayer"); using var act = up.GetStatic<AndroidJavaObject>("currentActivity"); using var app = act.Call<AndroidJavaObject>("getApplicationContext"); using var wifi = app.Call<AndroidJavaObject>("getSystemService", "wifi");
                foreach (var l in new[] { wifi.Call<AndroidJavaObject>("createWifiLock", new AndroidJavaClass("android.os.Build$VERSION").GetStatic<int>("SDK_INT") >= 29 ? 4 : 3, "snowfight:play"), wifi.Call<AndroidJavaObject>("createMulticastLock", "snowfight:find") }) { l.Call("setReferenceCounted", false); l.Call("acquire"); locks.Add(l); }
            }
            catch (AndroidJavaException e) { Debug.LogWarning("wifi lock: " + e.Message); }
        }
        /// A hotspot without internet: Android would send our packets out over mobile data, where the host is not. While joining, this app uses the Wi-Fi only.
        bool tied;
        void Wifi(bool on, bool hosting)
        {
            if (!on && !tied) return; try
            {
                using var up = new AndroidJavaClass("com.unity3d.player.UnityPlayer"); using var act = up.GetStatic<AndroidJavaObject>("currentActivity"); using var cm = act.Call<AndroidJavaObject>("getSystemService", "connectivity"); using var k = new AndroidJavaClass("android.net.ConnectivityManager"); var tie = AndroidJNI.GetMethodID(k.GetRawClass(), "bindProcessToNetwork", "(Landroid/net/Network;)Z");
                void Tie(IntPtr n) { AndroidJNI.CallBooleanMethod(cm.GetRawObject(), tie, new[] { new jvalue { l = n } }); if (AndroidJNI.ExceptionOccurred() != IntPtr.Zero) AndroidJNI.ExceptionClear(); }
                if (tied) { Tie(IntPtr.Zero); tied = false; } if (!on) return; Look();
                foreach (var n in cm.Call<AndroidJavaObject[]>("getAllNetworks"))
                {
                    using (n) { if (tied) continue; using var can = cm.Call<AndroidJavaObject>("getNetworkCapabilities", n); if (can == null || !can.Call<bool>("hasTransport", 1) || can.Call<bool>("hasTransport", 4)) continue; using var link = cm.Call<AndroidJavaObject>("getLinkProperties", n); var name = link?.Call<string>("getInterfaceName"); if (hosting && near.Exists(x => x.on != name)) continue; Tie(n.GetRawObject()); tied = true; }        // a host with its own hotspot must keep serving that one
                }
            }
            catch (AndroidJavaException e) { Debug.LogWarning("wifi: " + e.Message); }
        }
#else
        void Wifi(bool on, bool hosting) { }
        void Radio(bool on) { }
#endif
    }
}
