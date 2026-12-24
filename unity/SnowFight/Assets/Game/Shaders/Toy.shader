// Gifts, traps and boulders: painted per corner, no pictures. Snow (white corners) sparkles.
Shader "SnowFight/Toy"
{
    Properties { _Lift("Own light", Range(0,1)) = .12 }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry" }
        Pass
        {
            Tags { "LightMode"="UniversalForward" } Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #include "Look.hlsl"
            CBUFFER_START(UnityPerMaterial) half _Lift; CBUFFER_END
            struct A { float4 p : POSITION; float3 n : NORMAL; half4 c : COLOR; };
            struct V { float4 p : SV_POSITION; float3 w : TEXCOORD0; half3 n : TEXCOORD1; half4 c : COLOR; };
            V vert(A i) { V o; o.w = TransformObjectToWorld(i.p.xyz); o.p = TransformWorldToHClip(o.w); o.n = TransformObjectToWorldNormal(i.n); o.c = i.c; return o; }
            half4 frag(V i, bool front : SV_IsFrontFace) : SV_Target
            {
                half3 n = normalize(i.n) * (front ? 1 : -1), v = normalize(GetWorldSpaceViewDir(i.w)), a = i.c.rgb; half sh = MainLightRealtimeShadow(TransformWorldToShadowCoord(i.w)), nl = dot(n, SUN), white = smoothstep(.45, .8, min(a.r, a.b));
                half3 amb = lerp(half3(.32, .29, .34), half3(.46, .56, .82), n.y * .5 + .5); if (_Night > .5) amb = lerp(half3(.15, .16, .24), half3(.26, .36, .64), n.y * .5 + .5);
                half3 h = normalize(SUN + v); half s = pow(saturate(dot(n, h)), 40) * (1 - white);
                half3 c = a * (amb + SUNCOL * saturate((nl + .15) / 1.15) * sh + _Lift) + SUNCOL * s * .22 * sh + Glint(i.w, v) * white + pow(1 - saturate(dot(n, v)), 4) * Sky(reflect(-v, n)) * .14;
                return half4(Tone(Air(c, i.w)), 1);
            }
            ENDHLSL
        }
        UsePass "SnowFight/Fighter/ShadowCaster"
    }
}
