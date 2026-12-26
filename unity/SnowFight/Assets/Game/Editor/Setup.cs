using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.Build;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace SnowFight.EditorTools
{
    public class Importer : AssetPostprocessor
    {
        public override uint GetVersion() => 2;
        public static readonly string[] Loops = { "Idle_Loop", "Walk_Loop", "Jog_Fwd_Loop", "Sprint_Loop", "Jump_Loop", "Slide_Loop", "Crouch_Idle_Loop", "Crouch_Fwd_Loop", "Dance_Loop" }, Keep = { "OverhandThrow", "Roll", "LayToIdle", "Yes" };
        void OnPreprocessModel()
        {
            if (!assetPath.StartsWith("Assets/Game/")) return; var m = (ModelImporter)assetImporter; bool anim = assetPath.Contains("/Anims/"), map = assetPath.Contains("/Maps/");
            m.materialImportMode = map ? ModelImporterMaterialImportMode.ImportViaMaterialDescription : ModelImporterMaterialImportMode.None; m.isReadable = false; bool body = assetPath.Contains("/Fighters/"); m.importBlendShapes = body; if (body) { m.generateMeshLods = true; m.maximumMeshLod = 3; } m.importCameras = m.importLights = false; m.importAnimation = anim;
            m.animationType = map ? ModelImporterAnimationType.None : ModelImporterAnimationType.Human; if (!map) m.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
        }
        void OnPreprocessAnimation()
        {
            if (!assetPath.Contains("/Anims/")) return; var m = (ModelImporter)assetImporter; var list = new List<ModelImporterClipAnimation>();
            foreach (var c in m.defaultClipAnimations)
            {
                c.name = c.name.Split('|').Last(); bool loop = Loops.Contains(c.name); if (!loop && !Keep.Contains(c.name)) continue; c.loopTime = loop; c.lockRootRotation = c.lockRootHeightY = c.lockRootPositionXZ = true; c.keepOriginalOrientation = c.keepOriginalPositionY = c.keepOriginalPositionXZ = true; list.Add(c);
            }
            m.clipAnimations = list.ToArray();
        }
        void OnPreprocessTexture()
        {
            if (!assetPath.StartsWith("Assets/Game/")) return; var t = (TextureImporter)assetImporter; bool nrm = assetPath.Contains("_nrm") || assetPath.Contains("_nor."), light = assetPath.Contains("_light") || assetPath.Contains("_mask") || assetPath.Contains("_mat.");
            t.textureType = nrm ? TextureImporterType.NormalMap : TextureImporterType.Default; t.sRGBTexture = !nrm && !light; t.mipmapEnabled = true; t.wrapMode = light ? TextureWrapMode.Clamp : TextureWrapMode.Repeat; t.anisoLevel = light ? 1 : 4; if (assetPath.Contains("_hair.")) { t.alphaIsTransparency = true; t.mipMapsPreserveCoverage = true; t.alphaTestReferenceValue = .42f; t.wrapMode = TextureWrapMode.Clamp; } t.maxTextureSize = assetPath.Contains("/Fighters/") && !assetPath.Contains("_mat.") ? 4096 : assetPath.Contains("/Fighters/") || light || assetPath.Contains("_sky") ? 2048 : 1024;
            t.SetPlatformTextureSettings(new TextureImporterPlatformSettings { name = "Android", overridden = true, maxTextureSize = t.maxTextureSize, format = light ? TextureImporterFormat.ASTC_5x5 : TextureImporterFormat.ASTC_6x6 });
        }
        void OnPreprocessAudio()
        {
            var a = (AudioImporter)assetImporter; bool music = assetPath.Contains("amb_") || assetPath.Contains("music"); var s = a.defaultSampleSettings; s.loadType = music ? AudioClipLoadType.Streaming : AudioClipLoadType.DecompressOnLoad; s.compressionFormat = music ? AudioCompressionFormat.Vorbis : AudioCompressionFormat.ADPCM; a.defaultSampleSettings = s; a.forceToMono = !music;
        }
    }

#if UNITY_ANDROID
    /// Hotspot play needs the Wi-Fi chip kept awake and allowed to hear "who is there?" calls.
    public class Permissions : UnityEditor.Android.IPostGenerateGradleAndroidProject
    {
        public int callbackOrder => 1;
        public void OnPostGenerateGradleAndroidProject(string path)
        {
            string p = Path.Combine(path, "src/main/AndroidManifest.xml"), x = File.ReadAllText(p); foreach (var q in new[] { "INTERNET", "ACCESS_NETWORK_STATE", "ACCESS_WIFI_STATE", "CHANGE_WIFI_MULTICAST_STATE", "WAKE_LOCK", "VIBRATE" }) if (!x.Contains("android.permission." + q + "\"")) x = x.Replace("<application", $"<uses-permission android:name=\"android.permission.{q}\" />\n  <application"); File.WriteAllText(p, x);
        }
    }
#endif

    public static class Setup
    {
        const string G = "Assets/Game/", Version = "1.0.3"; const int Code = 13;
        static T Load<T>(string p) where T : Object { var a = AssetDatabase.LoadAssetAtPath<T>(G + p); if (!a) throw new FileNotFoundException(G + p); return a; }
        static Texture2D Tex(string n) => Load<Texture2D>("Textures/" + n + (File.Exists(G + "Textures/" + n + ".jpg") ? ".jpg" : ".png"));
        static T Save<T>(T o, string p) where T : Object { AssetDatabase.DeleteAsset(G + p); AssetDatabase.CreateAsset(o, G + p); return o; }

        [MenuItem("Snow Fight/Set up project")]
        public static void All()
        {
            Directory.CreateDirectory(G + "Made"); AssetDatabase.Refresh(); if (!AssetDatabase.LoadAllAssetsAtPath(G + "Anims/ual1.fbx").Any(c => c.name == Importer.Keep[1])) foreach (var q in new[] { "ual1", "ual2" }) AssetDatabase.ImportAsset(G + $"Anims/{q}.fbx", ImportAssetOptions.ForceUpdate); Player(); Pipeline(); var a = ScriptableObject.CreateInstance<GameAssets>();
            var arena = Shader.Find("SnowFight/Arena"); var glow = Shader.Find("SnowFight/Glow"); var lit = Shader.Find("SnowFight/Fighter");
            a.glowAdd = Save(new Material(glow), "Made/glow_add.mat"); a.glowAdd.SetFloat("_Dst", 1); a.glowBlend = Save(new Material(glow), "Made/glow_blend.mat");
            a.snow = Save(new Material(lit), "Made/snow.mat"); a.snow.SetTexture("_Tex", Tex("ball")); a.snow.SetTexture("_Nrm", Tex("ball_nor")); a.wall = Save(new Material(lit), "Made/wall.mat"); a.wall.SetTexture("_Tex", Tex("snow")); a.wall.SetTexture("_Nrm", Tex("snow_02_nor")); a.toy = Save(new Material(Shader.Find("SnowFight/Toy")), "Made/toy.mat"); a.toys = Load<GameObject>("Maps/pickups.fbx"); a.noise = Tex("noise"); a.big = Load<Font>("Fonts/Resources/PatuaOne.ttf"); a.small = Load<Font>("Fonts/Dosis-Bold.ttf");
            foreach (var id in Cast.Maps.Append("home")) Map(id, arena, glow); a.motion = Motion(); a.fighters = Cast.All.Select(h => Fighter(h.id, lit)).ToArray(); a.close = Cast.All.Select(h => Close(h.id)).ToArray(); Save(a, "Resources/GameAssets.asset"); Scene(a); AssetDatabase.SaveAssets(); Debug.Log("SETUP DONE");
        }

        static void Player()
        {
            PlayerSettings.companyName = "KAPADIYA TECH LABS"; PlayerSettings.productName = "Snow Fight"; Quiet(); PlayerSettings.bundleVersion = Version; PlayerSettings.colorSpace = ColorSpace.Linear;
            var an = NamedBuildTarget.Android; PlayerSettings.SetApplicationIdentifier(an, "com.snowfight.arena"); PlayerSettings.SetScriptingBackend(an, ScriptingImplementation.IL2CPP); PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64; PlayerSettings.SetManagedStrippingLevel(an, ManagedStrippingLevel.Medium);
            PlayerSettings.Android.forceInternetPermission = true; PlayerSettings.Android.bundleVersionCode = Code; PlayerSettings.Android.renderOutsideSafeArea = true; PlayerSettings.Android.minSdkVersion = (AndroidSdkVersions)26; PlayerSettings.Android.optimizedFramePacing = true; PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.Android, false); PlayerSettings.SetGraphicsAPIs(BuildTarget.Android, new[] { GraphicsDeviceType.Vulkan, GraphicsDeviceType.OpenGLES3 });
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.AutoRotation; PlayerSettings.allowedAutorotateToPortrait = PlayerSettings.allowedAutorotateToPortraitUpsideDown = false; PlayerSettings.allowedAutorotateToLandscapeLeft = PlayerSettings.allowedAutorotateToLandscapeRight = true; PlayerSettings.gcIncremental = true; var ic = Load<Texture2D>("UI/icon.png"); PlayerSettings.SetIcons(NamedBuildTarget.Unknown, new[] { ic }, IconKind.Any); PlayerSettings.SplashScreen.show = false; PlayerSettings.SplashScreen.showUnityLogo = false;
            Time.fixedDeltaTime = 1 / 60f;
        }

        /// Nothing in this game talks to the internet: no analytics, no crash reports, no ads.
        static void Quiet()
        {
            var ps = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/ProjectSettings.asset")[0]); void Off(string n) { var p = ps.FindProperty(n); if (p == null) { Debug.Log("no setting " + n); return; } if (p.propertyType == SerializedPropertyType.Boolean) p.boolValue = false; else p.intValue = 0; }
            Off("submitAnalytics"); Off("enableCrashReportAPI"); var sp = ps.FindProperty("androidSplashScreen"); var full = AssetDatabase.LoadAssetAtPath<Texture2D>(G + "UI/start.jpg"); if (sp != null && full) sp.objectReferenceValue = full; ps.ApplyModifiedPropertiesWithoutUndo(); PlayerSettings.Android.splashScreenScale = AndroidSplashScreenScale.ScaleToFill;
        }

        static void Pipeline()
        {
            var r = Save(ScriptableObject.CreateInstance<UniversalRendererData>(), "Made/renderer.asset"); ResourceReloader(r); r.renderingMode = RenderingMode.Forward; EditorUtility.SetDirty(r);
            var p = Save(UniversalRenderPipelineAsset.Create(r), "Made/pipeline.asset"); p.supportsHDR = false; p.msaaSampleCount = 2; p.shadowDistance = 24; p.shadowCascadeCount = 1; p.mainLightShadowmapResolution = 1024; p.supportsCameraDepthTexture = p.supportsCameraOpaqueTexture = false; p.useSRPBatcher = true; EditorUtility.SetDirty(p);
            GraphicsSettings.defaultRenderPipeline = p; for (int i = 0; i < QualitySettings.names.Length; i++) { QualitySettings.SetQualityLevel(i, false); QualitySettings.renderPipeline = p; QualitySettings.vSyncCount = 0; QualitySettings.skinWeights = SkinWeights.FourBones; }
        }
        static void ResourceReloader(ScriptableRendererData r) { UnityEngine.Rendering.ResourceReloader.ReloadAllNullIn(r, UniversalRenderPipelineAsset.packagePath); }

        static void Map(string id, Shader arena, Shader glow)
        {
            var g = (GameObject)PrefabUtility.InstantiatePrefab(Load<GameObject>($"Maps/{(id == "frostbyte" ? "glacier" : id)}.fbx")); int n = 0; var from = new Dictionary<string, string> { ["paint"] = "container", ["pine"] = "mossy", ["gold"] = "metal", ["glacier"] = "ice" }; string path = id switch { "rustyard" => "asphalt", "neon" => "slab", "ruins" => "tiles", "magma" => "castle", "home" => "cobble", _ => "" };
            foreach (var mr in g.GetComponentsInChildren<MeshRenderer>())
            {
                mr.shadowCastingMode = ShadowCastingMode.Off; var ms = mr.sharedMaterials; string kind = mr.name.StartsWith("ground") ? "GROUND" : mr.name.StartsWith("mountain") ? "HILL" : mr.name.StartsWith("trees") ? "TREE" : "PROP";
                for (int i = 0; i < ms.Length; i++)
                {
                    string s = ms[i] ? ms[i].name.Split('.')[0] : "concrete"; Material m;
                    if (mr.name.StartsWith("glowing")) { m = new Material(glow); m.SetFloat("_Dst", 0); m.SetFloat("_Z", 1); m.SetFloat("_Power", mr.name.EndsWith("city") ? 2.2f : 3.8f); }
                    else
                    {
                        m = new Material(arena); m.SetFloat("_Kind", System.Array.IndexOf(new[] { "PROP", "GROUND", "HILL", "TREE" }, kind)); m.shaderKeywords = new[] { "_KIND_" + kind }; m.SetTexture("_Snow", Tex("snow_02_diff")); m.SetTexture("_SnowN", Tex("snow_02_nor")); m.SetTexture("_Ice", Tex("ice")); m.SetTexture("_Mask", Tex(id + "_mask")); if (kind == "GROUND") { if (path != "") { m.SetTexture("_Path", Tex(path)); m.SetFloat("_PathOn", 1); } if (id == "magma") { m.SetTexture("_LavaTex", Tex("lava")); m.SetFloat("_LavaOn", 1); } } m.SetTexture("_Nrm", Tex("rock_face_03_nor"));
                        if (kind == "PROP") { string t = from.TryGetValue(s, out var f) ? f : s; m.SetTexture("_Tex", Tex(s == "snow" ? "snow_02_diff" : t)); if (s == "snow") m.SetTexture("_Nrm", Tex("snow_02_nor")); m.SetFloat("_Icy", s is "ice" or "glacier" ? 1 : s == "snow" ? -1 : 0); } else m.SetTexture("_Tex", Tex("rock_face_03_diff"));
                    }
                    ms[i] = Save(m, $"Made/{id}_{n++}_{s}.mat");
                }
                mr.sharedMaterials = ms;
            }
            GameObjectUtility.SetStaticEditorFlags(g, StaticEditorFlags.BatchingStatic); var pf = PrefabUtility.SaveAsPrefabAsset(g, G + $"Made/{id}.prefab"); Object.DestroyImmediate(g); string L = id == "frostbyte" ? "glacier" : id;
            var a = ScriptableObject.CreateInstance<MapAssets>(); a.scene = pf; a.lights = new[] { Tex(L + "_ground_light"), Tex(L + "_props_light"), Tex(L + "_ground_night_light"), Tex(L + "_props_night_light") }; a.rules = Load<TextAsset>($"Maps/{id}.json"); Save(a, $"Resources/map_{id}.asset");
        }

        /// Made once per change of the fighter or of the recipe: it takes a while.
        static Mesh Close(string id)
        {
            string p = $"Made/{id}_lobby.asset"; var old = AssetDatabase.LoadAssetAtPath<Mesh>(G + p); System.DateTime T(string f) => File.GetLastWriteTimeUtc(G + f); if (old && T(p) > T($"Fighters/{id}.fbx") && T(p) > T($"Fighters/h_{id}_{id}_tex.jpg") && T(p) > T("Editor/Detail.cs")) return old;
            var s = Load<GameObject>($"Fighters/{id}.fbx").GetComponentInChildren<SkinnedMeshRenderer>(); return Save(Detail.Make(id, s.sharedMesh, 1 / s.sharedMesh.bindposes[0].lossyScale.x), p);
        }
        static GameObject Fighter(string id, Shader lit)
        {
            var src = Load<GameObject>($"Fighters/{id}.fbx"); var av = src.GetComponent<Animator>()?.avatar; Debug.Log($"AVATAR {id} human={(av ? av.isHuman : false)} valid={(av ? av.isValid : false)}");
            var g = (GameObject)PrefabUtility.InstantiatePrefab(src); var m = new Material(lit); m.SetTexture("_Tex", Load<Texture2D>($"Fighters/h_{id}_{id}_tex.jpg")); m.SetTexture("_Nrm", Load<Texture2D>($"Fighters/h_{id}_{id}_nrm.jpg")); m.SetTexture("_Mat", Load<Texture2D>($"Fighters/h_{id}_{id}_mat.png")); Save(m, $"Made/{id}.mat"); Material hm = null; var ht = AssetDatabase.LoadAssetAtPath<Texture2D>(G + $"Fighters/h_{id}_{id}_hair.png"); if (ht) { hm = new Material(lit); hm.SetTexture("_Tex", ht); hm.SetFloat("_Hair", 1); hm.EnableKeyword("_HAIR"); hm.renderQueue = 2450; hm.SetShaderPassEnabled("ShadowCaster", false); Save(hm, $"Made/{id}_hair.mat"); }
            foreach (var s in g.GetComponentsInChildren<SkinnedMeshRenderer>()) { s.sharedMaterials = Enumerable.Range(0, s.sharedMaterials.Length).Select(k => k == 1 && hm ? hm : m).ToArray(); s.updateWhenOffscreen = false; } var pf = PrefabUtility.SaveAsPrefabAsset(g, G + $"Made/{id}.prefab"); Object.DestroyImmediate(g); return pf;
        }

        static AnimationClip Clip(string n) => AssetDatabase.LoadAllAssetsAtPath(G + "Anims/ual1.fbx").Concat(AssetDatabase.LoadAllAssetsAtPath(G + "Anims/ual2.fbx")).OfType<AnimationClip>().FirstOrDefault(c => c.name == n) ?? throw new FileNotFoundException("clip " + n);
        static RuntimeAnimatorController Motion()
        {
            string p = G + "Made/motion.controller"; AssetDatabase.DeleteAsset(p); var c = AnimatorController.CreateAnimatorControllerAtPath(p);
            c.AddParameter("Speed", AnimatorControllerParameterType.Float); c.AddParameter("Rate", AnimatorControllerParameterType.Float); c.AddParameter("ThrowT", AnimatorControllerParameterType.Float); c.AddParameter("Air", AnimatorControllerParameterType.Bool); foreach (var q in new[] { "Slide", "Crouch", "Roll", "Rise", "Dance" }) c.AddParameter(q, AnimatorControllerParameterType.Bool);
            var sm = c.layers[0].stateMachine;
            var run = c.CreateBlendTreeInController("Run", out var bt, 0); run.speedParameterActive = true; run.speedParameter = "Rate"; bt.blendParameter = "Speed"; bt.useAutomaticThresholds = false;
            bt.AddChild(Clip("Idle_Loop"), 0); bt.AddChild(Clip("Walk_Loop"), 1); bt.AddChild(Clip("Jog_Fwd_Loop"), 2); bt.AddChild(Clip("Sprint_Loop"), 3); sm.defaultState = run;
            var air = sm.AddState("Air"); air.motion = Clip("Jump_Loop"); var sl = sm.AddState("Slide"); sl.motion = Clip("Slide_Loop");
            var low = c.CreateBlendTreeInController("Low", out var lt, 0); low.speedParameterActive = true; low.speedParameter = "Rate"; lt.blendParameter = "Speed"; lt.useAutomaticThresholds = false; lt.AddChild(Clip("Crouch_Idle_Loop"), 0); lt.AddChild(Clip("Crouch_Fwd_Loop"), 1);
            var roll = sm.AddState("Roll"); roll.motion = Clip("Roll"); roll.speed = Clip("Roll").length / (Sim.RollTime + .16f); var rise = sm.AddState("Rise"); rise.motion = Clip("LayToIdle"); rise.speed = Clip("LayToIdle").length / Sim.RiseTime * .92f; var dance = sm.AddState("Dance"); dance.motion = Clip("Dance_Loop");
            void Go(AnimatorState a, AnimatorState b, string q, bool on, float t) { var x = a.AddTransition(b); x.hasExitTime = false; x.hasFixedDuration = true; x.duration = t; x.AddCondition(on ? AnimatorConditionMode.If : AnimatorConditionMode.IfNot, 0, q); }
            Go(run, sl, "Slide", true, .1f); Go(run, air, "Air", true, .12f); Go(air, run, "Air", false, .1f); Go(sl, run, "Slide", false, .18f); Go(sl, air, "Air", true, .12f);
            Go(run, low, "Crouch", true, .2f); Go(low, run, "Crouch", false, .2f); Go(low, air, "Air", true, .12f); Go(sl, low, "Crouch", true, .2f); foreach (var a in new[] { run, low, air, sl, rise }) Go(a, roll, "Roll", true, .06f); Go(roll, run, "Roll", false, .16f); Go(rise, run, "Rise", false, .2f); Go(run, dance, "Dance", true, .25f); Go(dance, run, "Dance", false, .2f);
            var mask = new AvatarMask(); foreach (var part in new[] { AvatarMaskBodyPart.Root, AvatarMaskBodyPart.LeftLeg, AvatarMaskBodyPart.RightLeg, AvatarMaskBodyPart.LeftFootIK, AvatarMaskBodyPart.RightFootIK, AvatarMaskBodyPart.LeftHandIK, AvatarMaskBodyPart.RightHandIK }) mask.SetHumanoidBodyPartActive(part, false); Save(mask, "Made/upper.mask");
            var um = new AnimatorStateMachine { name = "Arms", hideFlags = HideFlags.HideInHierarchy }; AssetDatabase.AddObjectToAsset(um, c); c.AddLayer(new AnimatorControllerLayer { name = "Arms", avatarMask = mask, defaultWeight = 0, stateMachine = um });
            var th = um.AddState("Throw"); th.motion = Clip("OverhandThrow"); th.timeParameterActive = true; th.timeParameter = "ThrowT";
            // the same throw with the whole body: a long step, hips down and through. Used when you stand or walk. The feet are planted after this, so the IK pass sits here
            var fm = new AnimatorStateMachine { name = "Whole", hideFlags = HideFlags.HideInHierarchy }; AssetDatabase.AddObjectToAsset(fm, c); c.AddLayer(new AnimatorControllerLayer { name = "Whole", defaultWeight = 0, stateMachine = fm, iKPass = true }); var tw = fm.AddState("Throw"); tw.motion = Clip("OverhandThrow"); tw.timeParameterActive = true; tw.timeParameter = "ThrowT"; EditorUtility.SetDirty(c); return c;
        }

        static void Scene(GameAssets a)
        {
            var s = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); var c = new GameObject("Camera", typeof(Camera), typeof(AudioListener)) { tag = "MainCamera" }; c.GetComponent<Camera>().clearFlags = CameraClearFlags.Skybox;
            var sky = new Material(Shader.Find("SnowFight/Sky")); Save(sky, "Made/sky.mat"); RenderSettings.skybox = sky; RenderSettings.ambientMode = AmbientMode.Trilight; RenderSettings.ambientSkyColor = new Color(.42f, .52f, .7f); RenderSettings.ambientEquatorColor = new Color(.32f, .38f, .5f); RenderSettings.ambientGroundColor = new Color(.24f, .28f, .36f);
            RenderSettings.fog = false; RenderSettings.fogMode = FogMode.Exponential; RenderSettings.fogDensity = .005f; RenderSettings.fogColor = new Color32(0x6f, 0x9c, 0xc4, 255); var l = new GameObject("Moon", typeof(Light)).GetComponent<Light>(); l.type = LightType.Directional; l.color = new Color(.74f, .85f, 1); l.intensity = 1.25f; l.shadows = LightShadows.Soft; l.shadowStrength = .8f; l.transform.rotation = Quaternion.LookRotation(-Mood.Dir); RenderSettings.sun = l; l.shadowBias = .02f; l.shadowNormalBias = .3f;
            new GameObject("Game", typeof(Game)); string p = G + "Made/Arena.unity"; EditorSceneManager.SaveScene(s, p); EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(p, true) };
        }

        /// The song made on a free plan is for one phone only. No other build may hold it.
        // Android wants its own icons: without them phones show the Unity logo. The round and square shapes are cut from a picture with a wide margin.
        static void Icons(NamedBuildTarget an, Texture2D ic)
        {
            Texture2D back = Load<Texture2D>("UI/icon_back.png"), front = Load<Texture2D>("UI/icon_front.png"), mono = Load<Texture2D>("UI/icon_mono.png");
            foreach (var kind in PlayerSettings.GetSupportedIconKinds(an))
            {
                var all = PlayerSettings.GetPlatformIcons(an, kind);
                foreach (var i in all) if (i.maxLayerCount >= 3) i.SetTextures(back, front, mono); else if (i.maxLayerCount == 2) i.SetTextures(back, front); else i.SetTextures(ic);
                PlayerSettings.SetPlatformIcons(an, kind, all); Debug.Log($"ICONS {kind}: {all.Length}, {(all.Length > 0 ? all[0].maxLayerCount : 0)} layers");
            }
        }
        static bool Has(string a) => System.Environment.GetCommandLineArgs().Contains(a);
        static void NoDraft() { if (!System.Environment.GetCommandLineArgs().Contains("-draftsong") && Directory.GetFiles("Assets", "*draft*", SearchOption.AllDirectories).FirstOrDefault(f => !f.EndsWith(".cs")) is string f) throw new System.Exception("A draft that may not be given to others is in the project: " + f); }
        static void Build(BuildTarget t, string path) { NoDraft(); if (t == BuildTarget.Android) Icons(NamedBuildTarget.Android, Load<Texture2D>("UI/icon.png")); Directory.CreateDirectory(Path.GetDirectoryName(path)); var r = BuildPipeline.BuildPlayer(new BuildPlayerOptions { scenes = new[] { G + "Made/Arena.unity" }, locationPathName = path, target = t, options = BuildOptions.CompressWithLz4HC }); Debug.Log($"BUILD {r.summary.result} {r.summary.totalSize / 1048576} MB"); if (r.summary.result != UnityEditor.Build.Reporting.BuildResult.Succeeded) EditorApplication.Exit(1); }
        static void Tools()
        {
            var t = System.Type.GetType("UnityEditor.Android.AndroidExternalToolsSettings, UnityEditor.Android.Extensions"); void Set(string n, string v) => t.GetProperty(n).SetValue(null, v);
            Set("sdkRootPath", @"E:\Android\SdkUnity"); Set("ndkRootPath", @"E:\Android\SdkUnity\ndk\27.2.12479018"); Set("jdkRootPath", @"E:\Android\jdk-17"); PlayerSettings.Android.targetSdkVersion = (AndroidSdkVersions)36;
        }
        static void Store(bool on) { var a = Load<GameAssets>("Resources/GameAssets.asset"); a.store = on; EditorUtility.SetDirty(a); AssetDatabase.SaveAssets(); }
        static string Arg(string n) { var a = System.Environment.GetCommandLineArgs(); int i = System.Array.IndexOf(a, n); return i >= 0 && i + 1 < a.Length ? a[i + 1] : ""; }
        /// The file to put on a phone by hand: signed with the test key, shows the frame rate.
        public static void Apk() { Tools(); Store(false); PlayerSettings.Android.useCustomKeystore = false; EditorUserBuildSettings.buildAppBundle = false; Build(BuildTarget.Android, Has("-draftsong") ? $"Build/SnowFight-{Version}-DRAFT-song-own-phone-only.apk" : $"Build/SnowFight-{Version}.apk"); }
        /// The file for Google Play:  -executeMethod SnowFight.EditorTools.Setup.Bundle -out <file.aab> [-code <number>], key from KEY_FILE, KEY_ALIAS, KEY_PASS. The key is never written into the project.
        public static void Bundle()
        {
            string E(string n) => System.Environment.GetEnvironmentVariable(n) ?? ""; string path = Arg("-out"); if (path == "") path = $"Build/SnowFight-{Version}.aab"; Tools(); int was = PlayerSettings.Android.bundleVersionCode; if (int.TryParse(Arg("-code"), out int code)) PlayerSettings.Android.bundleVersionCode = code; bool key = File.Exists(E("KEY_FILE"));
            if (System.Environment.GetCommandLineArgs().Contains("-draftsong")) throw new System.Exception("never with the draft song"); try { Store(true); if (key) { PlayerSettings.Android.useCustomKeystore = true; PlayerSettings.Android.keystoreName = E("KEY_FILE"); PlayerSettings.Android.keyaliasName = E("KEY_ALIAS"); PlayerSettings.Android.keystorePass = PlayerSettings.Android.keyaliasPass = E("KEY_PASS"); } else Debug.Log("NO KEY: this file is signed with the test key, good for checking only"); EditorUserBuildSettings.buildAppBundle = true; Build(BuildTarget.Android, path); }
            finally { PlayerSettings.Android.useCustomKeystore = false; PlayerSettings.Android.keystoreName = PlayerSettings.Android.keyaliasName = PlayerSettings.Android.keystorePass = PlayerSettings.Android.keyaliasPass = ""; PlayerSettings.Android.bundleVersionCode = was; EditorUserBuildSettings.buildAppBundle = false; Store(false); }
        }
        public static void AllWindows() { All(); Windows(); }
        public static void Windows() => Build(BuildTarget.StandaloneWindows64, "Build/Win/SnowFight.exe");
    }
}

namespace SnowFight
{
    /// Short name for the release script.
    public static class Setup { public static void Bundle() => EditorTools.Setup.Bundle(); }
}
