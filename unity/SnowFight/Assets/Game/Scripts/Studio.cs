using System.IO;
using UnityEngine;

namespace SnowFight
{
    /// Close-up check of the movement: plays one scripted routine at an even pace and photographs it. Started with -studio <folder> <front|side|back>.
    public class Studio
    {
        public const float Dt = 1 / 60f; readonly string dir, view; int frame, shot; bool hit1, hit2, down;
        public Studio(string dir, string view) { this.dir = dir; this.view = view; Time.captureDeltaTime = Dt; Directory.CreateDirectory(dir); }
        float T => frame * Dt - (view == "clip" ? .5f : 3.2f);
        public Cmd Command()
        {
            float t = T; var c = new Cmd { yaw = 0, aimAt = new Vector3(0, 2, 200) };
            if (view == "clip") return c; c.fire = t is > .6f and < 1.5f or > 3f and < 3.6f or > 5.6f and < 6.2f; c.move = t is > 2.2f and < 3.9f ? new Vector2(0, 1) : t is > 4.1f and < 4.7f ? new Vector2(-1, 0) : default; c.dash = t is > 4.1f and < 4.12f; c.slide = t is > 5.1f and < 5.12f or > 6.4f and < 6.42f; return c;
        }
        public void After(FighterView v, Camera cam)
        {
            float t = T; if (view == "clip")
            {
                v.testThrow = Mathf.Clamp01(t / 2); var l = v.transform.InverseTransformPoint(v.hand.position); if (t > 0) Debug.Log($"CLIP {v.testThrow:0.000} right {l.x:0.00} up {l.y:0.00} front {l.z:0.00}"); if (t > 2) Application.Quit();
            }
            else if (t > 6.6f && !hit1) { hit1 = true; v.Hit(Vector3.back, 45, false, v.BodyAt + new Vector3(.06f, .25f, .2f)); } if (t > 7.3f && !hit2) { hit2 = true; v.Hit(new Vector3(.7f, 0, -.7f), 60, true, v.BodyAt + new Vector3(-.05f, .65f, .15f)); } if (t > 8 && !down) { down = true; var b = v.body; b.vel = new Vector3(0, 3.6f, -6); b.grounded = false; b.down = Sim.DownTime; v.KnockDown(b.vel); }
            var at = v.BodyAt + Vector3.up * .05f; var off = view == "front" ? new Vector3(.75f, .25f, 2.3f) : view != "back" ? new Vector3(2.4f, .15f, .3f) : new Vector3(.75f, .55f, -2.3f); cam.fieldOfView = 48; if (view == "hand") { at = Vector3.Lerp(v.Palm, v.BodyAt + new Vector3(.1f, .1f, .2f), .25f); off = new Vector3(.28f, .16f, .52f); } if (view == "palm") { at = v.Palm; off = new Vector3(-.3f, .24f, .32f); } if (view == "face") { at = v.Head.position + Vector3.up * .08f; float o = Mathf.Sin(t * 1.3f) * .55f; off = new Vector3(Mathf.Sin(o), .03f, Mathf.Cos(o)) * .72f; } cam.transform.position = at + off; cam.transform.LookAt(at);
            if (down && (t < 8.25f || frame % 6 == 0)) Debug.Log($"FALL {t:0.00} body {v.body.pos.y:0.00} hips {v.BodyAt.y:0.00} off {new Vector2(v.BodyAt.x - v.body.pos.x, v.BodyAt.z - v.body.pos.z).magnitude:0.00}"); if (frame++ % (view == "clip" ? 5 : 6) == 0 && t > (view == "clip" ? 0 : -1.4f)) ScreenCapture.CaptureScreenshot(Path.Combine(dir, $"{view}{shot++:000}.png")); if (t > (view is "hand" or "palm" or "face" ? 2.4f : 10.4f)) Application.Quit();
        }
    }
}
