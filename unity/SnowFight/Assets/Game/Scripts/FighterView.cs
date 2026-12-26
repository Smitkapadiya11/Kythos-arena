using System.Collections.Generic;
using UnityEngine;

namespace SnowFight
{
    /// Draws one fighter. Captured clips give the base motion; on top of that the legs turn with the run, the chest and
    /// head follow the aim, both hands pack the snowball, feet stand on steps, hits push the body and knockouts go limp.
    [DefaultExecutionOrder(-10)]
    public class FighterView : MonoBehaviour
    {
        static readonly int PSpeed = Animator.StringToHash("Speed"), PRate = Animator.StringToHash("Rate"), PAir = Animator.StringToHash("Air"),
            PSlide = Animator.StringToHash("Slide"), PCrouch = Animator.StringToHash("Crouch"), PRoll = Animator.StringToHash("Roll"), PRise = Animator.StringToHash("Rise"), PDance = Animator.StringToHash("Dance"), PThrow = Animator.StringToHash("ThrowT"), IdFlash = Shader.PropertyToID("_Flash"), IdCaked = Shader.PropertyToID("_Caked"), IdTeam = Shader.PropertyToID("_Team"), IdLamp = Shader.PropertyToID("_Lamp"), IdSun = Shader.PropertyToID("_Sunlit");
        static readonly int[] IdSplat = { Shader.PropertyToID("_Splat0"), Shader.PropertyToID("_Splat1"), Shader.PropertyToID("_Splat2"), Shader.PropertyToID("_Splat3") };
        const float WindUp = .185f, LetGo = .275f;        // points of the throw clip: arm furthest back, fingers open
        public Body body; public Transform hand; public bool mine; public System.Action<Vector3> onStep;
        public Vector3 aimAt; public float[] lamps; public float testThrow = -1; public bool Limp { get; private set; }
        Animator an; SkinnedMeshRenderer skin; MeshRenderer[] extra; MaterialPropertyBlock mpb; Transform hips, head; readonly List<Rigidbody> rag = new(); Transform ball;
        float sunlit = 1; float legYaw, aimYaw, throwT, throwW, handW, flash, caked, fade, speed, ikW, lastL, lastR, stop, leg = .85f; bool throwing, backwards;
        Vector3 shove, shoveV, lean, lastVel; Vector3 footL, footR, stagger; class Splat { public Transform bone; public Vector3 at; public float size; } readonly Splat[] splats = { new(), new(), new(), new() }; int splatN; static readonly HumanBodyBones[] SplatOn = { HumanBodyBones.Head, HumanBodyBones.Chest, HumanBodyBones.Spine, HumanBodyBones.Hips, HumanBodyBones.LeftUpperArm, HumanBodyBones.RightUpperArm, HumanBodyBones.LeftUpperLeg, HumanBodyBones.RightUpperLeg };
        int blinkAt = -1; float blink, dip, dipV, sway, swayT, lastFall, drive; bool wasUp; public static float Raise; Vector3 lag; float idle, breath, stride = 1, aimW = 1, riseB, downT, whole, scoop, scoopT, turnW; bool downed; Transform[] bones; Quaternion[] was; Vector3 hipWas; public bool pose, dance; float gripW, gripC, full, ready; Quaternion[] bind; Vector3 hipBind; Quaternion[] footBind = new Quaternion[2]; Quaternion headBind; float stand; float sway01 => Mathf.PerlinNoise(sway, swayT * .5f) * 2 - 1; Hands hands;

        /// No team glow around the fighter in the lobby.
        public void Plain(Mesh close) { mpb.SetColor(IdTeam, Color.clear); if (close) skin.sharedMesh = close; }
        public void Init(Body b, GameAssets a, Color team, Mesh ballMesh)
        {
            body = b; cam = Camera.main.transform; lodT = Random.value * .2f; an = GetComponent<Animator>(); an.runtimeAnimatorController = a.motion; an.applyRootMotion = false;
            an.cullingMode = AnimatorCullingMode.CullUpdateTransforms; skin = GetComponentInChildren<SkinnedMeshRenderer>(); mpb = new MaterialPropertyBlock(); extra = GetComponentsInChildren<MeshRenderer>();
            mpb.SetColor(IdTeam, new Color(team.r, team.g, team.b, .5f)); skin.SetPropertyBlock(mpb);
            hips = an.GetBoneTransform(HumanBodyBones.Hips); head = an.GetBoneTransform(HumanBodyBones.Head); hand = an.GetBoneTransform(HumanBodyBones.RightHand);
            Tall = head.position.y - transform.position.y + .215f; leg = hips.position.y - an.GetBoneTransform(HumanBodyBones.LeftFoot).position.y;
            ball = new GameObject("held", typeof(MeshFilter), typeof(MeshRenderer)).transform; ball.GetComponent<MeshFilter>().sharedMesh = ballMesh;
            ball.GetComponent<MeshRenderer>().sharedMaterial = a.snow; ball.SetParent(transform, false);
            blinkAt = skin.sharedMesh.GetBlendShapeIndex("blink"); if (blinkAt < 0 && skin.sharedMesh.blendShapeCount > 0) blinkAt = 0; blink = Random.Range(1, 4f); sway = Random.value * 9; hands = new Hands(an); BuildRagdoll(); bones = hips.GetComponentsInChildren<Transform>(); was = new Quaternion[bones.Length]; bind = new Quaternion[bones.Length]; for (int i = 0; i < bones.Length; i++) bind[i] = bones[i].localRotation; var up = Quaternion.Inverse(transform.rotation); hipBind = up * (hips.position - transform.position); headBind = up * head.rotation; footBind[0] = up * an.GetBoneTransform(HumanBodyBones.LeftFoot).rotation; footBind[1] = up * an.GetBoneTransform(HumanBodyBones.RightFoot).rotation; legYaw = aimYaw = b.yaw;
        }

