using System.Collections.Generic;
using UnityEngine;

namespace SnowFight
{
    /// Walks to the nearest enemy, strafes in range, leads its throws and misses like a person. Backs off when hurt, fetches warmth, uses its power when it makes sense.
    public class Bot
    {
        readonly Sim sim; public readonly Body me; readonly List<Vector3> path = new(); readonly int level; readonly float nerve;
        Body foe; float think, strafe = 1, holdUntil, nextThrow, error, yaw, dodge, seenFor, power, power2, kneel; bool sees, away; Vector3 goal, roam, lastAt; bool wants; int stuck;

        public Bot(Sim s, Body b, int level = 1) { sim = s; me = b; this.level = level; yaw = b.yaw; think = Random.value * .3f; nerve = Random.Range(.8f, 1.25f); }

        public void Tick(float dt)
        {
            if (!me.alive) { path.Clear(); nextThrow = sim.time + 1; seenFor = 0; me.cmd = new Cmd { yaw = me.yaw, aimAt = me.cmd.aimAt }; return; }
            if ((think -= dt) <= 0) Think();
            seenFor = sees ? seenFor + dt : 0; var c = new Cmd(); Vector3 go = default, n = Sim.Dir(yaw);
            if (foe != null && foe.alive && sees)
            {
                var to = foe.pos - me.pos; to.y = 0; float dist = to.magnitude; n = to / Mathf.Max(.1f, dist); float near = me.type == 4 ? 2.5f : 8, far = me.type == 4 ? 5 : 16;
                go = new Vector3(n.z, 0, -n.x) * strafe + n * (away ? -.9f : dist > far ? .8f : dist < near ? -.6f : .1f);
                if (sim.time > nextThrow && me.ammo > 0 && seenFor > .55f - .15f * level)
                {
                    holdUntil = sim.time + (me.free > 0 ? .12f : Random.Range(.3f, .8f)); nextThrow = holdUntil + Random.Range(.5f, 1.5f) * (1.35f - .3f * level) * nerve; error = Random.Range(-1f, 1f) * (.42f + dist * .072f) * (1.7f - .55f * level) + (foe.vel.magnitude > 5 ? Random.Range(-.5f, .5f) : 0);
                }
                c.fire = sim.time < holdUntil; float t = dist / Sim.BallSpeed(me.charge);
                c.aimAt = foe.pos + Vector3.up * 1.05f + new Vector3(foe.vel.x, 0, foe.vel.z) * (t * .75f) + new Vector3(n.z, .22f, -n.x) * error;
            }
            else
            {
                while (path.Count > 0 && (new Vector3(me.pos.x, 0, me.pos.z) - path[0]).magnitude < .8f) path.RemoveAt(0);
                if (path.Count > 0) { go = path[0] - me.pos; go.y = 0; n = go.normalized; go = n; } c.aimAt = me.pos + Vector3.up * 1.4f + n * 10; if (me.ammo == Sim.AmmoMax && Random.value < .002f && go.sqrMagnitude > .5f) c.slide = sim.map.lava.Length == 0 || Dry(me.pos, go.normalized, 5.5f, .2f);
            }
            if (go.sqrMagnitude > .1f) { var next = me.pos + go.normalized * 1.3f; if (sees && sim.Blocked(next, me.radius, me.pos.y, Sim.Step) || Sim.Zone(sim.map.lava, next, .6f)) { strafe = -strafe; if (sees) go = -go * .5f; } }
            if (sim.map.lava.Length > 0) go = Cool(go);
            yaw = Mathf.MoveTowardsAngle(yaw, Mathf.Atan2(n.x, n.z) * Mathf.Rad2Deg, 400 * dt); c.yaw = yaw; c.move = Vector2.ClampMagnitude(new Vector2(go.x, go.z), 1);
            if (dodge > 0 && (sim.map.lava.Length == 0 || go.sqrMagnitude > .1f && Dry(me.pos, go.normalized, 5.5f, .2f))) { if (Random.value < .4f) c.jump = true; else if (Random.value < .5f) c.slide = true; else c.dash = true; dodge = 0; }
            if (power > 0) { c.special = true; power -= dt; } if (power2 > 0) { c.special2 = true; power2 -= dt; }
            if (me.crouch != kneel > 0 && !c.slide && !me.prev.slide && new Vector2(me.vel.x, me.vel.z).magnitude < me.speed * .7f && !me.Low) c.slide = true; kneel -= dt; if (me.crouch) c.move *= .6f; if (me.down > 0) c.dash = me.down < Sim.RiseTime - .25f && level > 0 && stuck == 0 && nerve > 1; me.cmd = c;
        }

        bool Dry(Vector3 at, Vector3 dir, float far, float pad) { for (float d = .4f; d <= far; d += .5f) if (Sim.Zone(sim.map.lava, at + dir * d, pad)) return false; return true; }

