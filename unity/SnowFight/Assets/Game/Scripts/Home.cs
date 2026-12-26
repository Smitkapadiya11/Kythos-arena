using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace SnowFight
{
    /// Start screen on the village square. Left column: who you are. Right column: what you play and the one big button. The middle belongs to the fighter.
    public class Home : Ui
    {
        public const string Site = "https://kapadiya.tech", Web = "https://snowfight.kapadiya.tech/", Policy = Web + "privacy.html", Terms = Web + "terms.html";
        public Action play, friends; public Action<int> fighter, sky, mode, bots, place, show; public float turn; Net net; RectTransform main, book, settings, meet, ask, help, credits; RectTransform[] pages; readonly Image[] dyes = new Image[8], dyeR = new Image[8]; readonly Text[] dyeT = new Text[8]; Text levelT; Image levelB; Text why, tryT, count, heroN, heroL, lookT, soundT, musicT, buzzT, sizeT, helpT; readonly Image[] cells = new Image[16], rims = new Image[16]; readonly Text[] cellN = new Text[16], cellH = new Text[16];
        readonly RawImage[] powP = new RawImage[2]; readonly Image[] powB = new Image[2]; readonly Text[] powN = new Text[2], powH = new Text[2];
        readonly Image[] who = new Image[6], who2 = new Image[6]; readonly Text[] pickT = new Text[4], setT = new Text[5]; readonly Image[] setB = new Image[5]; Image go; Moments.Book data; Action save; float look = 1; int type, modeI, mapI = -1, skyI = 2, levelI = 1;
        RectTransform find, lobby; readonly Text[] foundT = new Text[4], foundS = new Text[4]; readonly Image[] foundB = new Image[4]; readonly Text[,] seatT = new Text[2, 5]; readonly Image[,] seatB = new Image[2, 5], seatX = new Image[2, 5]; readonly Net.Player[,] seatP = new Net.Player[2, 5]; Text findT, nameT, meetT, hostT, troubleT, askT, askV, startT; Image startB; string typed; Net.Player sure; Action<string> typedDone; TouchScreenKeyboard keys; float dots, dragX; bool drag;
        static readonly string[] Skies = { "EVENING", "NIGHT", "SURPRISE" }, Levels = { "EASY", "NORMAL", "HARD" }, Loud = { "OFF", "QUIET", "NORMAL", "LOUD" }; static readonly float[] Vol = { 0, .35f, .7f, 1 };
        static readonly Vector2 Mid = new(.5f, .5f), L = new(0, .5f), R = new(1, .5f), BL = default, TR = Vector2.one, TL = new(0, 1), BR = new(1, 0), Top = new(.5f, 1), Bot = new(.5f, 0);
        static readonly Color Cell = new(.8f, .95f, .8f, .09f), Night = new(.012f, .072f, .062f, .955f);
        const float Col = 400, Edge = 34;
        public bool Ready => main;

        public void Init(GameAssets a, Fx f, Net n)
        {
            net = n; Make(a, f, 5); main = Layer("home"); var dark = new Color(.006f, .040f, .040f, .72f); Side(main, L, new Vector2(330, 0), new Vector2(660, Tall + 40), dark); var sr = Side(main, R, new Vector2(-330, 0), new Vector2(660, Tall + 40), dark); sr.rectTransform.localScale = new Vector3(-1, 1, 1);
            Lights(main, Wide + 60, 6, Mathf.Max(3, Mathf.RoundToInt(Wide / 320)), 40, 6); var h = Fill(Layer("safe")); h.SetParent(main, false); Safe(h);

            // ---- left: the name of the game, your fighter, both powers, everybody else ----
            Pic(h, "logo", TL, new Vector2(Edge + 142, -108), new Vector2(282, 166), Color.white);
            var p = Glass(h, BL, new Vector2(Edge + Col / 2, 26 + 237), new Vector2(Col, 474)).transform; heroN = Txt(p, "", TL, new Vector2(24, -40), 56, Cream, TextAnchor.MiddleLeft, true); heroL = Txt(p, "", TR, new Vector2(-24, -42), 21, Soft, TextAnchor.MiddleRight, false, 220); Trim(p, Top, new Vector2(0, -82), new Vector2(Col - 14, 22));
            for (int i = 0; i < 2; i++)
            {
                int k = i; var c = Box(p, Top, new Vector2(0, -136 - i * 84), new Vector2(Col - 26, 78), Cell); powB[i] = Dot(c.transform, L, new Vector2(42, 0), 58, Color.white); powP[i] = Pic(c.transform, "special", L, new Vector2(42, 0), new Vector2(34, 34), Color.white);
                powN[i] = Txt(c.transform, "", L, new Vector2(84, 19), 27, Gold, TextAnchor.MiddleLeft, true, 280); powH[i] = Fold(Txt(c.transform, "", L, new Vector2(84, -14), 17, Soft, TextAnchor.MiddleLeft), 276, 40); On(c.rectTransform, () => show(k));
            }
            for (int i = 0; i < 6; i++)
            {
                int k = i; var u = Cast.All[i]; var c = Box(p, Top, new Vector2(-126 + i % 3 * 126, -313 - i / 3 * 99), new Vector2(119, 92), new Color(u.light.r * .25f, u.light.g * .25f, u.light.b * .25f, .9f)); var m = Pic(c.transform, "port_" + u.id, Mid, new Vector2(0, 1), new Vector2(111, 84), Color.white); m.uvRect = new Rect(0, .10f, 1, .757f);
                var tag = Flat(c.transform, Bot, new Vector2(0, 14), new Vector2(111, 21), new Color(0, .03f, .03f, .68f)); Txt(tag.transform, u.name, Mid, new Vector2(0, 1), 20, Cream, TextAnchor.MiddleCenter, true); who[i] = Rim(c.transform, Gold); On(c.rectTransform, () => { type = k; turn = 0; fighter(k); Marks(); });
            }

            // ---- right: one column, everything the same width as the big button ----
            float x = -Edge - Col / 2; var fr = Glass(h, BR, new Vector2(x, 26 + 36), new Vector2(Col, 72)); Pic(fr.transform, "people", L, new Vector2(56, 0), new Vector2(40, 40), Gold); Txt(fr.transform, "PLAY WITH FRIENDS", Mid, new Vector2(24, 0), 33, Cream, TextAnchor.MiddleCenter, true); On(fr.rectTransform, () => Friends());
            go = Press(h, "THROW", BR, new Vector2(x, 178), new Vector2(Col, 124), 96, () => play());
            var box = Glass(h, BR, new Vector2(x, 358), new Vector2(Col, 196)); string[] cap = { "MODE", "MAP", "SKY", "COMPUTER PLAYERS" }; Action[] step = { () => { modeI = (modeI + 1) % Cast.Modes.Length; mode(modeI); }, () => { mapI = mapI >= Cast.Maps.Length - 1 ? -1 : mapI + 1; place(mapI); }, () => { skyI = (skyI + 1) % 3; sky(skyI); }, () => { levelI = (levelI + 1) % 3; bots(levelI); } };
            for (int i = 0; i < 4; i++) { int k = i; pickT[i] = Chip(box.transform, Mid, new Vector2(-93.5f + i % 2 * 187, 45 - i / 2 * 90), new Vector2(180, 83), cap[i], () => { step[k](); Marks(); }, out _); }
            why = Lift(Fold(Txt(h, "", BR, new Vector2(x, 512), 25, Cream), Col, 60)); tryT = Lift(Fold(Txt(h, "", BR, new Vector2(x, 474), 18, Soft), Col, 44));
            void Small(string icon, float at, Action act) { var g = Glass(h, TR, new Vector2(at, -70), new Vector2(76, 76)); Pic(g.transform, icon, Mid, default, new Vector2(40, 40), Cream); On(g.rectTransform, act); }
            Small("gear", -Edge - 38, () => Open(settings)); Small("help", -Edge - 122, () => Open(help));
            var b = Glass(h, TR, new Vector2(-Edge - 284, -70), new Vector2(232, 76)); Pic(b.transform, "book", L, new Vector2(38, 0), new Vector2(38, 38), Gold); levelT = Txt(b.transform, "", L, new Vector2(70, 12), 26, Cream, TextAnchor.MiddleLeft, true); count = Txt(b.transform, "", R, new Vector2(-20, 12), 22, Gold, TextAnchor.MiddleRight, true); Flat(b.transform, L, new Vector2(140, -16), new Vector2(140, 7), Line); levelB = Flat(b.transform, L, new Vector2(70, -16), new Vector2(0, 7), Gold); levelB.rectTransform.pivot = L; On(b.rectTransform, () => Open(book));

            // ---- under the fighter: who made this ----
            var kt = Box(h, Bot, new Vector2(0, 26 + 23), new Vector2(312, 46), Ink); Sew(kt.transform, Thread); Txt(kt.transform, "KAPADIYA TECH LABS", Mid, new Vector2(-14, 0), 25, Cream, TextAnchor.MiddleCenter, true); Pic(kt.transform, "out", R, new Vector2(-28, 0), new Vector2(20, 20), Gold); On(kt.rectTransform, () => Application.OpenURL(Site));

            Pages(); Meet(); pages = new[] { main, book, settings, help, credits, meet }; Open(main);
        }

        // ---- the other pages ----
        void Pages()
        {
            RectTransform c; (book, c) = Sheet("THROW BOOK", "Every named throw you land is written here for good. Tap one to make it your try.");
            for (int i = 0; i < 16; i++) { int k = i; var q = Box(c, Mid, new Vector2(-540 + i % 4 * 360, 164 - i / 4 * 102), new Vector2(350, 94), Cell); cells[i] = q; rims[i] = Rim(q.transform, Gold); cellN[i] = Txt(q.transform, "", L, new Vector2(22, 17), 29, Cream, TextAnchor.MiddleLeft, true); cellH[i] = Txt(q.transform, "", L, new Vector2(22, -17), 17, Soft, TextAnchor.MiddleLeft); On(q.rectTransform, () => { data.goal = data.goal == k ? -1 : k; save(); Refresh(); }); }
            Txt(c, "SNOWBALL\nTRAIL", Mid, new Vector2(-714, -252), 25, Gold, TextAnchor.MiddleLeft, true); for (int i = 0; i < 8; i++) { int k = i; var q = Box(c, Mid, new Vector2(-498 + i * 154, -252), new Vector2(146, 64), Ink); dyeR[i] = Rim(q.transform, Gold); dyes[i] = Dot(q.transform, L, new Vector2(26, 0), 24, Color.white); dyeT[i] = Txt(q.transform, "", L, new Vector2(48, 0), i == 7 ? 15 : 20, Cream, TextAnchor.MiddleLeft); On(q.rectTransform, () => { if (k >= Cast.Level(data.xp).level) return; data.trail = net.myTrail = k; save(); Refresh(); }); }

            (settings, c) = Sheet("SETTINGS", ""); Text Row(int i, string n, Action act) { var q = Glass(c, Mid, new Vector2(-335, 172 - i * 80), new Vector2(620, 72)); Txt(q.transform, n, L, new Vector2(32, 0), 32, Cream, TextAnchor.MiddleLeft, true); var t = Txt(q.transform, "", R, new Vector2(-32, 0), 30, Gold, TextAnchor.MiddleRight, true); On(q.rectTransform, () => { act(); Values(); }); return t; }
            lookT = Row(0, "LOOK SPEED", () => { look = look >= 2 ? .5f : look + .25f; PlayerPrefs.SetFloat("look", look); }); sizeT = Row(1, "BUTTON SIZE", () => { Hud.Size = Hud.Size > 1.1f ? .85f : Hud.Size + .15f; PlayerPrefs.SetFloat("pads", Hud.Size); }); helpT = Row(2, "AIM HELP", () => { Hud.Help = !Hud.Help; PlayerPrefs.SetInt("help", Hud.Help ? 1 : 0); }); soundT = Row(3, "SOUND", () => { AudioListener.volume = Vol[(Step(AudioListener.volume) + 1) % 4]; PlayerPrefs.SetFloat("sound", AudioListener.volume); fx.Ui("confirm", 0, .6f); }); musicT = Row(4, "LOBBY MUSIC", () => { Fx.Music = Vol[(Step(Fx.Music) + 1) % 4]; PlayerPrefs.SetFloat("music", Fx.Music); fx.Loud(); }); buzzT = Row(5, "VIBRATION", () => { Fx.BuzzOn = !Fx.BuzzOn; PlayerPrefs.SetInt("buzz", Fx.BuzzOn ? 1 : 0); fx.Buzz(30, 160); });
            void Link(int i, string icon, string n, string sub, Action act) { var q = Glass(c, Mid, new Vector2(335, 172 - i * 80), new Vector2(620, 72)); Pic(q.transform, icon, L, new Vector2(52, 0), new Vector2(40, 40), Gold); Txt(q.transform, n, L, new Vector2(96, 13), 30, Cream, TextAnchor.MiddleLeft, true); Txt(q.transform, sub, L, new Vector2(96, -17), 18, Soft, TextAnchor.MiddleLeft); Pic(q.transform, icon is "help" or "info" ? "right" : "out", R, new Vector2(-42, 0), new Vector2(24, 24), Soft); On(q.rectTransform, act); }
            Link(0, "help", "HOW TO PLAY", "Buttons, powers and gifts", () => Open(help)); Link(1, "info", "CREDITS", "Who made what in this game", () => Open(credits)); Link(2, "lock", "PRIVACY POLICY", "What stays on your phone", () => Application.OpenURL(Policy)); Link(3, "lock", "TERMS OF USE", "The rules for playing", () => Application.OpenURL(Terms)); Link(4, "globe", "KAPADIYA TECH LABS", "kapadiya.tech", () => Application.OpenURL(Site)); Txt(c, $"Snow Fight: One More Throw   version {Application.version}", Mid, new Vector2(0, -290), 20, Soft);
            look = PlayerPrefs.GetFloat("look", 1); Hud.Size = PlayerPrefs.GetFloat("pads", 1); Hud.Help = PlayerPrefs.GetInt("help", 1) == 1; AudioListener.volume = PlayerPrefs.GetFloat("sound", 1); Fx.Music = PlayerPrefs.GetFloat("music", 1); fx.Loud(); Fx.BuzzOn = PlayerPrefs.GetInt("buzz", 1) == 1; Values();

            (help, c) = Sheet("HOW TO PLAY", "Knock out the other team. The first team to the score on top wins."); (string icon, string name, string text)[] cards =
            {
                ("throw", "THROW", "Hold the red button to wind up. Let go to throw. Let go while the ring is gold for a perfect throw."), ("crouch", "CROUCH AND SLIDE", "Standing or walking, it takes you down behind cover, where you pack snow twice as fast. Running, it makes you slide."), ("roll", "ROLL", "Dodge in any direction. If you were knocked down, rolling gets you up sooner."),
                ("special", "TWO POWERS", "Every fighter has two of their own. Tap them in the start screen to see what they do. They fill up again by themselves."), ("speed", "KNOCK THEM OVER", "Several quick hits, a perfect throw or a hit in the air puts them on their back. That is your chance."), ("gift", "GIFTS", "Green gives you health, gold makes your throws heavier for a while, and blue is a shield."),
            };
            for (int i = 0; i < 6; i++) { var q = Glass(c, Mid, new Vector2(-484 + i % 3 * 484, 92 - i / 3 * 232), new Vector2(468, 218)); var d = Dot(q.transform, TL, new Vector2(62, -58), 80, i == 0 ? Red : new Color(.05f, .20f, .16f)); Ring(d.transform, Mid, default, 80, new Color(1, .8f, .42f, .6f)); Pic(d.transform, cards[i].icon, Mid, default, new Vector2(44, 44), Color.white); Txt(q.transform, cards[i].name, TL, new Vector2(120, -58), 32, Gold, TextAnchor.MiddleLeft, true, 330); Fold(Txt(q.transform, cards[i].text, TL, new Vector2(26, -160), 22, Cream, TextAnchor.UpperLeft), 418, 104); }

            (credits, c) = Sheet("CREDITS", "Snow Fight is made by KAPADIYA TECH LABS"); var tx = Resources.Load<TextAsset>("credits").text.Replace("\r", "").Split("\n--\n");
            for (int i = 0; i < 2; i++) { var q = Glass(c, Mid, new Vector2(-365 + i * 730, -34), new Vector2(710, 474)); var t = Txt(q.transform, tx[i], TL, new Vector2(30, -246), 23, Cream, TextAnchor.UpperLeft); Fold(t, 650, 440); t.lineSpacing = 1.02f; }
        }
        static int Step(float v) { int k = 0; for (int i = 0; i < 4; i++) if (Mathf.Abs(Vol[i] - v) < Mathf.Abs(Vol[k] - v)) k = i; return k; }
        Text Chip(Transform on, Vector2 anchor, Vector2 at, Vector2 size, string cap, Action a, out Image box) { box = Box(on, anchor, at, size, Cell); Txt(box.transform, cap, Mid, new Vector2(0, size.y * .25f), 15, Gold); var t = Txt(box.transform, "", Mid, new Vector2(0, -size.y * .12f), 25, Cream, TextAnchor.MiddleCenter, true); Fold(t, size.x - 12, size.y * .6f); On(box.rectTransform, a); return t; }
        void Values() { Hud.Look = look; lookT.text = $"{look:0.00}"; sizeT.text = Hud.Size < .9f ? "SMALL" : Hud.Size > 1.1f ? "BIG" : "NORMAL"; helpT.text = Hud.Help ? "ON" : "OFF"; soundT.text = Loud[Step(AudioListener.volume)]; musicT.text = Loud[Step(Fx.Music)]; buzzT.text = Fx.BuzzOn ? "ON" : "OFF"; }

        /// A page: knitted band on top with the title on a cloth label, everything below fits any screen shape.
        (RectTransform page, RectTransform inside) Sheet(string title, string sub)
        {
            var s = Layer(title); Fill(Flat(s, default, default, default, Night).rectTransform); Knit(s, Top, new Vector2(0, -46), new Vector2(Wide + 8, 92)); Flat(s, Top, new Vector2(0, -94), new Vector2(Wide + 8, 4), new Color(0, 0, 0, .35f)); var lab = Box(s, Top, new Vector2(0, -46), new Vector2(150 + title.Length * 27, 74), new Color(.018f, .085f, .072f, 1)); Sew(lab.transform, new Color(1, .93f, .78f, .8f)); Txt(lab.transform, title, Mid, new Vector2(0, 1), 58, Cream, TextAnchor.MiddleCenter, true);
            if (sub != "") Txt(s, sub, Top, new Vector2(0, -122), 22, Soft, TextAnchor.MiddleCenter, false, 1000); var h = Layer("safe"); h.SetParent(s, false); Safe(h); var b = Box(h, TL, new Vector2(Edge + 38, -46), new Vector2(76, 70), new Color(.018f, .085f, .072f, 1)); Sew(b.transform, new Color(1, .93f, .78f, .8f)); Pic(b.transform, "left", Mid, default, new Vector2(36, 36), Cream); On(b.rectTransform, Back);
            var c = Layer("inside"); c.SetParent(s, false); c.anchorMin = c.anchorMax = Mid; c.sizeDelta = new Vector2(1480, 720); c.anchoredPosition = default; c.localScale = Vector3.one * Mathf.Min(1, (Wide - 36) / 1480f); return (s, c);
        }
        RectTransform from; void Back() { if (meet.gameObject.activeSelf) { if (net.Online) { net.Leave(); Friends(); return; } net.Leave(); } Open(credits.gameObject.activeSelf || help.gameObject.activeSelf && from == settings ? settings : main); }
        void Open(RectTransform r) { from = settings && settings.gameObject.activeSelf ? settings : main; foreach (var x in pages) { x.gameObject.SetActive(x == r); x.GetComponent<CanvasGroup>().alpha = 0; } }

        // ---- friends: one phone hosts, the others see it in the list and tap it ----
        void Meet()
        {
            RectTransform c; (meet, c) = Sheet("WITH FRIENDS", ""); meetT = Txt(meet, "", Top, new Vector2(0, -122), 22, Soft, TextAnchor.MiddleCenter, false, 900); var nh = Layer("name"); nh.SetParent(meet, false); Safe(nh); var nb = Box(nh, TR, new Vector2(-Edge - 130, -46), new Vector2(260, 70), new Color(.018f, .085f, .072f, 1)); Sew(nb.transform, new Color(1, .93f, .78f, .8f)); Txt(nb.transform, "YOUR NAME", L, new Vector2(22, 17), 15, Gold, TextAnchor.MiddleLeft); nameT = Txt(nb.transform, "", L, new Vector2(22, -9), 28, Cream, TextAnchor.MiddleLeft, true); On(nb.rectTransform, () => Ask("Your name", net.myName, false, s => { net.myName = Net.Clean(s); PlayerPrefs.SetString("name", net.myName); Refresh(); }));
            find = Sub("find", c); Press(find, "HOST A GAME", Mid, new Vector2(-370, 110), new Vector2(560, 130), 70, () => { net.size = Cast.Size[modeI]; net.map = mapI; net.sky = skyI; net.level = levelI; net.myTeam = 0; var bad = net.Host(); if (bad != "") { Friends(bad); return; } Refresh(); });
            var how = Glass(find, Mid, new Vector2(-370, -118), new Vector2(560, 250)); Fold(Txt(how.transform, "1.  One phone turns on its hotspot.\n2.  The others join that Wi-Fi.\n3.  One phone taps HOST A GAME.\n4.  The others tap that game on the right.\n\nNo internet is used.", L, new Vector2(34, 0), 24, Cream, TextAnchor.MiddleLeft), 500, 220);
            findT = Txt(find, "", Mid, new Vector2(38, 158), 26, Gold, TextAnchor.MiddleLeft); for (int i = 0; i < 4; i++) { int k = i; foundB[i] = Glass(find, Mid, new Vector2(370, 88 - i * 86), new Vector2(660, 78)); foundT[i] = Txt(foundB[i].transform, "", L, new Vector2(28, 13), 32, Cream, TextAnchor.MiddleLeft, true); foundS[i] = Txt(foundB[i].transform, "", L, new Vector2(28, -18), 19, Soft, TextAnchor.MiddleLeft); Pic(foundB[i].transform, "right", R, new Vector2(-40, 0), new Vector2(34, 34), Gold); On(foundB[i].rectTransform, () => { if (k >= net.games.Count) return; if (net.games[k].proto != Net.Proto) { troubleT.text = "That phone has another version. Install the same one on both phones."; return; } Enter(net.games[k].ip); }); }
            var ty = Glass(find, Mid, new Vector2(370, -278), new Vector2(660, 66)); Txt(ty.transform, "NOT IN THE LIST?  TYPE THE HOST'S ADDRESS", Mid, default, 26, Cream, TextAnchor.MiddleCenter, true); On(ty.rectTransform, () => Ask("Host's address", PlayerPrefs.GetString("ip", "192.168."), true, s => { PlayerPrefs.SetString("ip", s.Trim()); Enter(s); })); troubleT = Lift(Txt(find, "", Mid, new Vector2(-370, -290), 23, Foe)); Fold(troubleT, 600, 60);

            lobby = Sub("lobby", c); for (int t = 0; t < 2; t++) { int tm = t; var head = Glass(lobby, Mid, new Vector2(-575 + t * 330, 186), new Vector2(316, 58)); Txt(head.transform, t == 0 ? "BLUE TEAM" : "RED TEAM", Mid, default, 32, t == 0 ? Blue : Foe, TextAnchor.MiddleCenter, true); for (int i = 0; i < 5; i++) { seatB[t, i] = Box(lobby, Mid, new Vector2(-575 + t * 330, 126 - i * 56), new Vector2(316, 50), Cell); seatT[t, i] = Txt(seatB[t, i].transform, "", L, new Vector2(18, 0), 24, Cream, TextAnchor.MiddleLeft); int row = i; seatX[t, i] = Box(seatB[t, i].transform, R, new Vector2(-27, 0), new Vector2(46, 42), new Color(.74f, .09f, .11f, .8f)); Txt(seatX[t, i].transform, "X", Mid, new Vector2(0, 1), 26, Cream, TextAnchor.MiddleCenter, true); On(seatX[t, i].rectTransform, () => { var p = seatP[tm, row]; if (p == null) return; if (sure != p) { sure = p; Refresh(); return; } sure = null; net.Remove(p); Refresh(); }); } var jb = Glass(lobby, Mid, new Vector2(-575 + t * 330, -158), new Vector2(316, 52)); Txt(jb.transform, t == 0 ? "JOIN BLUE" : "JOIN RED", Mid, default, 27, Cream, TextAnchor.MiddleCenter, true); On(jb.rectTransform, () => { net.myTeam = tm; Refresh(); }); }
            string[] cap = { "MODE", "MAP", "SKY", "EMPTY PLACES", "COMPUTER PLAYERS" }; Action[] step = { () => { int k = Array.IndexOf(Cast.Size, net.size); for (int q = 1; q <= 5; q++) if (net.Resize(Cast.Size[(k + q) % 5])) break; }, () => net.map = net.map >= Cast.Maps.Length - 1 ? -1 : net.map + 1, () => net.sky = (net.sky + 1) % 3, () => net.bots = !net.bots, () => net.level = (net.level + 1) % 3 }; var card = Glass(lobby, Mid, new Vector2(320, 79), new Vector2(780, 272));
            for (int i = 0; i < 5; i++) { int k = i; setT[i] = Chip(card.transform, Mid, i < 4 ? new Vector2(-188 + i % 2 * 376, 86 - i / 2 * 86) : new Vector2(0, -86), i < 4 ? new Vector2(368, 79) : new Vector2(744, 79), cap[i], () => { if (net.role != Net.Role.Host) return; step[k](); Refresh(); }, out setB[i]); }
            startB = Press(lobby, "START", Mid, new Vector2(320, -132), new Vector2(780, 112), 76, () => { if (net.role == Net.Role.Host && Can) friends(); }); startT = Txt(lobby, "", Mid, new Vector2(320, -132), 28, Cream); hostT = Txt(lobby, "", Mid, new Vector2(320, -216), 20, Soft);
            for (int i = 0; i < 6; i++) { int k = i; var u = Cast.All[i]; var q = Box(lobby, Mid, new Vector2(-681 + i * 109, -262), new Vector2(101, 118), new Color(u.light.r * .25f, u.light.g * .25f, u.light.b * .25f, .9f)); var m = Pic(q.transform, "port_" + u.id, Mid, new Vector2(0, 8), new Vector2(92, 92), Color.white); m.uvRect = new Rect(.06f, .02f, .88f, .88f); Txt(q.transform, u.name, Bot, new Vector2(0, 15), 21, Cream, TextAnchor.MiddleCenter, true); who2[i] = Rim(q.transform, Gold); On(q.rectTransform, () => { type = k; fighter(k); Marks(); }); }

            ask = Layer("ask"); Fill(Flat(ask, default, default, default, Night).rectTransform); askT = Txt(ask, "", Mid, new Vector2(0, 90), 30, Gold); askV = Txt(ask, "", Mid, new Vector2(0, 20), 60, Cream, TextAnchor.MiddleCenter, true); Txt(ask, "Enter to finish, Escape to go back", Mid, new Vector2(0, -60), 22, Soft); ask.gameObject.SetActive(false);
        }
        RectTransform Sub(string n, Transform on) { var r = Layer(n); r.SetParent(on, false); return Fill(r); }
        bool Can { get { if (net.bots) return true; int a = 0, b = 0; foreach (var p in net.players) if (p.team == 0) a++; else b++; return a > 0 && b > 0; } }
        void Enter(string ip) { net.myTeam = 9; var bad = net.Join(ip); if (bad != "") Friends(bad); else Refresh(); }
        public void Friends(string trouble = "") { if (!net.Online) net.Search(); troubleT.text = trouble; Open(meet); Refresh(); }

        void Ask(string title, string start, bool address, Action<string> done)
        {
            typedDone = done; typed = start; if (TouchScreenKeyboard.isSupported) { keys = TouchScreenKeyboard.Open(start, address ? TouchScreenKeyboardType.NumbersAndPunctuation : TouchScreenKeyboardType.Default, false, false, false, false, title, address ? 15 : 12); return; }
            askT.text = title; ask.gameObject.SetActive(true);
        }
        void Typing()
        {
            if (keys != null) { if (keys.status == TouchScreenKeyboard.Status.Visible) return; var k = keys; keys = null; if (k.status == TouchScreenKeyboard.Status.Done || k.status == TouchScreenKeyboard.Status.LostFocus) typedDone(k.text); return; }
            if (!ask.gameObject.activeSelf) return; foreach (char c in Input.inputString) { if (c == '\b') { if (typed.Length > 0) typed = typed[..^1]; } else if (c is '\n' or '\r') { ask.gameObject.SetActive(false); typedDone(typed); return; } else if (typed.Length < 15) typed += c; } askV.text = typed + "_"; if (Input.GetKeyDown(KeyCode.Escape)) ask.gameObject.SetActive(false);
        }

        // ---- keeping it up to date ----
        public void Current(int t, int m, int map, int sk, int lv) { type = t; modeI = m; mapI = map; skyI = sk; levelI = lv; }
        public void Show(Moments.Book b, Action saved) { data = b; save = saved; gameObject.SetActive(true); if (!(meet.gameObject.activeSelf && (net.Online || net.Searching))) Open(main); Refresh(); }
        void Marks()
        {
            var h = Cast.All[type]; for (int i = 0; i < 6; i++) who[i].enabled = who2[i].enabled = i == type; heroN.text = h.name; heroL.text = h.line; for (int i = 0; i < 2; i++) { powP[i].texture = Resources.Load<Texture2D>($"ui/sp{(i == 0 ? "" : "2")}_{h.id}"); powB[i].color = Color.Lerp(h.light, Color.black, .55f); powN[i].text = i == 0 ? h.power : h.power2; powH[i].text = i == 0 ? h.how : h.how2; }
            pickT[0].text = Cast.Modes[modeI]; pickT[1].text = mapI < 0 ? "SURPRISE" : Cast.MapNames[mapI]; pickT[2].text = Skies[skyI]; pickT[3].text = Levels[levelI];
        }
        public void Refresh()
        {
            if (data == null) return; int n = 0; for (int i = 0; i < 16; i++)
            {
                bool got = data.found[i] > 0; if (got) n++; cellN[i].text = got ? Moments.Throws[i].name + (data.found[i] > 1 ? $"  <color=#ffcc6b>x{data.found[i]}</color>" : "") : Moments.Throws[i].name; cellN[i].color = got ? Cream : new Color(.88f, .90f, .84f, .45f); cellH[i].text = Moments.Throws[i].how; cells[i].color = got ? new Color(.74f, .09f, .11f, .55f) : Cell; rims[i].enabled = data.goal == i;
            }
            var (lvl, into) = Cast.Level(data.xp); levelT.text = $"LEVEL {lvl}"; levelB.rectTransform.sizeDelta = new Vector2(140f * into / Cast.Need(lvl), 7); for (int i = 0; i < 8; i++) { bool has = i < lvl; dyeR[i].enabled = i == Mathf.Min(data.trail, lvl - 1); var dc = Color.Lerp(Cast.Trails[i].a, Cast.Trails[i].b, .3f); dc.a = has ? 1 : .25f; dyes[i].color = dc; dyeT[i].text = has ? Cast.Trails[i].name.Replace(" ", "\n") : $"Level {i + 1}"; dyeT[i].color = has ? Cream : Soft; }
            count.text = $"{n}/16"; Marks();
            why.text = data.rival != "" ? $"<color=#ff8a80>{data.rival}</color> got you {data.rivalHits} times. Get even." : data.matches == 0 ? "Hold, aim, let go on gold." : n < 16 ? $"{16 - n} throws you have never landed" : $"Your farthest is {data.far:0} m. Beat it.";
            tryT.text = data.goal >= 0 ? $"Your try:  <color=#ffcc6b>{Moments.Throws[data.goal].name}</color>   {Moments.Throws[data.goal].how}" : ""; nameT.text = net.myName; bool on = net.Online && !net.joining; find.gameObject.SetActive(!on); lobby.gameObject.SetActive(on);
            if (!on)
            {
                meetT.text = "Play over one hotspot or Wi-Fi, up to ten people"; for (int i = 0; i < 4; i++) { bool has = i < net.games.Count && !net.joining; foundB[i].gameObject.SetActive(has); if (!has) continue; var g = net.games[i]; foundT[i].text = g.proto != Net.Proto ? "Another version of the game" : g.name + "'s game"; foundS[i].text = g.proto != Net.Proto ? "Update the game on both phones" : $"{g.n} of {g.max} players     {(g.map < 0 || g.map > 4 ? "Surprise map" : Cast.MapNames[g.map])}{(g.live ? "     already playing, you can jump in" : "")}"; } return;
            }
            bool host = net.role == Net.Role.Host; meetT.text = host ? "Friends can see your game now. Start when everybody is in." : $"You are in {(net.players.Count > 0 ? net.players[0].name : "the")}'s game"; var at = new int[2]; Array.Clear(seatP, 0, 10); foreach (var p in net.players) { if (at[p.team] > 4) continue; int k = at[p.team]++; seatT[p.team, k].text = $"{p.name}   <color=#ffcc6b>{Cast.All[p.type].name}</color>{(p == net.players[0] ? "   host" : "")}"; bool can = host && p != net.players[0]; if (can) seatP[p.team, k] = p; if (can && sure == p) seatT[p.team, k].text = $"Remove {p.name}?"; seatX[p.team, k].gameObject.SetActive(can); seatB[p.team, k].color = p.guid == net.guid ? new Color(1, .75f, .35f, .28f) : new Color(.8f, .95f, .8f, .18f); }
            for (int t = 0; t < 2; t++) for (int i = 0; i < 5; i++) { seatB[t, i].gameObject.SetActive(i < net.size); if (i >= at[t]) { seatX[t, i].gameObject.SetActive(false); seatT[t, i].text = net.bots ? "<color=#9db8a8>computer</color>" : "<color=#9db8a8>free</color>"; seatB[t, i].color = new Color(.8f, .95f, .8f, .06f); } }
            setT[0].text = $"{net.size} VS {net.size}"; setT[1].text = net.map < 0 || net.map > 4 ? "SURPRISE" : Cast.MapNames[net.map]; setT[2].text = Skies[Mathf.Clamp(net.sky, 0, 2)]; setT[3].text = net.bots ? "COMPUTER PLAYS" : "STAY EMPTY"; setT[4].text = net.bots ? Levels[Mathf.Clamp(net.level, 0, 2)] : "NONE"; foreach (var q in setB) q.color = host ? Cell : new Color(Cell.r, Cell.g, Cell.b, .03f);
            startB.gameObject.SetActive(host && Can); startT.text = host ? Can ? "" : "Someone has to be on each team" : net.live ? "Joining the match..." : "Waiting for the host to start"; var ips = Net.Mine(); hostT.text = !host ? "" : ips.Count > 0 ? "If a friend does not see the game, they can type  " + string.Join("  or  ", ips.GetRange(0, Mathf.Min(2, ips.Count))) : "This phone is not on a hotspot or Wi-Fi yet";
        }
        void Update()
        {
            float dt = Mathf.Min(Time.unscaledDeltaTime, .05f); if (!ask.gameObject.activeSelf && keys == null) Taps(dt); Typing(); Twinkle(); foreach (var x in pages) if (x.gameObject.activeSelf) { var g = x.GetComponent<CanvasGroup>(); g.alpha = Mathf.MoveTowards(g.alpha, 1, dt * 5); }
            // drag in the middle to look at the fighter from every side
            float mx = Input.mousePosition.x; if (Input.GetMouseButtonDown(0)) { drag = main.gameObject.activeSelf && Idle; dragX = mx; } if (!Input.GetMouseButton(0)) drag = false; if (drag) { turn -= (mx - dragX) * Px * .45f; dragX = mx; }
            go.color = Color.Lerp(Red, new Color(.90f, .15f, .15f), .5f + .5f * Mathf.Sin(Time.unscaledTime * 2.4f)); dots += dt; if (meet.gameObject.activeSelf) { var d = new string('.', (int)(dots * 2) % 4); findT.text = net.joining ? "Joining" + d : net.games.Count > 0 ? "TAP A GAME TO JOIN" : "Looking for games near you" + d; if (dots > 6) { dots = 0; if (net.role == Net.Role.Host) Refresh(); } }
            if (Input.GetKeyDown(KeyCode.Escape) && !ask.gameObject.activeSelf) { if (main.gameObject.activeSelf) Application.Quit(); else Back(); }
        }
    }
}
