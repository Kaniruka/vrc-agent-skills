// Reusable CodeDom C# 6 snippet for MCP-for-Unity execute_code
// Purpose: Inspect the active avatar's hair/outfit/eye/body material palette, shared-asset conflicts
//          across other avatars in the scene, BOTH resolved renderQueue and YAML m_CustomRenderQueue,
//          key lilToon tone levers (_MainTexHSVG, _MatCapBlendMode, _MatCapShadowMask, _Rim*, _Shadow*),
//          and existing MaterialSwap (with referencePath fallback) / CostumeChanger / Parameters headroom.

var sb = new System.Text.StringBuilder();
var scene = UnityEngine.SceneManagement.SceneManager.GetActiveScene();

// === 参数区 ===
string targetAvatarName = ""; // 留空则自动取首个激活的 VRCAvatarDescriptor
// === 参数区结束 ===

UnityEngine.GameObject avatar = null;
var allAvatars = new System.Collections.Generic.List<UnityEngine.GameObject>();
var roots = scene.GetRootGameObjects();
for (int i = 0; i < roots.Length; i++)
{
    var d = roots[i].GetComponent("VRCAvatarDescriptor");
    if (d == null) continue;
    allAvatars.Add(roots[i]);
    if (!string.IsNullOrEmpty(targetAvatarName))
    {
        if (roots[i].name == targetAvatarName) avatar = roots[i];
    }
    else if (avatar == null && roots[i].activeSelf)
    {
        avatar = roots[i];
    }
}
if (avatar == null) return "ERROR: Target avatar with VRCAvatarDescriptor not found.";

sb.AppendLine("PROJECT_DATA_PATH=" + UnityEngine.Application.dataPath);
sb.AppendLine("AVATAR=" + avatar.name + " (otherAvatarsInScene=" + (allAvatars.Count - 1) + ")");

// 1. Track materials used by OTHER avatars for sharing detection
var otherMatUsers = new System.Collections.Generic.Dictionary<UnityEngine.Material, System.Collections.Generic.HashSet<string>>();
for (int ai = 0; ai < allAvatars.Count; ai++)
{
    var av = allAvatars[ai];
    if (av == avatar) continue;
    var rList = av.GetComponentsInChildren<UnityEngine.Renderer>(true);
    for (int ri = 0; ri < rList.Length; ri++)
    {
        var mats = rList[ri].sharedMaterials;
        for (int mi = 0; mi < mats.Length; mi++)
        {
            var m = mats[mi];
            if (m == null) continue;
            if (!otherMatUsers.ContainsKey(m))
                otherMatUsers[m] = new System.Collections.Generic.HashSet<string>();
            otherMatUsers[m].Add(av.name);
        }
    }
}

// 2. Collect target avatar renderers and group by material
var matToRenderers = new System.Collections.Generic.Dictionary<UnityEngine.Material, System.Collections.Generic.List<string>>();
var targetRenderers = avatar.GetComponentsInChildren<UnityEngine.Renderer>(true);
for (int ri = 0; ri < targetRenderers.Length; ri++)
{
    var rend = targetRenderers[ri];
    var mats = rend.sharedMaterials;
    string activeTag = rend.gameObject.activeInHierarchy ? "" : "[OFF]";
    for (int mi = 0; mi < mats.Length; mi++)
    {
        var m = mats[mi];
        if (m == null) continue;
        if (!matToRenderers.ContainsKey(m))
            matToRenderers[m] = new System.Collections.Generic.List<string>();
        matToRenderers[m].Add(rend.name + "[" + mi + "]" + activeTag);
    }
}

// Helper labels for lilToon blend modes (lil_common_functions.hlsl:325-335)
string[] bmNames = new string[] { "Norm", "Add", "Scr", "Mul" };