        // ---- moments ----
        public bool Whipping => throwing && throwT < LetGo && !Limp;
        public Vector3 Palm => Hands.Ball(hands.right, full); public Transform Head => head; public float Tall { get; private set; } = 1.8f; public float BallSize => Mathf.Lerp(Hands.Small, Hands.Big, full) * 2;
        public void Released() { throwing = true; throwT = Mathf.Clamp(throwT > LetGo ? 0 : throwT, WindUp * .82f, WindUp); throwW = 1; idle = 0; }
        public void Hit(Vector3 dir, float power, bool headshot, Vector3 at)
        {
            // snow sticks where the ball landed and stays on that part of the body
            Transform near = null; float d = 1e9f; foreach (var h in SplatOn) { var t = an.GetBoneTransform(h); if (!t || headshot != (h == HumanBodyBones.Head)) continue; float m = (t.position - at).sqrMagnitude; if (m < d) { d = m; near = t; } }
            if (near) { var c = near.position + (headshot ? Vector3.up * .08f : Vector3.zero); var p = at - c; p = c + Vector3.ClampMagnitude(p - dir * .1f, headshot ? .115f : .16f); var s = splats[splatN++ % 4]; s.bone = near; s.at = near.InverseTransformPoint(p); s.size = headshot ? Mathf.Lerp(.055f, .085f, Mathf.Clamp01(power / 60)) : Mathf.Lerp(.1f, .17f, Mathf.Clamp01(power / 60)); }
            float k = Mathf.Clamp(power / 45, .4f, 1.4f); shoveV += transform.InverseTransformDirection(dir) * (headshot ? 20 : 15) * k; stagger = transform.InverseTransformDirection(dir) * .2f * k; idle = 0;
            flash = 1; dipV -= 1.5f * k; blink = Mathf.Min(blink, .16f); caked = Mathf.Min(.5f, caked + .14f * k); stop = .04f + .05f * k;
        }
        float lodT; Transform cam; float castT = 9; int castK; const float CastLen = .75f;
        /// Each power has its own move, so you can read it from across the arena.
        public void Cast(int kind) { castK = kind; idle = 0; if (kind == 0) return; castT = 0; if (kind is 1 or 4 or 9) dipV -= 2.6f; if (kind is 6 or 8) flash = 1; if (kind == 2) { dipV -= 1.2f; flash = 1; } }
        /// The body goes limp and flies: feet leave the ground, the chest turns over the hips.
        int smooth;
        void Rag(Vector3 launch, float spin)
        {
            Limp = true; an.enabled = false; skin.updateWhenOffscreen = true; ball.gameObject.SetActive(false); var flat = new Vector3(launch.x, 0, launch.z); var axis = flat.sqrMagnitude > .01f ? Vector3.Cross(Vector3.up, flat.normalized) : transform.right; var turn = axis * spin + Random.insideUnitSphere * .9f; var mid = transform.position + Vector3.up * .95f;
            foreach (var r in rag) { r.interpolation = RigidbodyInterpolation.None; r.position = r.transform.position; r.rotation = r.transform.rotation; } Physics.SyncTransforms(); smooth = 3;
            foreach (var r in rag) { r.isKinematic = false; r.GetComponent<Collider>().enabled = true; r.linearVelocity = launch + Vector3.Cross(turn, r.position - mid); r.angularVelocity = turn + (r.transform == hips ? default : Random.insideUnitSphere * 5); }
        }
        public void KnockOut(Vector3 dir)
        {
            if (Limp && !downed) return; bool flying = Limp; downed = false; dir.y = 0; dir = dir.sqrMagnitude > .01f ? dir.normalized : -transform.forward; if (flying) foreach (var r in rag) r.linearVelocity += dir * 2 + Vector3.up * 1.5f; else Rag(lastVel * .6f + dir * 4.6f + Vector3.up * 4.2f, 4.2f); if (blinkAt >= 0) skin.SetBlendShapeWeight(blinkAt, 100);
        }
        /// Knocked over but not out: limp through the air, then back on your feet.
        public void KnockDown(Vector3 launch) { if (Limp) return; downed = true; downT = 0; throwing = false; throwW = 0; lastVel = launch; Rag(launch + Vector3.up * .6f, 3.4f); }
        void Rise(Vector3 pos)
        {
            for (int i = 0; i < bones.Length; i++) was[i] = bones[i].localRotation; hipWas = hips.position; var f = hips.position - head.position; legYaw = Mathf.Atan2(f.x, f.z) * Mathf.Rad2Deg; Limp = downed = false; Stiff(); transform.position = pos; riseB = 1; aimW = 0; speed = 0; lean = default; transform.rotation = Quaternion.Euler(0, legYaw, 0); an.enabled = true; an.Play("Rise", 0, 0); skin.updateWhenOffscreen = false;
        }
        void Stiff() { foreach (var r in rag) { if (!r.isKinematic) { r.linearVelocity = default; r.angularVelocity = default; } r.isKinematic = true; r.GetComponent<Collider>().enabled = false; } }
        public void Respawn()
        {
            Limp = downed = false; an.enabled = true; dip = dipV = drive = riseB = 0; aimW = 1; lag = default; foreach (var s in splats) s.size = 0; skin.updateWhenOffscreen = false; caked = 0; shove = shoveV = default; throwing = false; throwW = 0; Stiff();
            castT = 9; legYaw = aimYaw = body.yaw; an.Rebind(); an.Update(0);
        }
        public bool Hidden { set { if (skin.enabled == value) { skin.enabled = !value; foreach (var x in extra) x.enabled = !value; ball.GetComponent<MeshRenderer>().enabled = !value; } } }
        public Vector3 BodyAt => Limp ? hips.position : transform.position + Vector3.up;

