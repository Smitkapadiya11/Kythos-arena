using UnityEngine;
using UnityEngine.UI;

namespace SnowFight
{
    /// First thing you see: a photo from the middle of a snowball fight, the name, who made it, and a string of bulbs that lights up while the game loads.
    public class Opening : MonoBehaviour
    {
        const int Bulbs = 11; readonly RawImage[] glass = new RawImage[Bulbs], halo = new RawImage[Bulbs]; readonly RectTransform[] flake = new RectTransform[46]; RawImage photo; CanvasGroup all; float age, done, shown; bool leaving; Font font; float W, H;
        static readonly Color[] Hue = { new(1, .74f, .34f), new(1, .30f, .22f), new(1, .74f, .34f), new(.36f, .86f, .48f), new(1, .74f, .34f), new(.38f, .66f, 1) };
        public bool Enough => age > 2.6f; public void At(float k) => done = Mathf.Max(done, k); public void Leave() => leaving = true;

        T Add<T>(Transform on, Vector2 anchor, Vector2 at, Vector2 size) where T : Graphic { var g = new GameObject("o", typeof(RectTransform)); g.transform.SetParent(on, false); var r = (RectTransform)g.transform; r.anchorMin = r.anchorMax = anchor; r.sizeDelta = size; r.anchoredPosition = at; var c = g.AddComponent<T>(); c.raycastTarget = false; return c; }
        RawImage Pic(string n, Vector2 anchor, Vector2 at, Vector2 size, Color c) { var i = Add<RawImage>(transform, anchor, at, size); i.texture = Resources.Load<Texture2D>("ui/" + n); i.color = c; return i; }
        Text Line(string s, Vector2 anchor, Vector2 at, int size, Color c) { var t = Add<Text>(transform, anchor, at, new Vector2(900, size * 1.5f)); t.font = font; t.fontSize = size; t.text = s; t.color = c; t.alignment = TextAnchor.MiddleCenter; t.horizontalOverflow = HorizontalWrapMode.Overflow; var o = t.gameObject.AddComponent<Shadow>(); o.effectColor = new Color(0, .02f, .04f, .75f); o.effectDistance = new Vector2(0, -2); return t; }

        void Awake()
        {
            var c = gameObject.AddComponent<Canvas>(); c.renderMode = RenderMode.ScreenSpaceOverlay; c.sortingOrder = 50; var cs = gameObject.AddComponent<CanvasScaler>(); cs.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize; cs.referenceResolution = new Vector2(1600, 720); cs.matchWidthOrHeight = 1; all = gameObject.AddComponent<CanvasGroup>(); H = 720; W = 720f * Screen.width / Screen.height; font = Resources.Load<Font>("PatuaOne");
            var mid = Vector2.one * .5f; var back = Add<Image>(transform, mid, default, new Vector2(W + 40, H + 40)); back.color = new Color(.02f, .05f, .08f); photo = Pic("title", mid, default, default, Color.white); if (photo.texture) { float r = photo.texture.width / (float)photo.texture.height; photo.rectTransform.sizeDelta = W / H > r ? new Vector2(W, W / r) : new Vector2(H * r, H); }
            var dark = new Texture2D(1, 32, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp }; for (int i = 0; i < 32; i++) dark.SetPixel(0, i, new Color(.004f, .03f, .035f, Mathf.Pow(1 - i / 31f, 1.4f) * .92f)); dark.Apply(); var low = Add<RawImage>(transform, new Vector2(.5f, 0), new Vector2(0, 105), new Vector2(W + 40, 210)); low.texture = dark;
            for (int i = 0; i < flake.Length; i++) { var f = Pic("flake", default, new Vector2(Random.value * W, Random.value * H), Vector2.one * Random.Range(3f, 11f), new Color(1, 1, 1, Random.Range(.35f, .9f))); flake[i] = f.rectTransform; }
            float tall = W / H < 1.6f ? 250 : 292; Pic("logo", new Vector2(.5f, 1), new Vector2(0, -tall * .5f - 18), new Vector2(tall * 1262 / 743f, tall), Color.white);
            for (int i = 0; i < Bulbs; i++) { float u = i / (Bulbs - 1f); var at = new Vector2((u - .5f) * 440, 92 - 4 * u * (1 - u) * 14); if (i > 0) { float v = (i - 1) / (Bulbs - 1f); var b = new Vector2((v - .5f) * 440, 92 - 4 * v * (1 - v) * 14); var d = at - b; var w = Add<Image>(transform, new Vector2(.5f, 0), (at + b) / 2 + new Vector2(0, 11), new Vector2(d.magnitude + 1, 2.5f)); w.color = new Color(.04f, .07f, .05f); w.rectTransform.localRotation = Quaternion.Euler(0, 0, Mathf.Atan2(d.y, d.x) * Mathf.Rad2Deg); } halo[i] = Pic("flake", new Vector2(.5f, 0), at, Vector2.one * 86, default); glass[i] = Pic("bulb", new Vector2(.5f, 0), at, Vector2.one * 26, Color.gray); Pic("cap", new Vector2(.5f, 0), at, Vector2.one * 26, Color.white); }
            Line("KAPADIYA TECH LABS", new Vector2(.5f, 0), new Vector2(0, 38), 30, new Color(.98f, .94f, .85f));
        }
        void Update()
        {
            float dt = Mathf.Min(Time.unscaledDeltaTime, .05f); age += dt; shown = Mathf.MoveTowards(shown, Mathf.Min(done, age / 2.4f), dt * 1.6f); photo.rectTransform.localScale = Vector3.one * (1.02f + .05f * Mathf.SmoothStep(0, 1, age / 7));
            for (int i = 0; i < Bulbs; i++) { float on = Mathf.Clamp01(shown * (Bulbs + .5f) - i); var c = Hue[i % Hue.Length]; glass[i].color = Color.Lerp(new Color(c.r * .28f, c.g * .28f, c.b * .28f), Color.Lerp(c, Color.white, .4f), on); halo[i].color = new Color(c.r, c.g, c.b, .5f * on * (.9f + .1f * Mathf.Sin(age * 5 + i * 2))); }
            for (int i = 0; i < flake.Length; i++) { var r = flake[i]; float s = r.sizeDelta.x; var p = r.anchoredPosition + new Vector2(Mathf.Sin(age * .8f + i) * 14 - 12, -20 - s * 9) * dt; if (p.y < -10) p = new Vector2(Random.value * W, H + 10); r.anchoredPosition = p; }
            if (leaving && (all.alpha -= dt * 2.2f) <= 0) { photo.texture = null; Destroy(gameObject); Resources.UnloadUnusedAssets(); }
        }
    }
}