        /// Turns the way it wants to go just enough to stay out of the lava, looking ahead along the speed it already has.
        Vector3 Cool(Vector3 go)
        {
            if (Sim.Zone(sim.map.lava, me.pos, .1f))
            {   // in it: the shortest way out that no wall closes
                Vector3 best = go; float near = 99; for (int k = 0; k < 16; k++) { var d = Quaternion.Euler(0, k * 22.5f, 0) * Vector3.forward; for (float f = .4f; f < near; f += .4f) { var p = me.pos + d * f; if (sim.Blocked(p, me.radius, me.pos.y, Sim.Step)) break; if (!Sim.Zone(sim.map.lava, p, .15f)) { near = f; best = d; } } }
                return best;
            }
            var v = new Vector3(me.vel.x, 0, me.vel.z); var from = me.pos + v * .16f; float want = Mathf.Min(1, go.magnitude), pad = sees ? .5f : .12f; bool drift = Sim.Zone(sim.map.lava, from, pad); if (want < .1f && !drift) return go; var dir = want < .1f ? -v.normalized : go.normalized; if (drift) want = 1;
            for (int k = 0; k < 12; k++) { float a = (k + 1) / 2 * 30 * ((k & 1) == 0 ? 1 : -1); var d = Quaternion.Euler(0, a, 0) * dir; if (Dry(from, d, 1.5f, pad) && (k == 0 || !sim.Blocked(me.pos + d * .8f, me.radius, me.pos.y, Sim.Step))) return d * want; }
            return drift ? -v.normalized : go;
        }

        void Think()
        {
            think = .25f + Random.value * .15f; foe = null; float best = 1e9f; int close = 0;
            foreach (var b in sim.bodies)
            {
                if (!b.alive || b.team == me.team) continue; float d = (b.pos - me.pos).magnitude; if (d < 6) close++; if (d > 5 && sim.Hidden(b)) continue;
                if (!sim.Clear(me.pos + Vector3.up * 1.5f, b.pos + Vector3.up * 1.2f)) d += 25; if (b == foe) d -= 4; if (d < best) { best = d; foe = b; }
            }
            if (sees && best > 9 && !away && kneel < -3 && Random.value < .12f) kneel = Random.Range(1.2f, 2.4f); if (best < 6 || away) kneel = Mathf.Min(kneel, 0); sees = foe != null && best < 25; away = me.hp < me.maxHp * .3f; if (Random.value < .2f) strafe = -strafe; dodge = 0; path.Clear();
            if (!sees || away)
            {   // hurt or alone: the nearest thing worth having, otherwise the nearest enemy
                goal = foe?.pos ?? new Vector3(Random.Range(-12, 12), 0, Random.Range(-12, 12)); wants = false; float bd = away ? 40 : 11;
                foreach (var p in sim.map.pickups) if (!p.gone && (p.kind == 0 ? me.hp < me.maxHp * .75f : p.kind == 2 ? me.shield < 25 : sim.time >= me.overUntil)) { float d = new Vector2(p.x - me.pos.x, p.z - me.pos.z).magnitude; if (d < bd) { bd = d; goal = new Vector3(p.x, 0, p.z); wants = true; } }
                if (!sees || wants && away) { bool way = sim.Path(me.pos, goal, path); if (!way && wants) { wants = false; if (foe != null) way = sim.Path(me.pos, foe.pos, path); } if (!way && !sees) sim.Path(me.pos, roam, path); if (wants && away && bd < 14) sees = false; }
            if (!sees && (me.pos - lastAt).magnitude < .5f && ++stuck > 3) { stuck = 0; roam = new Vector3(Random.Range(-20, 20), 0, Random.Range(-20, 20)); sim.Path(me.pos, roam, path); think = 1.6f; if (path.Count == 0) dodge = 1; } else if ((me.pos - lastAt).magnitude >= .5f) stuck = 0; lastAt = me.pos;
            }
            foreach (var o in sim.balls) if (o.team != me.team && (o.pos - me.pos).magnitude < 9 && Vector3.Dot(o.vel.normalized, (me.pos + Vector3.up - o.pos).normalized) > .96f && Random.value < .16f + .14f * level) dodge = 1;
            if (me.specialCd <= 0 && Random.value < .3f + .2f * level) {
            bool use = me.type switch { 0 => sees && best < 13, 1 => sees && me.hp < me.maxHp * .6f && best > 5, 2 => sees && (away || best > 14), 3 => me.hp < me.maxHp * .6f, 4 => close > 0 || best < 6, _ => sees }; if (use && me.type == 2 && sim.map.lava.Length > 0 && !Dry(me.pos, Sim.Dir(yaw), 8, .3f)) use = false; if (use) power = .1f; }
            if (me.special2Cd > 0 || Random.value > .25f + .2f * level) return; bool two = me.type switch { 0 => sees && best < 16, 1 => sees && best is > 3 and < 15, 2 => close > 1 || away && best < 14, 3 => best < 12, 4 => sees && best is > 2.5f and < 8, _ => sees && best is > 6 and < 24 }; if (two && me.type == 4 && sim.map.lava.Length > 0 && !Dry(me.pos, Sim.Dir(yaw), 10, .3f)) two = false; if (two) power2 = .1f;
        }
    }
}