        // ---- every frame ----
        public void Animate(Vector3 pos, float dt)
        {
            castT += dt; flash = Mathf.MoveTowards(flash, 0, dt * 7); caked = Mathf.MoveTowards(caked, 0, dt * .12f);
            mpb.SetFloat(IdFlash, flash * flash * (mine ? .5f : .9f)); if ((lodT -= dt) < 0 && cam) { lodT = .2f; float far = (cam.position - transform.position).magnitude; int lod = Mathf.Min(far < 5.5f ? 0 : far < 11 ? 1 : far < 20 ? 2 : 3, skin.sharedMesh.lodCount - 1); if (skin.forceMeshLod != lod) skin.forceMeshLod = (short)lod; } mpb.SetFloat(IdCaked, caked);
            sunlit = Mathf.MoveTowards(sunlit, Physics.Raycast(BodyAt + Vector3.up * .2f, Mood.Dir, 60, 1) ? 0 : 1, dt * 5); mpb.SetFloat(IdSun, sunlit);
            if (lamps != null) { var dir = Vector3.zero; float sum = 0; for (int i = 0; i + 6 < lamps.Length; i += 7) { var d = new Vector3(lamps[i], lamps[i + 1], lamps[i + 2]) - BodyAt; float q = lamps[i + 6] * 2.4f / (1.2f + d.sqrMagnitude); sum += q; dir += d.normalized * q; } dir = dir.normalized; mpb.SetVector(IdLamp, new Vector4(dir.x, dir.y, dir.z, Mathf.Min(1.6f, sum) * (Mood.Night ? 1 : .35f))); }
            for (int i = 0; i < 4; i++) { var s = splats[i]; if (!s.bone) continue; s.size = Mathf.MoveTowards(s.size, 0, dt * (s.bone == head ? .03f : .02f)); var w = s.bone.TransformPoint(s.at); mpb.SetVector(IdSplat[i], new Vector4(w.x, w.y, w.z, s.size)); }
            skin.SetPropertyBlock(mpb); foreach (var x in extra) x.SetPropertyBlock(mpb);
            if (Limp)
            {
                if (smooth > 0 && --smooth == 0) foreach (var r in rag) r.interpolation = RigidbodyInterpolation.Interpolate; foreach (var r in rag) r.linearVelocity += Vector3.down * ((Sim.BodyG + Physics.gravity.y) * dt); if (!downed) return; downT += dt; var off = body.pos - hips.position; off.y = 0; off = Vector3.ClampMagnitude(off, 1.5f) * Mathf.Min(1, downT * 2) * (22 * dt); foreach (var r in rag) r.linearVelocity += off;      // the limp body is steered to where the rules say it is. Its root stays put: moving it would drag every limb along a second time
                if (downT > .3f && body.down < Sim.RiseTime) Rise(pos); else return;
            }
            stagger = Vector3.Lerp(stagger, default, 1 - Mathf.Exp(-6 * dt)); transform.position = pos + (mine ? .5f : 1) * (transform.rotation * stagger); stop -= dt; an.speed = stop > 0 ? .05f : 1;                     // a tiny freeze sells the hit
            var v = new Vector3(body.vel.x, 0, body.vel.z); float sp = v.magnitude;
            aimYaw = mine ? body.yaw : Mathf.LerpAngle(aimYaw, body.yaw, 1 - Mathf.Exp(-14 * dt));

            // legs run where the body goes; past sideways they run backwards instead of twisting round
            float want = aimYaw;
            if (sp > .6f)
            {
                float off = Mathf.DeltaAngle(aimYaw, Mathf.Atan2(v.x, v.z) * Mathf.Rad2Deg);
                if (backwards ? Mathf.Abs(off) < 85 : Mathf.Abs(off) > 105) backwards = !backwards;
                if (backwards) off = Mathf.DeltaAngle(180, off);
                want = aimYaw + Mathf.Clamp(off, -75, 75);
            }
            else { backwards = false; if (!pose && Mathf.Abs(Mathf.DeltaAngle(legYaw, aimYaw)) < 26) want = legYaw; }  // feet stay planted until the turn is big
            bool rolling = body.dashTime > 0, rising = body.down > 0; if (rolling && sp > 1) { want = Mathf.Atan2(v.x, v.z) * Mathf.Rad2Deg; backwards = false; }
            aimW = Mathf.MoveTowards(aimW, rolling || rising ? 0 : 1, dt * (rolling ? 12 : 5)); if (!rising) legYaw = Mathf.LerpAngle(legYaw, want, 1 - Mathf.Exp(-(rolling ? 30 : 11) * dt)); riseB = Mathf.MoveTowards(riseB, 0, dt * 3.2f);

            // lean into acceleration
            var acc = Vector3.ClampMagnitude((body.vel - lastVel) / Mathf.Max(dt, .004f), 30); acc.y = 0; lastVel = body.vel;
            lean = Vector3.Lerp(lean, rolling || rising ? default : acc * .6f + v * (body.rush > 0 ? 1.6f : .75f), 1 - Mathf.Exp(-8 * dt)); var axis = Vector3.Cross(Vector3.up, lean);
            transform.rotation = Quaternion.AngleAxis(Mathf.Min(lean.magnitude, body.rush > 0 ? 24 : 15), axis) * Quaternion.Euler(0, legYaw, 0);

            // the clips walk at 1.3, run at 7.4 and sprint at 11 metres a second. In between, the steps get shorter as well as slower, so a foot on the ground stays where it is
            speed = Mathf.Lerp(speed, sp, 1 - Mathf.Exp(-14 * dt)); float k = speed * .78f / leg, par, own, rate; bool low = body.crouch && body.grounded && !rolling;
            if (low) { par = Mathf.Clamp01(k / .8f); own = 1.05f * Mathf.Max(par, .2f); rate = Mathf.Clamp(k / own, .8f, 1.7f); }
            else if (k < 1.3f) { par = k / 1.3f; own = Mathf.Max(k, .1f); rate = 1; }
            else if (k < 7.4f) { float w = Mathf.Pow(Mathf.Clamp01((1.07f * k - 1.39f) / (4.03f + .337f * k)), .55f); par = 1 + w; own = Mathf.Lerp(1.39f, 5.42f, w) / Mathf.Lerp(1.07f, .733f, w); rate = Mathf.Lerp(Mathf.Pow(k / own, .4f), 1.1f, w); }
            else { float w = Mathf.Clamp01((.733f * k - 5.42f) / (.48f + .2f * k)); par = 2 + w; own = Mathf.Lerp(5.42f, 5.9f, w) / Mathf.Lerp(.733f, .533f, w); rate = Mathf.Lerp(1.1f, 1, w); }
            stride = Mathf.Lerp(stride, Mathf.Clamp(k / (own * rate), .45f, 1.6f), 1 - Mathf.Exp(-12 * dt)); an.SetFloat(PSpeed, par); an.SetFloat(PRate, (backwards ? -1 : 1) * rate);
            an.SetBool(PAir, !body.grounded && !rising); an.SetBool(PSlide, body.slideTime > 0); an.SetBool(PCrouch, low); an.SetBool(PRoll, rolling); an.SetBool(PRise, rising); an.SetBool(PDance, dance);

            // weight: knees take up landings and hard stops, hips trail behind sudden moves and drive the throw
            if (!body.grounded) { wasUp = true; lastFall = Mathf.Min(lastFall, body.vel.y); } else if (wasUp) { wasUp = false; dipV += Mathf.Max(lastFall, -9) * .24f; lastFall = 0; }
            float brake = Mathf.Max(0, -Vector3.Dot(acc, v.normalized)); dipV -= brake * .035f * dt * 60 * .25f; dipV += (-dip * 150 - dipV * 17) * dt; dip = Mathf.Clamp(dip + dipV * dt, -.26f, .05f); lag = Vector3.Lerp(lag, Vector3.ClampMagnitude(acc * -.0035f, .07f), 1 - Mathf.Exp(-9 * dt));
            swayT += dt * .9f; drive = Mathf.Lerp(drive, throwW <= 0 ? 0 : throwT < LetGo && !Whipping ? -throwT / WindUp : Mathf.Clamp01(1.6f - throwT * 1.8f), 1 - Mathf.Exp(-(Whipping ? 26 : 12) * dt));
            blink -= dt; if (blinkAt >= 0) skin.SetBlendShapeWeight(blinkAt, blink < .16f ? Mathf.Sin(Mathf.Clamp01(1 - blink / .16f) * Mathf.PI) * 100 : 0); if (blink <= 0) blink = Random.value < .15f ? .3f : Random.Range(1.8f, 5.5f);

            // arm: goes back while you hold, whips forward when you let go
            if (body.charging) { throwing = false; throwW = Mathf.MoveTowards(throwW, 1, dt * 9); if (throwT > LetGo) { throwT += dt * 3.4f; if (throwT >= 1) throwT = 0; } else throwT = Mathf.MoveTowards(throwT, WindUp * (.5f + .5f * body.charge), dt * .8f); }      // straight out of the last throw into the next one
            else if (throwing) { throwT += dt * (throwT < .34f ? 1.75f : 1.35f) * (stop > 0 ? .1f : 1); if (throwT > .58f) throwW = Mathf.MoveTowards(throwW, 0, dt * 4.5f); if (throwT >= 1 || throwW <= 0) { throwing = false; throwT = 0; } }
            else { throwW = Mathf.MoveTowards(throwW, 0, dt * 6); if (throwW <= 0) throwT = 0; }
            an.SetFloat(PThrow, Mathf.Clamp(throwT, 0, .99f)); an.SetLayerWeight(1, Mathf.SmoothStep(0, 1, throwW)); whole = Mathf.MoveTowards(whole, body.grounded && !body.crouch && !body.Low && speed < 2.2f ? Mathf.Clamp01(1.5f - speed * .7f) : 0, dt * 6); an.SetLayerWeight(2, Mathf.SmoothStep(0, 1, throwW) * whole);
            if (testThrow >= 0) { an.SetFloat(PThrow, testThrow * .99f); an.SetLayerWeight(1, 1); an.SetLayerWeight(2, 1); }
            handW = Mathf.MoveTowards(handW, (pose || body.charging) && (pose ? idle % 6.5f is > 2.4f and < 4.2f : body.charge < .3f && speed < 3) ? 1 : 0, dt * (pose ? 3 : 8));    // second hand packs the snow first
            bool dig = low && !body.charging && body.ammo < Sim.AmmoMax && !throwing && speed < .6f; scoop = Mathf.MoveTowards(scoop, dig ? 1 : 0, dt * 5); scoopT += dt * 2.9f;

            shoveV += (-shove * 190 - shoveV * 16) * dt; shove += shoveV * dt; shove = Vector3.ClampMagnitude(shove, .9f);
            bool show = body.ammo > 0 && !throwing && !rolling && !rising && scoop < .5f; ball.gameObject.SetActive(show); full = body.charging ? Mathf.MoveTowards(full, body.charge, dt * 4) : Whipping ? full : Mathf.MoveTowards(full, 0, dt * 3); fade = BallSize;
            gripW = Mathf.MoveTowards(gripW, show || Whipping ? 1 : 0, dt * (throwing ? 16 : 9)); gripC = 1;

            ready = Mathf.MoveTowards(ready, show && !pose && !body.charging && !low && body.grounded && throwW <= 0 && speed < 2.4f && castT > CastLen && !dance ? 1 : 0, dt * 4);
            stand = Mathf.MoveTowards(stand, pose && !dance ? 1 : 0, stand == 0 && pose && !dance ? 1 : dt * 4); if (pose) { full = .8f; fade = BallSize; }
            // standing still: breathe
            breath += dt * Mathf.Lerp(1.7f, 4, Mathf.Clamp01(speed / 6)); idle = show && speed < .4f && body.grounded && !body.charging && throwW <= 0 ? idle + dt : 0;
        }

