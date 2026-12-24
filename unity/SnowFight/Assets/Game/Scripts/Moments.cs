using System;
using System.Collections.Generic;
using UnityEngine;

namespace SnowFight
{
    /// What makes the next throw worth making. Named throws are found by playing, never sold and never timed out:
    /// a surprise in the match, a book that remembers them, a try the player picks for next time, and a rival who remembers too.
    public class Moments
    {
        [Serializable] public class Book { public int[] found = new int[16]; public int matches, wins, xp, trail, goal = -1, rivalHits; public float far; public string rival = ""; }
        public class Shot { public Vector3 from; public bool air, slide, ice; public float charge; }
        public class Card { public string title, line, rival, rest; public bool win; public int found, fresh, before, after; public int[] tries; }

        public static readonly (string name, string how)[] Throws =
        {
            ("LONG ONE", "Knock someone out from 22 metres"), ("POSTCARD", "Knock someone out from 32 metres"), ("TOO CLOSE", "Knock someone out within 3 metres"), ("SNOW ANGEL", "Knock someone out while you are in the air"),
            ("LOW ROAD", "Knock someone out while sliding"), ("BIRD DOWN", "Hit a jumping player out of the air"), ("NICE SLIDE", "Knock out someone who is sliding"), ("TWO FOR TEA", "Two knockouts in 4 seconds"),
            ("AVALANCHE", "Three knockouts in 9 seconds"), ("BARELY STANDING", "Knock someone out with 20 health or less"), ("QUICK WRIST", "Knock someone out with a flick, no wind-up"), ("COLD REVENGE", "Get the player who last got you"),
            ("LAST SNOWBALL", "Knock someone out in the last 10 seconds"), ("COLD EARS", "Full wind-up, straight to the head"), ("UNTOUCHED", "Five knockouts without going down"), ("ON THIN ICE", "Both of you on the ice"),
        };
        public Book book; readonly Sim sim; readonly Body me; readonly Dictionary<int, Shot> shots = new(); readonly List<int> now = new(); readonly Dictionary<string, int> gotMe = new();
        readonly string startRival; float lastKo = -99, koBefore = -99, hurtAt = -99; int hurtBy = -1, nemesis = -1, streak; bool newBest, goalDone; int freshN; static int inARow;

        public Moments(Sim sim, Body me)
        {
            this.sim = sim; this.me = me; try { book = JsonUtility.FromJson<Book>(PlayerPrefs.GetString("book", "")); } catch (Exception) { } book ??= new Book(); if (book.found == null || book.found.Length != Throws.Length) book.found = new int[Throws.Length]; startRival = book.rival;
        }
        public int Found { get { int n = 0; foreach (var f in book.found) if (f > 0) n++; return n; } }
        public (string name, string how) Goal => book.goal >= 0 && !goalDone ? Throws[book.goal] : ("", "");

