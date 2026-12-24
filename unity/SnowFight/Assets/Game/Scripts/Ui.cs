using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace SnowFight
{
    /// Small kit every screen is built from: pine-green cloth with a stitched edge, red enamel buttons with snow on top, knitted bands and strings of bulbs, and one place that handles taps.
    public class Follow : MonoBehaviour { public Image shadow; void OnEnable() { if (shadow) shadow.enabled = true; } void OnDisable() { if (shadow) shadow.enabled = false; } }
    public class Ui : MonoBehaviour
    {
        public static readonly Color Gold = new(1, .80f, .42f), Ink = new(.014f, .098f, .080f, .88f), Line = new(.96f, .90f, .76f, .20f), Thread = new(.96f, .90f, .76f, .42f), Cream = new(.98f, .94f, .85f), Red = new(.74f, .09f, .11f), Soft = new(.88f, .90f, .84f, .82f), Blue = new(.36f, .75f, 1), Foe = new(1, .42f, .42f);
        public Canvas canvas; protected GameAssets assets; protected Fx fx; public float Px => 1 / canvas.scaleFactor; public static float Wide = 1600, Tall = 720;
        class Tap { public RectTransform r; public Action act; public float press; } readonly List<Tap> taps = new(); Tap held; int heldId;
        protected static Sprite frost, soft; static Sprite round, edge, stitch, disc, ring, fade, side, band; static readonly Dictionary<string, Texture2D> icons = new();

        protected void Make(GameAssets a, Fx f, int order)
        {
            assets = a; fx = f; canvas = gameObject.AddComponent<Canvas>(); canvas.renderMode = RenderMode.ScreenSpaceOverlay; canvas.sortingOrder = order;
            var cs = gameObject.AddComponent<CanvasScaler>(); cs.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize; cs.referenceResolution = new Vector2(1600, 720); cs.matchWidthOrHeight = 1; if (Screen.width < Screen.height * 1.75f) { cs.referenceResolution = new Vector2(1260, 720); cs.matchWidthOrHeight = 0; Wide = 1260; Tall = 1260f * Screen.height / Screen.width; } else { Wide = 720f * Screen.width / Screen.height; Tall = 720; }      // tablets and unfolded phones: fit the width instead
            if (round) return; stitch = Cut("stitch", 32, true); round = Shape(64, 24, (d, v) => Mathf.Clamp01(.5f - d)); edge = Shape(64, 24, (d, v) => Mathf.Clamp01(.5f - d) * Mathf.Clamp01(d + 2.5f)); disc = Shape(128, 0, (d, v) => Mathf.Clamp01(.5f - d), 63); ring = Shape(128, 0, (d, v) => Mathf.Clamp01(.5f - d) * Mathf.Clamp01(d + 7), 63); fade = Shape(64, 24, (d, v) => Mathf.Clamp01(.5f - d) * Mathf.Pow(v, 1.6f)); side = Strip(x => Mathf.Pow(1 - x, 1.5f)); { var t = new Texture2D(64, 64, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp }; var px = new Color32[4096]; for (int i = 0; i < 4096; i++) { float x = Mathf.Abs(i % 64 - 31.5f) / 31.5f, y = Mathf.Abs(i / 64 - 31.5f) / 31.5f, d = Mathf.Pow(Mathf.Pow(x, 3) + Mathf.Pow(y, 3), 1 / 3f); px[i] = new Color(1, 1, 1, Mathf.Pow(Mathf.Clamp01((d - .45f) / .65f), 1.7f)); } t.SetPixels32(px); t.Apply(false, true); frost = Sprite.Create(t, new Rect(0, 0, 64, 64), Vector2.one * .5f); }
            soft = Shape(128, 0, (d, v) => Mathf.Pow(Mathf.Clamp01(-d / 62), 2.2f), 63); band = Strip(x => Mathf.Pow(Mathf.Sin(x * Mathf.PI), 1.3f));
        }
        static Texture2D Art(string n) { if (!icons.TryGetValue(n, out var t) || !t) icons[n] = t = Resources.Load<Texture2D>("ui/" + n); return t; }
        static Sprite Cut(string n, float border, bool full = false) { var t = Art(n); return Sprite.Create(t, new Rect(0, 0, t.width, t.height), Vector2.one * .5f, 100, 0, SpriteMeshType.FullRect, Vector4.one * border); }
        static Sprite Strip(Func<float, float> alpha)
        {
            var t = new Texture2D(128, 4, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp }; var px = new Color32[512]; for (int i = 0; i < 512; i++) px[i] = new Color(1, 1, 1, alpha((i % 128 + .5f) / 128)); t.SetPixels32(px); t.Apply(false, true); return Sprite.Create(t, new Rect(0, 0, 128, 4), Vector2.one * .5f);
        }
        // rounded box drawn from its distance to the edge, stretched without blurring its corners
        static Sprite Shape(int n, int border, Func<float, float, float> alpha, float radius = 20)
        {
            var t = new Texture2D(n, n, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp }; var px = new Color32[n * n]; float h = n * .5f - 1;
            for (int i = 0; i < px.Length; i++) { float x = Mathf.Abs(i % n + .5f - n * .5f) - h + radius, y = Mathf.Abs(i / n + .5f - n * .5f) - h + radius; float d = new Vector2(Mathf.Max(x, 0), Mathf.Max(y, 0)).magnitude + Mathf.Min(Mathf.Max(x, y), 0) - radius; px[i] = new Color(1, 1, 1, alpha(d, (i / n) / (n - 1f))); }
            t.SetPixels32(px); t.Apply(false, true); return Sprite.Create(t, new Rect(0, 0, n, n), Vector2.one * .5f, 100, 0, SpriteMeshType.FullRect, Vector4.one * border);
        }

        // ---- pieces ----
        protected static T Add<T>(Transform on, Vector2 anchor, Vector2 pos, Vector2 size) where T : Graphic
        { var g = new GameObject(typeof(T).Name, typeof(T)); g.transform.SetParent(on, false); var c = g.GetComponent<T>(); c.raycastTarget = false; var r = c.rectTransform; r.anchorMin = r.anchorMax = anchor; r.anchoredPosition = pos; r.sizeDelta = size; return c; }
        protected static Image Flat(Transform on, Vector2 a, Vector2 p, Vector2 s, Color c) { var i = Add<Image>(on, a, p, s); i.color = c; return i; }
        protected static Image Box(Transform on, Vector2 a, Vector2 p, Vector2 s, Color c) { var i = Flat(on, a, p, s, c); i.sprite = round; i.type = Image.Type.Sliced; return i; }
        protected static Image Rim(Transform on, Color c) { var i = Flat(on, default, default, default, c); i.sprite = edge; i.type = Image.Type.Sliced; Fill(i.rectTransform); return i; }
        protected static Image Dot(Transform on, Vector2 a, Vector2 p, float s, Color c) { var i = Flat(on, a, p, Vector2.one * s, c); i.sprite = disc; return i; }
        protected static Image Ring(Transform on, Vector2 a, Vector2 p, float s, Color c) { var i = Flat(on, a, p, Vector2.one * s, c); i.sprite = ring; return i; }
        protected static Image Dial(Image i) { i.type = Image.Type.Filled; i.fillMethod = Image.FillMethod.Radial360; i.fillOrigin = 2; return i; }
        protected static Image Glass(Transform on, Vector2 a, Vector2 p, Vector2 s) { var i = Box(on, a, p, s, Ink); Sew(i.transform, Thread); return i; }
        /// A stitched seam just inside the edge.
        protected static Image Sew(Transform on, Color c) { var i = Flat(on, default, default, default, c); i.sprite = stitch; i.type = Image.Type.Tiled; i.pixelsPerUnitMultiplier = 1.7f; i.fillCenter = false; Fill(i.rectTransform); i.rectTransform.offsetMin = Vector2.one * -3; i.rectTransform.offsetMax = Vector2.one * 3; return i; }
        /// Snow that settled on the upper edge.
        protected static void Snowed(RectTransform on, float width, int kind = 0, float h = 34) { var g = Pic(on, kind == 0 ? "snow_a" : "snow_b", new Vector2(.5f, 1), new Vector2(0, -h * .5f + h * .24f), new Vector2(width + 6, h), Color.white); float use = Mathf.Clamp(width / (h * 8), .25f, 1); g.uvRect = new Rect(0, 0, 1, 1); if (use < .7f) g.uvRect = new Rect(0, 0, 1, 1); }
        /// The knitted band, as wide as you like: whole stitches only.
        protected static RawImage Knit(Transform on, Vector2 a, Vector2 p, Vector2 s) { var i = Pic(on, "knit", a, p, s, Color.white); i.uvRect = new Rect(0, 0, s.x / (s.y * 512f / 252f), 1); return i; }
        /// Only the zigzag edge of the pattern, for thin trims.
        protected static RawImage Trim(Transform on, Vector2 a, Vector2 p, Vector2 s) { var i = Pic(on, "knit", a, p, s, Color.white); i.uvRect = new Rect(0, 16 / 21f, s.x / (s.y * 512f / 60), 5 / 21f); return i; }
        protected static void Safe(RectTransform r) { var s = Screen.safeArea; r.anchorMin = new Vector2(s.xMin / Screen.width, 0); r.anchorMax = new Vector2(s.xMax / Screen.width, 1); r.offsetMin = r.offsetMax = default; }
        protected bool Idle => held == null;
        protected Text Fold(Text t, float width, float height) { t.horizontalOverflow = HorizontalWrapMode.Wrap; t.rectTransform.sizeDelta = new Vector2(width, height); t.lineSpacing = .92f; return t; }

        // ---- a string of bulbs, each with its own slow flicker ----
        class Bulb { public Image glow; public RawImage glass; public Color c; public float at; } readonly List<Bulb> bulbs = new(); static readonly Color[] Bulbs = { new(1, .74f, .34f), new(1, .30f, .22f), new(1, .74f, .34f), new(.36f, .86f, .48f), new(1, .74f, .34f), new(.38f, .66f, 1) };
        protected void Lights(Transform on, float width, float y, int spans, float sag, int each, float size = 26)
        {
            var wire = new Color(.05f, .08f, .06f, .95f); float w = width / spans; for (int s = 0; s < spans; s++) for (int k = 0; k < each; k++)
                {
                    float U(float u) => 4 * u * (1 - u) * -sag; float x0 = -width / 2 + w * (s + k / (float)each), x1 = x0 + w / each, y0 = y + U(k / (float)each), y1 = y + U((k + 1) / (float)each); var d = new Vector2(x1 - x0, y1 - y0); var seg = Flat(on, new Vector2(.5f, 1), new Vector2((x0 + x1) / 2, (y0 + y1) / 2), new Vector2(d.magnitude + 1, 2.5f), wire); seg.rectTransform.localRotation = Quaternion.Euler(0, 0, Mathf.Atan2(d.y, d.x) * Mathf.Rad2Deg);
                    int q = s * each + k; var c = Bulbs[q % Bulbs.Length]; var at = new Vector2((x0 + x1) / 2, (y0 + y1) / 2 - size * .5f); var gl = Dot(on, new Vector2(.5f, 1), at, size * 3.4f, c); gl.sprite = soft; float tilt = Mathf.Sin(q * 2.4f) * 9; var g = Pic(on, "bulb", new Vector2(.5f, 1), at, Vector2.one * size, c); var cap = Pic(on, "cap", new Vector2(.5f, 1), at, Vector2.one * size, Color.white); g.rectTransform.localRotation = cap.rectTransform.localRotation = Quaternion.Euler(0, 0, tilt); bulbs.Add(new Bulb { glow = gl, glass = g, c = c, at = q * 1.7f });
                }
        }
        protected void Twinkle() { float t = Time.unscaledTime; foreach (var b in bulbs) { float k = .72f + .28f * Mathf.Sin(t * 1.3f + b.at) * Mathf.Sin(t * .7f + b.at * 2.3f); b.glow.color = new Color(b.c.r, b.c.g, b.c.b, .34f * k); b.glass.color = Color.Lerp(b.c * .55f, Color.Lerp(b.c, Color.white, .35f), k) + new Color(0, 0, 0, 1); } }
        protected static Image Side(Transform on, Vector2 a, Vector2 p, Vector2 s, Color c) { var i = Flat(on, a, p, s, c); i.sprite = side; return i; }
        protected static Image Band(Transform on, Vector2 a, Vector2 p, Vector2 s, Color c) { var i = Flat(on, a, p, s, c); i.sprite = band; return i; }
        protected static RectTransform Fill(RectTransform r) { r.anchorMin = default; r.anchorMax = Vector2.one; r.offsetMin = r.offsetMax = default; return r; }
        protected static RawImage Pic(Transform on, string n, Vector2 a, Vector2 p, Vector2 s, Color c) { var i = Add<RawImage>(on, a, p, s); i.texture = Art(n); i.color = c; return i; }
        protected Text Txt(Transform on, string s, Vector2 a, Vector2 p, int size, Color c, TextAnchor al = TextAnchor.MiddleCenter, bool big = false, float width = 600)
        {
            if (big) size = Mathf.RoundToInt(size * .8f);
            var t = Add<Text>(on, a, p, new Vector2(width, size * 1.4f)); t.font = big ? assets.big : assets.small; t.fontSize = size; t.alignment = al; t.text = s; t.color = c; t.horizontalOverflow = HorizontalWrapMode.Overflow; t.verticalOverflow = VerticalWrapMode.Overflow;
            float x = al is TextAnchor.MiddleLeft or TextAnchor.UpperLeft ? 0 : al is TextAnchor.MiddleRight or TextAnchor.UpperRight ? 1 : .5f; t.rectTransform.pivot = new Vector2(x, .5f); return t;
        }
        protected static Text Lift(Text t) { var o = t.gameObject.AddComponent<Shadow>(); o.effectColor = new Color(0, .02f, .08f, .55f); o.effectDistance = new Vector2(0, -2); return t; }
        protected RectTransform Layer(string n) { var g = new GameObject(n, typeof(RectTransform), typeof(CanvasGroup)); g.transform.SetParent(transform, false); return Fill(g.GetComponent<RectTransform>()); }
        protected Image Press(Transform on, string s, Vector2 a, Vector2 p, Vector2 size, int font, Action act)
        {
            var sh = Box(on, a, p + new Vector2(0, -6), size, new Color(.28f, .02f, .04f)); var i = Box(on, a, p, size, Red); i.gameObject.AddComponent<Follow>().shadow = sh; var g = Flat(i.transform, default, default, default, new Color(1, .36f, .26f, .34f)); g.sprite = fade; g.type = Image.Type.Sliced; Fill(g.rectTransform); Sew(i.transform, new Color(1, .93f, .78f, .75f)); Lift(Txt(i.transform, s, Vector2.one * .5f, new Vector2(0, -font * .02f - 3), font, Cream, TextAnchor.MiddleCenter, true)); Snowed(i.rectTransform, size.x, size.y > 100 ? 0 : 1, Mathf.Clamp(size.y * .36f, 24, 42)); On(i.rectTransform, act); return i;
        }

        // test runs can press things by themselves: -click "2:1330,240;4:..." means second 2, at that point of a 1600x720 screen
        static List<(float t, Vector2 p)> script; static int step; static bool pressed;
        static bool Script(out bool down, out bool up, out Vector2 at)
        {
            down = up = false; at = default; if (script == null) { script = new(); var a = Environment.GetCommandLineArgs(); int i = Array.IndexOf(a, "-click"); if (i >= 0) foreach (var c in a[i + 1].Split(';')) { var q = c.Split(':', ','); script.Add((int.Parse(q[0]), new Vector2(int.Parse(q[1]) * Screen.width / 1600f, (720 - int.Parse(q[2])) * Screen.height / 720f))); } }
            if (step >= script.Count) return false; at = script[step].p; float t = Time.realtimeSinceStartup - script[step].t; if (t < 0) return true; if (!pressed) pressed = down = true; else if (t > .15f) { up = true; pressed = false; step++; } return true;
        }
        // ---- taps: press shrinks a little, letting go on the same thing does it ----
        protected void On(RectTransform r, Action a) => taps.Add(new Tap { r = r, act = a });
        protected static bool Over(RectTransform r, Vector2 p) => r.gameObject.activeInHierarchy && RectTransformUtility.RectangleContainsScreenPoint(r, p);
        protected void Taps(float dt)
        {
            bool down, up; Vector2 at; if (Script(out down, out up, out at)) { } else if (Input.touchCount > 0) { var t = Input.GetTouch(0); down = t.phase == TouchPhase.Began; up = t.phase is TouchPhase.Ended or TouchPhase.Canceled; at = t.position; } else { down = Input.GetMouseButtonDown(0); up = Input.GetMouseButtonUp(0); at = Input.mousePosition; }
            if (down) for (int i = taps.Count - 1; i >= 0; i--) if (Over(taps[i].r, at)) { held = taps[i]; break; }
            foreach (var t in taps) { float to = t == held ? 1 : 0; if (t.press == to) continue; t.press = Mathf.MoveTowards(t.press, to, dt * 12); t.r.localScale = Vector3.one * (1 - .05f * t.press); }
            if (up && held != null) { var h = held; held = null; if (Over(h.r, at)) { fx.Ui("click", 0, .5f); fx.Buzz(8, 60); h.act(); } }
        }
    }
}
