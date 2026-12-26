using System.Collections.Generic;
using UnityEngine;

namespace SnowFight
{
    /// All effects and sounds are made once at the start and reused, so nothing is created during play.
    public class Fx : MonoBehaviour
    {
        public static bool BuzzOn = true;
        ParticleSystem chunks, puff, fall, breath, spark; class Ring { public Transform t; public Mesh m; public float age = 9, life, size; public Color c; } readonly Ring[] rings = new Ring[10]; int ringN; AudioSource amb; readonly Dictionary<string, AudioClip> clips = new(); AudioSource[] near; AudioSource flat; int next;
        Mesh printMesh, splatMesh; Material printMat, splatMat; readonly Matrix4x4[] splats = new Matrix4x4[80]; int splatN; readonly Matrix4x4[] prints = new Matrix4x4[96]; int printN;

        public static Texture2D Dot(float hard)
        {
            var t = new Texture2D(64, 64, TextureFormat.RGBA32, true); var px = new Color32[4096];
            for (int i = 0; i < 4096; i++) { float d = new Vector2(i % 64 - 31.5f, i / 64 - 31.5f).magnitude / 31.5f; px[i] = new Color(1, 1, 1, Mathf.Pow(Mathf.Clamp01((1 - d) * hard), 1.5f)); }
            t.SetPixels32(px); t.Apply(true, true); return t;
        }

        public void Init(GameAssets a)
        {
            var soft = new Material(a.glowBlend) { mainTexture = Dot(1) }; var hard = new Material(a.glowBlend) { mainTexture = Dot(3) };
            chunks = Make("chunks", hard, 900, .7f, 1.6f); puff = Make("puff", soft, 420, .8f, .05f); breath = Make("breath", soft, 60, 1, -.02f); spark = Make("spark", new Material(a.glowAdd) { mainTexture = Dot(1.6f) }, 420, .8f, .12f); spark.GetComponent<ParticleSystemRenderer>().sharedMaterial.SetFloat("_Power", 1.6f);
            var rm = new Material(a.glowAdd) { mainTexture = Hoop() }; rm.SetFloat("_Power", 1.7f); for (int i = 0; i < rings.Length; i++) { var o = new GameObject("ring", typeof(MeshFilter), typeof(MeshRenderer)); var q = new Mesh { vertices = new[] { new Vector3(-1, 0, -1), new Vector3(1, 0, -1), new Vector3(1, 0, 1), new Vector3(-1, 0, 1) }, uv = new[] { Vector2.zero, Vector2.right, Vector2.one, Vector2.up }, triangles = new[] { 0, 2, 1, 0, 3, 2 }, colors = new Color[4] }; q.bounds = new Bounds(default, Vector3.one * 2); o.GetComponent<MeshFilter>().sharedMesh = q; o.GetComponent<MeshRenderer>().sharedMaterial = rm; o.transform.parent = transform; o.SetActive(false); rings[i] = new Ring { t = o.transform, m = q }; }
            fall = Make("snowfall", hard, 500, 6, 0); var e = fall.emission; e.enabled = true; e.rateOverTime = 75; var sh = fall.shape; sh.enabled = true; sh.shapeType = ParticleSystemShapeType.Box; sh.scale = new Vector3(26, .1f, 26);
            var m = fall.main; m.startSpeed = 0; m.startSize = new ParticleSystem.MinMaxCurve(.02f, .055f); m.prewarm = false; m.startColor = new Color(.95f, .98f, 1, .85f);
            var vel = fall.velocityOverLifetime; vel.enabled = true; vel.space = ParticleSystemSimulationSpace.World; vel.x = new ParticleSystem.MinMaxCurve(-.7f, .2f); vel.y = new ParticleSystem.MinMaxCurve(-1.7f, -1.1f); vel.z = new ParticleSystem.MinMaxCurve(-.3f, .3f); fall.Play();
            var g = puff.sizeOverLifetime; g.enabled = true; g.size = new ParticleSystem.MinMaxCurve(1, AnimationCurve.Linear(0, .4f, 1, 1.6f)); var gb = breath.sizeOverLifetime; gb.enabled = true; gb.size = g.size;
            foreach (var c in Resources.LoadAll<AudioClip>("sfx")) clips[c.name] = c;
            near = new AudioSource[20];
            for (int i = 0; i < near.Length; i++) { var s = new GameObject("snd").AddComponent<AudioSource>(); s.transform.parent = transform; s.spatialBlend = 1; s.minDistance = 3; s.maxDistance = 40; s.rolloffMode = AudioRolloffMode.Linear; s.dopplerLevel = 0; near[i] = s; }
            flat = gameObject.AddComponent<AudioSource>(); amb = gameObject.AddComponent<AudioSource>(); amb.loop = true; amb.volume = .5f;
            printMesh = new Mesh { vertices = new[] { new Vector3(-.07f, 0, -.14f), new Vector3(.07f, 0, -.14f), new Vector3(.07f, 0, .14f), new Vector3(-.07f, 0, .14f) }, uv = new[] { Vector2.zero, Vector2.right, Vector2.one, Vector2.up }, triangles = new[] { 0, 2, 1, 0, 3, 2 } };
            var pc = new Color(.12f, .2f, .34f, .5f); printMesh.colors = new[] { pc, pc, pc, pc }; printMat = new Material(soft) { enableInstancing = true };
            splatMesh = new Mesh { vertices = new[] { new Vector3(-1, -1, 0), new Vector3(1, -1, 0), new Vector3(1, 1, 0), new Vector3(-1, 1, 0) }, uv = printMesh.uv, triangles = new[] { 0, 2, 1, 0, 3, 2, 0, 1, 2, 0, 2, 3 } }; var sc = new Color(.93f, .96f, 1, .95f); splatMesh.colors = new[] { sc, sc, sc, sc }; splatMat = new Material(a.glowBlend) { mainTexture = Smash(), enableInstancing = true };
        }