        void OnAnimatorIK(int layer)
        {
            if (layer != 2 || Limp) return;
            float planted = 1 - Mathf.SmoothStep(0, 1, throwW) * whole, still = Mathf.Clamp01(1 - speed) * ikW * planted * (body.crouch ? .3f : 1), sw = Mathf.PerlinNoise(sway, swayT * .35f) * 2 - 1; var fwd = Quaternion.Euler(0, aimYaw, 0);
            an.bodyPosition += Vector3.up * (.045f * leg * still + dip * leg / .85f + Mathf.Sin(breath) * .004f * still - Mathf.Abs(sw) * .008f * still) + lag + transform.right * (sw * .032f * still) + fwd * new Vector3(0, -.035f * Mathf.Abs(drive), drive > 0 ? drive * .11f : drive * .07f) * ikW * planted;
            an.bodyRotation = Quaternion.AngleAxis(drive * -16, Vector3.up) * Quaternion.AngleAxis(sw * -2.2f * still, transform.forward) * Quaternion.AngleAxis(-dip * 55, transform.right) * an.bodyRotation;
            // chest and head follow the aim, hits bend the spine like a spring
            float twist = Mathf.Clamp(Mathf.DeltaAngle(legYaw, aimYaw), -80, 80), pitch = 0; var to = aimAt - (transform.position + Vector3.up * 1.5f);
            if (to.sqrMagnitude > 1) pitch = Mathf.Clamp(-Mathf.Asin(to.normalized.y) * Mathf.Rad2Deg, -35, 35);
            var turn = Quaternion.Euler(pitch * .3f - Mathf.Max(0, drive) * 16 + shove.z * 32 + Mathf.Sin(breath) * 1.1f, twist * .5f, -shove.x * 28); turn = Quaternion.Slerp(Quaternion.identity, turn, aimW);
            foreach (var bone in Spine) { var t = an.GetBoneTransform(bone); if (t) an.SetBoneLocalRotation(bone, Quaternion.Inverse(t.parent.rotation) * transform.rotation * turn * Quaternion.Inverse(transform.rotation) * t.parent.rotation * t.localRotation); }
            an.SetLookAtWeight(.8f * aimW, 0, .85f, 0, .55f); an.SetLookAtPosition(aimAt);
            ikW = Mathf.MoveTowards(ikW, body.grounded && !body.Low && body.down <= 0 ? 1 : 0, Time.deltaTime * 6);
            Foot(AvatarIKGoal.LeftFoot, ref footL); Foot(AvatarIKGoal.RightFoot, ref footR);
        }
        static readonly HumanBodyBones[] Spine = { HumanBodyBones.Spine, HumanBodyBones.Chest };

