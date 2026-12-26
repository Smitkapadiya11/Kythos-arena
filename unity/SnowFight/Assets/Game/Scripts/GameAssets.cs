using UnityEngine;

namespace SnowFight
{
    /// Filled in by Editor/Setup.cs, loaded from Resources.
    public class GameAssets : ScriptableObject
    {
        public GameObject[] fighters; public Mesh[] close; public RuntimeAnimatorController motion;
        public Material glowAdd, glowBlend, snow, wall, toy; public GameObject toys; public Texture2D noise; public Font big, small; public bool store;
    }
}