        ParticleSystem Make(string n, Material m, int max, float life, float gravity)
        {
            var g = new GameObject(n); g.transform.parent = transform; var p = g.AddComponent<ParticleSystem>(); p.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var a = p.main; a.maxParticles = max; a.simulationSpace = ParticleSystemSimulationSpace.World; a.startLifetime = life; a.gravityModifier = gravity; a.playOnAwake = false; a.loop = true;
            var e = p.emission; e.enabled = false; var s = p.shape; s.enabled = false;
            var c = p.colorOverLifetime; c.enabled = true; var gr = new Gradient(); gr.SetKeys(new[] { new GradientColorKey(Color.white, 0) }, new[] { new GradientAlphaKey(1, 0), new GradientAlphaKey(1, .5f), new GradientAlphaKey(0, 1) }); c.color = gr;
            var r = g.GetComponent<ParticleSystemRenderer>(); r.sharedMaterial = m; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; p.Play(); return p;
        }

        /// The mark a snowball leaves on a wall: a packed middle and thrown-out crumbs.
        static Texture2D Smash()
        {
            const int n = 128; var a = new float[n * n]; var r = new System.Random(4); void Blob(float x, float y, float s, float hard) { for (int j = Mathf.Max(0, (int)(y - s)); j < Mathf.Min(n, y + s); j++) for (int i = Mathf.Max(0, (int)(x - s)); i < Mathf.Min(n, x + s); i++) { float d = 1 - new Vector2(i - x, j - y).magnitude / s; if (d > 0) a[j * n + i] = Mathf.Max(a[j * n + i], Mathf.Min(1, d * hard)); } }
            for (int i = 0; i < 26; i++) { float q = (float)r.NextDouble() * 6.28f, d = (float)r.NextDouble() * 17; Blob(64 + Mathf.Cos(q) * d, 64 + Mathf.Sin(q) * d, 9 + (float)r.NextDouble() * 9, 2.4f); } for (int i = 0; i < 90; i++) { float q = (float)r.NextDouble() * 6.28f, d = 20 + Mathf.Pow((float)r.NextDouble(), 1.6f) * 38; Blob(64 + Mathf.Cos(q) * d, 64 + Mathf.Sin(q) * d, Mathf.Lerp(6, 1.6f, (d - 20) / 38) * (.6f + (float)r.NextDouble()), 2.2f); }
            var px = new Color32[n * n]; for (int i = 0; i < px.Length; i++) { float g = .86f + .14f * (float)r.NextDouble(); px[i] = new Color(g, g, 1, a[i]); } var t = new Texture2D(n, n, TextureFormat.RGBA32, true) { wrapMode = TextureWrapMode.Clamp }; t.SetPixels32(px); t.Apply(true, true); return t;
        }
        /// Snow sticks to whatever it hit.
        public void Splat(Vector3 at, Vector3 normal, float size) => splats[splatN++ % splats.Length] = Matrix4x4.TRS(at + normal * (.012f + splatN % 7 * .0015f), Quaternion.AngleAxis(Random.value * 360, normal) * Quaternion.LookRotation(normal, Mathf.Abs(normal.y) > .9f ? Vector3.forward : Vector3.up), Vector3.one * size * Random.Range(.8f, 1.2f));
        static Texture2D Hoop()
        {
            var t = new Texture2D(128, 128, TextureFormat.RGBA32, true) { wrapMode = TextureWrapMode.Clamp }; var px = new Color32[16384]; for (int i = 0; i < px.Length; i++) { float d = new Vector2(i % 128 - 63.5f, i / 128 - 63.5f).magnitude / 63.5f; px[i] = new Color(1, 1, 1, d > 1 ? 0 : Mathf.Pow(Mathf.Clamp01(1 - Mathf.Abs(d - .86f) / .12f), 1.5f) + Mathf.Pow(d, 5) * .22f); }
            t.SetPixels32(px); t.Apply(true, true); return t;
        }
        public void Loud() => amb.volume = place == "home" ? .5f * Music : .5f;
        /// The lobby song is one file: sfx/music_lobby_song.ogg. While there is none, the older tune plays.
        public static float Music = 1; string place = "";
        public void Place(string map) { place = map; Loud(); var c = map == "home" ? clips.TryGetValue("music_lobby_song", out var a) || clips.TryGetValue("music_lobby_song_draft", out a) || clips.TryGetValue("music_menu", out a) ? a : null : clips.TryGetValue("amb_" + map, out var w) ? w : null; if (amb.clip == c) return; amb.clip = c; if (c) amb.Play(); }
        /// A ring of light on the ground that runs outwards: powers, warnings, landings.
        public void Wave(Vector3 at, Color c, float size, float life) { var r = rings[ringN++ % rings.Length]; r.age = 0; r.life = life; r.size = size; r.c = c; r.t.position = at + Vector3.up * .06f; r.t.gameObject.SetActive(true); }
        public void Spark(Vector3 at, Color c, int n, float speed, float spread = .3f, float size = .09f, float up = 1)
        {
            var e = new ParticleSystem.EmitParams { startColor = c }; for (int i = 0; i < n; i++) { e.position = at + Random.insideUnitSphere * spread; e.velocity = Random.insideUnitSphere * speed + Vector3.up * up; e.startSize = size * Random.Range(.5f, 1.3f); e.startLifetime = Random.Range(.35f, .9f); spark.Emit(e, 1); }
        }

