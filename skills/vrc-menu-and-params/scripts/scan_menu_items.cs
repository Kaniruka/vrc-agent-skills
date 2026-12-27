// Reusable CodeDom C# 6 snippet for MCP-for-Unity execute_code
// Purpose: Read-only scan of all MA/MenuFolder menu nodes, 4 freeze markers, and recursive external VRCExpressionsMenu assets on the active avatar.

// === 参数区 ===
// 留空默认只读扫描当前激活角色；需扫描未激活角色（如 Eku_Another_FBT）时填其根节点名称
string targetAvatarName = "";
// ==============

var sb = new System.Text.StringBuilder();
var scene = UnityEngine.SceneManagement.SceneManager.GetActiveScene();
UnityEngine.GameObject avatar = null;
var roots = scene.GetRootGameObjects();
for (int i = 0; i < roots.Length; i++)
{
    bool match = string.IsNullOrEmpty(targetAvatarName) ? roots[i].activeSelf : (roots[i].name == targetAvatarName);
    if (match && roots[i].GetComponent("VRCAvatarDescriptor") != null)
    {
        avatar = roots[i];
        break;
    }
}
if (avatar == null) return "ERROR: Target avatar with VRCAvatarDescriptor not found! targetAvatarName=" + targetAvatarName;

// 1. Collect all AnimationClip curve & object-reference paths under Assets/
var animPaths = new System.Collections.Generic.HashSet<string>();
var clipGuids = UnityEditor.AssetDatabase.FindAssets("t:AnimationClip", new string[] { "Assets" });
for (int i = 0; i < clipGuids.Length; i++)
{
    string cp = UnityEditor.AssetDatabase.GUIDToAssetPath(clipGuids[i]);
    var clip = UnityEditor.AssetDatabase.LoadAssetAtPath<UnityEngine.AnimationClip>(cp);
    if (clip == null) continue;
    var bds = UnityEditor.AnimationUtility.GetCurveBindings(clip);
    for (int b = 0; b < bds.Length; b++)
        if (!string.IsNullOrEmpty(bds[b].path)) animPaths.Add(bds[b].path);
    var obds = UnityEditor.AnimationUtility.GetObjectReferenceCurveBindings(clip);
    for (int b = 0; b < obds.Length; b++)
        if (!string.IsNullOrEmpty(obds[b].path)) animPaths.Add(obds[b].path);
}

// 2. Collect all referencePath strings from components under avatar
var refPaths = new System.Collections.Generic.HashSet<string>();
var allAvatarComps = avatar.GetComponentsInChildren<UnityEngine.Component>(true);
for (int i = 0; i < allAvatarComps.Length; i++)
{
    var c = allAvatarComps[i];
    if (c == null || c is UnityEngine.Transform) continue;
    var so = new UnityEditor.SerializedObject(c);
    var it = so.GetIterator();
    bool enter = true;
    while (it.NextVisible(enter))
    {
        enter = true;
        if (it.propertyType == UnityEditor.SerializedPropertyType.String &&
            it.name == "referencePath" &&
            !string.IsNullOrEmpty(it.stringValue))
        {
            refPaths.Add(it.stringValue);
        }
    }
}

// Helper: relative path from avatar root
var getRelPath = new System.Func<UnityEngine.Transform, string>(delegate(UnityEngine.Transform tr)
{
    if (tr == avatar.transform) return "";
    string path = tr.name;
    var p = tr.parent;
    while (p != null && p != avatar.transform)
    {
        path = p.name + "/" + path;
        p = p.parent;
    }
    return path;
});

