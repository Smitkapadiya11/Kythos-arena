using System.Collections.Generic;
using UnityEngine;

namespace SnowFight
{
    /// Things that come and go in a match: warm drinks and power-ups, snow walls, steaming vents, and the arc of your own throw.
    public class Props : MonoBehaviour
    {
        static readonly Color[] Hue = { new(.35f, 1, .55f), new(1, .72f, .25f), new(.4f, .75f, 1) }; static readonly string[] Gift = { "gift_health", "gift_power", "gift_shield" };
        class Item { public Transform t, face, box; public float a; } class Block { public Box box; public Transform t; public float age; public List<Transform> bits = new(); public List<Vector3> at = new(); }
        readonly List<Item> items = new(); readonly List<Block> blocks = new(); GameAssets assets; Fx fx; Mesh cube; LineRenderer arc; readonly Dictionary<int, Transform> made = new(); readonly List<int> gone = new(); Mesh ballMesh; Transform mark; Mesh markMesh; readonly Vector3[] pts = new Vector3[22]; float steam;

        public void Init(GameAssets a, Fx f, Mesh ball)
        {
            ballMesh = ball;
            assets = a; fx = f; var c = GameObject.CreatePrimitive(PrimitiveType.Cube); cube = c.GetComponent<MeshFilter>().sharedMesh; Destroy(c);
            arc = new GameObject("arc").AddComponent<LineRenderer>(); arc.transform.parent = transform; arc.sharedMaterial = new Material(a.glowBlend) { mainTexture = Fx.Dot(4) }; arc.sharedMaterial.mainTexture = Texture2D.whiteTexture; arc.positionCount = pts.Length; arc.widthCurve = AnimationCurve.Linear(0, .012f, 1, .05f); arc.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; arc.enabled = false; arc.numCapVertices = 0;
        }
        static Mesh Quad(Color c, float s, bool flat = false) { var u = flat ? Vector3.forward : Vector3.up; return new Mesh { vertices = new[] { (-Vector3.right - u) * s, (Vector3.right - u) * s, (Vector3.right + u) * s, (u - Vector3.right) * s }, uv = new[] { Vector2.zero, Vector2.right, Vector2.one, Vector2.up }, triangles = new[] { 0, 2, 1, 0, 3, 2 }, colors = new[] { c, c, c, c } }; }
        Transform Part(Transform on, Mesh m, Material mat, Vector3 at) { var g = new GameObject("part", typeof(MeshFilter), typeof(MeshRenderer)); g.transform.SetParent(on, false); g.transform.localPosition = at; g.GetComponent<MeshFilter>().sharedMesh = m; var r = g.GetComponent<MeshRenderer>(); r.sharedMaterial = mat; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; return g.transform; }

        /// One of the models in pickups.fbx, standing on the point it is given.
        Transform Toy(Transform on, string name, bool shadow = true)
        {
            var hold = new GameObject(name).transform; hold.SetParent(on, false); var src = assets.toys.transform.Find(name); var g = Instantiate(src.gameObject, hold).transform; g.localPosition = Vector3.zero; g.localRotation = src.localRotation; g.localScale = src.localScale;
            var r = g.GetComponent<MeshRenderer>(); r.sharedMaterial = assets.toy; r.shadowCastingMode = shadow ? UnityEngine.Rendering.ShadowCastingMode.On : UnityEngine.Rendering.ShadowCastingMode.Off; return hold;
        }

        public void Build(Sim s)
        {
            foreach (var m in made.Values) Destroy(m.gameObject); made.Clear();
            foreach (var i in items) Destroy(i.t.gameObject); items.Clear(); foreach (var b in blocks) Destroy(b.t.gameObject); blocks.Clear();
            foreach (var p in s.map.pickups)
            {
                var g = new GameObject("pickup").transform; g.parent = transform; float y = s.Floor(new Vector3(p.x, 2, p.z), .1f); g.position = new Vector3(p.x, y, p.z); var face = new GameObject("face").transform; face.SetParent(g, false); face.localPosition = Vector3.up * .95f; var h = Hue[p.kind];
                Part(face, Quad(new Color(h.r, h.g, h.b, .4f), .8f), new Material(assets.glowAdd) { mainTexture = Fx.Dot(1) }, Vector3.forward * .4f); var box = Toy(g, Gift[p.kind]); box.localScale = Vector3.one * 1.5f; Part(g, Quad(new Color(h.r, h.g, h.b, .5f), .8f, true), new Material(assets.glowAdd) { mainTexture = Fx.Dot(1) }, Vector3.up * .05f); items.Add(new Item { t = g, face = face, box = box, a = 1 });
            }
        }