        /// A snowball bursting: crumbs back at the thrower, a fan of snow onwards, and a cloud that hangs for a moment.
        public void Burst(Vector3 at, Vector3 dir, float power)
        {
            var e = new ParticleSystem.EmitParams(); int n = (int)(8 + 24 * power);
            for (int i = 0; i < n; i++)
            {
                bool on = i % 3 == 0; e.position = at; e.velocity = Random.insideUnitSphere * (2.4f + 2.6f * power) + dir * (on ? 3.2f * power : -2f) + Vector3.up * (1.6f + power); e.startSize = Random.Range(.025f, .07f) * (i % 7 == 0 ? 2.1f : 1) * (.8f + .3f * power); e.startLifetime = Random.Range(.35f, .95f);
                e.startColor = Color.Lerp(new Color(.75f, .85f, 1), Color.white, Random.value); chunks.Emit(e, 1);
            }
            Cloud(at, 3 + (int)(4 * power), .45f + .45f * power, .6f);
        }
        /// The big one: somebody leaves the ground in a column of snow.
        public void Blast(Vector3 at, Vector3 dir, float power)
        {
            Burst(at, dir, 1.4f * power); var e = new ParticleSystem.EmitParams { startColor = new Color(.93f, .97f, 1, .62f) }; for (int i = 0; i < 14 * power; i++) { e.position = at + Random.insideUnitSphere * .3f + Vector3.down * .4f; e.velocity = Vector3.up * Random.Range(.6f, 4.2f) + Random.insideUnitSphere * 1.3f + dir * 1.2f; e.startSize = Random.Range(.5f, 1.25f); e.startLifetime = Random.Range(.5f, 1.15f); puff.Emit(e, 1); }
        }
        /// The falling snow of a hiding cloud: thick enough that nobody sees through.
        public void Fog(Vector3 at, float r) { var e = new ParticleSystem.EmitParams { startColor = new Color(.9f, .95f, 1, .5f) }; for (int i = 0; i < 3; i++) { var p = Random.insideUnitCircle * r; e.position = at + new Vector3(p.x, Random.Range(.3f, 1.7f), p.y); e.velocity = new Vector3(-p.y, .25f, p.x) * .35f; e.startSize = Random.Range(1.7f, 2.9f); e.startLifetime = Random.Range(.9f, 1.5f); puff.Emit(e, 1); } }
        public void Cloud(Vector3 at, int n, float size, float alpha)
        {
            var e = new ParticleSystem.EmitParams(); e.startColor = new Color(.9f, .95f, 1, alpha);
            for (int i = 0; i < n; i++) { e.position = at + Random.insideUnitSphere * size * .2f; e.velocity = Random.insideUnitSphere * .8f + Vector3.up * .4f; e.startSize = size * Random.Range(.7f, 1.2f); e.startLifetime = Random.Range(.4f, .8f); puff.Emit(e, 1); }
        }
        public void Breath(Vector3 at, Vector3 fwd)
        {
            var e = new ParticleSystem.EmitParams { position = at, velocity = fwd * .7f + Vector3.up * .15f, startSize = .22f, startLifetime = .9f, startColor = new Color(.9f, .95f, 1, .2f) }; breath.Emit(e, 1);
        }
        public void Trail(Vector3 at, int kind) { if (kind > 0) { var c = Cast.Trails[kind]; Spark(at, Color.Lerp(c.a, c.b, kind == 7 ? .5f + .5f * Mathf.Sin(Time.time * 9) : Random.value), 2, .25f, .04f, .1f, 0); } var e = new ParticleSystem.EmitParams { position = at, velocity = Random.insideUnitSphere * .3f, startSize = .1f, startLifetime = .3f, startColor = new Color(.92f, .96f, 1, .7f) }; puff.Emit(e, 1); }
        public void Print(Vector3 at, float yaw) { prints[printN++ % prints.Length] = Matrix4x4.TRS(at, Quaternion.Euler(0, yaw, 0), Vector3.one); }
        readonly Color[] hue = new Color[4]; public void Clean() => printN = splatN = 0;
        public void Follow(Vector3 cam) { fall.transform.position = cam + Vector3.up * 5; }
        void Update()
        {
            foreach (var r in rings) { if (r.age > r.life) continue; r.age += Time.deltaTime; float k = r.age / r.life; if (k >= 1) { r.t.gameObject.SetActive(false); continue; } r.t.localScale = Vector3.one * (r.size * (1 - (1 - k) * (1 - k))); var c = r.c; c.a = (1 - k) * (1 - k); hue[0] = hue[1] = hue[2] = hue[3] = c; r.m.colors = hue; }
            int n = Mathf.Min(printN, prints.Length); if (!SystemInfo.supportsInstancing) return; if (n > 0 && printMat) Graphics.RenderMeshInstanced(new RenderParams(printMat) { worldBounds = new Bounds(Vector3.zero, Vector3.one * 80) }, printMesh, 0, prints, n); n = Mathf.Min(splatN, splats.Length); if (n > 0) Graphics.RenderMeshInstanced(new RenderParams(splatMat) { worldBounds = new Bounds(Vector3.zero, Vector3.one * 80) }, splatMesh, 0, splats, n);
        }