sb.AppendLine("\n--- MATERIAL_PALETTE (" + matToRenderers.Count + " unique mats) ---");
foreach (var kv in matToRenderers)
{
    var mat = kv.Key;
    string mPath = UnityEditor.AssetDatabase.GetAssetPath(mat);
    string shName = mat.shader != null ? mat.shader.name : "<NULL>";
    string sharedInfo = otherMatUsers.ContainsKey(mat) ? " SHARED_WITH=[" + string.Join(",", new System.Collections.Generic.List<string>(otherMatUsers[mat]).ToArray()) + "]" : " [ISOLATED]";
    int customQ = -999;
    if (!string.IsNullOrEmpty(mPath))
    {
        var msoQ = new UnityEditor.SerializedObject(mat);
        var cqProp = msoQ.FindProperty("m_CustomRenderQueue");
        if (cqProp != null) customQ = cqProp.intValue;
    }

    string mainTex = (mat.HasProperty("_MainTex") && mat.GetTexture("_MainTex") != null) ? mat.GetTexture("_MainTex").name : "-";
    string hsvgStr = mat.HasProperty("_MainTexHSVG") ? mat.GetVector("_MainTexHSVG").ToString("0.00") : "-";
    string hsvgMask = (mat.HasProperty("_MainColorAdjustMask") && mat.GetTexture("_MainColorAdjustMask") != null) ? mat.GetTexture("_MainColorAdjustMask").name : "-";
    string m2 = (mat.HasProperty("_UseMain2ndTex") && mat.GetFloat("_UseMain2ndTex") > 0.5f && mat.HasProperty("_Main2ndTex") && mat.GetTexture("_Main2ndTex") != null)
        ? mat.GetTexture("_Main2ndTex").name + "(bm=" + (mat.HasProperty("_Main2ndTexBlendMode") ? mat.GetInt("_Main2ndTexBlendMode").ToString() : "?") + ")" : "-";
    string m3 = (mat.HasProperty("_UseMain3rdTex") && mat.GetFloat("_UseMain3rdTex") > 0.5f && mat.HasProperty("_Main3rdTex") && mat.GetTexture("_Main3rdTex") != null)
        ? mat.GetTexture("_Main3rdTex").name + "(bm=" + (mat.HasProperty("_Main3rdTexBlendMode") ? mat.GetInt("_Main3rdTexBlendMode").ToString() : "?") + ")" : "-";

    string mc1 = "-";
    if (mat.HasProperty("_UseMatCap") && mat.GetFloat("_UseMatCap") > 0.5f && mat.HasProperty("_MatCapTex") && mat.GetTexture("_MatCapTex") != null)
    {
        int bm1 = mat.HasProperty("_MatCapBlendMode") ? mat.GetInt("_MatCapBlendMode") : -1;
        string bm1s = (bm1 >= 0 && bm1 < bmNames.Length) ? bmNames[bm1] : bm1.ToString();
        float bl1 = mat.HasProperty("_MatCapBlend") ? mat.GetFloat("_MatCapBlend") : -1f;
        float sm1 = mat.HasProperty("_MatCapShadowMask") ? mat.GetFloat("_MatCapShadowMask") : -1f;
        float el1 = mat.HasProperty("_MatCapEnableLighting") ? mat.GetFloat("_MatCapEnableLighting") : -1f;
        float ms1 = mat.HasProperty("_MatCapMainStrength") ? mat.GetFloat("_MatCapMainStrength") : -1f;
        mc1 = mat.GetTexture("_MatCapTex").name + "[" + bm1s + " b=" + bl1.ToString("0.00") + " shM=" + sm1.ToString("0.00") + " lit=" + el1.ToString("0.00") + " main=" + ms1.ToString("0.00") + "]";
    }

    string mc2 = "-";
    if (mat.HasProperty("_UseMatCap2nd") && mat.GetFloat("_UseMatCap2nd") > 0.5f && mat.HasProperty("_MatCap2ndTex") && mat.GetTexture("_MatCap2ndTex") != null)
    {
        int bm2 = mat.HasProperty("_MatCap2ndBlendMode") ? mat.GetInt("_MatCap2ndBlendMode") : -1;
        string bm2s = (bm2 >= 0 && bm2 < bmNames.Length) ? bmNames[bm2] : bm2.ToString();
        float bl2 = mat.HasProperty("_MatCap2ndBlend") ? mat.GetFloat("_MatCap2ndBlend") : -1f;
        float sm2 = mat.HasProperty("_MatCap2ndShadowMask") ? mat.GetFloat("_MatCap2ndShadowMask") : -1f;
        float el2 = mat.HasProperty("_MatCap2ndEnableLighting") ? mat.GetFloat("_MatCap2ndEnableLighting") : -1f;
        mc2 = mat.GetTexture("_MatCap2ndTex").name + "[" + bm2s + " b=" + bl2.ToString("0.00") + " shM=" + sm2.ToString("0.00") + " lit=" + el2.ToString("0.00") + "]";
    }

    string colStr = mat.HasProperty("_Color") ? UnityEngine.ColorUtility.ToHtmlStringRGBA(mat.GetColor("_Color")) : "-";
    string shType = mat.HasProperty("_ShadowColorType") ? mat.GetInt("_ShadowColorType").ToString() : "-";
    string shCol = mat.HasProperty("_ShadowColor") ? UnityEngine.ColorUtility.ToHtmlStringRGB(mat.GetColor("_ShadowColor")) : "-";
    string sh2Col = mat.HasProperty("_Shadow2ndColor") ? UnityEngine.ColorUtility.ToHtmlStringRGB(mat.GetColor("_Shadow2ndColor")) : "-";
    string shInfo = "t=" + shType + " s1=#" + shCol + " s2=#" + sh2Col + " bd=" + (mat.HasProperty("_ShadowBorder") ? mat.GetFloat("_ShadowBorder").ToString("0.00") : "-") + " bl=" + (mat.HasProperty("_ShadowBlur") ? mat.GetFloat("_ShadowBlur").ToString("0.00") : "-") + " st=" + (mat.HasProperty("_ShadowStrength") ? mat.GetFloat("_ShadowStrength").ToString("0.00") : "-");

    string rimStr = "OFF";
    if (mat.HasProperty("_UseRim") && mat.GetFloat("_UseRim") > 0.5f)
    {
        rimStr = "#" + (mat.HasProperty("_RimColor") ? UnityEngine.ColorUtility.ToHtmlStringRGBA(mat.GetColor("_RimColor")) : "-")
            + " pow=" + (mat.HasProperty("_RimFresnelPower") ? mat.GetFloat("_RimFresnelPower").ToString("0.00") : "-")
            + " bm=" + (mat.HasProperty("_RimBlendMode") ? mat.GetInt("_RimBlendMode").ToString() : "-");
    }

    string em = (mat.HasProperty("_UseEmission") && mat.GetFloat("_UseEmission") > 0.5f && mat.HasProperty("_EmissionMap") && mat.GetTexture("_EmissionMap") != null)
        ? mat.GetTexture("_EmissionMap").name + "(#" + (mat.HasProperty("_EmissionColor") ? UnityEngine.ColorUtility.ToHtmlStringRGB(mat.GetColor("_EmissionColor")) : "-") + ")" : "-";

    sb.AppendLine("* " + mat.name + sharedInfo + " | q=" + mat.renderQueue + " customQ=" + customQ + " | " + shName);
    sb.AppendLine("  path=" + mPath);
    sb.AppendLine("  usedBy=" + string.Join(", ", kv.Value.ToArray()));
    sb.AppendLine("  _Color=#" + colStr + " HSVG=" + hsvgStr + " mask=" + hsvgMask + " | Shadow[" + shInfo + "]");
    sb.AppendLine("  Rim[" + rimStr + "] | Main=" + mainTex + " M2=" + m2 + " M3=" + m3 + " Em=" + em);
    sb.AppendLine("  MC1=" + mc1 + " | MC2=" + mc2);
}

