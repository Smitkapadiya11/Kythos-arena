using System.Collections.Generic;
using System.IO;
using UnityEngine;

namespace SnowFight.EditorTools
{
    /// Grows locks of hair and tufts of fur out of a fighter's smooth shell. Colours come from the strands painted on the character sheet.
    public static class Hair
    {
        struct Tri { public Vector3 a, b, c; public Vector2 ua, ub, uc; }
        struct Hit { public Vector3 p, n; public Vector2 uv; public float d; }
        public static void Grow(GameObject g, string id, Material m, System.Func<Mesh, string, Mesh> save)
        {
            var an = g.GetComponent<Animator>(); var sk = g.GetComponentInChildren<SkinnedMeshRenderer>(); var baked = new Mesh(); sk.BakeMesh(baked, true); var M = sk.transform.localToWorldMatrix; var v = baked.vertices; var uv = baked.uv; var tr = baked.triangles; for (int i = 0; i < v.Length; i++) v[i] = M.MultiplyPoint3x4(v[i]);
            Texture2D Pic(string n) { var t = new Texture2D(2, 2); t.LoadImage(File.ReadAllBytes("Assets/Game/Fighters/" + n)); return t; } var mat = Pic($"h_{id}_{id}_mat.png"); var tex = Pic($"h_{id}_{id}_tex.jpg");
            var head = an.GetBoneTransform(HumanBodyBones.Head); float size = head.position.y / 1.6445f; var C = head.position + Vector3.up * .095f * size + Vector3.forward * .02f * size; bool nova = id == "glimmer"; Random.InitState(7);
            var near = new List<Tri>(); for (int i = 0; i < tr.Length; i += 3) { var t = new Tri { a = v[tr[i]], b = v[tr[i + 1]], c = v[tr[i + 2]], ua = uv[tr[i]], ub = uv[tr[i + 1]], uc = uv[tr[i + 2]] }; if ((t.a - C).magnitude < .42f * size) near.Add(t); }
            bool Cast(Vector3 from, Vector3 dir, bool far, out Hit h)
            {
                h = new Hit { d = far ? 0 : 9 }; bool ok = false;
                foreach (var t in near)
                {
                    Vector3 e1 = t.b - t.a, e2 = t.c - t.a, p = Vector3.Cross(dir, e2); float det = Vector3.Dot(e1, p); if (Mathf.Abs(det) < 1e-12f) continue; var s = from - t.a; float u = Vector3.Dot(s, p) / det; if (u < 0 || u > 1) continue; var q = Vector3.Cross(s, e1); float w = Vector3.Dot(dir, q) / det; if (w < 0 || u + w > 1) continue; float d = Vector3.Dot(e2, q) / det;
                    if (d <= .01f || (far ? d <= h.d || d > .2f * size : d >= h.d)) continue; ok = true; h.d = d; h.p = from + dir * d; h.n = Vector3.Cross(e1, e2).normalized; h.uv = t.ua * (1 - u - w) + t.ub * u + t.uc * w;
                }
                if (ok && Vector3.Dot(h.n, dir) < 0) h.n = -h.n; return ok;
            }
            List<Vector3> P = new(), N = new(); List<Vector2> U = new(); List<int> T = new();
            void Lock(Vector3 p, Vector3 d, Vector3 n, float len, float wide, System.Func<Vector3, Vector3> flow, float bend, float off, Rect patch, float curl)
            {
                const int K = 5; float u0 = Random.Range(patch.xMin, patch.xMax), du = wide * .16f / size; int s0 = P.Count; var turn = Random.Range(-curl, curl);
                for (int k = 0; k <= K; k++)
                {
                    float t = k / (float)K; if (Cast(C, (p - C).normalized, true, out var h) && off > 0) { float min = h.d + off * size * (.35f + t); if ((p - C).magnitude < min) p = C + (p - C).normalized * min; n = Vector3.Slerp(n, (p - C).normalized, .5f); }
                    var side = Vector3.Cross(d, n).normalized; float w = wide * size * .5f * Mathf.Sqrt(Mathf.Max(0, 1 - t * t)) * (.75f + .5f * t * (1 - t)); if (k == K) w = .0004f; var up = Vector3.Cross(side, d).normalized; if (Vector3.Dot(up, n) < 0) up = -up;
                    P.Add(p - side * w); P.Add(p + up * w * .45f); P.Add(p + side * w); N.Add((up - side * .75f).normalized); N.Add(up); N.Add((up + side * .75f).normalized); float vv = Mathf.Lerp(patch.yMax, patch.yMin, t); U.Add(new Vector2(u0 - du, vv)); U.Add(new Vector2(u0, vv)); U.Add(new Vector2(u0 + du, vv));
                    if (k < K) { int a = s0 + k * 3; T.AddRange(new[] { a, a + 1, a + 3, a + 1, a + 4, a + 3, a + 1, a + 2, a + 4, a + 2, a + 5, a + 4 }); }
                    d = (Quaternion.AngleAxis(turn, up) * d + flow(p) * bend).normalized; p += d * (len * size / K);
                }
            }
            void Finish(string n, Transform bone)
            {
                var ms = new Mesh { name = n }; var p = new Vector3[P.Count]; var nn = new Vector3[P.Count]; for (int i = 0; i < p.Length; i++) { p[i] = bone.InverseTransformPoint(P[i]); nn[i] = bone.InverseTransformDirection(N[i]); } ms.vertices = p; ms.normals = nn; ms.uv = U.ToArray(); ms.triangles = T.ToArray(); ms.RecalculateTangents(); ms.RecalculateBounds();
                var o = new GameObject(n, typeof(MeshFilter), typeof(MeshRenderer)); o.transform.SetParent(bone, false); o.GetComponent<MeshFilter>().sharedMesh = save(ms, $"Made/{id}_{n}.asset"); o.GetComponent<MeshRenderer>().sharedMaterial = m; Debug.Log($"HAIR {id} {n} {T.Count / 3} triangles"); P.Clear(); N.Clear(); U.Clear(); T.Clear();
            }

            // hair: strands painted on the back of the head
            var strands = new Rect(1452 / 3072f, 1 - (nova ? 262 : 235) / 2048f, 168 / 3072f, (nova ? 190 : 130) / 2048f); var crown = C + new Vector3(nova ? 0 : .015f, .13f, -.05f) * size;
            int want = nova ? 330 : 420; for (int i = 0; i < want; i++)
            {
                float y = 1 - (i + .5f) / want * 1.45f, r = Mathf.Sqrt(1 - y * y), ang = i * 2.39996f + Random.Range(-.1f, .1f); var dir = new Vector3(Mathf.Cos(ang) * r, y, Mathf.Sin(ang) * r); if (!Cast(C, dir, true, out var h)) continue;
                if (mat.GetPixelBilinear(h.uv.x, h.uv.y).b < .5f) continue; var q = (h.p - C) / size; var away = Vector3.ProjectOnPlane(h.p - crown, h.n).normalized;
                if (nova)
                {
                    if (q.z > .02f && q.y > .015f && q.y < .098f) continue;                        // the goggles stay clear
                    if (q.z > .055f) continue; System.Func<Vector3, Vector3> fall = p => (Vector3.down * 1.5f + Vector3.ProjectOnPlane(p - crown, (p - C).normalized).normalized * .6f - new Vector3(p.x - C.x, 0, p.z - C.z).normalized * (p.y < C.y - .06f * size ? .55f : 0)).normalized;
                    float len = q.y > .09f ? .06f : Mathf.Clamp(q.y + .125f, .05f, .15f) + Random.Range(-.01f, .016f); Lock(h.p - h.n * .002f, (away + Vector3.down * .3f + h.n * .12f).normalized, h.n, len, Random.Range(.022f, .034f), fall, .55f, .005f, strands, 5);
                }
                else
                {
                    bool front = q.z > .045f && q.y > .03f; float lift = front ? .75f : q.y > .05f ? Random.Range(.35f, .8f) : Random.Range(.05f, .28f); var sweep = new Vector3(front ? .55f : .12f, 0, 0);
                    System.Func<Vector3, Vector3> tousle = p => (Vector3.ProjectOnPlane(p - crown, (p - C).normalized).normalized + sweep * .5f + Vector3.down * (front ? .75f : .45f)).normalized; float len = q.y > .05f ? Random.Range(.055f, .09f) : Random.Range(.026f, .042f);
                    Lock(h.p - h.n * .003f, (away + sweep + h.n * lift + Random.insideUnitSphere * .22f).normalized, h.n, len, Random.Range(.015f, .026f), tousle, front ? .42f : .3f, .004f, strands, 9);
                }
            }
            Finish("hair", head);
            if (!nova) return;

            // fur collar: every bright, colourless spot on the shell around the neck grows a few tufts
            var chest = an.GetBoneTransform(HumanBodyBones.UpperChest) ?? an.GetBoneTransform(HumanBodyBones.Chest); var spots = new List<(Tri t, float area)>(); float all = 0;
            foreach (var t in near) { var c = (t.a + t.b + t.c) / 3; var w = (t.ua + t.ub + t.uc) / 3; var col = tex.GetPixelBilinear(w.x, w.y); Color.RGBToHSV(col, out _, out float sat, out float val); float high = (c.y - head.position.y) / size; if (high > .02f || high < -.2f || sat > .16f || val < .42f || mat.GetPixelBilinear(w.x, w.y).r > .3f) continue; float ar = Vector3.Cross(t.b - t.a, t.c - t.a).magnitude * .5f; all += ar; spots.Add((t, ar)); }
            var axis = new Vector3(head.position.x, 0, head.position.z); var fur = new Rect(0, 0, 0, 0); { float bx = 0, by = 0, best = 0; for (int x = 380; x < 460; x += 6) for (int y = 330; y < 400; y += 6) { var c = tex.GetPixelBilinear(x / 3072f, 1 - y / 2048f); Color.RGBToHSV(c, out _, out float sa, out float va); if (va - sa * 2 > best) { best = va - sa * 2; bx = x; by = y; } } fur = new Rect((bx - 8) / 3072f, 1 - (by + 14) / 2048f, 16 / 3072f, 24 / 2048f); Debug.Log($"FUR {spots.Count} spots, painted at {bx},{by}"); }
            foreach (var (t, ar) in spots) { float n = ar / all * 520; int c = (int)n + (Random.value < n % 1 ? 1 : 0); for (int k = 0; k < c; k++) { float a = Random.value, b = Random.value; if (a + b > 1) { a = 1 - a; b = 1 - b; } var p = t.a + (t.b - t.a) * a + (t.c - t.a) * b; var o = p - axis; o.y = 0; var nn = Vector3.Cross(t.b - t.a, t.c - t.a).normalized; if (Vector3.Dot(nn, o.normalized + Vector3.up * .5f) < 0) nn = -nn; Lock(p - nn * .003f, (nn + Random.insideUnitSphere * .55f).normalized, nn, Random.Range(.022f, .038f), Random.Range(.008f, .013f), _ => Vector3.down, .22f, 0, fur, 14); } }
            if (P.Count > 0) Finish("fur", chest);
        }
    }
}