// Helper: compute frozen flags for a node
var getFrozenFlags = new System.Func<UnityEngine.Transform, string, string>(delegate(UnityEngine.Transform tr, string relPath)
{
    var flags = new System.Collections.Generic.List<string>();

    // [FROZEN:COMPONENT]
    var comps = tr.GetComponents<UnityEngine.Component>();
    for (int i = 0; i < comps.Length; i++)
    {
        if (comps[i] == null) continue;
        string tn = comps[i].GetType().Name;
        if (tn == "Transform" ||
            tn == "ModularAvatarMenuItem" ||
            tn == "ModularAvatarMenuInstaller" ||
            tn == "ModularAvatarMenuInstallTarget" ||
            tn == "ModularAvatarMenuGroup" ||
            tn == "MenuFolder" ||
            tn == "ModularAvatarMaterialSwap" ||
            tn == "ModularAvatarObjectToggle")
            continue;
        flags.Add("[FROZEN:COMPONENT]");
        break;
    }

    // [FROZEN:RENDERER]
    if (tr.GetComponentsInChildren<UnityEngine.Renderer>(true).Length > 0)
        flags.Add("[FROZEN:RENDERER]");

    // [FROZEN:ANIMPATH]
    string prefix = relPath + "/";
    foreach (string ap in animPaths)
    {
        if (ap == relPath || ap.StartsWith(prefix, System.StringComparison.Ordinal))
        {
            flags.Add("[FROZEN:ANIMPATH]");
            break;
        }
    }

    // [FROZEN:REFPATH]
    foreach (string rp in refPaths)
    {
        if (rp == relPath || rp.StartsWith(prefix, System.StringComparison.Ordinal))
        {
            flags.Add("[FROZEN:REFPATH]");
            break;
        }
    }

    return string.Join(" ", flags.ToArray());
});

// 3. Walk avatar hierarchy in pre-order to list every node with MA/Menu components
sb.AppendLine("=== A. AVATAR MENU COMPONENTS (" + avatar.name + ") ===");
var externalMenus = new System.Collections.Generic.List<string>();
var externalMenuSet = new System.Collections.Generic.HashSet<string>();

var trStack = new System.Collections.Generic.Stack<UnityEngine.Transform>();
trStack.Push(avatar.transform);
while (trStack.Count > 0)
{
    var tr = trStack.Pop();
    for (int c = tr.childCount - 1; c >= 0; c--) trStack.Push(tr.GetChild(c));
    if (tr == avatar.transform) continue;

    var comps = tr.GetComponents<UnityEngine.Component>();
    bool hasMenuComp = false;
    var compNames = new System.Collections.Generic.List<string>();
    UnityEngine.Component miComp = null;
    UnityEngine.Component instComp = null;
    UnityEngine.Component tgtComp = null;
    UnityEngine.Component mfComp = null;

    for (int i = 0; i < comps.Length; i++)
    {
        if (comps[i] == null) continue;
        string tn = comps[i].GetType().Name;
        if (tn == "Transform") continue;
        compNames.Add(tn);
        if (tn == "ModularAvatarMenuItem") { hasMenuComp = true; miComp = comps[i]; }
        else if (tn == "ModularAvatarMenuInstaller") { hasMenuComp = true; instComp = comps[i]; }
        else if (tn == "ModularAvatarMenuInstallTarget") { hasMenuComp = true; tgtComp = comps[i]; }
        else if (tn == "ModularAvatarMenuGroup") { hasMenuComp = true; }
        else if (tn == "MenuFolder") { hasMenuComp = true; mfComp = comps[i]; }
    }
    if (!hasMenuComp) continue;

    string relPath = getRelPath(tr);
    string frozen = getFrozenFlags(tr, relPath);
    string line = "  " + relPath + " | comps=[" + string.Join(",", compNames.ToArray()) + "] active=" + tr.gameObject.activeInHierarchy;

    if (miComp != null)
    {
        var so = new UnityEditor.SerializedObject(miComp);
        var lp = so.FindProperty("label");
        var cn = so.FindProperty("Control.name");
        var ct = so.FindProperty("Control.type");
        var ms = so.FindProperty("MenuSource");
        var ic = so.FindProperty("Control.icon");
        var sm = so.FindProperty("Control.subMenu");
        string lbl = lp != null ? lp.stringValue : "";
        string ctrlN = cn != null ? cn.stringValue : "";
        int tp = ct != null ? ct.intValue : -1;
        int msrc = ms != null ? ms.intValue : -1;
        string icPath = (ic != null && ic.objectReferenceValue != null) ? UnityEditor.AssetDatabase.GetAssetPath(ic.objectReferenceValue) : "NULL";
        string smPath = (sm != null && sm.objectReferenceValue != null) ? UnityEditor.AssetDatabase.GetAssetPath(sm.objectReferenceValue) : "NULL";
        if (smPath != "NULL" && externalMenuSet.Add(smPath)) externalMenus.Add(smPath);
        line += " | label='" + lbl.Replace("\n", "\\n") + "' ctrlName='" + ctrlN.Replace("\n", "\\n") + "' type=" + tp + " src=" + msrc + " icon=" + icPath + " subMenu=" + smPath;
    }
    if (instComp != null)
    {
        var so = new UnityEditor.SerializedObject(instComp);
        var ma = so.FindProperty("menuToAppend");
        var mt = so.FindProperty("installTargetMenu");
        string aPath = (ma != null && ma.objectReferenceValue != null) ? UnityEditor.AssetDatabase.GetAssetPath(ma.objectReferenceValue) : "NULL";
        string tPath = (mt != null && mt.objectReferenceValue != null) ? UnityEditor.AssetDatabase.GetAssetPath(mt.objectReferenceValue) : "ROOT";
        if (aPath != "NULL" && externalMenuSet.Add(aPath)) externalMenus.Add(aPath);
        line += " | Installer(append=" + aPath + " -> target=" + tPath + ")";
    }
    if (tgtComp != null)
    {
        var so = new UnityEditor.SerializedObject(tgtComp);
        var instRef = so.FindProperty("installer");
        var instObj = instRef != null ? instRef.objectReferenceValue as UnityEngine.Component : null;
        line += " | InstallTarget(-> " + (instObj != null ? getRelPath(instObj.transform) : "NULL") + ")";
    }
    if (mfComp != null)
    {
        var so = new UnityEditor.SerializedObject(mfComp);
        var mn = so.FindProperty("menuName");
        line += " | MenuFolder('" + (mn != null ? mn.stringValue : "") + "')";
    }
    if (!string.IsNullOrEmpty(frozen)) line += " | " + frozen;
    sb.AppendLine(line);
}

