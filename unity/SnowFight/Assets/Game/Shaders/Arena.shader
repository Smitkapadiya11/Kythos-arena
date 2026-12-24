// Arena surfaces. Sky light and sun shadows are baked; the sun itself is worked out per pixel so relief, ice and snow react to it.
Shader "SnowFight/Arena"
{
    Properties
    {
        _Tex("Surface", 2D) = "white" {} _Nrm("Relief", 2D) = "bump" {} _Snow("Snow", 2D) = "white" {} _SnowN("Snow relief", 2D) = "bump" {}
        _Mask("Ground mask", 2D) = "black" {} _Ice("Ice cracks", 2D) = "white" {} _Icy("Icy", Float) = 0 _Path("Trodden path", 2D) = "gray" {} _LavaTex("Lava", 2D) = "black" {} _PathOn("Path", Float) = 0 _LavaOn("Lava", Float) = 0
        [KeywordEnum(PROP, GROUND, HILL, TREE)] _Kind("Kind", Float) = 0
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry" }
        Pass
        {
            Tags { "LightMode"="UniversalForward" } Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma shader_feature_local _KIND_PROP _KIND_GROUND _KIND_HILL _KIND_TREE
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS
            #include "Look.hlsl"
            TEXTURE2D(_Tex); SAMPLER(sampler_Tex); TEXTURE2D(_Nrm); TEXTURE2D(_Snow); SAMPLER(sampler_Snow); TEXTURE2D(_SnowN); TEXTURE2D(_LightGround); SAMPLER(sampler_LightGround); TEXTURE2D(_LightProps); SAMPLER(sampler_LightProps); SAMPLER(sampler_Mask); TEXTURE2D(_Mask); TEXTURE2D(_Ice); TEXTURE2D(_Path); TEXTURE2D(_LavaTex);
            CBUFFER_START(UnityPerMaterial) half _Icy, _Kind, _PathOn, _LavaOn; CBUFFER_END
            float4 _Thin;   // a lantern post between the camera and you: x, z, how much of it is gone
            struct A { float4 p : POSITION; float3 n : NORMAL; float2 uv : TEXCOORD0; float2 uv2 : TEXCOORD1; half4 c : COLOR; };
            struct V { float4 p : SV_POSITION; float4 uv : TEXCOORD0; float3 w : TEXCOORD1; half3 n : TEXCOORD2; half4 c : COLOR; };
            V vert(A i)
            {
                V o; o.w = TransformObjectToWorld(i.p.xyz);
                #if _KIND_PROP
                    float2 post = o.w.xz - _Thin.xy; if (dot(post, post) < .3 && o.w.y > .12) o.w.xz -= post * _Thin.z;
                #elif _KIND_TREE
                    float t = _Time.y; o.w.xz += (sin(t * 1.3 + o.w.x * .35 + o.w.z * .2) + .5 * sin(t * 3.1 + o.w.z * .9)) * i.uv.y * float2(.55, .3);
                #endif
                o.p = TransformWorldToHClip(o.w); o.n = TransformObjectToWorldNormal(i.n); o.uv = float4(i.uv, i.uv2); o.c = i.c; return o;
            }
            #if _KIND_GROUND
                #define TX(t, uv) SAMPLE_TEXTURE2D(t, sampler_Snow, uv)
            #else
                #define TX(t, uv) SAMPLE_TEXTURE2D(t, sampler_Tex, uv)
            #endif
            half4 frag(V i, bool front : SV_IsFrontFace) : SV_Target
            {
                half3 n = normalize(i.n), v = normalize(_WorldSpaceCameraPos - i.w), c;
                #if _KIND_GROUND
                    half4 l = SAMPLE_TEXTURE2D(_LightGround, sampler_LightGround, i.uv.zw);
                #elif _KIND_PROP
                    half4 l = SAMPLE_TEXTURE2D(_LightProps, sampler_LightProps, i.uv.zw);
                #else
                    half4 l = _Night > .5 ? half4(i.c.b * sqrt(half3(.66, 1.05, 1.9)), i.c.g) : half4(i.c.r * sqrt(half3(.88, .97, 1.46)), i.c.a);
                #endif
                half3 sky = l.rgb * l.rgb * 2; half vis = l.a;
                #if _KIND_PROP || _KIND_GROUND
                    vis *= MainLightRealtimeShadow(TransformWorldToShadowCoord(i.w));
                #endif
                #if _KIND_GROUND
                    float2 q = i.w.xz * .3; half3 s = lerp(half3(.86, .91, 1), TX(_Snow, q).ggg * half3(1.1, 1.16, 1.26), .5); half big = SAMPLE_TEXTURE2D(_LookNoise, sampler_LookNoise, i.w.xz * .045).r;
                    half3 t1 = UnpackNormalScale(TX(_SnowN, q), .62), t2 = UnpackNormalScale(TX(_SnowN, q * .23 + .4), .38); half3 sn = normalize(n + half3(t1.x + t2.x, 0, t1.y + t2.y));
                    c = SnowLit(s, sn, v, sky, vis) + SUNCOL * Glint(i.w, v) * vis * 1.6;
                    half3 mk = SAMPLE_TEXTURE2D(_Mask, sampler_Mask, (46 - i.w.xz) / 92).rgb; half ice = mk.g;
                    if (_PathOn > .5)
                    {   // where many feet went the floor of the place shows through
                        half pa = smoothstep(.34, .62, mk.r + (big - .5) * .7 + t1.x * .12); if (pa > .01) { half3 a = TX(_Path, i.w.xz * .24).rgb; half g = a.g; half3 pn = normalize(half3((g - TX(_Path, i.w.xz * .24 + float2(.004, 0)).g) * 2.2, 1, (g - TX(_Path, i.w.xz * .24 + float2(0, .004)).g) * 2.2)); half3 h = normalize(SUN + v); half wet = pow(saturate(dot(pn, h)), 60) * .5; half3 pc = a * .9 * (sky * 1.1 + SUNCOL * saturate(dot(pn, SUN)) * vis) + SUNCOL * wet * vis; c = lerp(c, pc, pa * smoothstep(.75, .3, big * .5 + (1 - g) * .35)); }
                    }
                    if (_LavaOn > .5)
                    {
                        half la = mk.b + (big - .5) * .25; half burnt = smoothstep(.12, .42, la), hot = smoothstep(.42, .6, la); float2 lq = i.w.xz * .13; float lt = _Time.y * .012; half3 l1 = TX(_LavaTex, lq + float2(lt, lt * .6)).rgb, l2 = TX(_LavaTex, lq * 1.7 - float2(lt * .7, lt)).rgb;
                        c = lerp(c, half3(.05, .035, .03) * (sky * 1.4 + .1) + half3(.5, .09, .01) * burnt * .35, burnt); half3 lv = max(l1, l2 * .7); lv = lv * lv * half3(3.2, 2.1, 1.4) + half3(.5, .06, 0) * (.75 + .25 * sin(_Time.y * 1.3 + i.w.x * .7)); c = lerp(c, lv, hot);
                    }
                    ice = smoothstep(.35, .62, ice + (big - .5) * .55);
                    if (ice > .01)
                    {   // frozen lake: cracks at two depths under a mirror
                        float2 e = -v.xz / max(v.y, .25), iq = i.w.xz * .16; half k1 = TX(_Ice, iq).g, k2 = TX(_Ice, iq * 1.7 + e * .05 + .3).g, k3 = TX(_Ice, iq * .8 + e * .12).g; half cr = smoothstep(.62, .95, k1) * .8 + smoothstep(.6, .95, k2) * .3 + smoothstep(.55, .95, k3) * .22;
                        half3 body = lerp(half3(.012, .055, .085), half3(.45, .62, .7), saturate(cr)) * (sky * 1.6 + SUNCOL * .25 * vis); half3 im = normalize(half3((big - .5) * .035 + t2.x * .02, 1, t2.y * .02)); half3 r = reflect(-v, im);
                        half f = .03 + .97 * pow(1 - saturate(dot(im, v)), 5); half3 mir = lerp(half3(.13, .17, .28) * (1 - .8 * _Night), Sky(r), smoothstep(.1, .22, r.y)); body = lerp(body, mir * (_Night > .5 ? 1.2 : dot(sky, .33) * 1.4 + .45), f) + SUNCOL * pow(saturate(dot(r, SUN)), 260) * vis * 3;
                        c = lerp(c, body, ice);
                    }
                #elif _KIND_HILL
                    float2 q = i.w.xz * .06; half slope = n.y; float2 sq = abs(n.x) > abs(n.z) ? i.w.zy : i.w.xy; half3 rk = TX(_Tex, sq * .085).rgb; half3 rn = UnpackNormalScale(TX(_Nrm, sq * .085), 1.2);
                    half3 wn = normalize(n + (abs(n.x) > abs(n.z) ? half3(0, rn.y, rn.x) : half3(rn.x, rn.y, 0))); half3 t = UnpackNormalScale(TX(_SnowN, q), 1.2); half k = smoothstep(.5, .72, slope + (rk.g - .35) * .7 + wn.y * .08);
                    half3 rock = lerp(rk.ggg, rk, .35) * half3(.78, .84, .98) * (sky + SUNCOL * saturate(dot(wn, SUN)) * vis); c = lerp(rock, SnowLit(half3(.84, .87, .93), normalize(n + half3(t.x, 0, t.y) * .6), v, sky, vis), k);
                #elif _KIND_TREE
                    n = front ? n : -n; half needles = step(.05, i.uv.x); half3 a = lerp(half3(.10, .07, .05), half3(.035, .06, .035) * (.6 + i.uv.x), needles); half load = smoothstep(.25, .75, abs(n.y) + (frac(i.uv.x * 37.7) - .5) * .7) * needles * .8;
                    half thru = saturate(dot(-n, SUN)) * .35 * needles; c = lerp(a, half3(.8, .84, .92), load) * (sky * 1.3 + SUNCOL * (saturate(dot(n, SUN)) + thru) * vis);
                #else
                    half3 a = TX(_Tex, i.uv.xy).rgb; half g = a.g; a *= i.c.rgb * 2; half3 rn = UnpackNormalScale(TX(_Nrm, i.uv.xy), _Icy > .5 ? .35 : .8); half3 wn = Bump(n, i.w, i.uv.xy, rn);
                    half3 ts = UnpackNormalScale(TX(_SnowN, i.uv.xy * .8), 1); half cap = smoothstep(.45, .7, n.y + (.5 - g) * .4) * min(i.c.a * 2, 1); half3 sn = Bump(n, i.w, i.uv.xy, ts); half d = saturate(dot(wn, SUN));
                    if (_Icy > .5)
                    {   // old glacier ice: deep blue inside, light passes through, bright at the rim
                        half thick = saturate(dot(n, v)); half thru = pow(saturate(dot(-v, SUN) * .5 + .5), 3) * (1 - thick * .6); half cr = smoothstep(.6, .95, TX(_Ice, i.uv.xy * .7 - v.xz * .06).g); a = lerp(half3(.10, .30, .42), half3(.62, .8, .88), cr * .7 + (1 - thick) * .35);
                        half3 r = reflect(-v, wn); half f = .04 + .96 * pow(1 - saturate(dot(wn, v)), 5); c = a * (sky * 1.5 + SUNCOL * d * vis * .7) + half3(.25, .62, .72) * SUNCOL.g * thru * (.25 + .75 * vis) * .55; c = lerp(c, Sky(r) * (_Night > .5 ? 1 : dot(sky, .33) + .4), f * .7) + SUNCOL * pow(saturate(dot(r, SUN)), 90) * vis;
                    }
                    else if (_Icy < -.5)
                    {   // packed snow blocks: pale, soft, blue in the seams
                        a = lerp(half3(.80, .85, .93), half3(1, 1, 1) * g * 1.25, .45) * (.8 + .2 * i.c.g * 2); c = SnowLit(a, wn, v, sky * half3(1.05, 1.12, 1.25), vis) + SUNCOL * half3(.25, .3, .4) * pow(saturate(dot(-v, SUN) * .5 + .5), 4) * .22;
                    }
                    else { half3 h = normalize(SUN + v); c = a * (sky + SUNCOL * d * vis) + SUNCOL * pow(saturate(dot(wn, h)), 36) * .06 * vis; }
                    half3 sl = SnowLit(half3(.84, .87, .93), sn, v, sky, vis) + SUNCOL * Glint(i.w, v) * vis; c = lerp(c, sl, cap);
                #endif
                return half4(Tone(Air(c, i.w)), 1);
            }
            ENDHLSL
        }
    }
}
