using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace SnowFight
{
    /// Match screen and results. Left thumb runs, right side looks, the big button holds and releases a throw.
    public class Hud : Ui
    {
        public static float Look = 1, Size = 1; public static bool Help = true; public Vector2 move, look; public bool fire, jump, slide, dash, special, special2, again, home, board, sticky; public int pick = -1;
        RectTransform play, pad, thumbs, panel, knob, fireB, jumpB, slideB, dashB, specialB, secondB, topB, table; RectTransform[] pads; RawImage slidePic, sp2Pic; Image sp2Dial, sp2Back, sp2Rim, slideBack; Texture2D slideTex, crouchTex; float sp2Glow; CanvasGroup pg; Text scoreA, scoreB, clock, perf, small, note, hp, goalT, howT; Image barA, barB, noteB, hpBar, hpGhost, charge, chargePad, hurt, hit, dashDial, slideDial, from; readonly Image[] ammo = new Image[Sim.AmmoMax]; RectTransform stick, fromT;
        readonly Text[] feed = new Text[4]; readonly float[] feedT = new float[4]; readonly Image[] feedB = new Image[4]; class Tag { public Text name; public Image bar, back; public bool seen; public float check, a; } readonly List<Tag> tags = new();
        Image spDial, spBack, spRim, shield, waitB; RawImage spPic; Text waitT, perfT, back, boardT; readonly Image[] cuts = new Image[7]; readonly Text[,] rows = new Text[2, 5], nums = new Text[2, 5]; float perfA, boardAt, spGlow; Vector2 padOff; int heroNow = -1; class Num { public Text t; public Vector3 at; public float age = 9, size; public Color c; } readonly Num[] numbers = new Num[12]; int numN; readonly Dictionary<int, RectTransform> held = new();
        RectTransform sideL, sideR; Text lvT, lvGot, lvNew, topT; Image lvDial; readonly Text[] topN = new Text[6], topP = new Text[6]; int lvShown; Text endT, endL, endR, endC, endRest; readonly Text[] tryN = new Text[2], tryH = new Text[2]; readonly Image[] tryRim = new Image[2], pips = new Image[16]; Image more; Moments.Card card; RawImage face;
        int moveId = -1, lookId = -1, fireId = -1; Vector2 origin; float noteT, noteS, hitT, hurtT, fromTm, fromYaw, goalTm, ghost = 1, panelT; bool touch;
        static readonly Vector2 Mid = new(.5f, .5f), Top = new(.5f, 1), Bot = new(.5f, 0), BR = new(1, 0), TR = Vector2.one, L = new(0, .5f), R = new(1, .5f);

        public void Init(GameAssets a, Fx f)
        {
            Make(a, f, 1); touch = Application.isMobilePlatform || System.Array.IndexOf(System.Environment.GetCommandLineArgs(), "-touch") >= 0; play = Layer("play");
            hurt = Flat(play, default, default, default, default); Fill(hurt.rectTransform); hurt.sprite = frost;
            // score: both bars fill towards the winning line, so the finish always feels near
            var top = Glass(play, Top, new Vector2(0, -44), new Vector2(430, 68)); topB = top.rectTransform; clock = Txt(top.transform, "", Mid, new Vector2(0, 4), 38, Color.white, TextAnchor.MiddleCenter, true); scoreA = Txt(top.transform, "0", L, new Vector2(64, 6), 46, Blue, TextAnchor.MiddleCenter, true); scoreB = Txt(top.transform, "0", R, new Vector2(-64, 6), 46, Foe, TextAnchor.MiddleCenter, true);
            Flat(top.transform, L, new Vector2(98, -24), new Vector2(150, 4), Line); Flat(top.transform, R, new Vector2(-98, -24), new Vector2(150, 4), Line); barA = Flat(top.transform, L, new Vector2(23, -24), new Vector2(0, 4), Blue); barA.rectTransform.pivot = L; barB = Flat(top.transform, R, new Vector2(-23, -24), new Vector2(0, 4), Foe); barB.rectTransform.pivot = R;
            goalT = Lift(Txt(play, "", Top, new Vector2(0, -98), 24, Gold, TextAnchor.MiddleCenter, true)); howT = Lift(Txt(play, "", Top, new Vector2(0, -124), 18, Soft)); perf = Lift(Txt(play, "", new Vector2(0, 1), new Vector2(26, -36), 16, new Color(1, 1, 1, .75f), TextAnchor.MiddleLeft));
            for (int i = 0; i < 4; i++) { feedB[i] = Side(play, TR, new Vector2(-190, -32 - i * 30), new Vector2(460, 28), default); feedB[i].rectTransform.localScale = new Vector3(-1, 1, 1); feed[i] = Lift(Txt(play, "", TR, new Vector2(-28, -32 - i * 30), 21, Color.white, TextAnchor.MiddleRight)); }
            noteB = Band(play, Mid, new Vector2(0, 142), new Vector2(980, 122), default); small = Lift(Txt(play, "", Mid, new Vector2(0, 182), 26, Gold, TextAnchor.MiddleCenter)); note = Lift(Txt(play, "", Mid, new Vector2(0, 130), 68, Color.white, TextAnchor.MiddleCenter, true));
            for (int i = 0; i < 10; i++) { var t = new Tag { name = Lift(Txt(play, "", default, default, 19, Color.white)) }; var ol = t.name.gameObject.AddComponent<Outline>(); ol.effectColor = new Color(0, .03f, .1f, .85f); t.back = Flat(play, default, default, new Vector2(58, 5), new Color(0, .03f, .1f, .55f)); t.bar = Flat(t.back.transform, L, default, new Vector2(58, 5), Color.white); t.bar.rectTransform.pivot = L; tags.Add(t); }
            // you
            var me = Glass(play, Bot, new Vector2(0, 46), new Vector2(430, 62)); var pic = Dot(me.transform, L, new Vector2(-2, 6), 82, new Color(.05f, .1f, .2f, .9f)); Ring(pic.transform, Mid, default, 84, Gold); face = Pic(pic.transform, "port_bolt", Mid, new Vector2(0, 2), new Vector2(66, 68), Color.white); face.uvRect = new Rect(.19f, .20f, .64f, .66f);
            var bg = Box(me.transform, L, new Vector2(48, 12), new Vector2(300, 18), new Color(0, .02f, .08f, .7f)); bg.rectTransform.pivot = L; hpGhost = Flat(bg.transform, L, new Vector2(3, 0), new Vector2(294, 12), new Color(1, .5f, .4f, .8f)); hpGhost.rectTransform.pivot = L; hpBar = Flat(bg.transform, L, new Vector2(3, 0), new Vector2(294, 12), Blue); hpBar.rectTransform.pivot = L; for (int i = 0; i < cuts.Length; i++) cuts[i] = Flat(bg.transform, L, default, new Vector2(2, 12), new Color(0, .02f, .08f, .75f)); shield = Flat(bg.transform, L, new Vector2(3, 8), new Vector2(0, 5), new Color(.75f, .93f, 1)); shield.rectTransform.pivot = L; hp = Txt(me.transform, "", R, new Vector2(-44, 12), 30, Color.white, TextAnchor.MiddleCenter, true);
            for (int i = 0; i < ammo.Length; i++) ammo[i] = Dot(me.transform, L, new Vector2(58 + i * 24, -14), 16, Color.white);
            Dot(play, Mid, default, 7, new Color(1, 1, 1, .95f)); charge = Dial(Ring(play, Mid, default, 58, Gold)); perfT = Lift(Txt(play, "PERFECT", Mid, new Vector2(0, -58), 30, Gold, TextAnchor.MiddleCenter, true)); back = Lift(Txt(play, "", Mid, new Vector2(0, -20), 44, Color.white, TextAnchor.MiddleCenter, true)); for (int i = 0; i < numbers.Length; i++) { numbers[i] = new Num { t = Txt(play, "", default, default, 34, Color.white, TextAnchor.MiddleCenter, true) }; var nl = numbers[i].t.gameObject.AddComponent<Outline>(); nl.effectColor = new Color(0, .03f, .1f, .8f); }
            hit = Ring(play, Mid, default, 30, default);
            fromT = Layer("from"); fromT.SetParent(play, false); fromT.anchorMin = fromT.anchorMax = Mid; fromT.sizeDelta = Vector2.zero; from = Box(fromT, Mid, new Vector2(0, 170), new Vector2(120, 9), new Color(1, .35f, .3f, 0));
            // thumbs
            pad = Layer("pad"); pad.SetParent(play, false); var sa = Screen.safeArea; pad.anchorMin = new Vector2(sa.xMin / Screen.width, sa.yMin / Screen.height); pad.anchorMax = new Vector2(sa.xMax / Screen.width, sa.yMax / Screen.height); pad.offsetMin = pad.offsetMax = default; padOff = sa.position;
            stick = Ring(pad, default, Rest, 210, new Color(1, 1, 1, .28f)).rectTransform; knob = Dot(pad, default, Rest, 88, new Color(1, 1, 1, .42f)).rectTransform; thumbs = Layer("thumbs"); thumbs.SetParent(pad, false); thumbs.anchorMin = thumbs.anchorMax = thumbs.pivot = BR; thumbs.sizeDelta = default; thumbs.anchoredPosition = default;
            fireB = Thumb("throw", new Vector2(-190, 180), 184, new Color(.74f, .09f, .11f, .88f), out chargePad); jumpB = Thumb("jump", new Vector2(-370, 96), 108, Ink, out _); dashB = Thumb("roll", new Vector2(-374, 224), 108, Ink, out dashDial); slideB = Thumb("crouch", new Vector2(-62, 318), 104, Ink, out slideDial); slideBack = slideB.GetComponent<Image>(); slidePic = slideB.GetComponentInChildren<RawImage>(); crouchTex = Resources.Load<Texture2D>("ui/crouch"); slideTex = Resources.Load<Texture2D>("ui/slide");
            specialB = Thumb("special", new Vector2(-306, 346), 118, Ink, out spDial); spBack = specialB.GetComponent<Image>(); spPic = specialB.GetComponentInChildren<RawImage>(); spRim = Ring(specialB, Mid, default, 138, default); secondB = Thumb("special", new Vector2(-172, 386), 118, Ink, out sp2Dial); sp2Back = secondB.GetComponent<Image>(); sp2Pic = secondB.GetComponentInChildren<RawImage>(); sp2Rim = Ring(secondB, Mid, default, 138, default); pads = new[] { fireB, jumpB, slideB, dashB, specialB, secondB }; pad.gameObject.SetActive(touch);
            // everybody's numbers: tap the score, or hold Tab
            table = Layer("table"); table.SetParent(play, false); var tb = Glass(table, Mid, new Vector2(0, -95), new Vector2(980, 340)).transform; boardT = Txt(tb, "", Top, new Vector2(0, -34), 24, Gold);
            for (int t = 0; t < 2; t++) for (int i = 0; i < 5; i++) { rows[t, i] = Txt(tb, "", Top, new Vector2(t == 0 ? -460 : 30, -92 - i * 50), 28, Color.white, TextAnchor.MiddleLeft, true); nums[t, i] = Txt(tb, "", Top, new Vector2(t == 0 ? -30 : 460, -92 - i * 50), 24, Soft, TextAnchor.MiddleRight); } table.gameObject.SetActive(false);
            Results();
        }
        static readonly Vector2 Rest = new(235, 205);
        RectTransform Thumb(string icon, Vector2 p, float size, Color c, out Image dial) { var b = Dot(thumbs, BR, p, size, c); Ring(b.transform, Mid, default, size, new Color(1, .8f, .42f, .45f)); dial = Dial(Ring(b.transform, Mid, default, size, Gold)); Pic(b.transform, icon, Mid, default, Vector2.one * size * .5f, Color.white); return b.rectTransform; }

        void Results()
        {
            panel = Layer("results"); pg = panel.GetComponent<CanvasGroup>(); Fill(Flat(panel, default, default, default, new Color(.01f, .05f, .05f, .62f)).rectTransform); Lights(panel, Wide + 40, 4, Mathf.RoundToInt(Wide / 330), 34, 6, 24); var g = Glass(panel, Mid, new Vector2(0, -8), new Vector2(960, 628)).transform; Trim(g, Top, new Vector2(0, -17), new Vector2(900, 22));
            endT = Txt(g, "", Top, new Vector2(0, -74), 108, Color.white, TextAnchor.MiddleCenter, true); endL = Txt(g, "", Top, new Vector2(0, -146), 26, Soft); endR = Txt(g, "", Top, new Vector2(0, -186), 26, new Color(1, .6f, .55f));
            Txt(g, "THROW BOOK", Top, new Vector2(-400, -238), 30, Color.white, TextAnchor.MiddleLeft, true); endC = Txt(g, "", Top, new Vector2(400, -238), 30, Gold, TextAnchor.MiddleRight, true); for (int i = 0; i < 16; i++) pips[i] = Flat(g, Top, new Vector2(-377 + i * 50.3f, -270), new Vector2(43, 7), Line);
            Txt(g, "PICK WHAT YOU TRY NEXT", Top, new Vector2(0, -312), 22, Gold); for (int q = 0; q < 2; q++) { int k = q; var c = Box(g, Top, new Vector2(q == 0 ? -205 : 205, -386), new Vector2(390, 108), new Color(.8f, .95f, .8f, .10f)); tryRim[q] = Rim(c.transform, Line); tryN[q] = Txt(c.transform, "", Mid, new Vector2(0, 17), 40, Color.white, TextAnchor.MiddleCenter, true); tryH[q] = Txt(c.transform, "", Mid, new Vector2(0, -22), 20, Soft); On(c.rectTransform, () => pick = k); }
            var h = Glass(g, Bot, new Vector2(-340, 84), new Vector2(120, 104)); Pic(h.transform, "home", Mid, default, new Vector2(44, 44), Color.white); On(h.rectTransform, () => home = true); more = Press(g, "ONE MORE THROW", Bot, new Vector2(70, 84), new Vector2(660, 104), 64, () => again = true); waitB = Box(g, Bot, new Vector2(70, 84), new Vector2(660, 104), new Color(.8f, .95f, .8f, .10f)); waitT = Txt(waitB.transform, "", Mid, default, 28, Color.white); waitB.gameObject.SetActive(false); endRest = Txt(g, "", Bot, new Vector2(0, 18), 18, Soft); 
            // what this match earned, and how everybody did
            var sl = Glass(panel, Mid, new Vector2(-640, 6), new Vector2(280, 400)); sideL = sl.rectTransform; var dl = Ring(sl.transform, Top, new Vector2(0, -120), 170, Line); lvDial = Dial(Ring(sl.transform, Top, new Vector2(0, -120), 170, Gold)); Txt(sl.transform, "LEVEL", Top, new Vector2(0, -86), 20, Soft); lvT = Txt(sl.transform, "", Top, new Vector2(0, -130), 72, Color.white, TextAnchor.MiddleCenter, true); lvGot = Txt(sl.transform, "", Top, new Vector2(0, -236), 26, Gold); lvNew = Txt(sl.transform, "", Top, new Vector2(0, -306), 21, Soft);
            var sr = Glass(panel, Mid, new Vector2(640, 6), new Vector2(280, 400)); sideR = sr.rectTransform; Txt(sr.transform, "BEST PLAYERS", Top, new Vector2(0, -36), 28, Gold, TextAnchor.MiddleCenter, true); for (int i = 0; i < 6; i++) { topN[i] = Txt(sr.transform, "", Top, new Vector2(-118, -88 - i * 52), 25, Color.white, TextAnchor.MiddleLeft, true); topP[i] = Txt(sr.transform, "", Top, new Vector2(118, -88 - i * 52), 22, Soft, TextAnchor.MiddleRight); } panel.gameObject.SetActive(false);
        }

        public void ReadInput(float dt, float sens)
        {
            look = default; jump = slide = dash = special = special2 = again = home = false; pick = -1; sens *= Look;
            if (panel.gameObject.activeSelf) { move = default; fire = false; moveId = lookId = fireId = -1; held.Clear(); if (panelT > .6f) Taps(dt); return; }
            if (!touch)
            {
                if (Input.GetMouseButtonDown(0)) Cursor.lockState = CursorLockMode.Locked; if (Input.GetKeyDown(KeyCode.Escape)) Cursor.lockState = CursorLockMode.None;
                move = new Vector2(Input.GetAxisRaw("Horizontal"), Input.GetAxisRaw("Vertical")); fire = Input.GetMouseButton(0); jump = Input.GetKey(KeyCode.Space); slide = Input.GetKey(KeyCode.C); dash = Input.GetKey(KeyCode.LeftShift); special = Input.GetKey(KeyCode.E) || Input.GetMouseButton(1); special2 = Input.GetKey(KeyCode.Q); board = Input.GetKey(KeyCode.Tab);
                if (Cursor.lockState == CursorLockMode.Locked) look = new Vector2(Input.GetAxisRaw("Mouse X"), Input.GetAxisRaw("Mouse Y")) * 2 * sens; return;
            }
            float px = Px; if (thumbs.localScale.x != Size) thumbs.localScale = Vector3.one * Size;
            for (int i = 0; i < Input.touchCount; i++)
            {
                var t = Input.GetTouch(i); bool end = t.phase is TouchPhase.Ended or TouchPhase.Canceled;
                if (t.phase == TouchPhase.Began)
                {
                    var b = Nearest(t.position);
                    if (b == fireB && fireId < 0) fireId = t.fingerId;
                    else if (b != null && b != fireB) { held[t.fingerId] = b; jump |= b == jumpB; slide |= b == slideB; dash |= b == dashB; special |= b == specialB; special2 |= b == secondB; fx.Buzz(8, 70); }
                    else if (Over(topB, t.position)) board = !board;
                    else if (t.position.x < Screen.width * .45f && moveId < 0) { moveId = t.fingerId; origin = t.position; }
                    else if (lookId < 0) lookId = t.fingerId;
                }
                if (t.fingerId == moveId)
                {   // the stick comes to the thumb and is dragged along when the thumb goes too far, so it never runs out
                    var d = (t.position - origin) * px; if (d.magnitude > Reach) { origin += (d - d.normalized * Reach) / px; d = d.normalized * Reach; } stick.anchoredPosition = (origin - padOff) * px; knob.anchoredPosition = stick.anchoredPosition + d;
                    float m = Mathf.InverseLerp(.1f, .82f, d.magnitude / Reach); move = m <= 0 ? default : d.normalized * Mathf.Lerp(.3f, 1, m); if (end) { moveId = -1; move = default; }
                }
                else if (t.fingerId == lookId || t.fingerId == fireId || held.ContainsKey(t.fingerId))
                {   // small moves aim finely, a quick swipe turns you right round; every right-hand button can aim too
                    var d = t.deltaPosition * px; float quick = d.magnitude / Mathf.Max(dt, .004f); look += d * (sens * Mathf.Lerp(.12f, .235f, Mathf.InverseLerp(150, 2200, quick)) * (sticky && Help ? .62f : 1));
                }
                if (end) { if (t.fingerId == lookId) lookId = -1; if (t.fingerId == fireId) fireId = -1; held.Remove(t.fingerId); }
            }
            if (Input.touchCount == 0) { moveId = lookId = fireId = -1; move = default; held.Clear(); }
            if (moveId < 0) { stick.anchoredPosition = Vector2.Lerp(stick.anchoredPosition, Rest, dt * 12); knob.anchoredPosition = stick.anchoredPosition; }
            fire = fireId >= 0; foreach (var b in pads) { float to = b == fireB && fire || held.ContainsValue(b) ? .9f : 1; b.localScale = Vector3.one * Mathf.MoveTowards(b.localScale.x, to, dt * 2.4f); }
        }
        const float Reach = 96;
        /// The button this finger meant: a bit of room round each one, and the closest wins.
        RectTransform Nearest(Vector2 at)
        {
            RectTransform best = null; float near = 1; foreach (var b in pads) { float q = (at - (Vector2)b.position).magnitude * Px / (b.sizeDelta.x * Size * .62f); if (q < near) { near = q; best = b; } } return best;
        }

        // ---- what the match says ----
        public void Say(string big, string over = "", float t = 1.5f, bool loud = false) { note.text = big; small.text = over; noteT = t; noteS = loud ? 1.4f : .7f; }
        public void Feed(string s) { for (int i = 3; i > 0; i--) { feed[i].text = feed[i - 1].text; feedT[i] = feedT[i - 1]; } feed[0].text = s; feedT[0] = 4.5f; }
        public void HitMark(bool head, bool ko) { hitT = 1; hit.color = ko ? new Color(1, .35f, .25f) : head ? new Color(1, .8f, .2f) : Color.white; }
        public void Hurt(float k, Vector3 dir) { hurtT = Mathf.Max(hurtT, k); fromTm = 1.2f; fromYaw = Mathf.Atan2(-dir.x, -dir.z) * Mathf.Rad2Deg; }
        public void Goal(string name, string how) { goalT.text = name == "" ? "" : "YOUR TRY   " + name; howT.text = how; goalTm = 7; }
        public void Face(Body b)
        {
            var h = b.Hero; heroNow = b.type; face.texture = Resources.Load<Texture2D>("ui/port_" + h.id); spPic.texture = Resources.Load<Texture2D>("ui/sp_" + h.id); if (!spPic.texture) spPic.texture = Resources.Load<Texture2D>("ui/special"); spDial.color = h.light; spBack.color = new Color(h.light.r * .22f, h.light.g * .22f, h.light.b * .26f, .9f); ghost = 1; sp2Pic.texture = Resources.Load<Texture2D>("ui/sp2_" + h.id); sp2Dial.color = h.light; sp2Back.color = spBack.color;
            for (int i = 0; i < cuts.Length; i++) { float x = (i + 1) * 25 / b.maxHp; cuts[i].enabled = x < .99f; cuts[i].rectTransform.anchoredPosition = new Vector2(3 + 294 * x, 0); }
        }
        public void Power(string s) => Say(s, "", .8f);
        public void Perfect() => perfA = 1;
        public void Number(Vector3 at, string s, Color c, float size) { var n = numbers[numN++ % numbers.Length]; n.at = at + Vector3.up * .15f; n.age = 0; n.t.text = s; n.c = c; n.size = size; }
        public void Wait(string s) { if (!waitB.gameObject.activeSelf) { waitB.gameObject.SetActive(true); more.gameObject.SetActive(false); } waitT.text = s; }
        public void Board(bool on, Sim s, Body me)
        {
            on &= s != null; if (table.gameObject.activeSelf != on) { table.gameObject.SetActive(on); boardAt = 0; } if (!on || (boardAt -= Time.unscaledDeltaTime) > 0) return; boardAt = .3f; boardT.text = "OUT  /  DOWN  /  HELPED        POINTS";
            for (int t = 0; t < 2; t++) { int i = 0; order.Clear(); foreach (var b in s.bodies) if (b.team == me.team == (t == 0)) order.Add(b); order.Sort((x, y) => y.points - x.points); foreach (var b in order) { if (i > 4) break; rows[t, i].text = b.name; rows[t, i].color = b == me ? Gold : t == 0 ? Blue : Foe; nums[t, i++].text = $"{b.kills} / {b.deaths} / {b.assists}      {b.points}"; } for (; i < 5; i++) rows[t, i].text = nums[t, i].text = ""; }
        }
        readonly List<Body> order = new(); Sim order2;
        public string perfText { set => perf.text = value; }

        public void End(Moments.Card c, int chosen)
        {
            card = c; play.gameObject.SetActive(c == null); panel.gameObject.SetActive(c != null); waitB.gameObject.SetActive(false); more.gameObject.SetActive(true); if (c == null) { noteT = 0; board = false; foreach (var n in numbers) n.age = 9; for (int i = 0; i < 4; i++) feedT[i] = 0; return; }
            Cursor.lockState = CursorLockMode.None; panelT = 0; pg.alpha = 0; bool wide = Screen.width * Px > 1540; sideL.gameObject.SetActive(wide); sideR.gameObject.SetActive(wide); lvShown = -1; lvGot.text = $"+{c.after - c.before} snow"; endT.text = c.title; endT.color = c.win ? Gold : Color.white; endL.text = c.line; endR.text = c.rival; endC.text = $"{c.found} / 16"; endRest.text = c.rest; Chosen(chosen);
        }
        public void Chosen(int q) { for (int i = 0; i < 2; i++) { var t = Moments.Throws[card.tries[i]]; tryRim[i].color = i == q ? Gold : Line; tryN[i].color = i == q ? Gold : Color.white; tryN[i].text = t.name; tryH[i].text = t.how; } }

        float downAt = -1; float guestBack(Sim s, Body me) { if (downAt < 0 || downAt > s.time) downAt = s.time; return Mathf.Max(0, Sim.Respawn - (s.time - downAt)); }
        int sA = -1, sB = -1, sC = -1, sH = -1;
        public void Show(Sim s, Body me, Camera cam, string rival, float dt)
        {
            if (panel.gameObject.activeSelf)
            {
                if (order2 != s) { order2 = s; order.Clear(); order.AddRange(s.bodies); order.Sort((x, y) => y.points - x.points); for (int i = 0; i < 6; i++) { bool on = i < order.Count; topN[i].text = on ? order[i].name : ""; topP[i].text = on ? $"{order[i].kills} out   {order[i].points}" : ""; if (on) topN[i].color = order[i] == me ? Gold : order[i].team == me.team ? Blue : Foe; } }
                float run = Mathf.SmoothStep(0, 1, (panelT - .7f) / 1.4f); var (lv, into) = Cast.Level(Mathf.RoundToInt(Mathf.Lerp(card.before, card.after, run))); lvDial.fillAmount = into / (float)Cast.Need(lv); if (lv != lvShown) { if (lvShown > 0) { fx.Ui("charge_full"); fx.Buzz(40, 180); lvNew.text = lv <= 8 ? $"<color=#ffcc6b>NEW SNOWBALL TRAIL</color>\n{Cast.Trails[lv - 1].name}" : "LEVEL UP"; } else lvNew.text = lv < 8 ? $"Next level\n{Cast.Trails[lv].name} snowball trail" : ""; lvShown = lv; lvT.text = lv.ToString(); }
                Twinkle(); panelT += dt; pg.alpha = Mathf.Clamp01(panelT * 3); for (int i = 0; i < 16; i++) { bool on = i < card.found && panelT > .4f + i * .05f, fresh = i >= card.found - card.fresh; pips[i].color = !on ? Line : fresh ? Color.Lerp(Gold, Color.white, .5f + .5f * Mathf.Sin(panelT * 5)) : Gold; } return;
            }
            int us = s.score[me.team], them = s.score[1 - me.team]; if (us != sA) { sA = us; scoreA.text = sA.ToString(); barA.rectTransform.sizeDelta = new Vector2(150 * Mathf.Clamp01(sA / (float)s.limit), 4); } if (them != sB) { sB = them; scoreB.text = sB.ToString(); barB.rectTransform.sizeDelta = new Vector2(150 * Mathf.Clamp01(sB / (float)s.limit), 4); }
            int c = Mathf.Max(0, Mathf.CeilToInt(s.duration - s.time)); if (c != sC) { sC = c; clock.text = $"{c / 60}:{c % 60:00}"; clock.color = c <= 10 ? Gold : Color.white; }
            int h = Mathf.CeilToInt(me.hp); if (h != sH) { sH = h; hp.text = h.ToString(); } float f = Mathf.Clamp01(me.hp / me.maxHp); ghost = f > ghost ? f : Mathf.MoveTowards(ghost, f, dt * .45f); hpBar.rectTransform.sizeDelta = new Vector2(294 * f, 12); hpGhost.rectTransform.sizeDelta = new Vector2(294 * ghost, 12); hpBar.color = f < .34f ? Color.Lerp(Red, Foe, .5f + .5f * Mathf.Sin(Time.unscaledTime * 7)) : Blue;
            for (int i = 0; i < ammo.Length; i++) ammo[i].color = new Color(1, 1, 1, i < me.ammo ? 1 : .18f); charge.fillAmount = chargePad.fillAmount = me.charging ? me.charge : 0; bool sweet = Sim.Perfect(me); charge.color = chargePad.color = sweet ? Gold : Color.white; charge.rectTransform.localScale = Vector3.one * (sweet ? 1.18f : 1); shield.rectTransform.sizeDelta = new Vector2(294 * Mathf.Clamp01(me.shield / 50), 5); perfA = Mathf.MoveTowards(perfA, 0, dt * 1.4f); perfT.color = new Color(Gold.r, Gold.g, Gold.b, perfA); perfT.rectTransform.localScale = Vector3.one * (1 + perfA * perfA * .4f);
            if (!me.alive && !s.over) { float left = guestBack(s, me); back.text = $"BACK IN {Mathf.CeilToInt(left)}"; } else if (back.text != "") { back.text = ""; downAt = -1; }
            float cool = me.Hero.cool; bool ready = me.specialCd <= 0 && me.alive; spGlow = ready ? spGlow + dt : 0; if (touch) { spDial.fillAmount = 1 - me.specialCd / cool; spPic.color = new Color(1, 1, 1, ready ? 1 : .4f); var hl = me.Hero.light; hl.a = ready ? .35f + .3f * Mathf.Sin(spGlow * 4) : 0; spRim.color = hl; bool ready2 = me.special2Cd <= 0 && me.alive; sp2Glow = ready2 ? sp2Glow + dt : 0; sp2Dial.fillAmount = 1 - me.special2Cd / me.Hero.cool2; sp2Pic.color = new Color(1, 1, 1, ready2 ? 1 : .4f); hl.a = ready2 ? .35f + .3f * Mathf.Sin(sp2Glow * 4) : 0; sp2Rim.color = hl; bool fastNow = !me.crouch && new Vector2(me.vel.x, me.vel.z).sqrMagnitude > 20; var want = fastNow ? slideTex : crouchTex; if (slidePic.texture != want) slidePic.texture = want; slideBack.color = me.crouch ? new Color(.62f, .43f, .12f, .92f) : Ink; }
            foreach (var n in numbers) { n.age += dt; bool on = n.age < .9f; if (n.t.enabled != on) n.t.enabled = on; if (!on) continue; var v = cam.WorldToScreenPoint(n.at + Vector3.up * (n.age * .7f)); n.t.rectTransform.anchoredPosition = (Vector2)v * Px; n.c.a = v.z < 0 ? 0 : Mathf.Clamp01((.9f - n.age) * 3); n.t.color = n.c; n.t.rectTransform.localScale = Vector3.one * (n.size * (1 + Mathf.Max(0, .12f - n.age) * 6)); } if (touch) { dashDial.fillAmount = 1 - me.dashCd / Sim.DashCool; slideDial.fillAmount = 1 - me.slideCd / Sim.SlideCool; }
            noteT -= dt; noteS = Mathf.MoveTowards(noteS, 0, dt * 5); note.rectTransform.localScale = Vector3.one * (1 + noteS * noteS * .45f); note.color = new Color(1, 1, 1, Mathf.Clamp01(noteT * 3)); small.color = new Color(Gold.r, Gold.g, Gold.b, note.color.a); noteB.color = new Color(.01f, .055f, .05f, note.color.a * .78f);
            goalTm -= dt; howT.color = new Color(Soft.r, Soft.g, Soft.b, Mathf.Clamp01(goalTm)); for (int i = 0; i < 4; i++) { feedT[i] -= dt; feed[i].color = new Color(1, 1, 1, Mathf.Clamp01(feedT[i] * 2)); feedB[i].color = new Color(.01f, .055f, .05f, .95f * Mathf.Clamp01(feedT[i] * 2)); }
            hitT = Mathf.MoveTowards(hitT, 0, dt * 4); var hc = hit.color; hc.a = hitT; hit.color = hc; hit.rectTransform.localScale = Vector3.one * (1.6f - hitT * .6f); hurtT = Mathf.MoveTowards(hurtT, 0, dt * 1.6f); float weak = me.alive ? Mathf.Clamp01(1 - me.hp / me.maxHp / .34f) * (.35f + .12f * Mathf.Sin(Time.unscaledTime * 6)) : 0; hurt.color = new Color(.85f, .1f, .1f, Mathf.Max(weak, Mathf.Min(1, hurtT) * .8f));
            fromTm = Mathf.MoveTowards(fromTm, 0, dt); from.color = new Color(1, .35f, .3f, Mathf.Clamp01(fromTm * 1.5f) * .9f); fromT.localRotation = Quaternion.Euler(0, 0, cam.transform.eulerAngles.y - fromYaw); Names(s, me, cam, rival, dt);
        }

        /// Names over heads you can really see. A rival's name is gold, so the grudge is easy to find.
        void Names(Sim s, Body me, Camera cam, string rival, float dt)
        {
            for (int i = 0; i < tags.Count; i++)
            {
                var t = tags[i]; if (i >= s.bodies.Count || i == me.id) { t.name.enabled = t.back.enabled = t.bar.enabled = false; continue; } var b = s.bodies[i]; var at = b.pos + Vector3.up * 2.12f; var v = cam.WorldToScreenPoint(at); bool friend = b.team == me.team;
                if ((t.check -= dt) < 0) { t.check = .18f + i * .01f; var o = cam.transform.position; t.seen = b.alive && (friend || !s.Hidden(b)) && v.z > 1 && v.z < (friend ? 60 : 30) && !Physics.Raycast(o, at - o, (at - o).magnitude, 1); }
                t.a = Mathf.MoveTowards(t.a, t.seen && v.z > 1 && b.alive ? 1 : 0, dt * 6); bool on = t.a > 0; t.name.enabled = on; t.back.enabled = t.bar.enabled = on && !friend; if (!on) continue;
                bool riv = b.name == rival && !friend; if (t.name.text != b.name) t.name.text = b.name; var col = riv ? Gold : friend ? Blue : Foe; col.a = t.a * (friend ? .75f : .95f); t.name.color = col; t.name.rectTransform.anchoredPosition = (Vector2)v * Px + new Vector2(0, 14); t.back.rectTransform.anchoredPosition = (Vector2)v * Px; t.bar.color = col; t.bar.rectTransform.sizeDelta = new Vector2(58 * Mathf.Clamp01(b.hp / b.maxHp), 5);
            }
        }
    }
}
