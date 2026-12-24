Shader "SnowFight/Sky"
{
    SubShader
    {
        Tags { "Queue"="Background" "RenderType"="Background" "PreviewType"="Skybox" "RenderPipeline"="UniversalPipeline" } Cull Off ZWrite Off
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Look.hlsl"
            struct V { float4 p : SV_POSITION; float3 d : TEXCOORD0; };
            V vert(float4 p : POSITION) { V o; o.p = TransformObjectToHClip(p.xyz); o.d = p.xyz; return o; }
            half4 frag(V i) : SV_Target
            {
                float3 d = normalize(i.d); half3 c = Sky(d); half s = saturate(dot(d, SUN)); float2 q = d.xz / (max(d.y, 0) + .16); float t = _Time.y * .0022;
                #define NZ(u) SAMPLE_TEXTURE2D(_LookNoise, sampler_LookNoise, u)
                if (_Night > .5)
                {
                    half up = smoothstep(.04, .3, d.y); float3 g = d * 85, id = floor(g), f = frac(g) - .5; float r = frac(sin(dot(id, float3(12.99, 78.23, 37.72))) * 43758.5); half tw = .65 + .35 * sin(_Time.y * (1 + r * 3) + r * 90);
                    c += half3(.8, .9, 1.1) * step(.965, r) * smoothstep(.28, .02, length(f)) * tw * up * (.35 + 3 * frac(r * 731));
                    // northern lights: folded curtains with fine rays, green low and violet high
                    float2 a = d.xz / (d.y + .3); float tt = _Time.y * .05; float w = sin(a.x * 1.3 + tt) * .32 + sin(a.x * 2.9 - tt * 1.7) * .13 + sin(a.x * 6.1 + tt * 2.3) * .045;
                    half ray = NZ(float2(a.x * .8 + w * .5, .5 + t * 2)).b * .6 + NZ(float2(a.x * 2.3 + w, .2)).b * .4, fold = .5 + .5 * sin(a.x * 1.9 + tt * 1.3 + sin(a.x * .7) * 2), fold2 = .5 + .5 * sin(a.x * 1.4 - tt + 2);
                    half b1 = a.y + w - .25, b2 = a.y + w * 1.4 + .95; half cur = exp(-max(b1, 0) * 3.2) * smoothstep(-.09, .03, b1) * (.25 + 1.3 * ray * ray) * fold, cur2 = exp(-max(b2, 0) * 2.6) * smoothstep(-.1, .04, b2) * (.25 + 1.3 * ray * ray) * fold2;
                    c += (lerp(half3(.06, 1.1, .55), half3(.42, .16, .95), saturate(b1 * 1.7)) * cur + lerp(half3(.05, .9, .7), half3(.3, .2, 1), saturate(b2 * 1.5)) * cur2 * .7) * smoothstep(.05, .26, d.y);
                    half cl = smoothstep(.55, .9, NZ(q * float2(.10, .17) + float2(t, t * .4)).g * .8 + NZ(q * .42).r * .24) * smoothstep(.02, .16, d.y); c = lerp(c, half3(.05, .08, .17) + SUNCOL * pow(s, 8) * .3, cl * .7);
                    half disc = smoothstep(.99905, .9992, s); float3 X = normalize(cross(SUN, float3(0, 1, 0))), Y = cross(X, SUN); half sea = NZ(float2(dot(d, X), dot(d, Y)) * 7 + .37).r; c = lerp(c, half3(1.5, 1.6, 1.75) * (.55 + .55 * smoothstep(.3, .62, sea)), disc * (1 - cl * .5));
                    return half4(Tone(c), 1);
                }
                half a = SAMPLE_TEXTURE2D(_LookNoise, sampler_LookNoise, q * float2(.10, .17) + float2(t, t * .4)).g, b = SAMPLE_TEXTURE2D(_LookNoise, sampler_LookNoise, q * .42 + float2(t * 2.2, 0)).r;
                half cl = smoothstep(.5, .86, a * .8 + b * .24) * smoothstep(.02, .16, d.y); half3 lit = lerp(half3(.62, .42, .55), half3(2.3, 1.05, .55), saturate(s * s + .28 - (a - .6) * .8)); c = lerp(c, lit, cl * .8);
                c += SUNCOL * (smoothstep(.99965, .99985, s) * 14 + pow(s, 900) * 1.6 + pow(s, 160) * .5) * (1 - cl * .6);
                return half4(Tone(c), 1);
            }
            ENDHLSL
        }
    }
}
