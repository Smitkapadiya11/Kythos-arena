// Moonlit fighter: sheet colours, relief, team rim, white hit flash, and snow that sticks where you were hit.
Shader "SnowFight/Fighter"
{
    Properties
    {
        _Tex("Sheet", 2D) = "white" {} [Normal] _Nrm("Relief", 2D) = "bump" {} _Mat("Skin, metal, hair", 2D) = "black" {}
        _Team("Team", Color) = (0,0,0,0) _Flash("Flash", Range(0,1)) = 0 _Caked("Snow on body", Range(0,1)) = 0 _Sunlit("In the sun", Range(0,1)) = 1 _Splat0("Snow splat", Vector) = (0,0,0,0) _Splat1("", Vector) = (0,0,0,0) _Splat2("", Vector) = (0,0,0,0) _Splat3("", Vector) = (0,0,0,0) _Lamp("Lantern light", Vector) = (0,1,0,0) [Toggle(_HAIR)] _Hair("See-through strands", Float) = 0
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry" }
        HLSLINCLUDE
        #include "Look.hlsl"
        TEXTURE2D(_Tex); SAMPLER(sampler_Tex); TEXTURE2D(_Nrm); SAMPLER(sampler_Nrm); TEXTURE2D(_Mat); SAMPLER(sampler_Mat);
        CBUFFER_START(UnityPerMaterial) half4 _Team; half _Flash, _Caked, _Sunlit, _Hair; float4 _Splat0, _Splat1, _Splat2, _Splat3, _Lamp; float4 _Tex_ST, _Nrm_ST; CBUFFER_END
        float4 _Key;   // a warm light on the fighters in the lobby and in the opening picture: direction, strength
        ENDHLSL
        Pass
        {
            Tags { "LightMode"="UniversalForward" } Cull Off AlphaToMask [_Hair]
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma shader_feature_local_fragment _HAIR
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            struct A { float4 p : POSITION; float3 n : NORMAL; float4 t : TANGENT; float2 uv : TEXCOORD0; };
            struct V { float4 p : SV_POSITION; float2 uv : TEXCOORD0; float3 w : TEXCOORD1; half3 n : TEXCOORD2; half4 t : TEXCOORD3; };
            V vert(A i)
            {
                V o; o.w = TransformObjectToWorld(i.p.xyz); o.p = TransformWorldToHClip(o.w); o.n = TransformObjectToWorldNormal(i.n);
                o.t = half4(TransformObjectToWorldDir(i.t.xyz), i.t.w * GetOddNegativeScale()); o.uv = i.uv; return o;
            }
            half4 frag(V i, bool front : SV_IsFrontFace) : SV_Target
            {
                half4 tx = SAMPLE_TEXTURE2D(_Tex, sampler_Tex, i.uv); half cover = 1;
                #if _HAIR
                cover = saturate((tx.a - .42) / max(fwidth(tx.a), .02) + .5); clip(cover - .05); half3 mt = half3(0, 0, 1), tn = half3((tx.g - .12) * .6, 0, 1); front = true;
                #else
                half3 mt = SAMPLE_TEXTURE2D(_Mat, sampler_Mat, i.uv).rgb, tn = UnpackNormalScale(SAMPLE_TEXTURE2D(_Nrm, sampler_Nrm, i.uv), .9);
                #endif
                half3 n0 = normalize(i.n) * (front ? 1 : -1);
                half3 n = normalize(i.t.xyz * tn.x + cross(n0, i.t.xyz) * i.t.w * tn.y + n0 * tn.z), v = normalize(GetWorldSpaceViewDir(i.w));
                half3 a = tx.rgb; half blue = saturate((a.b - a.r) * 3) * (1 - mt.r); half3 sun = lerp(SUNCOL, dot(SUNCOL, half3(.35, .45, .2)).xxx * half3(.92, .95, 1.12), max(max(blue * .6, mt.b * .7), mt.r * .5)) * (1 - mt.r * .14 - mt.b * .42); a = max(lerp(dot(a, half3(.3, .6, .1)).xxx, a, 1.06 - mt.r * .10), 0) * lerp(.80, 1, max(mt.r, mt.g));
                half skin = mt.r, gold = mt.g, hair = mt.b; half nz = SAMPLE_TEXTURE2D(_LookNoise, sampler_LookNoise, i.uv * 8).r; half n2 = SAMPLE_TEXTURE2D(_LookNoise, sampler_LookNoise, i.uv * 17).b; float sp = -9; float4 S[4] = { _Splat0, _Splat1, _Splat2, _Splat3 };
                UNITY_UNROLL for (int q = 0; q < 4; q++) sp = max(sp, S[q].w > .02 ? 1.15 - distance(i.w, S[q].xyz) / S[q].w : -9);
                half snow = max(smoothstep(.0, .12, sp - .25 - (nz - .35) * .9 - (n2 - .5) * .5), smoothstep(0, .5, _Caked * (.7 + 1.3 * saturate(n0.y + .15)) - nz * .3 - n2 * .62) * saturate(_Caked * 8)); a = lerp(a, half3(.84, .88, .95), snow); n = normalize(lerp(n, n0, max(snow * .6, skin * .55))); if (_Key.w > .4)      // close up in the lobby: woven cloth, pores and dark seams
                {
                    half4 f1 = SAMPLE_TEXTURE2D(_LookNoise, sampler_LookNoise, i.uv * 34), f2 = SAMPLE_TEXTURE2D(_LookNoise, sampler_LookNoise, i.uv * 61 + .37); n = normalize(n + (i.t.xyz * (f1.b - f2.r) + n0.yzx * (f2.b - .5) * .4) * lerp(.16, .05, skin) * (1 - hair)); a *= lerp(1, saturate(.35 + tn.z * .7), .8 * (1 - skin)) * (1 + (f1.b - .5) * .12 * (1 - skin));
                }
                skin *= 1 - snow; gold *= 1 - snow; hair *= 1 - snow; a *= (1 + skin * (n2 - .5) * .07) * lerp(1, half3(.74, .74, .76), skin);
                half sh = _Sunlit * MainLightRealtimeShadow(TransformWorldToShadowCoord(i.w)), nl = dot(n, SUN), rough = lerp(lerp(lerp(.80, .56, skin), .34, gold), .85, max(snow, hair * .8)); half3 amb = lerp(half3(.30, .27, .33), half3(.42, .52, .80), n.y * .5 + .5) * .95; if (_Night > .5) amb = lerp(half3(.11, .13, .21), half3(.19, .29, .58), n.y * .5 + .5); amb += half3(1, .5, .18) * _Lamp.w * saturate(dot(n, _Lamp.xyz) * .6 + .4) + half3(1, .80, .56) * _Key.w * saturate(dot(n, _Key.xyz) * .8 + .2);
                half3 c = a * (amb + sun * saturate((nl + .08) / 1.08) * sh); c += a * half3(.9, .26, .12) * saturate(1 - abs(nl - .05) * 2.6) * sh * lerp(.05, .13, skin) * SUNCOL * .4; c += skin * a * half3(.08, .03, .02) * (n.y * .3 + .7) * (_Night > .5 ? .5 : 1);
                if (_Key.w > .4) { half rf = pow(1 - saturate(dot(n, v)), 3) * saturate(n.y * .4 + .7); c += (a * .8 + .05) * rf * (half3(1.25, .72, .34) * saturate(dot(n, normalize(half3(-.9, .25, .5)))) + half3(.30, .48, .95) * saturate(dot(n, normalize(half3(.9, .3, .55))))) * 1.5; }      // the tree lights on one edge, the night sky on the other
                half3 h = normalize(SUN + v); half nh = saturate(dot(n, h)), r2 = rough * rough, dn = nh * nh * (r2 * r2 - 1) + 1; half f = pow(1 - saturate(dot(n, v)), 4);
                c += SUNCOL * saturate(nl) * sh * (r2 * r2 / (dn * dn * 3.14)) * lerp(lerp(.035, .05, skin), a * 1.1, gold) + gold * a * Sky(reflect(-v, n)) * 1.3 + skin * pow(1 - saturate(dot(n, v)), 2.5) * amb * .10 + f * (1 - hair * .85) * (_Team.rgb * _Team.a * .4 + Sky(reflect(-v, n)) * lerp(.12, .07, max(skin, hair))) + _Flash * (.07 + f * 1.1);
                half3 sd = normalize(cross(n0, i.t.xyz) * i.t.w + n0 * ((n2 - .5) * .35 + tn.x * .4)); half th = dot(sd, h), hl = sqrt(saturate(1 - th * th)); c += hair * (pow(hl, 90) * .045 + pow(hl, 22) * .010) * (sun * sh * saturate(nl + .35) + amb * .35);
                return half4(Tone(Air(c, i.w)), cover);
            }
            ENDHLSL
        }
        Pass
        {
            Name "ShadowCaster" Tags { "LightMode"="ShadowCaster" } ZWrite On ColorMask 0
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"
            float3 _LightDirection;
            struct A { float4 p : POSITION; float3 n : NORMAL; };
            float4 vert(A i) : SV_POSITION
            {
                float4 c = TransformWorldToHClip(ApplyShadowBias(TransformObjectToWorld(i.p.xyz), TransformObjectToWorldNormal(i.n), _LightDirection));
                #if UNITY_REVERSED_Z
                c.z = min(c.z, UNITY_NEAR_CLIP_VALUE);
                #else
                c.z = max(c.z, UNITY_NEAR_CLIP_VALUE);
                #endif
                return c;
            }
            half4 frag() : SV_Target { return 0; }
            ENDHLSL
        }
    }
}