        /// Hands come last, on top of the clip: palm up under a tossed ball, two palms around one that is being packed, fingers closed on whatever is held.
        void PlaceHands()
        {
            var face = Quaternion.Euler(0, Mathf.LerpAngle(legYaw, aimYaw, .6f), 0); Hands.Side R = hands.right, L = hands.left;
            if (stand > 0) Stand(R, L);
            if (handW > 0)
            {
                float w = Mathf.SmoothStep(0, 1, handW), rub = Mathf.Sin(Time.time * 17) * 24; var p = transform.position + face * new Vector3(.03f, leg * 1.36f + Mathf.Sin(Time.time * 17) * .006f, .33f); var roll = Quaternion.AngleAxis(rub, face * Vector3.forward);
                Hands.Reach(R, p, face * new Vector3(-.55f, .25f, 1), roll * face * new Vector3(-.75f, .66f, 0), full, w, pose ? face * new Vector3(.5f, -1, -.2f) : default); Hands.Reach(L, p, face * new Vector3(.55f, .25f, 1), roll * face * new Vector3(.75f, -.66f, 0), full, w, pose ? face * new Vector3(-.5f, -1, -.2f) : default); Hands.Close(L, w, .9f, full);
            }
            else if (throwW > 0) ThrowArms(R, L);
            else if (pose) { }
            // waiting with a snowball: held ready in front of the hip, never hanging down like a mannequin
            else if (ready > 0) Hands.Reach(R, transform.position + face * new Vector3(.25f, leg * 1.13f + Raise + Mathf.Sin(breath) * .007f, .27f + sway01 * .02f), face * new Vector3(-.4f, .35f, 1), face * new Vector3(-.55f, .8f, -.1f), full, Mathf.SmoothStep(0, 1, ready));
            if (scoop > 0) { float s = Mathf.Sin(scoopT * Mathf.PI) * .5f + .5f; var p = transform.position + face * new Vector3(.2f - .06f * s, .1f + .34f * s, .46f - .1f * s); Hands.Reach(R, p, face * new Vector3(-.2f, -.5f + .5f * s, 1), face * new Vector3(-.5f, -.5f + s, .2f), full, Mathf.SmoothStep(0, 1, scoop)); }
            if (castT < CastLen && castK != 0)
            {
                float u = castT / CastLen, w = Mathf.SmoothStep(0, 1, Mathf.Min(u * 7, (1 - u) * 4)); Vector3 a;
                int ck = castK switch { 6 => 3, 7 => 7, 8 => 3, 9 => 1, 10 => 0, 11 => 5, _ => castK }; if (ck == 0) return; if (ck == 7) a = Vector3.Lerp(new Vector3(.2f, 1.05f, -.05f), new Vector3(.17f, 1.3f, .62f), Mathf.SmoothStep(0, 1, u * 5)); else if (ck is 1 or 4) a = Vector3.Lerp(new Vector3(.2f, 2.1f, .2f), new Vector3(.24f, .62f, .52f), Mathf.SmoothStep(0, 1, u * 4)); else if (ck == 3) a = Vector3.Lerp(new Vector3(.2f, 1.2f, .3f), new Vector3(.52f, 1.95f, .12f), Mathf.SmoothStep(0, 1, u * 2)); else if (ck == 5) a = new Vector3(.24f, 1.95f, .28f); else a = new Vector3(.3f, 1, -.35f);
                a.y *= leg / .9f; var palm = ck is 1 or 4 ? Vector3.down : ck == 7 ? Vector3.forward : ck == 2 ? Vector3.back : Vector3.up; Hands.Reach(R, transform.position + face * a, face * new Vector3(-.1f, ck is 1 or 4 ? 0 : .8f, 1), face * palm, full, w); if (ck != 5) Hands.Reach(L, transform.position + face * new Vector3(-a.x, a.y, a.z), face * new Vector3(.1f, ck is 1 or 4 ? 0 : .8f, 1), face * palm, full, w);
            }
            Hands.Close(R, gripW, gripC, full);
        }

