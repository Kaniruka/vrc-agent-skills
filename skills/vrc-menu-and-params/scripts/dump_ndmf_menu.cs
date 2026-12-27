// Reusable CodeDom C# 6 snippet for MCP-for-Unity execute_code
// Purpose: Run an in-memory NDMF build on a temporary clone of the active avatar (zero disk writes)
//          and dump the exact final VRChat Expression Menu tree, icon status, overflow warnings, and parameter bits.

var sb = new System.Text.StringBuilder();
var scene = UnityEngine.SceneManagement.SceneManager.GetActiveScene();
UnityEngine.GameObject avatar = null;
var roots = scene.GetRootGameObjects();
for (int i = 0; i < roots.Length; i++)
{
    if (roots[i].activeSelf && roots[i].GetComponent("VRCAvatarDescriptor") != null)
    {
        avatar = roots[i];
        break;
    }
}
if (avatar == null) return "ERROR: No active avatar with VRCAvatarDescriptor found!";

UnityEngine.GameObject clone = null;
try
{
    clone = UnityEngine.Object.Instantiate(avatar);
    clone.name = "__TEMP_NDMF_MENU_VERIFY__";
    clone.SetActive(true);

    System.Type scopeType = null;
    System.Type procType = null;
    var asms = System.AppDomain.CurrentDomain.GetAssemblies();
    for (int i = 0; i < asms.Length; i++)
    {
        if (scopeType == null) scopeType = asms[i].GetType("nadena.dev.ndmf.OverrideTemporaryDirectoryScope");
        if (procType == null) procType = asms[i].GetType("nadena.dev.ndmf.AvatarProcessor");
    }
    if (scopeType == null || procType == null) return "ERROR: NDMF types not found in loaded assemblies!";

    var scope = (System.IDisposable)System.Activator.CreateInstance(scopeType, new object[] { null });
    try
    {
        var procMethod = procType.GetMethod("ProcessAvatar", new System.Type[] { typeof(UnityEngine.GameObject) });
        procMethod.Invoke(null, new object[] { clone });
    }
    finally
    {
        scope.Dispose();
    }

    var desc = clone.GetComponent("VRCAvatarDescriptor");
    var rootMenu = desc.GetType().GetField("expressionsMenu").GetValue(desc) as UnityEngine.Object;
    var exprParams = desc.GetType().GetField("expressionParameters").GetValue(desc) as UnityEngine.Object;

    sb.AppendLine("=== BUILT VRCExpressionsMenu TREE (" + avatar.name + ") ===");
    if (rootMenu == null)
    {
        sb.AppendLine("  (NULL)");
    }
    else
    {
        var stackMenu = new System.Collections.Generic.Stack<UnityEngine.Object>();
        var stackDepth = new System.Collections.Generic.Stack<int>();
        var stackTitle = new System.Collections.Generic.Stack<string>();
        var visited = new System.Collections.Generic.HashSet<int>();

        stackMenu.Push(rootMenu);
        stackDepth.Push(0);
        stackTitle.Push("ROOT");

        while (stackMenu.Count > 0)
        {
            var cur = stackMenu.Pop();
            int depth = stackDepth.Pop();
            string title = stackTitle.Pop();
            if (cur == null) continue;
            int id = cur.GetInstanceID();
            string indent = new string(' ', depth * 2);
            if (visited.Contains(id)) { sb.AppendLine(indent + "[MENU] " + title + " (visited)"); continue; }
            visited.Add(id);

            var so = new UnityEditor.SerializedObject(cur);
            var ctrls = so.FindProperty("controls");
            int cnt = ctrls != null ? ctrls.arraySize : 0;
            sb.AppendLine(indent + "[MENU] " + title + " (" + cnt + " items" + (cnt > 8 ? " !!OVERFLOW!!" : "") + ")");

            var nextMenus = new System.Collections.Generic.List<UnityEngine.Object>();
            var nextTitles = new System.Collections.Generic.List<string>();
            for (int c = 0; c < cnt; c++)
            {
                var el = ctrls.GetArrayElementAtIndex(c);
                string nm = el.FindPropertyRelative("name").stringValue;
                int tp = el.FindPropertyRelative("type").intValue;
                string tpName = tp == 101 ? "Button" : (tp == 102 ? "Toggle" : (tp == 103 ? "SubMenu" : (tp == 203 ? "Radial" : tp.ToString())));
                string pName = el.FindPropertyRelative("parameter.name").stringValue;
                var ic = el.FindPropertyRelative("icon").objectReferenceValue;
                var sm = el.FindPropertyRelative("subMenu").objectReferenceValue;

                string line = indent + "  [" + c + "] " + nm + " <" + tpName + ">";
                if (!string.IsNullOrEmpty(pName)) line += " param=" + pName;
                line += (ic != null ? " [icon]" : " [NO_ICON]");
                sb.AppendLine(line);

                if (tp == 103 && sm != null && depth < 2)
                {
                    nextMenus.Add(sm);
                    nextTitles.Add(nm);
                }
            }
            for (int k = nextMenus.Count - 1; k >= 0; k--)
            {
                stackMenu.Push(nextMenus[k]);
                stackDepth.Push(depth + 1);
                stackTitle.Push(nextTitles[k]);
            }
        }
    }

    if (exprParams != null)
    {
        var pSo = new UnityEditor.SerializedObject(exprParams);
        var pArr = pSo.FindProperty("parameters");
        int bits = 0;
        if (pArr != null && pArr.isArray)
        {
            for (int i = 0; i < pArr.arraySize; i++)
            {
                var el = pArr.GetArrayElementAtIndex(i);
                if (!el.FindPropertyRelative("networkSynced").boolValue) continue;
                int vt = el.FindPropertyRelative("valueType").intValue;
                bits += (vt == 2) ? 1 : 8;
            }
        }
        sb.AppendLine("\n=== Expression Parameters Memory: " + bits + " / 256 bits ===");
    }
}
finally
{
    if (clone != null) UnityEngine.Object.DestroyImmediate(clone);
}

return sb.ToString();