        /// Returns what to show, and whether it is something new.
        public (string text, string over, bool big) On(SimEvent e)
        {
            switch (e.kind)
            {
                case Ev.Throw: if (e.a == me.id) shots[e.b] = new Shot { from = me.pos, air = !me.grounded, slide = me.slideTime > 0, ice = sim.OnIce(me.pos), charge = e.power }; return default;
                case Ev.Hit: if (e.b == me.id) { hurtBy = e.a; hurtAt = sim.time; } return default;
                case Ev.Kill: break;
                default: return default;
            }
            var by = sim.bodies[e.a]; var foe = sim.bodies[e.b];
            if (e.b == me.id) { streak = 0; nemesis = e.a; gotMe[by.name] = gotMe.TryGetValue(by.name, out var g) ? g + 1 : 1; return ("DOWN", by.name == startRival ? $"{by.name} again..." : $"{by.name} got you", false); }
            if (e.a != me.id) { if (by.team == me.team && e.b == hurtBy && sim.time - hurtAt < 3) { hurtAt = -99; return (by.name.ToUpper(), "had your back", false); } return default; }

            streak++; shots.TryGetValue(e.ball, out var s); s ??= new Shot { from = me.pos, charge = .5f }; float far = new Vector2(s.from.x - foe.pos.x, s.from.z - foe.pos.z).magnitude; now.Clear();
            if (sim.time - koBefore < 9) now.Add(8); else if (sim.time - lastKo < 4) now.Add(7);
            if (streak == 5) now.Add(14); if (far >= 32) now.Add(1); else if (far >= 22) now.Add(0); if (s.air) now.Add(3); if (s.slide) now.Add(4); if (me.hp <= 20 && me.alive) now.Add(9); if (e.b == nemesis) { now.Add(11); nemesis = -1; }
            if (sim.duration - sim.time < 10) now.Add(12); if (foe.pos.y > .4f && !foe.grounded) now.Add(5); if (foe.slideTime > 0) now.Add(6); if (e.head && s.charge >= .99f) now.Add(13); if (s.ice && sim.OnIce(foe.pos)) now.Add(15); if (s.charge < .2f) now.Add(10); if (far < 3) now.Add(2);
            koBefore = lastKo; lastKo = sim.time; int show = -1; bool fresh = false; string extra = "";
            foreach (int i in now) { if (book.found[i]++ == 0) freshN++; if (book.found[i] == 1 && !fresh) { show = i; fresh = true; } else if (show < 0) show = i; if (i == book.goal && !goalDone) { goalDone = true; show = i; extra = "You called it"; } }
            if (far > book.far + .5f) { if (book.far > 8) newBest = true; book.far = far; if (newBest && !fresh && far > 15) extra = "Farthest yet"; }
            Save(); if (foe.name == startRival && gotMe.Count >= 0 && show < 0) return ("EVEN", $"You got {foe.name} back", true);
            if (show < 0) return (e.head ? "HEADSHOT" : "KNOCKOUT", foe.name, false); string d = show is 0 or 1 ? $" {far:0} m" : "";
            return (Throws[show].name + d, extra != "" ? extra : fresh ? "New throw for your book" : foe.name, fresh || extra != "");
        }

        public Card End(System.Random rng)
        {
            int a = sim.score[me.team], b = sim.score[1 - me.team]; bool win = a > b; book.matches++; if (win) book.wins++; inARow++; if (goalDone) book.goal = -1;
            string top = ""; int n = 0; foreach (var k in gotMe) if (k.Value > n) { n = k.Value; top = k.Key; } if (n >= 2) { book.rival = top; book.rivalHits = n; }
            var open = new List<int>(); for (int i = 0; i < Throws.Length; i++) if (book.found[i] == 0) open.Add(i); if (open.Count < 2) for (int i = 0; i < Throws.Length; i++) if (!open.Contains(i)) open.Add(i);
            int x = open[rng.Next(open.Count)], y = x; while (y == x) y = open[rng.Next(open.Count)];
            int was = book.xp; book.xp += 25 + (win ? 25 : 0) + me.points + freshN * 20; Save(); return new Card
            {
                before = was, after = book.xp,
                title = a == b ? "DRAW" : win ? "VICTORY" : b - a <= 20 ? "SO CLOSE" : "THEY GOT THIS ONE", line = $"{me.kills} knockout{(me.kills == 1 ? "" : "s")}   ·   farthest ever {book.far:0} m" + (newBest ? "  (new)" : ""), win = win, found = Found, fresh = freshN,
                rival = n >= 2 ? $"{top} got you {n} times. Look out for them next match." : startRival != "" ? $"{startRival} is still out there." : "", tries = new[] { x, y }, rest = inARow >= 4 && inARow % 2 == 0 ? "Four or more in a row. Everything is saved, so this is a good place to stop." : ""
            };
        }
        public void Pick(int t) { book.goal = t; Save(); }
        public void Save() { PlayerPrefs.SetString("book", JsonUtility.ToJson(book)); }
    }
}