        /// In the lobby nobody is fighting: stand tall with the weight on one leg, the snowball on an open palm and the other arm hanging loose.
        void Stand(Hands.Side R, Hands.Side L)
        {
            float w = Mathf.SmoothStep(0, 1, stand), sw = sway01, br = Mathf.Sin(breath), size = leg / .85f; var root = transform.rotation;
            for (int i = 0; i < bones.Length; i++) bones[i].localRotation = Quaternion.Slerp(bones[i].localRotation, bind[i], w);
            hips.position = Vector3.Lerp(hips.position, transform.position + root * (hipBind + new Vector3((.030f + sw * .012f) * size, (-.022f + br * .0015f) * size + dip * .6f, -.01f)), w); hips.rotation = Quaternion.Slerp(Quaternion.identity, root * Quaternion.Euler(0, -9, 2.6f + sw * .8f) * Quaternion.Inverse(root), w) * hips.rotation;
            void Turn(HumanBodyBones b, float x, float y, float z) { var t = an.GetBoneTransform(b); if (t) t.rotation = Quaternion.Slerp(Quaternion.identity, root * Quaternion.Euler(x, y, z) * Quaternion.Inverse(root), w) * t.rotation; }
            Turn(HumanBodyBones.Spine, -1, 3, -2.4f - sw * .6f); Turn(HumanBodyBones.Chest, -1.5f + br * .9f + shove.z * 20, 3, -1.8f - shove.x * 20); Turn(HumanBodyBones.LeftShoulder, 0, 0, -br * .8f); Turn(HumanBodyBones.RightShoulder, 0, 0, br * .8f);
            float look = Mathf.PerlinNoise(swayT * .16f, 3) * 2 - 1; if (cam) { var c = Quaternion.Inverse(root) * (cam.position - transform.position); look += Mathf.Clamp(Mathf.Atan2(c.x, c.z) * Mathf.Rad2Deg, -45, 45) / 11 * .85f; } Turn(HumanBodyBones.Neck, 2, look * 4, 0); head.rotation = Quaternion.Slerp(head.rotation, root * Quaternion.Euler(1.5f + sw * 1.5f, look * 11, 1.6f) * headBind, w);
            Leg(HumanBodyBones.RightUpperLeg, HumanBodyBones.RightLowerLeg, HumanBodyBones.RightFoot, new Vector3(.105f * size, 0, -.035f), 13, 1, w); Leg(HumanBodyBones.LeftUpperLeg, HumanBodyBones.LeftLowerLeg, HumanBodyBones.LeftFoot, new Vector3(-.125f * size, 0, .09f * size), -17, 0, w);
            float arm = (R.lower.position - R.upper.position).magnitude + (R.hand.position - R.lower.position).magnitude;
            Hands.Reach(R, R.upper.position + root * new Vector3(.07f * arm, -.40f * arm + br * .005f + sw * .006f, .72f * arm), root * new Vector3(-.30f, .12f, 1), root * new Vector3(-.22f, 1, -.10f), full, w, root * new Vector3(.45f, -1, -.45f));
            Hands.Reach(L, L.upper.position + root * new Vector3(-.19f * arm, -1.13f * arm, .13f * arm + sw * .006f), root * new Vector3(.10f, -1, .16f), root * new Vector3(.86f, .02f, -.62f), 0, w, root * new Vector3(-.55f, 0, -1)); Hands.Close(L, w, .74f, 0);
        }
        void Leg(HumanBodyBones u, HumanBodyBones l, HumanBodyBones f, Vector3 to, float toe, int side, float w)
        {
            var root = transform.rotation; Transform a = an.GetBoneTransform(u), b = an.GetBoneTransform(l), c = an.GetBoneTransform(f); var turn = root * Quaternion.Euler(0, toe, 0); var goal = transform.position + root * to + Vector3.up * (hipBind.y - leg); goal = Vector3.Lerp(c.position, goal, w);
            float l1 = (b.position - a.position).magnitude, l2 = (c.position - b.position).magnitude, d = Mathf.Min((goal - a.position).magnitude, (l1 + l2) * .9995f); var line = (goal - a.position).normalized; var fwd = Vector3.ProjectOnPlane(turn * Vector3.forward, line).normalized; float x = (l1 * l1 - l2 * l2 + d * d) / (2 * d), h = Mathf.Sqrt(Mathf.Max(0, l1 * l1 - x * x)); var knee = a.position + line * x + fwd * h;
            var spin = Quaternion.Slerp(Quaternion.identity, Quaternion.Euler(0, toe * .75f, 0), w); a.rotation = root * spin * Quaternion.Inverse(root) * a.rotation; a.rotation = Quaternion.FromToRotation(b.position - a.position, knee - a.position) * a.rotation; b.rotation = Quaternion.FromToRotation(c.position - b.position, a.position + line * d - b.position) * b.rotation; c.rotation = Quaternion.Slerp(c.rotation, turn * footBind[side], w);
        }

