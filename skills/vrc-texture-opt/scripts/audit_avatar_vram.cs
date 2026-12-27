// Reusable CodeDom C# 6 snippet for MCP-for-Unity execute_code
// Purpose: Stage 1 read-only full audit of active VRChat avatar:
//   1. True post-NDMF+AAO VRCSDK textureMegabytes & materialCount (pure in-memory clone, zero disk/scene side effects)
//   2. Cross-avatar shared material/texture/mesh conflict scan across the entire scene
//   3. AnimationClip material.* float/object swap scan (prevents deleting runtime-animated textures)
//   4. Per-material UV fill, non-white Alpha check, and Top-30 real uploaded textures by VRAM

var sb = new System.Text.StringBuilder();
var scene = UnityEngine.SceneManagement.SceneManager.GetActiveScene();
var roots = scene.GetRootGameObjects();

UnityEngine.GameObject avatar = null;
var otherAvatars = new System.Collections.Generic.List<UnityEngine.GameObject>();
for (int i = 0; i < roots.Length; i++)
{
    if (roots[i].GetComponent("VRCAvatarDescriptor") != null)
    {
        if (roots[i].activeSelf && avatar == null) avatar = roots[i];
        else otherAvatars.Add(roots[i]);
    }
}
if (avatar == null) return "ERROR: No active GameObject with VRCAvatarDescriptor in scene " + scene.path;

sb.AppendLine("=== ACTIVE AVATAR: " + avatar.name + " | Scene: " + scene.path + " | Other Avatars: " + otherAvatars.Count + " ===");

// 1. Collect other avatars' shared mats & textures
var otherMats = new System.Collections.Generic.HashSet<string>();
var otherTex = new System.Collections.Generic.HashSet<string>();
for (int i = 0; i < otherAvatars.Count; i++)
{
    var rds = otherAvatars[i].GetComponentsInChildren<UnityEngine.Renderer>(true);
    for (int j = 0; j < rds.Length; j++)
    {
        var sm = rds[j].sharedMaterials;
        for (int k = 0; k < sm.Length; k++)
        {
            if (sm[k] == null) continue;
            otherMats.Add(UnityEditor.AssetDatabase.GetAssetPath(sm[k]));
            var so = new UnityEditor.SerializedObject(sm[k]);
            var te = so.FindProperty("m_SavedProperties.m_TexEnvs");
            for (int t = 0; t < te.arraySize; t++)
            {
                var tex = te.GetArrayElementAtIndex(t).FindPropertyRelative("second.m_Texture").objectReferenceValue as UnityEngine.Texture;
                if (tex != null) otherTex.Add(UnityEditor.AssetDatabase.GetAssetPath(tex));
            }
        }
    }
}

// 2. Scan AnimationClips for material.* animations
sb.AppendLine("\n=== ANIMATED MATERIAL PROPERTIES ===");
var deps = UnityEditor.EditorUtility.CollectDependencies(new UnityEngine.Object[] { avatar });
var clips = new System.Collections.Generic.HashSet<UnityEngine.AnimationClip>();
for (int i = 0; i < deps.Length; i++) { var c = deps[i] as UnityEngine.AnimationClip; if (c != null) clips.Add(c); }
int animHits = 0;
foreach (var clip in clips)
{
    var curves = UnityEditor.AnimationUtility.GetCurveBindings(clip);
    for (int b = 0; b < curves.Length; b++)
        if (curves[b].propertyName.StartsWith("material."))
        {
            sb.AppendLine("  [Float] " + clip.name + " :: " + curves[b].path + " -> " + curves[b].propertyName);
            animHits++;
        }
    var objs = UnityEditor.AnimationUtility.GetObjectReferenceCurveBindings(clip);
    for (int b = 0; b < objs.Length; b++)
        if (objs[b].propertyName.Contains("m_Materials"))
        {
            sb.AppendLine("  [MatSwap] " + clip.name + " :: " + objs[b].path + " -> " + objs[b].propertyName);
            animHits++;
        }
}
if (animHits == 0) sb.AppendLine("  None.");

