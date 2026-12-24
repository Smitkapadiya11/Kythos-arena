using System.Collections.Generic;
using System.Text;
using UnityEngine;

namespace SnowFight
{
    /// Plays many matches between computer players without drawing anything, to check that fights last long enough and no fighter is hopeless. Started with -balance <matches>.
    public static class Balance
    {
        static int Only { get { var a = System.Environment.GetCommandLineArgs(); int i = System.Array.IndexOf(a, "-only"); return i < 0 ? -1 : int.Parse(a[i + 1]); } }
        public static void Run(int many)
        {
            var o = new StringBuilder("BALANCE\n"); var kills = new int[6]; var downs = new int[6]; var pts = new int[6]; var mins = new float[6]; var dmgBy = new float[6]; var special = new int[6]; var second = new int[6]; int tumbles = 0, downsAll = 0;
            for (int mp = 0; mp < Cast.Maps.Length; mp++) if (Only < 0 || Only == mp) foreach (int size in new[] { 3, 5, 1 })
                {
                    float life = 0, fight = 0, left = 0, sc = 0, gap = 0; int lives = 0, hits = 0, stuck = 0, ended = 0, burn = 0;
                    for (int q = 0; q < many; q++)
                    {
                        Random.InitState(q * 97 + mp * 7 + size); var map = JsonUtility.FromJson<MapData>(Resources.Load<MapAssets>("map_" + Cast.Maps[mp]).rules.text); var s = new Sim(map, Cast.Time(size), Cast.Limit(size), q * 31 + mp); var bots = new List<Bot>(); for (int i = 0; i < size * 2; i++) bots.Add(new Bot(s, s.Add("b" + i, (i * 5 + q + (i >= size ? 2 : 0)) % 6, i % 2, true), 1));
                        var born = new float[10]; var first = new float[10]; var seen = new Vector3[10]; for (int i = 0; i < 10; i++) first[i] = -1;
                        for (int f = 0; !s.over && f < 60 * 400; f++)
                        {
                            foreach (var b in bots) b.Tick(1 / 60f); s.Tick(1 / 60f);
                            foreach (var e in s.events)
                            {
                                if (e.kind == Ev.Hit) { hits++; dmgBy[s.bodies[e.a].type] += e.power; if (first[e.b] < 0) first[e.b] = s.time; }
                                else if (e.kind == Ev.Burn) { burn++; var w = s.bodies[e.a]; if (burn < 60) o.AppendLine($"  burn {q} t{s.time:0.0} b{e.a} {Cast.All[w.type].name} at {e.pos.x:0.0} {e.pos.z:0.0} vel {w.vel.x:0.0} {w.vel.z:0.0} move {w.cmd.move.x:0.0} {w.cmd.move.y:0.0} slow {w.slow:0.0} ground {w.grounded} slide {w.slideTime:0.0}"); } else if (e.kind == Ev.Special) (e.b > 5 ? second : special)[s.bodies[e.a].type]++; else if (e.kind == Ev.Down) tumbles++;
                                else if (e.kind == Ev.Kill) { lives++; downsAll++; life += s.time - born[e.b]; if (first[e.b] >= 0) fight += s.time - first[e.b]; first[e.b] = -1; born[e.b] = s.time + Sim.Respawn; }
                            }
                            s.events.Clear(); foreach (var b in s.bodies) if (b.alive && b.hp >= b.maxHp) first[b.id] = -1; if (f % 300 == 299) foreach (var b in s.bodies) { if (b.alive && (b.pos - seen[b.id]).magnitude < .3f) stuck++; seen[b.id] = b.pos; }
                        }
                        left += s.duration - s.time; if (s.duration - s.time > 1) ended++; sc += s.score[0] + s.score[1]; gap += Mathf.Abs(s.score[0] - s.score[1]); foreach (var b in s.bodies) { kills[b.type] += b.kills; downs[b.type] += b.deaths; pts[b.type] += b.points; mins[b.type] += s.time / 60; }
                    }
                    o.AppendLine($"{Cast.Maps[mp],-10} {size}v{size}  life {life / Mathf.Max(1, lives):0.0}s  first hit to down {fight / Mathf.Max(1, lives):0.0}s  hits per down {hits / (float)Mathf.Max(1, lives):0.0}  downs per match {lives / (float)many:0.0}  score {sc / many:0} gap {gap / many:0} of {Cast.Limit(size)}  ended early {ended}/{many} with {left / many:0}s left  stood still {stuck / (float)many:0.0}  burns {burn / (float)many:0.0}");
                }
            for (int i = 0; i < 6; i++) o.AppendLine($"{Cast.All[i].name,-5} out/down {kills[i] / (float)Mathf.Max(1, downs[i]):0.00}  damage/min {dmgBy[i] / mins[i]:0}  points/min {pts[i] / mins[i]:0.0}  powers/min {special[i] / mins[i]:0.0} + {second[i] / mins[i]:0.0}"); o.AppendLine($"knocked over {tumbles / (float)Mathf.Max(1, downsAll):0.0} times for each knockout"); Debug.Log(o.ToString());
        }
    }
}