        public void Show(Sim s, Camera cam, float dt)
        {
            for (int i = 0; i < items.Count; i++)
            {
                var p = s.map.pickups[i]; var t = items[i]; t.a = Mathf.MoveTowards(t.a, p.gone ? 0 : 1, dt * 4); bool on = t.a > .01f; if (t.t.gameObject.activeSelf != on) { t.t.gameObject.SetActive(on); if (on) fx.Spark(t.t.position + Vector3.up, Hue[p.kind], 12, 1.4f); }
                if (on) { t.t.localScale = Vector3.one * t.a; t.face.rotation = cam.transform.rotation; float up = .55f + .09f * Mathf.Sin(Time.time * 2 + i); t.face.localPosition = Vector3.up * (up + .3f); t.box.localPosition = Vector3.up * up; t.box.localRotation = Quaternion.Euler(8, Time.time * 55 + i * 70, 0); }
            }
            Things(s, dt); foreach (var w in s.walls) if (w.until > 0 && blocks.Find(b => b.box == w) == null) Raise(w);
            for (int i = blocks.Count - 1; i >= 0; i--)
            {
                var b = blocks[i]; b.age += dt; float left = b.box.until - s.time; if (left <= 0 || !s.walls.Contains(b.box)) { foreach (var q in b.bits) fx.Burst(q.position, Vector3.up * .3f, .3f); fx.At("crumble", 3, b.t.position, .8f); Destroy(b.t.gameObject); blocks.RemoveAt(i); continue; }
                if (b.age < .6f || left < 1) for (int k = 0; k < b.bits.Count; k++) { float u = Mathf.Clamp01(b.age * 5 - b.at[k].y * .55f); b.bits[k].localPosition = b.at[k] + Vector3.down * ((1 - u) * (1 - u) * 1.1f) + (left < 1 ? Random.insideUnitSphere * .012f : default); }
            }
            if (s.map.vents.Length > 0 && (steam -= dt) < 0) { steam = .22f; foreach (var v in s.map.vents) { var p = new Vector3(v.x, .1f, v.z); float hot = Mathf.InverseLerp(6, 0, s.nextVent - s.time); fx.Cloud(p, 1, .5f + hot * .5f, .18f + .2f * hot); fx.Spark(p, new Color(1, .4f, .1f, .8f), 1 + (int)(hot * 4), .6f + hot, .5f, .07f, 1.5f + 2 * hot); } }
            if (s.map.lava.Length > 0 && Random.value < dt * 14) { var z = s.map.lava[Random.Range(0, s.map.lava.Length)]; fx.Spark(new Vector3(z.x + Random.Range(-.45f, .45f) * z.w, .05f, z.z + Random.Range(-.45f, .45f) * z.d), new Color(1, .45f, .12f), 1, .3f, .1f, .06f, 1.4f); }
        }

