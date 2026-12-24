// Soft additive or alpha sprites, lamps and particles: one cheap shader, tinted by vertex colour.
Shader "SnowFight/Glow"
{
    Properties { _MainTex("Shape", 2D) = "white" {} _Power("Power", Float) = 1 [Enum(Add,1,Blend,10)] _Dst("Blend", Float) = 10 [Toggle] _Z("Write depth", Float) = 0 }
    SubShader
    {
        Tags { "RenderType"="Transparent" "RenderPipeline"="UniversalPipeline" "Queue"="Transparent" }
        Pass
        {
            Blend SrcAlpha [_Dst] ZWrite [_Z] Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Look.hlsl"
            TEXTURE2D(_MainTex); SAMPLER(sampler_MainTex);
            CBUFFER_START(UnityPerMaterial) float4 _MainTex_ST; half _Power, _Dst, _Z; CBUFFER_END
            struct A { float4 p : POSITION; float2 uv : TEXCOORD0; half4 c : COLOR; };
            struct V { float4 p : SV_POSITION; float2 uv : TEXCOORD0; half4 c : COLOR; };
            V vert(A i) { V o; o.p = TransformObjectToHClip(i.p.xyz); o.uv = i.uv; o.c = i.c; return o; }
            half4 frag(V i) : SV_Target { half4 t = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, i.uv) * i.c; if (_Z > .5) t.a = 1; t.rgb *= _Power; if (_Dst > 5) t.rgb *= _FxTint; return t; }
            ENDHLSL
        }
    }
}