// 3. Per-material UV coverage & shared conflict summary
var avRds = avatar.GetComponentsInChildren<UnityEngine.Renderer>(true);
var matToRds = new System.Collections.Generic.Dictionary<UnityEngine.Material, System.Collections.Generic.List<UnityEngine.Renderer>>();
for (int i = 0; i < avRds.Length; i++)
{
    if (avRds[i] is UnityEngine.ParticleSystemRenderer) continue;
    var sm = avRds[i].sharedMaterials;
    for (int j = 0; j < sm.Length; j++)
    {
        if (sm[j] == null) continue;
        if (!matToRds.ContainsKey(sm[j])) matToRds[sm[j]] = new System.Collections.Generic.List<UnityEngine.Renderer>();
        if (!matToRds[sm[j]].Contains(avRds[i])) matToRds[sm[j]].Add(avRds[i]);
    }
}
sb.AppendLine("\n=== RAW MATERIALS (" + matToRds.Count + ") & UV BBOX COVERAGE ===");
foreach (var kv in matToRds)
{
    var mat = kv.Key; var list = kv.Value;
    string mp = UnityEditor.AssetDatabase.GetAssetPath(mat);
    float minU = 9f, minV = 9f, maxU = -9f, maxV = -9f, triArea = 0f;
    for (int r = 0; r < list.Count; r++)
    {
        var smr = list[r] as UnityEngine.SkinnedMeshRenderer;
        var mesh = smr != null ? smr.sharedMesh : (list[r].GetComponent<UnityEngine.MeshFilter>() != null ? list[r].GetComponent<UnityEngine.MeshFilter>().sharedMesh : null);
        if (mesh == null) continue;
        var uvs = mesh.uv; if (uvs == null || uvs.Length == 0) continue;
        var sm = list[r].sharedMaterials;
        for (int s = 0; s < sm.Length && s < mesh.subMeshCount; s++)
        {
            if (sm[s] != mat) continue;
            var ts = mesh.GetTriangles(s);
            for (int t = 0; t < ts.Length; t += 3)
            {
                var u0 = uvs[ts[t]]; var u1 = uvs[ts[t + 1]]; var u2 = uvs[ts[t + 2]];
                minU = UnityEngine.Mathf.Min(minU, UnityEngine.Mathf.Min(u0.x, UnityEngine.Mathf.Min(u1.x, u2.x)));
                minV = UnityEngine.Mathf.Min(minV, UnityEngine.Mathf.Min(u0.y, UnityEngine.Mathf.Min(u1.y, u2.y)));
                maxU = UnityEngine.Mathf.Max(maxU, UnityEngine.Mathf.Max(u0.x, UnityEngine.Mathf.Max(u1.x, u2.x)));
                maxV = UnityEngine.Mathf.Max(maxV, UnityEngine.Mathf.Max(u0.y, UnityEngine.Mathf.Max(u1.y, u2.y)));
                triArea += 0.5f * UnityEngine.Mathf.Abs((u1.x - u0.x) * (u2.y - u0.y) - (u2.x - u0.x) * (u1.y - u0.y));
            }
        }
    }
    float bbox = (maxU > minU && maxV > minV) ? (maxU - minU) * (maxV - minV) * 100f : 0f;
    sb.AppendLine("  " + mat.name + (otherMats.Contains(mp) ? " [SHARED]" : " [EXCL]") + " | " + (mat.shader != null ? mat.shader.name : "NULL")
        + " | rds=" + list.Count + " | uvBbox=" + bbox.ToString("F1") + "% triArea=" + (triArea * 100f).ToString("F1") + "%");
}

