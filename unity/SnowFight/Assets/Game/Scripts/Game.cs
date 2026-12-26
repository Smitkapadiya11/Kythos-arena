using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace SnowFight
{
    public class Game : MonoBehaviour
    {
        const float Tick = 1 / 60f, CamDist = 2.55f, CamSide = .55f, Eye = 1.56f;
        static readonly string[] Names = { "Frosty", "Ace", "Rio", "Kai", "Zara", "Theo", "Luna", "Arjun", "Meera", "Isha", "Kabir", "Tara", "Milo", "Piper", "Vikram", "Remy" };
        static readonly Color[] TeamCol = { new(.25f, .7f, 1), new(1, .3f, .33f) };
        public float matchTime; public bool autopilot;
        GameAssets assets; MapData map; MapAssets mapAssets; GameObject world; int mapAt = -1, size = 0, mapPick = -1, level = 1; Net net; Props props; Vector3[] seen; float auraT, slowmo, punch; bool specialQ, special2Q;  Sim sim; Body me; Hud hud; Fx fx; Camera cam; readonly List<Bot> bots = new(); readonly List<FighterView> views = new(); Bot pilot;
        class Shown { public float from, size; public FighterView by; public Ball ball; public Transform t; public Vector3 off; public float age, trail; public bool gold; public TrailRenderer tail; }
        readonly List<Shown> shown = new(); readonly Stack<Transform> pool = new(); Mesh sphere; Vector3[] was; Vector3 aim;
        string shotDir; int shotN; float shotT = 1, shotEvery = 2; int shotMax = 12; float backAt = -9; int slowFor, target; float[] lampAt; int matches; readonly int skyStart = Environment.TickCount & 1; int mood = -1, type; bool atHome; Home home; float acc, down, yaw, pitch = 4, camDist = CamDist, eye = Eye, shake, kick, bob, breathT, over, friction; bool jumpQ, slideQ, dashQ; Vector3 camPos;
        readonly float[] frames = new float[240]; int frameN; float statT, slow, worstAll, fpsSum; int fpsCount, hz; UniversalRenderPipelineAsset urp; StreamWriter log; Moments moments; Moments.Card card; Studio studio; float Step => studio != null ? Studio.Dt : Time.unscaledDeltaTime;

        bool ready, tested; Opening opening;
        void Start() => StartCoroutine(Begin());
        /// Loading in small steps, so the opening picture stays alive while it happens.
        System.Collections.IEnumerator Begin()
        {
            tested = Array.IndexOf(Switches.All, "-opening") < 0 && Switches.All.Length > 1 && !Application.isMobilePlatform; if (tested) Application.runInBackground = true; opening = new GameObject("opening").AddComponent<Opening>(); yield return null; yield return null;
            var args = Switches.All; autopilot |= Array.IndexOf(args, "-autopilot") >= 0;
            int si = Array.IndexOf(args, "-shots"); if (si >= 0) { shotDir = args[si + 1]; if (args.Length > si + 2 && float.TryParse(args[si + 2], System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out var se)) shotEvery = se; if (args.Length > si + 3 && int.TryParse(args[si + 3], out var sm)) shotMax = sm; Application.runInBackground = true; }
            int ni = Array.IndexOf(args, "-mood"); if (ni >= 0) mood = args[ni + 1] == "night" ? 1 : 0;
            int ti = Array.IndexOf(args, "-time"); if (ti >= 0) matchTime = int.Parse(args[ti + 1]);
            int st = Array.IndexOf(args, "-studio"); if (st >= 0) { studio = new Studio(args[st + 1], args[st + 2]); Application.runInBackground = true; }
            hz = Mathf.Clamp(Mathf.RoundToInt((float)Screen.currentResolution.refreshRateRatio.value), 60, 120); QualitySettings.vSyncCount = 0; Application.targetFrameRate = Application.isMobilePlatform ? hz : autopilot ? -1 : hz; Screen.sleepTimeout = SleepTimeout.NeverSleep;
            Physics.simulationMode = SimulationMode.FixedUpdate; Physics.IgnoreLayerCollision(2, 2, true);   // limbs that start a fall overlapping used to blast each other metres into the air
            urp = GraphicsSettings.currentRenderPipeline as UniversalRenderPipelineAsset;
            if (Application.isMobilePlatform && urp) urp.renderScale = Mathf.Clamp(1000f / Screen.height, .6f, 1);        // about 1000 lines is sharp on a phone and cheap enough
            var rq = Resources.LoadAsync<GameAssets>("GameAssets"); while (!rq.isDone) { opening.At(rq.progress * .55f); yield return null; } assets = (GameAssets)rq.asset; opening.At(.6f); yield return null; Shader.SetGlobalTexture("_LookNoise", assets.noise);
            var tmp = GameObject.CreatePrimitive(PrimitiveType.Sphere); sphere = Hands.Snowball(tmp.GetComponent<MeshFilter>().sharedMesh); Destroy(tmp);
            cam = Camera.main; cam.fieldOfView = 62; cam.nearClipPlane = .06f; cam.farClipPlane = 400;
            fx = new GameObject("fx").AddComponent<Fx>(); fx.Init(assets); opening.At(.7f); yield return null; hud = new GameObject("hud").AddComponent<Hud>(); hud.Init(assets, fx); hud.gameObject.SetActive(false); opening.At(.76f); yield return null; props = new GameObject("props").AddComponent<Props>(); props.Init(assets, fx, sphere); Physics.gravity = Vector3.down * 15; net = new GameObject("net").AddComponent<Net>(); home = new GameObject("home").AddComponent<Home>(); type = Mathf.Clamp(PlayerPrefs.GetInt("hero", PlayerPrefs.GetInt("fighter", 0) == 1 ? 5 : 0), 0, 5); size = PlayerPrefs.GetInt("size", 0); mapPick = PlayerPrefs.GetInt("map", -1); level = PlayerPrefs.GetInt("level", 1); net.myName = PlayerPrefs.GetString("name", "Player" + UnityEngine.Random.Range(100, 999)); PlayerPrefs.SetString("name", net.myName);
            home.play = () => { atHome = false; Match(Plan()); }; home.fighter = k => { type = net.myType = k; PlayerPrefs.SetInt("hero", k); Lobby(); }; home.sky = k => { mood = k; PlayerPrefs.SetInt("sky", k); Mood.Set(k != 0, assets, mapAssets); KeyLight(-.6f, .5f, -1, k != 0 ? 1.0f : .45f); }; home.mode = k => { size = k; PlayerPrefs.SetInt("size", k); }; home.bots = k => { level = k; PlayerPrefs.SetInt("level", k); }; home.place = k => { mapPick = k; PlayerPrefs.SetInt("map", k); }; home.show = k => views[0].Cast(k == 0 ? type : type + 6); home.friends = () => { atHome = false; var i = Plan(); net.Begin(i); Match(i); };
            net.begin = i => { atHome = false; Match(i); }; net.toLobby = () => { atHome = true; Lobby(); home.Friends(); }; net.ended = why => { bool was_ = !atHome; if (was_) { atHome = true; Lobby(); } home.Friends(why); }; net.changed = () => { if (atHome) home.Refresh(); }; net.seat = Seat;
            for (int i = 0; i < 40; i++) pool.Push(MakeBall()); int wh = Array.IndexOf(args, "-who"); if (wh >= 0) type = int.Parse(args[wh + 1]); if (mood < 0) mood = PlayerPrefs.GetInt("sky", 2); atHome = !autopilot && studio == null; int q = Array.IndexOf(args, "-map"); if (q >= 0) mapPick = Array.IndexOf(Cast.Maps, args[q + 1]); q = Array.IndexOf(args, "-size"); if (q >= 0) size = Array.IndexOf(Cast.Size, int.Parse(args[q + 1])); q = Array.IndexOf(args, "-name"); if (q >= 0) net.myName = args[q + 1]; net.myType = type;
            if (Array.IndexOf(args, "-home") >= 0) atHome = true; q = Array.IndexOf(args, "-balance"); if (q >= 0) { Balance.Run(int.Parse(args[q + 1])); Application.Quit(); enabled = false; yield break; } int hs = Array.IndexOf(args, "-host"), jn = Array.IndexOf(args, "-join"); if (hs >= 0 || jn >= 0) { atHome = true; Application.runInBackground = true; Application.targetFrameRate = 60; } int po = Array.IndexOf(args, "-poster"); if (po >= 0) { StartCoroutine(Poster(args[po + 1])); yield break; } home.Init(assets, fx, net); home.gameObject.SetActive(false); opening.At(.86f); yield return null; if (atHome) Lobby(); opening.At(1); if (!tested) while (!opening.Enough) { Shots(); yield return null; } if (hs >= 0) { hostAt = int.Parse(args[hs + 1]); net.size = Cast.Size[size]; net.map = mapPick; net.sky = mood; net.level = level; net.bots = Array.IndexOf(args, "-nobots") < 0; Debug.Log("HOST " + net.Host()); home.Friends(); } if (jn >= 0) { Debug.Log("JOIN " + net.Join(args[jn + 1])); home.Friends(); } if (!atHome) Match(Plan()); ready = true; opening.Leave(); if (assets.store) yield break;
#if !UNITY_ANDROID || UNITY_EDITOR
            try { log = new StreamWriter(Path.Combine(Application.persistentDataPath, "speed.csv")) { AutoFlush = true }; log.WriteLine($"# {SystemInfo.deviceModel}, {SystemInfo.graphicsDeviceName}, {SystemInfo.systemMemorySize} MB, {Screen.width}x{Screen.height}, {hz} Hz\nseconds,average_fps,slowest_1_percent_fps,worst_ms"); } catch (IOException) { }
#endif
        }

        /// The photo behind the opening screen: six people in the middle of a snowball fight on the village square.  -poster <folder>
        System.Collections.IEnumerator Poster(string dir)
        {
            Destroy(opening.gameObject); home.enabled = false; Application.runInBackground = true; Directory.CreateDirectory(dir); Time.captureDeltaTime = Studio.Dt; LoadMap(Cast.HomePlace); Mood.Set(mood != 0, assets, mapAssets); KeyLight(-.55f, .45f, -1, 1.35f); Shader.SetGlobalColor("_FxTint", new Color(1.15f, 1.12f, 1.12f)); sim = new Sim(map, 999, 999, 1); UnityEngine.Random.InitState(7);
            (int who, float x, float z, float yaw, int act)[] cast = { (0, -1.42f, -2.05f, 92, 0), (4, 1.42f, -2.1f, 218, 1), (2, .05f, -1.75f, 184, 2), (5, -.72f, -.35f, 158, 3), (1, .82f, .1f, 200, 4), (3, 2.0f, 1.25f, 215, 5) }; bool icon = Array.IndexOf(Switches.All, "-icon") >= 0; if (icon) { cast = new[] { (2, 0f, -2.4f, 172f, 6) }; FighterView.Raise = .47f; }   // one fighter close up, for the app icon
            foreach (var c in cast) { var b = sim.Add("", c.who, c.act % 2, false); me ??= b; b.pos = new Vector3(c.x, 0, c.z); b.yaw = c.yaw; b.grounded = true; b.ammo = 5; b.vel = c.act is 2 ? Sim.Dir(c.yaw) * 7 : c.act == 3 ? Sim.Dir(c.yaw) * 6 : default; View(b); }
            var balls = new List<Transform>(); (Vector3 at, float s)[] fly = { (new(-.62f, 1.5f, -1.75f), .13f), (new(.42f, 1.28f, -1.6f), .12f), (new(-.35f, 1.55f, 1.4f), .14f), (new(.3f, 1.9f, 2.2f), .15f), (new(-3.0f, 1.9f, 1.1f), .14f), (new(3.1f, 1.7f, -.4f), .15f), (new(-.1f, 2.5f, 4.5f), .15f), (new(2.9f, 2.4f, 4.0f), .15f) }; foreach (var q in fly) { var t = MakeBall(); t.gameObject.SetActive(true); t.localScale = Vector3.one * q.s; t.position = q.at; balls.Add(t); }
            const int N = 78; cam.fieldOfView = 47; for (int f = 0; f < N + 24; f++)
            {
                float t = f * Studio.Dt, end = N * Studio.Dt; for (int i = 0; i < cast.Length; i++)
                {
                    var c = cast[i]; var b = sim.bodies[i]; var v = views[i]; float rel = t - end; v.aimAt = new Vector3(c.x, 1.5f, c.z) + Sim.Dir(c.yaw) * 4; var p = b.pos; if (c.act is 2 or 3) p += b.vel * rel;
                    if (c.act is 0 or 4) { b.charging = c.act == 4 || rel < -.1f; b.charge = Mathf.Clamp01(t * 1.5f); if (c.act == 0 && f == N - 6) v.Released(); }
                    if (c.act == 1 && f == N - 9) { v.Hit(new Vector3(-.2f, .1f, .2f).normalized * -1, 60, false, p + new Vector3(-.10f, 1.2f, -.12f)); fx.Burst(p + new Vector3(-.25f, 1.25f, -.1f), new Vector3(1, .1f, -.1f), 1.2f); }
                    if (c.act == 2) b.slideTime = 1; if (c.act == 5) { if (f == N - 16) { b.down = 1.4f; v.KnockDown(new Vector3(-.5f, 3.4f, -.2f)); fx.Blast(p + Vector3.up, new Vector3(-.4f, .3f, -.2f), 1.1f); } }
                    if (c.act is 2 or 3 && f % 3 == 0) { fx.Cloud(p, 2, .4f, .5f); fx.Burst(p + Vector3.up * .05f, Vector3.up * .5f, .22f); } v.Animate(p, Studio.Dt);
                }
                if (f == N - 4 && !icon) { fx.Burst(new Vector3(.95f, 1.5f, 3f), Vector3.right, 1.1f); fx.Burst(new Vector3(-3.4f, .7f, .2f), new Vector3(-1, .3f, 0), 1.4f); }
                float k = f * .02f; cam.transform.position = new Vector3(.02f, .82f, -4.75f); cam.transform.rotation = Quaternion.Euler(-9.5f, 0, -3); if (icon) { foreach (var b in balls) b.gameObject.SetActive(false); cam.fieldOfView = 21; cam.transform.position = new Vector3(-.06f, 1.31f, -4.15f); cam.transform.rotation = Quaternion.Euler(0, 1, -4); } fx.Follow(cam.transform.position + cam.transform.forward * 3); foreach (var b in balls) b.Rotate(300 * Studio.Dt, 90 * Studio.Dt, 0);
                if (f >= N - 7 && f <= N + 8 && f % 2 == 0) ScreenCapture.CaptureScreenshot(Path.Combine(dir, $"p{f - N + 8:00}.png"), 2); yield return null;
            }
            for (int i = 0; i < 5; i++) yield return null; Application.Quit();
        }

        /// A lantern post between the camera and the player goes away while it is in the way.
        Vector4 thin;
        void Peek(Vector3 from, Vector3 to, float dt)
        {
            Vector2 a = new(from.x, from.z), ab = new Vector2(to.x, to.z) - a, at = default; bool found = false; float len = Mathf.Max(.01f, ab.sqrMagnitude);
            for (int i = 0; i + 6 < lampAt.Length; i += 7) { var p = new Vector2(lampAt[i], lampAt[i + 2]); float k = Mathf.Clamp(Vector2.Dot(p - a, ab) / len, -.1f, .9f); if ((a + ab * k - p).sqrMagnitude < .7f) { at = p; found = true; break; } }
            bool same = found && (at - new Vector2(thin.x, thin.y)).sqrMagnitude < .01f; if (found && !same && thin.z <= 0) { thin.x = at.x; thin.y = at.y; same = true; }
            thin.z = Mathf.MoveTowards(thin.z, same ? 1 : 0, dt * 14); Shader.SetGlobalVector("_Thin", thin);
        }

        static void KeyLight(float x, float y, float z, float power) { Shader.SetGlobalFloat("_Clear", power > 0 ? .7f : 0); var d = new Vector3(x, y, z).normalized; Shader.SetGlobalVector("_Key", new Vector4(d.x, d.y, d.z, power)); }

        Material streak; readonly bool clean = Array.IndexOf(Switches.All, "-clean") >= 0;   // pictures for the store page: no frame rate on them
        Transform MakeBall()
        {
            var g = new GameObject("snowball", typeof(MeshFilter), typeof(MeshRenderer)); g.GetComponent<MeshFilter>().sharedMesh = sphere; g.GetComponent<MeshRenderer>().sharedMaterial = assets.snow; g.SetActive(false); if (!streak) streak = new Material(assets.glowBlend) { mainTexture = Texture2D.whiteTexture };
            var t = g.AddComponent<TrailRenderer>(); t.sharedMaterial = streak; t.time = .17f; t.minVertexDistance = .12f; t.widthCurve = AnimationCurve.Linear(0, 1, 1, 0); t.shadowCastingMode = ShadowCastingMode.Off; t.numCapVertices = 0; t.emitting = false; return g.transform;
        }

        void Lamps()
        {
            var h = map.halos; h = lampAt = h[7..]; int n = h.Length / 7;   // the first glow was the old moon
            var v = new Vector3[n * 4]; var uv = new Vector2[n * 4]; var col = new Color[n * 4]; var tri = new int[n * 6];
            // crossed quads would show edges, so each glow faces the middle of the arena, where it is seen from
            for (int i = 0; i < n; i++)
            {
                var p = new Vector3(h[i * 7], h[i * 7 + 1], h[i * 7 + 2]); var f = new Vector3(p.x, 0, p.z); f = f.sqrMagnitude > .1f ? f.normalized : Vector3.forward; var r = Vector3.Cross(Vector3.up, f) * h[i * 7 + 6] * .75f; var u = Vector3.up * h[i * 7 + 6] * .75f; int k = i * 4;
                v[k] = p - r - u; v[k + 1] = p + r - u; v[k + 2] = p + r + u; v[k + 3] = p - r + u; uv[k] = Vector2.zero; uv[k + 1] = Vector2.right; uv[k + 2] = Vector2.one; uv[k + 3] = Vector2.up;
                for (int q = 0; q < 4; q++) col[k + q] = new Color(h[i * 7 + 3], h[i * 7 + 4], h[i * 7 + 5], .5f); int t = i * 6; tri[t] = k; tri[t + 1] = k + 2; tri[t + 2] = k + 1; tri[t + 3] = k; tri[t + 4] = k + 3; tri[t + 5] = k + 2;
            }
            var m = new Mesh { vertices = v, uv = uv, colors = col, triangles = tri }; var g = new GameObject("lamp glow", typeof(MeshFilter), typeof(MeshRenderer)); g.GetComponent<MeshFilter>().sharedMesh = m; g.GetComponent<MeshRenderer>().sharedMaterial = new Material(assets.glowAdd) { mainTexture = Fx.Dot(1) };
        }

        int hostAt = 99, logged, lastMap = -1;
        void GoHome() { net.Leave(); atHome = true; Lobby(); }
        /// The place itself: scenery, lamp glow and the walls the camera and bodies can feel.
        void LoadMap(int k)
        {
            if (k == mapAt) return; mapAt = k; if (world) Destroy(world); mapAssets = Resources.Load<MapAssets>("map_" + Cast.Place(k)); map = JsonUtility.FromJson<MapData>(mapAssets.rules.text); world = new GameObject("world"); Instantiate(mapAssets.scene, world.transform); var floor = world.AddComponent<BoxCollider>(); floor.center = Vector3.down * .5f; floor.size = new Vector3(100, 1, 100);
            foreach (var w in map.walls) { var c = world.AddComponent<BoxCollider>(); c.center = new Vector3(w.x, w.h * .5f, w.z); c.size = new Vector3(w.w, w.h, w.d); if (Cast.Place(k) == "frostbyte" && w.w == w.d && w.w is > 3.9f and < 4.6f) { var dome = world.AddComponent<SphereCollider>(); dome.center = new Vector3(w.x, -.1f, w.z); dome.radius = w.h + .4f; } }   // igloos are rounder than their walls: keeps the camera outside
            Lamps(); fx.Place(Cast.Place(k)); fx.Clean(); Resources.UnloadUnusedAssets();
        }
        /// A match is fully described by this, on one phone or on ten.
        Net.Info Plan()
        {
            bool host = net.role == Net.Role.Host; int n = host ? net.size : Cast.Size[size], m = host ? net.map : mapPick, sk = host ? net.sky : mood, lv = host ? net.level : level; if (m < 0) { do m = UnityEngine.Random.Range(0, Cast.Maps.Length); while (m == lastMap && matches > 0); }
            var i = new Net.Info { map = m, size = n, level = lv, night = sk == 2 ? (matches + skyStart) % 2 == 1 : sk == 1, duration = matchTime > 0 ? matchTime : Cast.Time(n), limit = Cast.Limit(n) }; var team = new int[2];
            if (host) foreach (var p in net.players) { i.all.Add(new Net.Entry { name = p.name, type = p.type, trail = p.trail, team = p.team, guid = p.guid }); team[p.team]++; } else { i.all.Add(new Net.Entry { name = net.myName, type = type, trail = net.myTrail, team = 0, guid = net.guid }); team[0]++; }
            int nm = UnityEngine.Random.Range(0, Names.Length); if (!host || net.bots) for (int t = 0; t < 2; t++) for (int off = UnityEngine.Random.Range(0, 6); team[t] < n; team[t]++) { int ty = 0; for (int q = 0; q < 6; q++) { ty = (off + q) % 6; if (!i.all.Exists(e => e.team == t && e.type == ty)) break; } i.all.Add(new Net.Entry { name = Names[nm++ % Names.Length], type = ty, team = t, bot = true }); }
            return i;
        }

        void Clear()
        {
            slowmo = 0; foreach (var s in shown) { s.t.gameObject.SetActive(false); pool.Push(s.t); } shown.Clear(); foreach (var v in views) Destroy(v.gameObject); views.Clear(); bots.Clear(); over = 0; card = null; hud.End(null, -1); acc = 0; hud.Board(false, null, null);
        }
        void View(Body b)
        {
            var v = Instantiate(assets.fighters[b.type]).AddComponent<FighterView>(); v.mine = b == me; v.lamps = lampAt; v.Init(b, assets, TeamCol[b.team == me.team ? 0 : 1], sphere); views.Add(v);
            v.onStep = p => { fx.At("step_snow", 5, p, v.mine ? .35f : .5f); if (sim.OnIce(b.pos)) return; float run = new Vector2(b.vel.x, b.vel.z).magnitude; fx.Cloud(p, 1, .14f + run * .02f, .2f + run * .03f); if (p.y < .3f) fx.Print(new Vector3(p.x, .012f, p.z), v.transform.eulerAngles.y); };
        }

        /// Start screen: your fighter in the chosen place, nobody else.
        void Lobby()
        {
            home.Current(type, size, mapPick, mood, level); LoadMap(Cast.HomePlace); Clear(); Mood.Set(mood != 0, assets, mapAssets); KeyLight(-.6f, .5f, -1, mood != 0 ? 1.0f : .45f); sim = new Sim(map, 99999, 99999, 1); me = sim.Add(net.myName, type, 0, false); View(me); views[0].pose = true; views[0].Plain(assets.close?[type]); Sharp(true); props.Build(sim); var at = Vector3.zero;
            me.pos = at; me.yaw = 180; me.vel = default; was = seen = new[] { at }; moments = new Moments(sim, me); sim.events.Clear(); hud.gameObject.SetActive(false); home.gameObject.SetActive(true); net.myTrail = Mathf.Clamp(moments.book.trail, 0, Mathf.Min(7, Cast.Level(moments.book.xp).level - 1)); home.Show(moments.book, moments.Save);
        }

        /// One fighter close to the camera: smooth edges and fine shadows. In a match the same work goes into speed.
        void Sharp(bool on) { if (!urp) return; urp.msaaSampleCount = on ? 4 : 2; urp.shadowDistance = on ? 9 : 24; urp.mainLightShadowmapResolution = on ? 2048 : 1024; if (Application.isMobilePlatform) { if (on) { matchScale = urp.renderScale; urp.renderScale = Mathf.Clamp(1300f / Screen.height, .7f, 1); } else urp.renderScale = matchScale; } }
        float matchScale = 1;

        void Match(Net.Info i)
        {
            Sharp(false);
            LoadMap(i.map); lastMap = i.map; Clear(); Mood.Set(i.night, assets, mapAssets); matches++; bool guest = net.role == Net.Role.Guest; int my = guest ? i.you : 0; sim = new Sim(map, i.duration, i.limit, Environment.TickCount) { guest = guest };
            foreach (var e in i.all) { var b = sim.Add(e.name, e.type, e.team, e.bot); b.trail = e.trail; if (net.role == Net.Role.Host && !e.bot && b.id > 0) b.queue = new Queue<(uint, Cmd)>(); } me = sim.bodies[my]; net.sim = sim; net.bodies = sim.bodies;
            foreach (var b in sim.bodies) { View(b); if (!guest && b != me) bots.Add(new Bot(sim, b, i.level)); } pilot = new Bot(sim, me, 2);
            moments = new Moments(sim, me); hud.Goal(moments.Goal.name, moments.Goal.how); hud.Face(me); props.Build(sim); was = new Vector3[sim.bodies.Count]; seen = new Vector3[was.Length]; for (int k = 0; k < was.Length; k++) was[k] = seen[k] = sim.bodies[k].pos;
            if (studio != null) { me.pos = was[0] = seen[0] = new Vector3(8.5f, 0, -26f); for (int k = 1; k < views.Count; k++) views[k].gameObject.SetActive(false); }
            KeyLight(0, 1, 0, 0); yaw = me.yaw; camPos = me.pos; if (net.role == Net.Role.Host) foreach (var e in sim.events) net.Log(e); sim.events.Clear(); logged = 0; hud.gameObject.SetActive(studio == null); home.gameObject.SetActive(false);
            hud.Say("GO", net.Online ? $"{Cast.MapNames[i.map]}" : moments.book.rival != "" ? $"{moments.book.rival} is looking for you" : map.twist, 2, true); fx.Ui("vo_go");
        }
        /// A friend took a place, or left it and a computer player fills in.
        void Seat(int k)
        {
            var all = net.info.all; for (int i = 0; i < all.Count && i < sim.bodies.Count; i++) { var b = sim.bodies[i]; if (b.name != all[i].name || b.bot != all[i].bot) { if (b != me && !atHome) hud.Feed(all[i].bot ? $"{b.name} left, the computer plays on" : $"{all[i].name} joined"); b.name = all[i].name; b.bot = all[i].bot; } b.trail = all[i].trail; if (net.role == Net.Role.Host && b != me) b.queue = b.bot ? null : b.queue ?? new Queue<(uint, Cmd)>(); }
        }

        void Update()
        {
            if (!ready) return;
            float real = Step, dt = Mathf.Min(real, .1f); Measure(real); if (slowmo > 0) { slowmo -= dt; if (!net.Online) dt *= .3f; }
            if (atHome) { views[0].aimAt = cam.transform.position; views[0].Animate(me.pos, dt); props.Show(sim, cam, dt); Shots(); if (net.role == Net.Role.Host && net.players.Count > hostAt) { hostAt = 99; home.friends(); } return; }
            hud.ReadInput(dt, 1 - friction * .4f); jumpQ |= hud.jump; slideQ |= hud.slide; dashQ |= hud.dash; specialQ |= hud.special; special2Q |= hud.special2; bool guest = net.role == Net.Role.Guest;
            if (!autopilot) { yaw += hud.look.x; pitch = Mathf.Clamp(pitch - hud.look.y, -40, 45); }
            if (Application.isMobilePlatform && Input.GetKeyDown(KeyCode.Escape)) { if (sim.over) hud.home |= card != null; else { if (Time.unscaledTime - backAt < 2.5f) { GoHome(); return; } backAt = Time.unscaledTime; hud.Say("LEAVE?", "Press back again to go to the start screen", 2.4f); } }
            if (sim.over) { if (over == 0) EndMatch(); over += dt; if (guest) hud.Wait(net.Silence > 2 ? "Looking for the host..." : "Waiting for the host to start the next one"); if (card == null && over > 1.6f) { card = moments.End(new System.Random()); hud.End(card, -1); } if (card != null && hud.pick >= 0) { moments.Pick(card.tries[hud.pick]); hud.Chosen(hud.pick); fx.Ui("confirm", 0, .5f); } if (card != null && hud.home) { if (net.role == Net.Role.Host) { net.Finish(); atHome = true; Lobby(); home.Friends(); } else GoHome(); return; } if (card != null && !guest && (hud.again || autopilot && over > 9)) { var i = Plan(); if (net.role == Net.Role.Host) net.Begin(i); Match(i); return; } }

            if (guest) { net.Place(dt); for (int i = 0; i < was.Length; i++) if (i != me.id) was[i] = sim.bodies[i].pos; was[me.id] += net.shift; net.shift = default; if (net.Silence > 1.5f && !sim.over) hud.Say("ONE MOMENT", "Looking for the host...", .5f); }
            acc += dt; int n = 0;
            while (acc >= Tick && n++ < 6)
            {
                acc -= Tick; if (guest) was[me.id] = me.pos; else for (int i = 0; i < was.Length; i++) was[i] = sim.bodies[i].pos;
                if (studio != null) { me.cmd = studio.Command(); yaw = 0; aim = me.cmd.aimAt; }
                else if (autopilot) { pilot.Tick(Tick); yaw = Mathf.LerpAngle(yaw, me.cmd.yaw, .12f); aim = me.cmd.aimAt; }
                else { var f = Sim.Dir(yaw); var r = new Vector3(f.z, 0, -f.x); var g = f * hud.move.y + r * hud.move.x; me.cmd = new Cmd { move = new Vector2(g.x, g.z), yaw = yaw, aimAt = aim, fire = hud.fire, jump = jumpQ, slide = slideQ, dash = dashQ, special = specialQ, special2 = special2Q }; }
                if (guest) { me.cmd = net.Round(me.cmd); if (!me.alive || sim.over) me.cmd = new Cmd { yaw = me.cmd.yaw, aimAt = me.cmd.aimAt }; net.Sent(me.cmd); if (!sim.over) sim.Predict(me, Tick); }
                else { if (studio == null) foreach (var b in bots) if (b.me.bot) b.Tick(Tick); sim.Tick(Tick); if (net.role == Net.Role.Host) { for (; logged < sim.events.Count; logged++) net.Log(sim.events[logged]); net.HostSend(sim); } }
                jumpQ = slideQ = dashQ = specialQ = special2Q = false;
            }
            if (n >= 6) acc = 0;
            float k = acc / Tick;
            for (int i = 0; i < views.Count; i++)
            {
                var b = sim.bodies[i]; var p = (b.pos - was[i]).sqrMagnitude > 9 ? b.pos : Vector3.Lerp(was[i], b.pos, k); if (guest && b == me) p += net.smooth; if (b.queue != null) p = (p - seen[i]).sqrMagnitude > 9 ? p : Vector3.Lerp(seen[i], p, 1 - Mathf.Exp(-24 * dt)); seen[i] = p; views[i].aimAt = b == me ? aim : b.cmd.aimAt; views[i].Animate(p, dt);
            }
            Events(); Auras(dt); props.Show(sim, cam, dt); bool aiming = me.charging && me.alive && !sim.over; props.Arc(aiming, views[me.id].Palm, me.cmd.aimAt, me.charge, Sim.Perfect(me)); hud.Show(sim, me, cam, moments.book.rival, dt); hud.Board(hud.board || sim.over && card == null, sim, me);
            Shots();
        }
        void Shots()
        {
            if (shotDir != null && Time.timeSinceLevelLoad > shotT) { shotT += shotEvery; ScreenCapture.CaptureScreenshot(Path.Combine(shotDir, $"s{shotN:00}.png")); if (++shotN > shotMax) Application.Quit(); }
        }

        void LateUpdate() { if (!ready) return; float dt = Mathf.Min(Step, .1f); if (studio != null) studio.After(views[0], cam); else if (atHome) { HomeCamera(); return; } else MoveCamera(dt); if (!autopilot && studio == null) SolveAim(); DrawBalls(dt); }

        /// Slow drift in front of your fighter, with the arena behind.
        void HomeCamera()
        {
            // every fighter fills the same part of the picture, feet to hair, whatever their height
            float t = Time.unscaledTime, tall = views[0].Tall, wide = Mathf.Min(1, cam.aspect / 1.7f); var at = new Vector3(0, tall * .462f, 0); cam.fieldOfView = 30; float away = tall * 2.32f / Mathf.Lerp(1, wide, .5f); cam.transform.position = Quaternion.Euler(0, 180 + Mathf.Sin(t * .13f) * 4, 0) * new Vector3(0, tall * .56f + Mathf.Sin(t * .21f) * .03f, away); cam.transform.LookAt(at); me.yaw = 166 + home.turn; fx.Follow(cam.transform.position + cam.transform.forward * 3);
        }

        // ---- camera: over the right shoulder, breathing with the run ----
        float lean = 1, shoulder = 1;
        void MoveCamera(float dt)
        {
            var v = views[me.id]; var target = v.BodyAt - Vector3.up * (v.Limp ? .2f : 1) + Vector3.up * (v.Limp ? .9f : (eye = Mathf.Lerp(eye, me.crouch || me.Low ? 1.02f : Eye, 1 - Mathf.Exp(-9 * dt))) * v.transform.localScale.y); if ((target - camPos).sqrMagnitude > 30) camPos = target;
            camPos = new Vector3(target.x, Mathf.Lerp(camPos.y, target.y, 1 - Mathf.Exp(-14 * dt)), target.z); { var root = me.pos + Vector3.up * .9f; var to = camPos - root; if (Physics.SphereCast(root, .2f, to.normalized, out var rh, to.magnitude, 1)) camPos = root + to.normalized * rh.distance; }   // never start looking from inside a wall
            float sp = new Vector2(me.vel.x, me.vel.z).magnitude; bob += sp * dt * 1.35f;
            shake = Mathf.MoveTowards(shake, 0, dt * 1.8f); kick = Mathf.Lerp(kick, 0, 1 - Mathf.Exp(-12 * dt)); float t = Time.unscaledTime * 38, sway = me.grounded && me.alive ? .03f * Mathf.Clamp01(sp / 7) : 0; punch = Mathf.Lerp(punch, 0, 1 - Mathf.Exp(-9 * dt));
            down = Mathf.MoveTowards(down, v.Limp ? 1 : 0, dt * 2.5f); var rot = Quaternion.Euler(pitch + down * 16 - kick * 1.2f + Mathf.Sin(t) * shake * 1.3f, yaw + Mathf.Sin(t * 1.31f) * shake * 1.1f, Mathf.Sin(t * .8f) * shake * 1.5f);
            float want = v.Limp ? 4f : CamDist - (me.charging ? .5f * me.charge : 0) - punch * .3f + .35f * Mathf.InverseLerp(5, 11, sp); var side = rot * Vector3.right;
            // no room behind the right shoulder: look over the left one until there is
            float Room(float k, out Vector3 at) { float s = Physics.SphereCast(camPos, .18f, side * k, out var sh, CamSide, 1) ? sh.distance : CamSide; at = camPos + side * (k * s); return Physics.SphereCast(at, .18f, rot * Vector3.back, out var bh, want, 1) ? bh.distance : want; }
            float right = Room(1, out _); if (lean > 0 ? right < 1.5f && Room(-1, out _) > right + .7f : right > want * .85f) lean = -lean; shoulder = Mathf.MoveTowards(shoulder, lean, dt * 6);
            float sd = Mathf.Abs(shoulder) * CamSide, sg = shoulder < 0 ? -1 : 1, s = Physics.SphereCast(camPos, .18f, side * sg, out var sh, sd, 1) ? sh.distance : sd; var from = camPos + side * (sg * s);
            float free = Physics.SphereCast(from, .18f, rot * Vector3.back, out var h, want, 1) ? h.distance : want; camDist = free < camDist ? free : Mathf.Lerp(camDist, free, 1 - Mathf.Exp(-7 * dt));
            cam.transform.SetPositionAndRotation(from + rot * new Vector3(Mathf.Sin(bob) * sway, Mathf.Abs(Mathf.Cos(bob)) * sway, -camDist), rot);
            if (Mood.Night) { var kd = (cam.transform.position - target + Vector3.up * 1.6f).normalized; Shader.SetGlobalVector("_Key", new Vector4(kd.x, kd.y, kd.z, .30f)); }
            v.Hidden = camDist < .95f;      // squeezed against a wall: look through yourself, not at the back of your head
            Peek(cam.transform.position, target, dt); cam.fieldOfView = Mathf.Lerp(cam.fieldOfView, 62 - (me.charging ? 6 * me.charge : 0) + 9 * Mathf.InverseLerp(5, 12, sp), 1 - Mathf.Exp(-8 * dt)) + kick * .15f + punch * .5f; fx.Follow(cam.transform.position + cam.transform.forward * 5);
            if ((breathT -= dt) < 0) { breathT = sp > 4 ? .8f : 2.2f; foreach (var w in views) if (!w.Limp && (w.transform.position - cam.transform.position).sqrMagnitude < 150) { var hd = w.GetComponent<Animator>().GetBoneTransform(HumanBodyBones.Head); fx.Breath(hd.position + w.transform.forward * .16f + Vector3.up * .05f, w.transform.forward); } }
        }

        /// The snowball goes where the dot points. Close to an enemy it leads them a little, and looking slows down.
        void SolveAim()
        {
            var o = cam.transform.position; var d = cam.transform.forward; float dist = Physics.Raycast(o, d, out var h, 80, 1) ? h.distance : 45; aim = o + d * dist; friction = 0; float best = 1e9f; Body foe = null;
            foreach (var b in sim.bodies)
            {
                if (!b.alive || b.team == me.team || sim.Hidden(b)) continue; var c = b.pos + Vector3.up * 1.15f; float m = (c - o).magnitude, a = Vector3.Angle(d, c - o) * Mathf.Deg2Rad, cone = (Application.isMobilePlatform && Hud.Help ? .06f : .012f) + Mathf.Atan(.42f / m);
                if (m > 45 || a > cone * 1.6f || Physics.Raycast(o, c - o, m * .97f, 1)) continue; friction = Mathf.Max(friction, 1 - a / (cone * 1.6f)); if (a < cone && a < best) { best = a; foe = b; }
            }
            if (foe == null) return; if (Application.isMobilePlatform && Hud.Help) d = Vector3.Slerp(d, (foe.pos + Vector3.up * 1.15f - o).normalized, .35f); var p = o + d * (foe.pos + Vector3.up * 1.15f - o).magnitude; p.y = Mathf.Clamp(p.y, foe.pos.y + .4f, foe.pos.y + 1.8f); float t = (foe.pos - me.pos).magnitude / Sim.BallSpeed(me.charge) + net.Behind; aim = p + new Vector3(foe.vel.x, 0, foe.vel.z) * (t * .7f);
        }

        // ---- snowballs leave the real hand, then join the flight the rules worked out ----
        void DrawBalls(float dt)
        {
            for (int i = shown.Count - 1; i >= 0; i--)
            {
                var s = shown[i]; if (!sim.balls.Contains(s.ball)) { s.t.gameObject.SetActive(false); pool.Push(s.t); shown.RemoveAt(i); continue; }
                s.t.localScale = Vector3.one * Mathf.Lerp(s.from, s.size, s.age * 6); if (s.tail && !s.tail.emitting && s.age > 0) { s.tail.Clear(); s.tail.emitting = true; }
                if (s.by && s.by.Whipping && s.age == 0) { s.t.position = s.by.Palm; s.off = s.t.position - Vector3.Lerp(s.ball.prev, s.ball.pos, acc / Tick); continue; }
                s.age += dt; s.t.position = Vector3.Lerp(s.ball.prev, s.ball.pos, acc / Tick) + s.off * Mathf.Clamp01(1 - s.age / .14f); s.t.Rotate(500 * dt, 200 * dt, 0); if ((s.trail -= dt) < 0) { s.trail = .022f; if (s.gold) fx.Spark(s.t.position, Ui.Gold, 1, .2f, .03f, .1f, 0); else fx.Trail(s.t.position, sim.bodies[s.ball.owner].trail); }
            }
        }

        TrailRenderer Tail(Transform t, Ball b, float power)
        {
            var r = t.GetComponent<TrailRenderer>(); r.Clear(); r.emitting = false; r.widthMultiplier = .1f + .07f * power; var c = b.perfect ? Ui.Gold : Cast.Trails[sim.bodies[b.owner].trail].a; r.startColor = new Color(c.r, c.g, c.b, .4f + .35f * power); r.endColor = new Color(c.r, c.g, c.b, 0); return r;
        }
        void Mark(Vector3 at, Vector3 dir, float size) { if (Physics.Raycast(at - dir * .5f, dir, out var h, 1.2f, 1)) fx.Splat(h.point, h.normal, size); }
        void Events()
        {
            foreach (var e in sim.events)
            {
                var v = views[Mathf.Clamp(e.a, 0, views.Count - 1)]; bool mine = e.a == me.id; var (said, above, big) = moments.On(e); if (said != null) { hud.Say(said, above, big ? 2.4f : 1.5f, big); if (big) { fx.Ui("confirm", 0, .9f); hud.Goal(moments.Goal.name, moments.Goal.how); } }
                switch (e.kind)
                {
                    case Ev.Throw:
                        bool again = mine && net.role == Net.Role.Guest && e.b >= 0 && !e.head; if (!again) v.Released(); var b = e.b < 0 ? null : sim.balls.Find(x => x.id == e.b); if (b != null) { var t = pool.Count > 0 ? pool.Pop() : MakeBall(); t.localScale = Vector3.one * v.BallSize; t.position = v.hand.position; t.gameObject.SetActive(true); shown.Add(new Shown { by = v, ball = b, t = t, from = v.BallSize, size = .15f + .08f * e.power, off = v.hand.position - b.pos, gold = b.perfect, tail = Tail(t, b, e.power) }); } if (again) break; if (e.extra) { fx.Spark(v.Palm, Ui.Gold, 8, 1.6f); if (mine && e.b < 0 | net.role != Net.Role.Guest && !e.head) { hud.Perfect(); fx.Ui("charge_full", 0, .8f); } }
                        fx.At(e.power > .9f ? "throw_big" : "whoosh", e.power > .9f ? 2 : 4, e.pos, .8f); if (mine) { kick = .8f + 1.3f * e.power; punch = .5f + e.power; fx.Buzz(14 + (int)(14 * e.power), 110 + (int)(120 * e.power)); } break;
                    case Ev.Hit:
                        var o = views[e.b]; if (e.power <= 0) { fx.Burst(e.pos, e.dir, .4f); if (mine) hud.Number(e.pos, "SAFE", Ui.Soft, 1); break; } o.Hit(e.dir, e.power * 1.6f, e.head, e.pos); if (mine) hud.Number(e.pos, Mathf.RoundToInt(e.power).ToString(), e.head ? Ui.Gold : Color.white, e.head ? 1.35f : 1); float hard = Mathf.InverseLerp(12, 45, e.power); fx.Burst(e.pos, e.dir, .8f + .8f * hard); fx.At("body_hit", 4, e.pos, .75f + .25f * hard, 1.12f - .3f * hard); if (hard > .4f) fx.At("snow_hit", 5, e.pos, .9f, .72f); if (e.head) fx.At("headshot", 0, e.pos, .7f);
                        if (mine) { hud.HitMark(e.head, false); fx.Ui("hitmark", 0, .7f); fx.Buzz(18, 140); } if (e.b == me.id) { shake = Mathf.Min(1, shake + .3f + .5f * hard); hud.Hurt(e.power / 40 + .2f, e.dir); fx.Buzz(45, 220); } break;
                    case Ev.Splash: fx.Burst(e.pos, e.dir, e.power); Mark(e.pos, e.dir, .16f + .2f * e.power); fx.At("snow_hit", 5, e.pos, .7f); break;
                    case Ev.Down: v.KnockDown(e.dir); fx.Blast(e.pos + Vector3.up * .8f, e.dir.normalized, 1); fx.At("land", 3, e.pos, .9f, .8f); fx.At("snow_hit", 5, e.pos, 1, .6f); if (mine) { shake = 1; hud.Say("KNOCKED DOWN", "Roll to get up faster", 1); fx.Buzz(80, 255); } else if (sim.bodies[e.a].team != me.team && (e.pos - me.pos).magnitude < 25) shake = Mathf.Max(shake, .22f); break;
                    case Ev.Drop: { var q = sim.balls.Find(x => x.id == e.b); if (q == null) break; var t = pool.Count > 0 ? pool.Pop() : MakeBall(); t.position = q.pos; t.gameObject.SetActive(true); shown.Add(new Shown { ball = q, t = t, from = .3f, size = .3f, tail = Tail(t, q, 1.5f) }); } break;
                    case Ev.Gone:
                        if (e.b == 0) { fx.Blast(e.pos + Vector3.up * .6f, e.dir.normalized, 2.2f); Mark(e.pos + Vector3.up * .8f, e.dir.normalized, 1.2f); fx.At("crumble", 3, e.pos); fx.At("ball_burst", 0, e.pos, .9f, .8f); shake = Mathf.Max(shake, .7f * Mathf.Clamp01(1 - (e.pos - me.pos).magnitude / 14)); }
                        else if (e.b == 2 && e.extra) { fx.Wave(e.pos, Cast.All[3].light, 2.6f, .5f); fx.Spark(e.pos + Vector3.up * .4f, new Color(.7f, .95f, 1), 34, 2.6f, .5f, .1f, 2.4f); fx.At("crumble", 3, e.pos, 1, 1.4f); }
                        break;
                    case Ev.Kill:
                        views[e.b].KnockOut(e.dir); fx.Blast(e.pos + Vector3.up, e.dir, 1.3f); if (mine && e.b != me.id) { slowmo = .3f; punch = 1.4f; } { var x = sim.bodies[e.a]; var y = sim.bodies[e.b]; string N(Body q) => $"<color={(q.team == me.team ? "#5cc0ff" : "#ff6b6b")}>{q.name}</color>"; hud.Feed(e.a == e.b ? $"{N(y)}  went down" : $"{N(x)}  got  {N(y)}" + (e.head ? "  in the head" : "")); } fx.At("death", 2, e.pos, .7f); if (mine) { hud.HitMark(e.head, true); fx.Ui("confirm", 0, .7f); fx.Buzz(35, 255); }
                        break;
                    case Ev.Spawn: v.Respawn(); was[e.a] = e.pos; if (mine) { yaw = me.yaw; pitch = 4; } break;
                    case Ev.Jump: fx.At("jump", 0, e.pos, .5f); fx.Cloud(e.pos, 2, .3f, .35f); break;
                    case Ev.Land: if (e.power > 3) { fx.At("land", 3, e.pos, .6f); fx.Cloud(e.pos, 4, .4f, .45f); if (mine) { kick = -Mathf.Min(2, e.power * .2f); fx.Buzz(10, 70); } } break;
                    case Ev.Slide: fx.At("slide", 0, e.pos, .7f); fx.Cloud(e.pos, 6, .5f, .5f); break;
                    case Ev.Dash: fx.At("slide", 0, e.pos, .55f, 1.25f); fx.Cloud(e.pos, 5, .5f, .5f); break;
                    case Ev.Special: Power(e, v, mine); break;
                    case Ev.Pickup: fx.At("pickup", 0, e.pos, .9f); fx.Spark(e.pos + Vector3.up, e.power < .5f ? new Color(.35f, 1, .55f) : e.power < 1.5f ? Ui.Gold : Ui.Blue, 22, 2.4f); if (mine) { hud.Say(e.power < .5f ? "WARMED UP" : e.power < 1.5f ? "HEAVY SNOW" : "SHIELD", e.power < .5f ? "+50 health" : e.power < 1.5f ? "Your throws hit harder for 8 seconds" : "Takes the next 50 damage", 1.4f); fx.Buzz(20, 120); } break;
                    case Ev.Warn: fx.Wave(e.pos, new Color(1, .25f, .08f), 3.6f, 1.7f); fx.At("sp_pincer", 0, e.pos, .3f, .6f); break;
                    case Ev.Erupt: fx.Spark(e.pos, new Color(1, .45f, .12f), 46, 3.5f, 1, .2f, 9); fx.Cloud(e.pos, 12, 1.6f, .5f); fx.Wave(e.pos, new Color(1, .5f, .15f), 4.5f, .6f); fx.At("ball_burst", 0, e.pos); if ((e.pos - me.pos).magnitude < 14) shake = Mathf.Min(1, shake + .5f); break;
                    case Ev.Burn: v.Hit(Vector3.up * .3f, 14, false, e.pos + Vector3.up * .5f); fx.Spark(e.pos + Vector3.up * .3f, new Color(1, .4f, .1f), 14, 1.4f, .4f, .1f, 2); if (mine) { hud.Hurt(.5f, Vector3.up); fx.Buzz(30, 160); hud.Say("HOT!", "Get out of the lava", .8f); } break;
                }
            }
            sim.events.Clear(); logged = 0;
        }

        // ---- what each power looks, sounds and feels like ----
        void Power(SimEvent e, FighterView v, bool mine)
        {
            int two = e.b / 6; var h = Cast.All[Mathf.Clamp(e.b % 6, 0, 5)]; var c = h.light; v.Cast(e.b); fx.At("sp_" + h.id, 0, e.pos, 1, two > 0 ? .82f : 1); if (mine) { fx.Buzz(60, 220); kick = 1.6f; hud.Power(two > 0 ? h.power2 : h.power); } float near = Mathf.Clamp01(1 - (e.pos - me.pos).magnitude / 16);
            switch (e.b)
            {
                case 0: fx.Spark(v.Palm, c, 22, 2.6f, .15f); fx.Wave(e.pos, c, 1.6f, .35f); break;
                case 1: fx.Wave(e.pos, c, 3.2f, .5f); shake = Mathf.Max(shake, near * .5f); break;
                case 2: { var to = e.dir; for (int i = 0; i <= 14; i++) fx.Spark(Vector3.Lerp(e.pos, to, i / 14f) + Vector3.up * 1.1f, c, 3, .5f, .45f, .12f, .4f); fx.Wave(e.pos, c, 1.8f, .4f); fx.Wave(to, c, 2.4f, .5f); fx.Cloud(e.pos + Vector3.up, 8, .9f, .6f); if (mine && net.role != Net.Role.Guest) was[me.id] = me.pos; } break;
                case 3: fx.Wave(e.pos, c, 6, .9f); fx.Spark(e.pos + Vector3.up * .6f, c, 30, 1.2f, .7f, .1f, 2); break;
                case 4: fx.Wave(e.pos, c, 6.6f, .45f); fx.Wave(e.pos, Color.white, 5, .3f); fx.Cloud(e.pos, 26, 2.2f, .7f); for (int i = 0; i < 20; i++) fx.Burst(e.pos + Quaternion.Euler(0, i * 18, 0) * Vector3.forward * (1 + i % 3), Vector3.down, .35f); shake = Mathf.Max(shake, near); if (near > 0 && !mine) fx.Buzz(70, 255); break;
                case 5: fx.Spark(v.Palm, c, 34, 1.8f, .3f, .12f); fx.Wave(e.pos, c, 2.2f, .6f); break;
                case 6: fx.Wave(e.pos, c, 2.6f, .4f); fx.Spark(e.pos + Vector3.up * .3f, c, 40, 2.2f, .5f, .1f, 3); break;
                case 7: fx.Blast(e.pos + Vector3.up * .4f, e.dir.normalized, 1); fx.At("crumble", 3, e.pos, .8f, .7f); shake = Mathf.Max(shake, near * .4f); break;
                case 8: fx.Blast(e.pos + Vector3.up * .8f, Vector3.up, 1.6f); for (int i = 0; i < 26; i++) fx.Fog(e.pos, Sim.CloudR); break;
                case 9: fx.Wave(e.pos, c, 1.6f, .5f); fx.Spark(e.pos + Vector3.up * .1f, c, 16, .8f, .5f, .08f, 1); break;
                case 10: fx.Cloud(e.pos + Vector3.up * .3f, 12, .9f, .6f); fx.Wave(e.pos, c, 2.4f, .35f); shake = Mathf.Max(shake, near * .35f); break;
                case 11: fx.Spark(v.Palm, c, 26, 2, .2f, .1f, 6); fx.Wave(e.pos, c, 4, 1.1f); fx.Wave(e.pos, Color.white, 3.4f, .8f); break;
            }
        }
        /// Lasting effects stay visible on the body: green while healing, gold with heavy snow, blue with a shield, violet while overcharged.
        void Auras(float dt)
        {
            if ((auraT -= dt) > 0) return; auraT = .07f; foreach (var b in sim.bodies)
            {
                if (!b.alive || (b.pos - cam.transform.position).sqrMagnitude > 900) continue; var v = views[b.id]; var p = v.BodyAt;
                if (b.fast > 0) { fx.Spark(b.pos + Vector3.up * .2f, Cast.All[0].light, 3, .4f, .3f, .09f, .8f); } if (b.rush > 0) { fx.Cloud(b.pos + Vector3.up * .2f, 3, .8f, .6f); fx.Burst(b.pos + Vector3.up * .1f, Sim.Dir(b.yaw) * -1, .3f); } if (b.root > 0) fx.Spark(b.pos + Vector3.up * .15f, new Color(.65f, .92f, 1), 3, .2f, .5f, .11f, .3f); if (b.Low && b.grounded) fx.Cloud(b.pos, 1, .5f, .4f); if (sim.time < b.regenUntil) fx.Spark(p + Vector3.down * .4f, Cast.All[3].light, 2, .3f, .45f, .1f, 1.6f); if (sim.time < b.overUntil) fx.Spark(v.Palm, Ui.Gold, 1, .35f, .1f, .09f, .5f); if (b.free > 0) fx.Spark(v.Palm, Cast.All[5].light, 2, .3f, .12f, .1f, .4f); if (b.shield > 0) fx.Spark(p, Ui.Blue, 1, .2f, .6f, .07f, .2f); if (sim.time < b.safeUntil && b != me) fx.Spark(p, Color.white, 1, .1f, .5f, .05f, .2f);
            }
        }

        void EndMatch() { bool win = sim.score[me.team] > sim.score[1 - me.team], draw = sim.score[0] == sim.score[1]; hud.Say(draw ? "DRAW" : win ? "VICTORY" : "TIME", "", 3, true); fx.Ui(draw ? "vo_draw" : win ? "vo_victory" : "vo_defeat"); }

        // ---- honest speed read-out: the slow frames matter more than the average ----
        void Measure(float real)
        {
            frames[frameN++ % frames.Length] = real; statT += real; slow = Mathf.Max(slow, real); fpsSum += real; fpsCount++; if (statT < 1 || assets.store && !Application.isMobilePlatform) return;
            int n = Mathf.Min(frameN, frames.Length); var a = new float[n]; Array.Copy(frames, a, n); Array.Sort(a); float p99 = a[Mathf.Clamp((int)(n * .99f), 0, n - 1)], fps = fpsCount / fpsSum; if (Time.timeSinceLevelLoad > 6) worstAll = Mathf.Max(worstAll, slow);
            // a phone that cannot hold the pace gets a steadier one first, then slightly fewer pixels
            if (Application.isMobilePlatform && urp && Time.timeSinceLevelLoad > 8) { if (target == 0) target = hz; slowFor = 1 / p99 < target * .86f ? slowFor + 1 : 0; if (slowFor >= 3) { slowFor = 0; if (target > 60) Application.targetFrameRate = target = 60; else if (urp.renderScale > .62f) urp.renderScale -= .07f; } }
            if (!assets.store && !clean) hud.perfText = $"{fps:0} fps   slow frames {1 / p99:0} fps\nworst {worstAll * 1000:0} ms   {(target > 0 ? target : hz)} Hz   sharpness {(urp ? urp.renderScale * 100 : 100):0}%"; log?.WriteLine($"{Time.timeSinceLevelLoad:0},{fps:0.0},{1 / p99:0.0},{slow * 1000:0.0}"); statT = slow = fpsSum = 0; fpsCount = 0;
        }
        void OnDestroy() => log?.Dispose();
    }
}
