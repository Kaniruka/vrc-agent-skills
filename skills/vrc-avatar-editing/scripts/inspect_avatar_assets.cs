// Reusable CodeDom C# 6 snippet for MCP-for-Unity execute_code
// Purpose: Inspect the active VRChat avatar's descriptor, shared menu/material conflicts across the scene,
//          all MA/plugin menu components, and zombie ModularAvatarObjectToggle targets.

var sb = new System.Text.StringBuilder();
var scene = UnityEngine.SceneManagement.SceneManager.GetActiveScene();
var roots = scene.GetRootGameObjects();

UnityEngine.GameObject avatar = null;
var allAvatars = new System.Collections.Generic.List<UnityEngine.GameObject>();
for (int i = 0; i < roots.Length; i++)
{
    if (roots[i].GetComponent("VRCAvatarDescriptor") != null)
    {
        allAvatars.Add(roots[i]);
        if (roots[i].activeSelf && avatar == null) avatar = roots[i];
    }
}
if (avatar == null) return "ERROR: No active GameObject with VRCAvatarDescriptor found in scene " + scene.path;

sb.AppendLine("=== ACTIVE AVATAR: " + avatar.name + " (scene=" + scene.path + ") ===");
var desc = avatar.GetComponent("VRCAvatarDescriptor");
var menuObj = desc.GetType().GetField("expressionsMenu").GetValue(desc) as UnityEngine.Object;
var paramObj = desc.GetType().GetField("expressionParameters").GetValue(desc) as UnityEngine.Object;
string activeMenuPath = menuObj != null ? UnityEditor.AssetDatabase.GetAssetPath(menuObj) : "<NULL>";
sb.AppendLine("  expressionsMenu      : " + activeMenuPath);
sb.AppendLine("  expressionParameters : " + (paramObj != null ? UnityEditor.AssetDatabase.GetAssetPath(paramObj) : "<NULL>"));

// 1. Check shared expressionsMenu conflicts across all avatars in scene
sb.AppendLine("\n=== SHARED expressionsMenu CHECK ===");
int sharedMenuUsers = 0;
for (int i = 0; i < allAvatars.Count; i++)
{
    var d = allAvatars[i].GetComponent("VRCAvatarDescriptor");
    var m = d.GetType().GetField("expressionsMenu").GetValue(d) as UnityEngine.Object;
    string mp = m != null ? UnityEditor.AssetDatabase.GetAssetPath(m) : "<NULL>";
    if (mp == activeMenuPath && allAvatars[i] != avatar)
    {
        sb.AppendLine("  [SHARED!] Also used by: " + allAvatars[i].name + " (active=" + allAvatars[i].activeSelf + ")");
        sharedMenuUsers++;
    }
}
if (sharedMenuUsers == 0) sb.AppendLine("  OK: expressionsMenu is exclusive to this avatar.");

// 2. Check all ModularAvatar / Plugin menu components & zombie ObjectToggle targets
sb.AppendLine("\n=== MA / PLUGIN MENU COMPONENTS & TOGGLE VALIDITY ===");
var comps = avatar.GetComponentsInChildren<UnityEngine.Component>(true);
for (int i = 0; i < comps.Length; i++)
{
    var c = comps[i];
    if (c == null) continue;
    string tn = c.GetType().Name;
    if (tn != "ModularAvatarMenuInstaller" && tn != "ModularAvatarMenuInstallTarget" &&
        tn != "ModularAvatarObjectToggle" && tn != "LightLimitChangerComponent" && tn != "DynamicGestureManager")
        continue;

    var parts = new System.Collections.Generic.List<string>();
    var cur = c.transform;
    while (cur != null && cur != avatar.transform) { parts.Add(cur.name); cur = cur.parent; }
    parts.Reverse();
    string rel = string.Join("/", parts.ToArray());

    if (tn == "ModularAvatarObjectToggle")
    {
        var so = new UnityEditor.SerializedObject(c);
        var arr = so.FindProperty("m_objects");
        int broken = 0;
        if (arr != null && arr.isArray)
        {
            for (int j = 0; j < arr.arraySize; j++)
            {
                var el = arr.GetArrayElementAtIndex(j);
                string rp = el.FindPropertyRelative("Object.referencePath").stringValue;
                var tgt = el.FindPropertyRelative("Object.targetObject").objectReferenceValue as UnityEngine.GameObject;
                bool inAvatar = !string.IsNullOrEmpty(rp) && avatar.transform.Find(rp) != null;
                bool tgtInside = tgt == null || tgt.transform.IsChildOf(avatar.transform);
                if (!inAvatar || !tgtInside) broken++;
            }
        }
        if (broken > 0)
            sb.AppendLine("  [ZOMBIE TOGGLE] " + rel + " (active=" + c.gameObject.activeInHierarchy + ", brokenTargets=" + broken + "/" + (arr != null ? arr.arraySize : 0) + ")");
    }
    else if (tn == "ModularAvatarMenuInstallTarget")
    {
        var so = new UnityEditor.SerializedObject(c);
        var inst = so.FindProperty("installer").objectReferenceValue as UnityEngine.Component;
        bool outside = inst != null && !inst.transform.IsChildOf(avatar.transform);
        sb.AppendLine("  [InstallTarget] " + rel + " (active=" + c.gameObject.activeInHierarchy + ") -> " +
            (inst == null ? "<NULL>" : inst.gameObject.name + (outside ? " [OUTSIDE AVATAR!]" : "")));
    }
    else
    {
        sb.AppendLine("  [" + tn + "] " + rel + " (active=" + c.gameObject.activeInHierarchy + ")");
    }
}

return sb.ToString();