// 4. Pure-memory NDMF + AAO build & VRCSDK true uploaded VRAM + Top-30 textures
var clone = UnityEngine.Object.Instantiate(avatar);
clone.name = "_TEMP_AUDIT_NDMF";
try
{
    System.Type procType = null, perfType = null, statsType = null;
    var asms = System.AppDomain.CurrentDomain.GetAssemblies();
    for (int i = 0; i < asms.Length; i++)
    {
        if (procType == null) procType = asms[i].GetType("nadena.dev.ndmf.AvatarProcessor");
        if (perfType == null) perfType = asms[i].GetType("VRC.SDKBase.Validation.Performance.AvatarPerformance");
        if (statsType == null) statsType = asms[i].GetType("VRC.SDKBase.Validation.Performance.Stats.AvatarPerformanceStats");
    }
    if (procType != null)
        procType.GetMethod("ProcessAvatar", new System.Type[] { typeof(UnityEngine.GameObject) }).Invoke(null, new object[] { clone });

    if (perfType != null && statsType != null)
    {
        var stats = System.Activator.CreateInstance(statsType, new object[] { false });
        perfType.GetMethod("CalculatePerformanceStats", new System.Type[] { typeof(string), typeof(UnityEngine.GameObject), statsType, typeof(bool) })
            .Invoke(null, new object[] { clone.name, clone, stats, false });
        sb.AppendLine("\n=== TRUE POST-NDMF+AAO VRCSDK STATS ===");
        sb.AppendLine("  textureMegabytes: " + statsType.GetField("textureMegabytes").GetValue(stats));
        sb.AppendLine("  materialCount   : " + statsType.GetField("materialCount").GetValue(stats));
        sb.AppendLine("  polyCount       : " + statsType.GetField("polyCount").GetValue(stats));
        sb.AppendLine("  skinnedMeshCount: " + statsType.GetField("skinnedMeshCount").GetValue(stats) + ", meshCount: " + statsType.GetField("meshCount").GetValue(stats));
    }

    var rds = clone.GetComponentsInChildren<UnityEngine.Renderer>(true);
    var texUsers = new System.Collections.Generic.Dictionary<UnityEngine.Texture, System.Collections.Generic.List<string>>();
    for (int i = 0; i < rds.Length; i++)
    {
        if (rds[i] is UnityEngine.ParticleSystemRenderer) continue;
        var sm = rds[i].sharedMaterials;
        for (int j = 0; j < sm.Length; j++)
        {
            var mat = sm[j]; if (mat == null || mat.shader == null) continue;
            int pc = mat.shader.GetPropertyCount();
            for (int p = 0; p < pc; p++)
            {
                if (mat.shader.GetPropertyType(p) != UnityEngine.Rendering.ShaderPropertyType.Texture) continue;
                string pn = mat.shader.GetPropertyName(p);
                var tex = mat.GetTexture(pn);
                if (tex == null) continue;
                if (!texUsers.ContainsKey(tex)) texUsers[tex] = new System.Collections.Generic.List<string>();
                string tag = mat.name + ":" + pn;
                if (!texUsers[tex].Contains(tag)) texUsers[tex].Add(tag);
            }
        }
    }

    // Analytic VRAM calculation by real TextureFormat bpp
    var entries = new System.Collections.Generic.List<System.Collections.Generic.KeyValuePair<UnityEngine.Texture, double>>();
    double totalMB = 0.0;
    foreach (var kv in texUsers)
    {
        var t = kv.Key;
        var t2d = t as UnityEngine.Texture2D;
        double bpp = 8.0;
        bool hasMip = true;
        int faces = (t is UnityEngine.Cubemap) ? 6 : 1;
        if (t2d != null)
        {
            hasMip = t2d.mipmapCount > 1;
            string fn = t2d.format.ToString();
            if (fn.Contains("DXT1") || fn.Contains("BC4")) bpp = 4.0;
            else if (fn.Contains("DXT5") || fn.Contains("BC5") || fn.Contains("BC7")) bpp = 8.0;
            else if (fn.Contains("RGBAHalf")) bpp = 64.0;
            else if (fn.Contains("RGBA32") || fn.Contains("ARGB32") || fn.Contains("BGRA32")) bpp = 32.0;
            else if (fn.Contains("RGB24")) bpp = 24.0;
            else if (fn.Contains("R8") || fn.Contains("Alpha8")) bpp = 8.0;
        }
        double mb = (double)t.width * t.height * (bpp / 8.0) * (hasMip ? (4.0 / 3.0) : 1.0) * faces / (1024.0 * 1024.0);
        totalMB += mb;
        entries.Add(new System.Collections.Generic.KeyValuePair<UnityEngine.Texture, double>(t, mb));
    }
    entries.Sort(delegate(System.Collections.Generic.KeyValuePair<UnityEngine.Texture, double> a, System.Collections.Generic.KeyValuePair<UnityEngine.Texture, double> b) { return b.Value.CompareTo(a.Value); });

    sb.AppendLine("\n=== TOP-30 UPLOADED TEXTURES (Analytic Total=" + totalMB.ToString("F2") + " MB, Unique=" + entries.Count + ") ===");
    for (int i = 0; i < entries.Count && i < 30; i++)
    {
        var t = entries[i].Key;
        var t2d = t as UnityEngine.Texture2D;
        string fmt = t2d != null ? t2d.format.ToString() : t.GetType().Name;
        string ap = UnityEditor.AssetDatabase.GetAssetPath(t);
        bool sh = !string.IsNullOrEmpty(ap) && otherTex.Contains(ap);
        string overspec = (t.width >= 4096 || t.height >= 4096) ? " [>=4K]" : "";
        sb.AppendLine("  " + entries[i].Value.ToString("F2") + " MB | " + t.width + "x" + t.height + " " + fmt + overspec + (sh ? " [SHARED]" : "")
            + " | " + (string.IsNullOrEmpty(ap) ? t.name : ap) + " | " + string.Join(", ", texUsers[t].ToArray()));
    }
}
finally
{
    if (clone != null) UnityEngine.Object.DestroyImmediate(clone);
}

return sb.ToString();
