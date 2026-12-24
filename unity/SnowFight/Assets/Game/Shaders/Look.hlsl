// One evening: low sun, blue shade, drifting cloud, haze. Every surface uses this, so everything sits in the same light.
#ifndef SNOWFIGHT_LOOK
#define SNOWFIGHT_LOOK
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
TEXTURE2D(_LookNoise); SAMPLER(sampler_LookNoise);
float3 _SunDir; half3 _SunCol, _FxTint; half _Night, _Clear;   // sun in the evening, moon at night
#define SUN _SunDir
#define SUNCOL _SunCol
half3 Sky(half3 d)
{
    if (_Night > .5)
    {
        half u = saturate(d.y), m = saturate(dot(d, SUN)); half3 n = lerp(half3(.085, .15, .30), half3(.012, .026, .085), smoothstep(-.02, .5, u));
        return n + SUNCOL * (pow(m, 5) * .035 + pow(m, 60) * .16) + half3(.02, .20, .13) * smoothstep(.12, .35, u) * smoothstep(.75, .4, u) * .1;
    }
    half up = saturate(d.y), s = saturate(dot(d, SUN)), side = saturate(dot(normalize(d.xz + 1e-4), normalize(SUN.xz)) * .5 + .5);
    half3 c = lerp(lerp(half3(.62, .44, .52), half3(1.5, .78, .38), side * side), half3(.30, .42, .72), smoothstep(0, .28, up)); c = lerp(c, half3(.07, .15, .40), smoothstep(.18, .95, up));
    return c + SUNCOL * (pow(s, 6) * .16 + pow(s, 48) * .35);
}
// far things sink into the evening air; towards the sun it glows
half3 Air(half3 c, float3 w)
{
    float3 v = w - _WorldSpaceCameraPos; float d = length(v); half3 dir = v / max(d, .01); half f = 1 - exp(-d * .0085 * exp(-max(w.y, 0) * .028)); half s = saturate(dot(dir, SUN));
    return lerp(c, _Night > .5 ? lerp(half3(.035, .062, .15), half3(.13, .20, .38), s * s) : lerp(half3(.34, .40, .60), half3(1.35, .78, .45), s * s * .85), f * .85 * (1 - _Clear));
}
half3 Tone(half3 c) { c *= _Night > .5 ? .78 : .82; c = c * (2.51 * c + .03) / (c * (2.43 * c + .59) + .14); return saturate(c); }
half3 Bump(half3 n, float3 w, float2 uv, half3 t) // relief without stored tangents
{
    float3 dp1 = ddx(w), dp2 = ddy(w); float2 d1 = ddx(uv), d2 = ddy(uv); float3 p2 = cross(dp2, n), p1 = cross(n, dp1); float3 T = p2 * d1.x + p1 * d2.x, B = p2 * d1.y + p1 * d2.y; float k = rsqrt(max(max(dot(T, T), dot(B, B)), 1e-12));
    return normalize(T * k * t.x + B * k * t.y + n * t.z);
}
half3 SnowLit(half3 a, half3 n, half3 v, half3 sky, half vis)
{
    half nl = dot(n, SUN), d = saturate((nl + .3) / 1.3); half3 c = a * (sky + SUNCOL * d * vis); c += a * half3(.7, .38, .34) * saturate(1 - abs(nl) * 5) * vis * .1 * (1 - _Night);   // light bleeding through the crust
    half back = pow(saturate(dot(-v, SUN)), 5) * pow(1 - saturate(dot(n, v)), 2); return c + SUNCOL * back * vis * .35;
}
half Glint(float3 w, half3 v)
{
    float2 g = floor(w.xz * 34 + w.y * 17); float r = frac(sin(dot(g, float2(12.9898, 78.233))) * 43758.5); half near = saturate(1 - distance(w, _WorldSpaceCameraPos) / 16);
    return step(.985, r) * saturate(sin(r * 9000 + dot(v, half3(61, 83, 47))) * 6 - 5) * near;
}
#endif