        /// The overhand throw: ball cocked behind the head while you hold, other arm at the target; then over the top, and down across the body.
        void ThrowArms(Hands.Side R, Hands.Side L)
        {
            var aim = Quaternion.Euler(0, aimYaw, 0); float w = Mathf.SmoothStep(0, 1, throwW), size = leg / .9f; Vector3 at, fingers, palm, elbow, other = new(.10f, .03f, .47f); float ow = w * .85f;
            Vector3 low = new(.27f, -.02f, .02f), back = new(.21f, .27f, -.20f), top = new(.15f, .44f, .08f), let = new(.0f, .24f, .52f), end = new(-.30f, -.30f, .30f);
            if (throwT <= LetGo && !throwing)
            {
                float c = body.charging ? Mathf.SmoothStep(0, 1, body.charge * 1.25f) : 1; at = Vector3.Lerp(low, back, c); if (body.charge >= 1) at += new Vector3(Mathf.Sin(Time.time * 31), Mathf.Cos(Time.time * 27), 0) * .004f;
                fingers = Vector3.Lerp(new Vector3(.2f, .3f, 1), new Vector3(.25f, .3f, -.95f), c); palm = Vector3.Lerp(Vector3.up, new Vector3(.2f, .95f, .3f), c); elbow = Vector3.Lerp(new Vector3(.4f, -1, -.4f), new Vector3(1, -.35f, -.15f), c); ow *= c;
            }
            else if (throwT <= LetGo)
            {
                float u = Mathf.InverseLerp(WindUp * .82f, LetGo, throwT); at = Vector3.Lerp(Vector3.Lerp(back, top, u), Vector3.Lerp(top, let, u), u); fingers = Vector3.Lerp(new Vector3(.25f, .3f, -.95f), new Vector3(0, .8f, .6f), u); palm = Vector3.Lerp(new Vector3(.2f, .95f, .3f), new Vector3(0, -.6f, .8f), u);
                elbow = new Vector3(1, -.2f, 0); other = Vector3.Lerp(other, new Vector3(-.06f, -.2f, .16f), u);
            }
            else
            {
                float u = Mathf.InverseLerp(LetGo, LetGo + .27f, throwT), e = 1 - (1 - u) * (1 - u); at = Vector3.Lerp(let, end, e) + Vector3.forward * (.12f * Mathf.Sin(e * Mathf.PI)); fingers = Vector3.Lerp(new Vector3(0, .8f, .6f), new Vector3(-.35f, -.75f, .5f), e); palm = Vector3.Lerp(new Vector3(0, -.6f, .8f), new Vector3(-.4f, -.5f, -.7f), e);
                elbow = new Vector3(1, -.1f, .1f); float gone = 1 - Mathf.SmoothStep(0, 1, Mathf.InverseLerp(LetGo + .16f, LetGo + .4f, throwT)); w *= gone; other = new Vector3(-.06f, -.2f, .16f); ow *= gone;
            }
            Hands.Reach(R, R.upper.position + aim * (at * size), aim * fingers, aim * palm, full, w, aim * elbow); Hands.Reach(L, L.upper.position + aim * (other * size), aim * new Vector3(.1f, .25f, 1), aim * new Vector3(.2f, -1, .2f), full, ow, aim * new Vector3(-1, -.7f, 0));
        }

        void Foot(AvatarIKGoal g, ref Vector3 n)
        {
            var p = an.GetIKPosition(g); float w = 0, side = Vector3.Dot(p - transform.position, transform.right); p -= transform.right * (side * .36f * Mathf.Clamp01(1.4f - speed) * (1 - Mathf.SmoothStep(0, 1, throwW) * whole)); var fw = transform.forward; fw.y = 0; float ahead = Vector3.Dot(p - transform.position, fw); p += fw * (ahead * (stride - 1) * Mathf.Clamp01(speed));
            if (Physics.Raycast(new Vector3(p.x, transform.position.y + .55f, p.z), Vector3.down, out var h, 1, 1))
            {
                float up = h.point.y - transform.position.y; w = ikW; n = Vector3.Lerp(n, new Vector3(0, up, 0), .35f);
                an.SetIKPosition(g, p + n); an.SetIKRotation(g, Quaternion.FromToRotation(Vector3.up, h.normal) * an.GetIKRotation(g));
            }
            an.SetIKPositionWeight(g, w); an.SetIKRotationWeight(g, w * .5f);
        }

