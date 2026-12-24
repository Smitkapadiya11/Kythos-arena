using UnityEngine;

namespace SnowFight
{
    /// Evening or night: one place sets the light for the whole scene.
    public static class Mood
    {
        public static Vector3 Dir = new(-.1703f, .2756f, .9461f); public static bool Night;
        public static void Set(bool night, GameAssets a, MapAssets m)
        {
            Night = night; Dir = night ? new Vector3(.6074f, .5878f, .5345f) : new Vector3(-.1703f, .2756f, .9461f);
            Shader.SetGlobalVector("_SunDir", Dir); Shader.SetGlobalVector("_SunCol", night ? new Vector4(.36f, .56f, 1.02f) : new Vector4(2.9f, 1.62f, .8f)); Shader.SetGlobalFloat("_Night", night ? 1 : 0);
            Shader.SetGlobalVector("_FxTint", night ? new Vector4(.55f, .64f, .84f) : Vector4.one); int i = night ? 2 : 0; Shader.SetGlobalTexture("_LightGround", m.lights[i]); Shader.SetGlobalTexture("_LightProps", m.lights[i + 1]);
            if (RenderSettings.sun) RenderSettings.sun.transform.rotation = Quaternion.LookRotation(-Dir); a.snow.SetFloat("_Flash", night ? .16f : 0);
        }
    }
}