        AudioClip Pick(string n, int k) => clips.TryGetValue(k > 0 ? n + "_" + Random.Range(0, k) : n, out var c) ? c : null;
        public void At(string n, int k, Vector3 p, float vol = 1, float pitch = 1)
        {
            var c = Pick(n, k); if (!c) return; var s = near[next++ % near.Length]; s.transform.position = p; s.clip = c; s.volume = vol; s.pitch = pitch * Random.Range(.94f, 1.07f); s.Play();
        }
        public void Ui(string n, int k = 0, float vol = 1) { var c = Pick(n, k); if (c) flat.PlayOneShot(c, vol); }

        // ---- vibration ----
#if UNITY_ANDROID && !UNITY_EDITOR
        AndroidJavaObject vib; AndroidJavaClass fxClass;
        public void Buzz(int ms, int strength)
        {
            if (!BuzzOn) return;
            try
            {
                if (vib == null) { using var up = new AndroidJavaClass("com.unity3d.player.UnityPlayer"); using var act = up.GetStatic<AndroidJavaObject>("currentActivity"); vib = act.Call<AndroidJavaObject>("getSystemService", "vibrator"); fxClass = new AndroidJavaClass("android.os.VibrationEffect"); }
                using var e = fxClass.CallStatic<AndroidJavaObject>("createOneShot", (long)ms, strength); vib.Call("vibrate", e);
            }
            catch (AndroidJavaException) { }
            if (ms < 0) Handheld.Vibrate();       // never runs: makes Unity ask for the vibration permission
        }
#else
        public void Buzz(int ms, int strength) { }
#endif
    }
}