        public string Debugging => $"shove {shove} chest {(Quaternion.Inverse(transform.rotation) * an.GetBoneTransform(HumanBodyBones.Chest).rotation * Vector3.up)} head {transform.InverseTransformPoint(head.position)}";
        void LateUpdate()
        {
            if (Limp) return; if (riseB > 0) { float q = Mathf.SmoothStep(0, 1, riseB); hips.position = Vector3.Lerp(hips.position, hipWas, q); for (int i = 0; i < bones.Length; i++) bones[i].localRotation = Quaternion.Slerp(bones[i].localRotation, was[i], q); } else if (aimW > .5f) PlaceHands();
            if (ball.gameObject.activeSelf)
            {
                ball.position = Palm; ball.rotation = hand.rotation; ball.localScale = Vector3.one * fade / transform.localScale.x;
            }
            // a step is heard when a foot comes down
            float l = an.GetBoneTransform(HumanBodyBones.LeftFoot).position.y - transform.position.y, r = an.GetBoneTransform(HumanBodyBones.RightFoot).position.y - transform.position.y;
            if (body.grounded && speed > 1.5f && body.slideTime <= 0)
            {
                float t = leg * .22f;
                if (l < t && lastL >= t) onStep?.Invoke(an.GetBoneTransform(HumanBodyBones.LeftFoot).position);
                if (r < t && lastR >= t) onStep?.Invoke(an.GetBoneTransform(HumanBodyBones.RightFoot).position);
            }
            lastL = l; lastR = r;
        }

        // ---- knockout body: 11 parts, switched off until needed ----
        void BuildRagdoll()
        {
            void Part(HumanBodyBones b, HumanBodyBones end, HumanBodyBones parent, float r, float mass, float swing)
            {
                var t = an.GetBoneTransform(b); if (!t) return; var e = an.GetBoneTransform(end); var g = t.gameObject; g.layer = 2;
                var tip = e && e != t ? t.InverseTransformPoint(e.position) : t.InverseTransformPoint(t.position + Vector3.up * .2f); float s = t.lossyScale.x;
                var rb = g.AddComponent<Rigidbody>(); rb.mass = mass; rb.isKinematic = true; rb.angularDamping = .9f; rb.linearDamping = .05f; rb.maxAngularVelocity = 14; rb.maxDepenetrationVelocity = 1.5f; rb.maxLinearVelocity = 12; rb.solverIterations = 12; rb.interpolation = RigidbodyInterpolation.Interpolate;
                var c = g.AddComponent<CapsuleCollider>(); c.center = tip * .5f; c.radius = r / s; c.height = tip.magnitude + r / s; c.enabled = false;
                var ab = new Vector3(Mathf.Abs(tip.x), Mathf.Abs(tip.y), Mathf.Abs(tip.z)); c.direction = ab.x > ab.y && ab.x > ab.z ? 0 : ab.y > ab.z ? 1 : 2;
                if (swing > 0)
                {
                    var j = g.AddComponent<CharacterJoint>(); j.connectedBody = an.GetBoneTransform(parent).GetComponent<Rigidbody>(); j.axis = tip.normalized; j.enableProjection = true;
                    j.swingAxis = Vector3.Cross(tip, Mathf.Abs(tip.normalized.x) < .8f ? Vector3.right : Vector3.forward).normalized;
                    j.swing1Limit = new SoftJointLimit { limit = swing }; j.swing2Limit = new SoftJointLimit { limit = swing * .6f }; j.lowTwistLimit = new SoftJointLimit { limit = -20 }; j.highTwistLimit = new SoftJointLimit { limit = 20 }; j.swingLimitSpring = j.twistLimitSpring = new SoftJointLimitSpring { spring = 60, damper = 6 };   // eased back into its limits, never kicked
                }
                rag.Add(rb);
            }
            Part(HumanBodyBones.Hips, HumanBodyBones.Spine, HumanBodyBones.Hips, .13f, 12, 0);
            Part(HumanBodyBones.LeftUpperLeg, HumanBodyBones.LeftLowerLeg, HumanBodyBones.Hips, .08f, 7, 50); Part(HumanBodyBones.RightUpperLeg, HumanBodyBones.RightLowerLeg, HumanBodyBones.Hips, .08f, 7, 50);
            Part(HumanBodyBones.LeftLowerLeg, HumanBodyBones.LeftFoot, HumanBodyBones.LeftUpperLeg, .06f, 4, 45); Part(HumanBodyBones.RightLowerLeg, HumanBodyBones.RightFoot, HumanBodyBones.RightUpperLeg, .06f, 4, 45);
            Part(HumanBodyBones.Chest, HumanBodyBones.Neck, HumanBodyBones.Hips, .14f, 14, 25);
            Part(HumanBodyBones.LeftUpperArm, HumanBodyBones.LeftLowerArm, HumanBodyBones.Chest, .055f, 2.5f, 75); Part(HumanBodyBones.RightUpperArm, HumanBodyBones.RightLowerArm, HumanBodyBones.Chest, .055f, 2.5f, 75);
            Part(HumanBodyBones.LeftLowerArm, HumanBodyBones.LeftHand, HumanBodyBones.LeftUpperArm, .045f, 2, 60); Part(HumanBodyBones.RightLowerArm, HumanBodyBones.RightHand, HumanBodyBones.RightUpperArm, .045f, 2, 60);
            Part(HumanBodyBones.Head, HumanBodyBones.Head, HumanBodyBones.Chest, .11f, 4, 35);
        }
    }
}
