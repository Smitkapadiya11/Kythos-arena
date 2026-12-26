using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace SnowFight.EditorTools
{
    /// The lobby shows one fighter up close, so it gets its own mesh: many more triangles, round outlines, and the folds, seams and padding of the sheet as real shape.
    public static class Detail
    {
        const float Edge = .0128f, Deep = .0055f;       // longest edge that stays whole, how far a fold stands out (metres)
        struct P { public Vector3 p, n, bp, bn; public Vector4 t; public Vector2 uv; public BoneWeight w; }

        public static Mesh Make(string id, Mesh src, float scale)
        {
            var ps = new List<P>(); Vector3[] v = src.vertices, n = src.normals; var t = src.tangents; var uv = src.uv; var w = src.boneWeights; int bs = src.blendShapeCount; Vector3[] bp = new Vector3[v.Length], bn = new Vector3[v.Length], bt = new Vector3[v.Length]; if (bs > 0) src.GetBlendShapeFrameVertices(0, 0, bp, bn, bt);
            for (int i = 0; i < v.Length; i++) ps.Add(new P { p = v[i], n = n[i], t = t[i], uv = uv[i], w = w[i], bp = bp[i], bn = bn[i] });
            if (id == "zipp") for (int i = 0; i < ps.Count; i++) { var q = ps[i]; float x = q.uv.x * 3072, y = (1 - q.uv.y) * 2048; if (x > 1536 || y > 920 || x < 300 && y > 780) continue; q.p -= q.n * (Mathf.SmoothStep(0, 1, Mathf.InverseLerp(600, 720, y)) * .009f / scale); ps[i] = q; }       // the neck stays inside the collar
            var tris = new List<int>[src.subMeshCount]; int before = 0; for (int s = 0; s < tris.Length; s++) { var r = src.GetLod(s, 0); var all = src.GetIndices(s, 0); tris[s] = all.Take((int)Mathf.Min(r.indexCount, all.Length)).ToList(); before += tris[s].Count / 3; }
            float edge = Edge / scale; var body = tris[0]; for (int round = 0; round < 5; round++) { int was = body.Count; body = Split(ps, body, edge); if (body.Count == was) break; }
            // folds
            var h = Height(id, out int W, out int H, out var keep); var at = new Dictionary<Vector3Int, int>(); var group = new int[ps.Count]; var push = new List<Vector3>(); var count = new List<int>(); var used = new bool[ps.Count]; foreach (var i in body) used[i] = true;
            for (int i = 0; i < ps.Count; i++) { var k = Key(ps[i].p * scale); if (!at.TryGetValue(k, out int g)) { at[k] = g = push.Count; push.Add(default); count.Add(0); } group[i] = g; if (!used[i]) continue; int x = Mathf.Clamp((int)(ps[i].uv.x * W), 0, W - 1), y = Mathf.Clamp((int)(ps[i].uv.y * H), 0, H - 1); push[g] += ps[i].n * h[y * W + x]; count[g]++; }
            Vector3[] a = Smooth(ps, body, group, push.Count); for (int i = 0; i < ps.Count; i++) if (used[i]) { var q = ps[i]; q.p += push[group[i]] / Mathf.Max(1, count[group[i]]) * (Deep / scale); ps[i] = q; }
            var b = Smooth(ps, body, group, push.Count); for (int i = 0; i < ps.Count; i++) if (used[i]) { var q = ps[i]; q.n = (q.n + (b[group[i]] - a[group[i]]) * .8f).normalized; ps[i] = q; }

            tris[0] = body; var m = new Mesh { name = id + "_lobby", indexFormat = UnityEngine.Rendering.IndexFormat.UInt32 }; m.SetVertices(ps.Select(q => q.p).ToArray()); m.SetNormals(ps.Select(q => q.n).ToArray()); m.SetTangents(ps.Select(q => q.t).ToArray()); m.SetUVs(0, ps.Select(q => q.uv).ToArray()); m.boneWeights = ps.Select(q => q.w).ToArray(); m.bindposes = src.bindposes; m.subMeshCount = tris.Length; for (int s = 0; s < tris.Length; s++) m.SetTriangles(tris[s], s);
            if (bs > 0) m.AddBlendShapeFrame(src.GetBlendShapeName(0), 100, ps.Select(q => q.bp).ToArray(), ps.Select(q => q.bn).ToArray(), null); m.RecalculateBounds(); MeshUtility.Optimize(m); MeshUtility.SetMeshCompression(m, ModelImporterMeshCompression.Low); Debug.Log($"DETAIL {id} triangles {before} -> {tris.Sum(q => q.Count) / 3}, points {ps.Count}"); return m;
        }
        static Vector3Int Key(Vector3 p) => Vector3Int.RoundToInt(p * 20000);

        static Vector3[] Smooth(List<P> ps, List<int> tri, int[] group, int groups)
        {
            var s = new Vector3[groups]; for (int i = 0; i < tri.Count; i += 3) { var c = Vector3.Cross(ps[tri[i + 1]].p - ps[tri[i]].p, ps[tri[i + 2]].p - ps[tri[i]].p); for (int k = 0; k < 3; k++) s[group[tri[i + k]]] += c; } for (int i = 0; i < groups; i++) s[i] = s[i].normalized; return s;
        }

        /// Cuts every long edge in half. Both neighbours see the same edge, so no gaps open; the new point is lifted towards the round surface the normals describe.
        static List<int> Split(List<P> ps, List<int> tri, float edge)
        {
            var sum = new Dictionary<Vector3Int, Vector3>(); var seen = new HashSet<int>(); foreach (var i in tri) if (seen.Add(i)) { var k = Key(ps[i].p); sum.TryGetValue(k, out var s); sum[k] = s + ps[i].n; }
            var mid = new Dictionary<long, int>(); float e2 = edge * edge; var o = new List<int>(tri.Count * 2);
            int Mid(int a, int b)
            {
                if ((ps[a].p - ps[b].p).sqrMagnitude <= e2) return -1; long key = a < b ? (long)a << 32 | (uint)b : (long)b << 32 | (uint)a; if (mid.TryGetValue(key, out int m)) return m; P x = ps[a], y = ps[b]; if (Key(x.p).GetHashCode() > Key(y.p).GetHashCode()) (x, y) = (y, x); var c = (x.p + y.p) * .5f;
                Vector3 nx = Vector3.ClampMagnitude(sum[Key(x.p)], 1), ny = Vector3.ClampMagnitude(sum[Key(y.p)], 1); var lift = (nx * Vector3.Dot(x.p - c, nx) + ny * Vector3.Dot(y.p - c, ny)) * .5f; lift = Vector3.ClampMagnitude(lift * .6f, (x.p - y.p).magnitude * .12f); var t = Vector4.Lerp(x.t, y.t, .5f); var tv = ((Vector3)t).normalized;
                ps.Add(new P { p = c + lift, n = (x.n + y.n).normalized, t = new Vector4(tv.x, tv.y, tv.z, x.t.w), uv = (x.uv + y.uv) * .5f, w = Mix(x.w, y.w), bp = (x.bp + y.bp) * .5f, bn = (x.bn + y.bn) * .5f }); return mid[key] = ps.Count - 1;
            }
            void T(int a, int b, int c) { o.Add(a); o.Add(b); o.Add(c); }
            for (int i = 0; i < tri.Count; i += 3)
            {
                int a = tri[i], b = tri[i + 1], c = tri[i + 2], ab = Mid(a, b), bc = Mid(b, c), ca = Mid(c, a); int k = (ab >= 0 ? 1 : 0) + (bc >= 0 ? 1 : 0) + (ca >= 0 ? 1 : 0); if (k == 0) { T(a, b, c); continue; } if (k == 3) { T(a, ab, ca); T(ab, b, bc); T(ca, bc, c); T(ab, bc, ca); continue; }
                for (int turn = 0; turn < 3; turn++)
                {
                    if (k == 1 && ab >= 0) { T(a, ab, c); T(ab, b, c); break; } if (k == 2 && ca < 0) { T(ab, b, bc); if ((ps[ab].p - ps[c].p).sqrMagnitude < (ps[a].p - ps[bc].p).sqrMagnitude) { T(a, ab, c); T(ab, bc, c); } else { T(a, ab, bc); T(a, bc, c); } break; }
                    (a, b, c) = (b, c, a); (ab, bc, ca) = (bc, ca, ab);
                }
            }
            return o;
        }
        static BoneWeight Mix(BoneWeight a, BoneWeight b)
        {
            var d = new Dictionary<int, float>(); void Add(int i, float w) { if (w <= 0) return; d.TryGetValue(i, out var q); d[i] = q + w; } Add(a.boneIndex0, a.weight0); Add(a.boneIndex1, a.weight1); Add(a.boneIndex2, a.weight2); Add(a.boneIndex3, a.weight3); Add(b.boneIndex0, b.weight0); Add(b.boneIndex1, b.weight1); Add(b.boneIndex2, b.weight2); Add(b.boneIndex3, b.weight3);
            var s = d.OrderByDescending(x => x.Value).ThenBy(x => x.Key).Take(4).ToArray(); float all = s.Sum(x => x.Value); int I(int k) => k < s.Length ? s[k].Key : 0; float F(int k) => k < s.Length ? s[k].Value / all : 0; return new BoneWeight { boneIndex0 = I(0), boneIndex1 = I(1), boneIndex2 = I(2), boneIndex3 = I(3), weight0 = F(0), weight1 = F(1), weight2 = F(2), weight3 = F(3) };
        }

        /// Lit cloth is bright where it stands out and dark in the folds: the middle sizes of that pattern are the shape. Skin and hair stay as they are.
        static float[] Height(string id, out int W, out int H, out float[] keep)
        {
            string p = "Assets/Game/Fighters/h_" + id + "_" + id; Texture2D c = new(2, 2), m = new(2, 2); c.LoadImage(File.ReadAllBytes(p + "_tex.jpg")); m.LoadImage(File.ReadAllBytes(p + "_mat.png")); int k = 2; W = c.width / k; H = c.height / k; var a = c.GetPixels32(); var b = m.GetPixels32(); int cw = c.width, mw = m.width, mh = m.height; var l = new float[W * H]; keep = new float[W * H];
            for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { float s = 0; for (int j = 0; j < k; j++) for (int i = 0; i < k; i++) { var q = a[(y * k + j) * cw + x * k + i]; s += q.r * .3f + q.g * .59f + q.b * .11f; } l[y * W + x] = Mathf.Log(8 + s / (k * k)); var z = b[y * mh / H * mw + x * mw / W]; keep[y * W + x] = 1 - Mathf.Clamp01((z.r + z.b) / 255f * 1.6f); }
            Object.DestroyImmediate(c); Object.DestroyImmediate(m); float[] f = Blur(l, W, H, 2), g = Blur(l, W, H, 14), far = Blur(l, W, H, 40), o = new float[W * H]; var mask = Blur(keep, W, H, 4); for (int i = 0; i < o.Length; i++) { float q = (f[i] - g[i]) * 2.2f + (g[i] - far[i]) * 2.6f; o[i] = q / (1 + Mathf.Abs(q)) * Mathf.Clamp01(mask[i] * 2 - 1); } return o;
        }
        static float[] Blur(float[] s, int W, int H, int r)
        {
            var a = (float[])s.Clone(); var b = new float[a.Length]; for (int pass = 0; pass < 3; pass++)
            {
                for (int y = 0; y < H; y++) { float q = 0; for (int x = -r; x <= r; x++) q += a[y * W + Mathf.Clamp(x, 0, W - 1)]; for (int x = 0; x < W; x++) { b[y * W + x] = q / (2 * r + 1); q += a[y * W + Mathf.Min(W - 1, x + r + 1)] - a[y * W + Mathf.Max(0, x - r)]; } }
                for (int x = 0; x < W; x++) { float q = 0; for (int y = -r; y <= r; y++) q += b[Mathf.Clamp(y, 0, H - 1) * W + x]; for (int y = 0; y < H; y++) { a[y * W + x] = q / (2 * r + 1); q += b[Mathf.Min(H - 1, y + r + 1) * W + x] - b[Mathf.Max(0, y - r) * W + x]; } }
            }
            return a;
        }
    }
}