        float fogT;
        /// Boulders, clouds, traps: made when they appear in the rules, removed when they leave them.
        void Things(Sim s, float dt)
        {
            fogT -= dt; bool puff = fogT < 0; if (puff) fogT = .055f;
            foreach (var t in s.things)
            {
                if (!made.TryGetValue(t.id, out var m))
                {
                    m = new GameObject("thing").transform; m.parent = transform; m.position = t.pos; made[t.id] = m; if (t.kind == 0) { Toy(m, "boulder").localPosition = Vector3.down * .52f; }
                    if (t.kind == 2) { var col = Cast.All[3].light; Part(m, Quad(new Color(.6f, .95f, 1, .5f), Sim.TrapR * 1.1f, true), new Material(assets.glowAdd) { mainTexture = Fx.Dot(1) }, Vector3.up * .03f); Toy(m, "trap", false); }
                }
                if (t.kind == 0) { float r = t.Size; var at = t.pos + Vector3.up * r * .92f; m.position = Vector3.Lerp(m.position, at, t.age < .05f ? 1 : 1 - Mathf.Exp(-30 * dt)); m.localScale = Vector3.one * r * 2; m.rotation = Quaternion.AngleAxis(t.vel.magnitude / r * Mathf.Rad2Deg * dt, Vector3.Cross(Vector3.up, t.vel.normalized)) * m.rotation; if (puff) { fx.Cloud(t.pos + Vector3.up * .15f - t.vel.normalized * r * .5f, 2, r, .5f); fx.Burst(t.pos + Vector3.up * .1f, Vector3.up * .4f, .12f); } }
                else if (t.kind == 1) { if (puff && t.until - s.time > .8f) fx.Fog(t.pos, Sim.CloudR); }
                else if (t.kind == 2) m.localScale = Vector3.one * Mathf.SmoothStep(0, 1, t.age * 1.6f);
                else if (puff && Random.value < .35f) { var p = Random.insideUnitCircle * 3.4f; fx.Spark(t.pos + new Vector3(p.x, .1f, p.y), Cast.All[5].light, 2, .2f, .2f, .09f, 1.2f); }
            }
            gone.Clear(); foreach (var k in made.Keys) if (!s.things.Exists(t => t.id == k)) gone.Add(k); foreach (int k in gone) { Destroy(made[k].gameObject); made.Remove(k); }
        }

        /// Tank's wall: blocks shoot up out of the ground from the bottom row to the top.
        void Raise(Box w)
        {
            var g = new GameObject("snow wall", typeof(BoxCollider)); g.transform.parent = transform; float low = w.h - 2.3f; g.transform.position = new Vector3(w.x, low, w.z); var col = g.GetComponent<BoxCollider>(); col.center = Vector3.up * 1.15f; col.size = new Vector3(w.w, 2.3f, w.d); var b = new Block { box = w, t = g.transform }; bool z = w.d > w.w; float len = Mathf.Max(w.w, w.d);
            for (int row = 0; row < 4; row++) for (int i = 0; i < 4 + row % 2; i++)
                {
                    int n = 4 + row % 2; float s = len / n, a = (i + .5f) * s - len / 2; var at = new Vector3(z ? 0 : a, .29f + row * .57f, z ? a : 0); var q = Part(g.transform, cube, assets.wall, at); q.localScale = z ? new Vector3(Random.Range(.82f, 1), .56f, s * .97f) : new Vector3(s * .97f, .56f, Random.Range(.82f, 1)); q.localRotation = Quaternion.Euler(0, Random.Range(-3f, 3f), 0); q.GetComponent<MeshRenderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.On; b.bits.Add(q); b.at.Add(at);
                }
            blocks.Add(b); fx.Cloud(g.transform.position + Vector3.up * .3f, 14, 1.3f, .6f);
        }

        /// The path your snowball will take, drawn while you wind up; it turns gold at the perfect moment.
        public void Arc(bool on, Vector3 from, Vector3 to, float charge, bool perfect)
        {
            arc.enabled = on; if (!on) return; var v = Sim.Launch(from, to, charge); float t = new Vector2(to.x - from.x, to.z - from.z).magnitude / Sim.BallSpeed(charge); int n = pts.Length; for (int i = 0; i < n; i++) { float q = Mathf.Lerp(.05f, 1, i / (n - 1f)) * t; pts[i] = from + v * q + Vector3.down * (.5f * Sim.BallG * q * q); }
            arc.SetPositions(pts); var c = perfect ? new Color(1, .82f, .3f) : Color.white; arc.startColor = new Color(c.r, c.g, c.b, 0); arc.endColor = new Color(c.r, c.g, c.b, perfect ? .85f : .2f + .35f * charge);
        }
    }
}
