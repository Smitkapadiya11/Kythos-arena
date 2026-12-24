# Snow Fight: One More Throw (Unity)

Third-person snowball arena shooter for Android, made by KAPADIYA TECH LABS. Unity 6000.7.1f1, URP.

- 6 fighters with two powers each, 5 maps in evening and night light
- Solo against computer players, or up to 10 friends on one Wi-Fi network or hotspot (no internet needed)
- Throw, crouch and slide, roll, jump

## Where things are

| Path | What |
| --- | --- |
| `SnowFight/Assets/Game/Scripts/Sim.cs` | All match rules, without any Unity scene |
| `.../Net.cs` | Play with friends: the host runs the match, own UDP on port 47830. Raise `Proto` whenever rules or maps change |
| `.../FighterView.cs`, `Hands.cs` | How the fighters move |
| `.../Home.cs`, `Hud.cs`, `Ui.cs`, `Opening.cs` | Menus, match screen, the look of both, opening screen |
| `SnowFight/Assets/Game/Editor/Setup.cs` | Makes every generated asset, and builds |
| `tools/` | Scripts that made the fighters, maps and menu art (Blender and Python), and the test scripts |

## Build

Unity Hub must be open and signed in.

```bash
Unity.exe -batchmode -quit -projectPath unity/SnowFight -executeMethod SnowFight.EditorTools.Setup.AllWindows   # assets + Windows test build
```

The signed file for Google Play comes from `store/build-release.ps1`. The key and its password are never stored here.

Outside assets and their licences: `SnowFight/Assets/Game/UI/Resources/credits.txt`.