// 3. Report existing MaterialSwap / CostumeChanger / Int & custom-bitwidth parameters
sb.AppendLine("\n--- PRESET_AND_SWAP_COMPONENTS ---");
var allComps = avatar.GetComponentsInChildren<UnityEngine.Component>(true);
for (int i = 0; i < allComps.Length; i++)
{
    var c = allComps[i];
    if (c == null) continue;
    string tn = c.GetType().Name;
    if (tn == "ModularAvatarMaterialSwap" || tn == "CostumeChanger" || tn == "ModularAvatarParameters")
    {
        sb.AppendLine("[" + tn + "] at " + c.gameObject.name + " (active=" + c.gameObject.activeInHierarchy + ")");
        if (tn == "ModularAvatarMaterialSwap")
        {
            var so = new UnityEditor.SerializedObject(c);
            var rootObjProp = so.FindProperty("m_root.targetObject");
            var rootPathProp = so.FindProperty("m_root.referencePath");
            string rootDesc = (rootObjProp != null && rootObjProp.objectReferenceValue != null)
                ? rootObjProp.objectReferenceValue.name
                : (rootPathProp != null && !string.IsNullOrEmpty(rootPathProp.stringValue) ? "ref:" + rootPathProp.stringValue : "<NULL>");
            var swaps = so.FindProperty("m_swaps");
            int swapCount = (swaps != null && swaps.isArray) ? swaps.arraySize : -1;
            sb.AppendLine("  m_root=" + rootDesc + " swaps=" + swapCount);
        }
        else if (tn == "CostumeChanger")
        {
            var so = new UnityEditor.SerializedObject(c);
            var mn = so.FindProperty("menuName");
            var cs = so.FindProperty("costumes");
            sb.AppendLine("  menuName=" + (mn != null ? mn.stringValue : "?") + " costumes=" + (cs != null && cs.isArray ? cs.arraySize.ToString() : "?"));
        }
        else if (tn == "ModularAvatarParameters")
        {
            var so = new UnityEditor.SerializedObject(c);
            var arr = so.FindProperty("parameters");
            if (arr != null && arr.isArray)
            {
                for (int pi = 0; pi < arr.arraySize; pi++)
                {
                    var el = arr.GetArrayElementAtIndex(pi);
                    var np = el.FindPropertyRelative("nameOrPrefix");
                    var tp = el.FindPropertyRelative("syncType");
                    var lo = el.FindPropertyRelative("localOnly");
                    var bw = el.FindPropertyRelative("bitWidth");
                    var sv = el.FindPropertyRelative("saved");
                    var ip = el.FindPropertyRelative("internalParameter");
                    if (np == null || tp == null) continue;
                    // ParameterSyncType: NotSynced=0, Int=1, Float=2, Bool=3
                    if (tp.intValue == 1)
                    {
                        bool isLocal = (lo != null && lo.boolValue);
                        int width = bw != null ? bw.intValue : 8;
                        bool isSaved = (sv != null && sv.boolValue);
                        bool isInternal = (ip != null && ip.boolValue);
                        sb.AppendLine("  IntParam: " + np.stringValue + " (localOnly=" + isLocal + ", bitWidth=" + width + ", saved=" + isSaved + ", internal=" + isInternal + ")");
                    }
                }
            }
        }
    }
}

return sb.ToString();
