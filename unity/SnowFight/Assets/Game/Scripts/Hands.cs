using UnityEngine;

namespace SnowFight
{
    /// Both hands of one fighter: works out once how the fingers close around a snowball, then holds, tosses and packs it.
    public class Hands
    {
        public const float Small = .043f, Big = .052f;      // radius of a loose and of a tightly packed snowball
        public class Side { public Transform upper, lower, hand; public Transform[] joint = new Transform[15]; public Quaternion[] loose = new Quaternion[15], small = new Quaternion[15], big = new Quaternion[15]; public Vector3 cSmall, cBig, fingers, palm; }
        public readonly Side right, left;
        static readonly string[] Names = { "thumb", "index", "middle", "ring", "pinky" };

        public Hands(Animator an)
        {
            right = Make(an, HumanBodyBones.RightUpperArm, HumanBodyBones.RightLowerArm, HumanBodyBones.RightHand, "r"); left = Make(an, HumanBodyBones.LeftUpperArm, HumanBodyBones.LeftLowerArm, HumanBodyBones.LeftHand, "l");
        }
        static Side Make(Animator an, HumanBodyBones u, HumanBodyBones l, HumanBodyBones h, string end)
        {
            var s = new Side { upper = an.GetBoneTransform(u), lower = an.GetBoneTransform(l), hand = an.GetBoneTransform(h) };
            foreach (var t in s.hand.GetComponentsInChildren<Transform>()) for (int f = 0; f < 5; f++) for (int j = 0; j < 3; j++) if (t.name == $"{Names[f]}_0{j + 1}_{end}") s.joint[f * 3 + j] = t;
            for (int i = 0; i < 15; i++) { if (!s.joint[i]) { Debug.LogError("finger missing " + i + end); return s; } s.loose[i] = s.joint[i].localRotation; }
            Vector3 at = s.hand.position, f1 = s.joint[6].position - at, across = s.joint[3].position - s.joint[12].position; var palm = Vector3.Cross(f1, across).normalized * (end == "r" ? 1 : -1); float size = f1.magnitude;
            s.fingers = s.hand.InverseTransformDirection(f1.normalized); s.palm = s.hand.InverseTransformDirection(palm);
            for (int k = 0; k < 2; k++)
            {
                float r = k == 0 ? Small : Big, skin = size * .1f; var c = at + f1 * .93f + across.normalized * size * .08f + palm * (r + size * .13f);
                for (int f = 0; f < 5; f++) for (int j = 0; j < 3; j++)
                {
                    var b = s.joint[f * 3 + j]; var p = b.position; var seg = (j < 2 ? s.joint[f * 3 + j + 1].position : p + (p - s.joint[f * 3 + 1].position) * .85f) - p;
                    var axis = Vector3.Cross(seg, f == 0 ? c - p : palm).normalized; float most = f == 0 ? 42 : j == 0 ? 62 : j == 1 ? 72 : 45, best = f == 0 ? -10 : -25;
                    for (float a = best; a <= most; a += 1.5f) { var q = Quaternion.AngleAxis(a, axis) * seg; float t = Mathf.Clamp01(Vector3.Dot(c - p, q) / q.sqrMagnitude); if ((p + q * Mathf.Max(t, .5f) - c).magnitude < r + skin) break; best = a; }
                    b.rotation = Quaternion.AngleAxis(best, axis) * b.rotation;
                }
                for (int i = 0; i < 15; i++) { (k == 0 ? s.small : s.big)[i] = s.joint[i].localRotation; s.joint[i].localRotation = s.loose[i]; }
                if (k == 0) s.cSmall = s.hand.InverseTransformPoint(c); else s.cBig = s.hand.InverseTransformPoint(c);
            }
            return s;
        }
        public static Vector3 Ball(Side s, float full) => s.hand.TransformPoint(Vector3.Lerp(s.cSmall, s.cBig, full));
        /// Fingers: weight over the clip, how far closed, how big the ball is.
        public static void Close(Side s, float weight, float closed, float full)
        {
            if (weight <= 0 || !s.joint[0]) return;
            for (int i = 0; i < 15; i++) s.joint[i].localRotation = Quaternion.Slerp(s.joint[i].localRotation, Quaternion.SlerpUnclamped(s.loose[i], Quaternion.Slerp(s.small[i], s.big[i], full), closed), weight);
        }
        /// Puts the middle of the held ball at a place, with the palm and fingers facing where asked. The forearm shares the twist, so the wrist never breaks.
        public static void Reach(Side s, Vector3 ball, Vector3 fingers, Vector3 palm, float full, float w, Vector3 elbow = default)
        {
            if (w <= 0) return; var rot = Quaternion.LookRotation(fingers, palm) * Quaternion.Inverse(Quaternion.LookRotation(s.fingers, s.palm)); rot = Quaternion.Slerp(s.hand.rotation, rot, w);
            var to = ball - rot * Vector3.Scale(Vector3.Lerp(s.cSmall, s.cBig, full), s.hand.lossyScale); to = Vector3.Lerp(s.hand.position, to, w);
            Vector3 a = s.upper.position, b = s.lower.position, c = s.hand.position; float l1 = (b - a).magnitude, l2 = (c - b).magnitude, d = Mathf.Clamp((to - a).magnitude, Mathf.Abs(l1 - l2) + .01f, (l1 + l2) * .995f);
            var axis = Vector3.Cross(b - a, c - b); if (axis.sqrMagnitude < 1e-7f) axis = s.upper.right; axis.Normalize();
            float now = Vector3.Angle(a - b, c - b), want = Mathf.Acos(Mathf.Clamp((l1 * l1 + l2 * l2 - d * d) / (2 * l1 * l2), -1, 1)) * Mathf.Rad2Deg; s.lower.rotation = Quaternion.AngleAxis(now - want, axis) * s.lower.rotation;
            s.upper.rotation = Quaternion.FromToRotation(s.hand.position - a, to - a) * s.upper.rotation;
            if (elbow != default) { var line = (to - a).normalized; float off = Vector3.SignedAngle(Vector3.ProjectOnPlane(s.lower.position - a, line), Vector3.ProjectOnPlane(elbow, line), line); s.upper.rotation = Quaternion.AngleAxis(off * w, line) * s.upper.rotation; }   // which way the elbow points
            var along = (s.hand.position - s.lower.position).normalized; var turn = rot * Quaternion.Inverse(s.hand.rotation); if (turn.w < 0) turn = new Quaternion(-turn.x, -turn.y, -turn.z, -turn.w);
            float twist = 2 * Mathf.Atan2(Vector3.Dot(new Vector3(turn.x, turn.y, turn.z), along), turn.w) * Mathf.Rad2Deg; twist = Mathf.DeltaAngle(0, twist); s.lower.rotation = Quaternion.AngleAxis(twist * .7f, along) * s.lower.rotation; s.hand.rotation = rot;
        }
        /// A hand-packed snowball: not quite round, with pressed flats and crumbs.
        public static Mesh Snowball(Mesh sphere)
        {
            var m = Object.Instantiate(sphere); m.name = "snowball"; var v = m.vertices; var n = new Vector3[v.Length]; for (int i = 0; i < v.Length; i++) { var d = v[i].normalized; v[i] = At(d); Vector3 t = Vector3.Cross(d, Mathf.Abs(d.y) < .9f ? Vector3.up : Vector3.right).normalized, u = Vector3.Cross(d, t); n[i] = Vector3.Cross(At((d + t * .06f).normalized) - v[i], At((d + u * .06f).normalized) - v[i]).normalized; if (Vector3.Dot(n[i], d) < 0) n[i] = -n[i]; }
            m.vertices = v; m.normals = n; m.RecalculateBounds(); m.RecalculateTangents(); return m;
            static float N(Vector3 p) => (Mathf.PerlinNoise(p.x + 7.3f, p.y + 3.1f) + Mathf.PerlinNoise(p.y + 11.7f, p.z + 5.9f) + Mathf.PerlinNoise(p.z + 2.3f, p.x + 9.1f)) / 3 - .47f;
            static Vector3 At(Vector3 d) => d * (.5f * (1 + N(d * 1.3f) * .22f + N(d * 3.4f) * .16f));
        }
    }
}
