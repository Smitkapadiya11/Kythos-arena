using UnityEngine;

namespace SnowFight
{
    public class Hero { public string id, name, line, power, how, power2, how2; public float hp, speed, radius, cool, cool2; public Color light; }

    /// The six fighters and what makes each one different. Every screen and the match rules read from here.
    public static class Cast
    {
        public static readonly Hero[] All =
        {
            new() { id = "bolt", name = "BOLT", line = "Quick hands", power = "TRIPLE", how = "Three fast snowballs in a fan", power2 = "ADRENALINE", how2 = "Four seconds of fast feet and fast hands", hp = 108, speed = 6.4f, radius = .7f, cool = 11, cool2 = 17, light = new Color(.29f, .71f, 1) },
            new() { id = "tanko", name = "TANK", line = "Slow, very tough", power = "SNOW WALL", how = "A thick wall that stops every throw", power2 = "BOULDER", how2 = "A giant snowball that rolls people over", hp = 160, speed = 5.7f, radius = .85f, cool = 12, cool2 = 17, light = new Color(.5f, .9f, .82f) },
            new() { id = "zipp", name = "ZIPP", line = "Fastest, fragile", power = "BLINK", how = "Gone, and 7 metres further in a flash", power2 = "WHITEOUT", how2 = "A snow cloud nobody can see you in", hp = 100, speed = 7.2f, radius = .58f, cool = 8, cool2 = 18, light = new Color(1, .82f, .24f) },
            new() { id = "mossbot", name = "MOSS", line = "Hard to wear down", power = "REGROW", how = "Heals you, and friends close to you", power2 = "FROST TRAP", how2 = "Freezes the first enemy who steps on it", hp = 122, speed = 5.8f, radius = .78f, cool = 13, cool2 = 14, light = new Color(.42f, .94f, .48f) },
            new() { id = "pincer", name = "PIKE", line = "Best up close", power = "SHOCKWAVE", how = "A ground slam that throws everyone back", power2 = "BULL RUSH", how2 = "Run straight through them, shoulder first", hp = 125, speed = 6.5f, radius = .72f, cool = 11, cool2 = 14, light = new Color(1, .38f, .26f) },
            new() { id = "glimmer", name = "NOVA", line = "Sharpshooter", power = "OVERCHARGE", how = "Next three throws leave at full power", power2 = "SNOWFALL", how2 = "A dozen snowballs drop where you aim", hp = 100, speed = 6.5f, radius = .62f, cool = 12, cool2 = 18, light = new Color(.75f, .55f, 1) },
        };
        public static readonly string[] Maps = { "frostbyte", "rustyard", "neon", "ruins", "magma" }, MapNames = { "FROSTBYTE GLACIER", "RUSTYARD FOUNDRY", "NEON ROOFTOPS", "OVERGROWN RUINS", "MAGMA CORE" };
        public const int HomePlace = 5; public static string Place(int k) => k == HomePlace ? "home" : Maps[k];
        public static readonly string[] Modes = { "3 VS 3", "5 VS 5", "1 VS 1", "2 VS 2", "4 VS 4" }; public static readonly int[] Size = { 3, 5, 1, 2, 4 };
        /// Colours your snowballs leave in the air: earned by playing, one for each level. Friends see yours.
        public static readonly (string name, Color a, Color b)[] Trails = { ("SNOW", Color.white, Color.white), ("EMBER", new(1, .45f, .1f), new(1, .75f, .2f)), ("MINT", new(.3f, 1, .65f), new(.6f, 1, .9f)), ("ROSE", new(1, .35f, .6f), new(1, .7f, .8f)), ("OCEAN", new(.15f, .5f, 1), new(.3f, .95f, 1)), ("VIOLET", new(.6f, .3f, 1), new(.9f, .6f, 1)), ("GOLD", new(1, .7f, .15f), new(1, .95f, .55f)), ("NORTHERN LIGHTS", new(.2f, 1, .6f), new(.65f, .3f, 1)) };
        public static int Need(int level) => 90 + 45 * level;
        public static (int level, int into) Level(int xp) { int l = 1; while (xp >= Need(l)) { xp -= Need(l); l++; } return (l, xp); }
        public static float Time(int size) => size >= 4 ? 300 : size == 3 ? 240 : 180;
        public static int Limit(int size) => size switch { 1 => 50, 2 => 120, 3 => 200, 4 => 300, _ => 400 };
    }
}