// 4. Dump referenced external VRCExpressionsMenu assets recursively
sb.AppendLine("\n=== B. EXTERNAL VRCExpressionsMenu ASSETS (RECURSIVE) ===");
var menuQueue = new System.Collections.Generic.Queue<string>();
var visitedAssets = new System.Collections.Generic.HashSet<string>();
for (int i = 0; i < externalMenus.Count; i++) menuQueue.Enqueue(externalMenus[i]);

while (menuQueue.Count > 0)
{
    string mPath = menuQueue.Dequeue();
    if (string.IsNullOrEmpty(mPath) || !visitedAssets.Add(mPath)) continue;
    var asset = UnityEditor.AssetDatabase.LoadAssetAtPath<UnityEngine.Object>(mPath);
    if (asset == null) { sb.AppendLine("  MISSING ASSET: " + mPath); continue; }
    var so = new UnityEditor.SerializedObject(asset);
    var ctrls = so.FindProperty("controls");
    int cnt = (ctrls != null && ctrls.isArray) ? ctrls.arraySize : 0;
    sb.AppendLine("  ASSET: " + mPath + " (" + cnt + " controls)");
    for (int c = 0; c < cnt; c++)
    {
        var el = ctrls.GetArrayElementAtIndex(c);
        string nm = el.FindPropertyRelative("name").stringValue;
        int tp = el.FindPropertyRelative("type").intValue;
        string pn = el.FindPropertyRelative("parameter.name").stringValue;
        var ic = el.FindPropertyRelative("icon").objectReferenceValue;
        var sm = el.FindPropertyRelative("subMenu").objectReferenceValue;
        string icPath = ic != null ? UnityEditor.AssetDatabase.GetAssetPath(ic) : "NULL";
        string smPath = sm != null ? UnityEditor.AssetDatabase.GetAssetPath(sm) : "NULL";
        sb.AppendLine("    [" + c + "] name='" + nm.Replace("\n", "\\n") + "' type=" + tp + " param='" + pn + "' icon=" + icPath + (smPath != "NULL" ? " sub=" + smPath : ""));
        if (tp == 103 && smPath != "NULL" && !visitedAssets.Contains(smPath))
            menuQueue.Enqueue(smPath);
    }
}

return sb.ToString();
