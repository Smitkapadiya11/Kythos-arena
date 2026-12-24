using UnityEngine;

namespace SnowFight
{
    /// One map: loaded when it is played, thrown out again when another one is.
    public class MapAssets : ScriptableObject { public GameObject scene; public Texture2D[] lights; public TextAsset rules; }
}
