// Reusable CodeDom C# 6 snippet for MCP-for-Unity execute_code
// Purpose: Run an in-memory NDMF build (zero disk writes) and report the compiled VRChat ExpressionsMenu tree, overflows, missing icons, untranslated labels, and synced parameter bits.

// === 参数区 ===
int maxDepth = 8;
// 留空默认验证当前激活角色；需验证未激活角色时填其根节点名称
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

var hasCjk = new System.Func<string, bool>(delegate(string s)
{
    if (string.IsNullOrEmpty(s)) return false;
    for (int i = 0; i < s.Length; i++)
    {
        char ch = s[i];
        if ((ch >= '\u3040' && ch <= '\u30ff') || (ch >= '\u4e00' && ch <= '\u9fff')) return true;
    }
    return false;
});

var hasLatin = new System.Func<string, bool>(delegate(string s)
{
    if (string.IsNullOrEmpty(s)) return false;
    for (int i = 0; i < s.Length; i++)
    {
        char ch = s[i];
        if ((ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z')) return true;
    }
    return false;
});

UnityEngine.GameObject clone = null;
int overflowCount = 0;
int noIconCount = 0;
int untranslatedCount = 0;
int syncedBits = 0;

try
{
    clone = UnityEngine.Object.Instantiate(avatar);
    clone.name = "__TEMP_NDMF_VERIFY_MENU__";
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
        procType.GetMethod("ProcessAvatar", new System.Type[] { typeof(UnityEngine.GameObject) }).Invoke(null, new object[] { clone });
    }
    finally
    {
        scope.Dispose();
    }

    var desc = clone.GetComponent("VRCAvatarDescriptor");
    var rootMenu = desc.GetType().GetField("expressionsMenu").GetValue(desc) as UnityEngine.Object;
    var exprParams = desc.GetType().GetField("expressionParameters").GetValue(desc) as UnityEngine.Object;

    sb.AppendLine("=== COMPILED VRCExpressionsMenu (" + avatar.name + ") ===");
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
            string indent = new string(' ', depth * 2);
            if (!visited.Add(cur.GetInstanceID()))
            {
                sb.AppendLine(indent + "[MENU] " + title.Replace("\n", "\\n") + " (visited)");
                continue;
            }

            var so = new UnityEditor.SerializedObject(cur);
            var ctrls = so.FindProperty("controls");
            int cnt = (ctrls != null && ctrls.isArray) ? ctrls.arraySize : 0;
            if (cnt > 8) overflowCount++;
            sb.AppendLine(indent + "[MENU] " + title.Replace("\n", "\\n") + " (" + cnt + " items" + (cnt > 8 ? " !!OVERFLOW!!" : "") + ")");

            var nextMenus = new System.Collections.Generic.List<UnityEngine.Object>();
            var nextTitles = new System.Collections.Generic.List<string>();
            for (int c = 0; c < cnt; c++)
            {
                var el = ctrls.GetArrayElementAtIndex(c);
                string nm = el.FindPropertyRelative("name").stringValue;
                int tp = el.FindPropertyRelative("type").intValue;
                string tpName = tp == 101 ? "Btn" : (tp == 102 ? "Tgl" : (tp == 103 ? "Sub" : (tp == 203 ? "Rad" : tp.ToString())));
                var ic = el.FindPropertyRelative("icon").objectReferenceValue as UnityEngine.Texture2D;
                var sm = el.FindPropertyRelative("subMenu").objectReferenceValue;

                bool missIcon = (ic == null);
                bool untr = (!hasCjk(nm) && hasLatin(nm));
                if (missIcon) noIconCount++;
                if (untr) untranslatedCount++;

                string iconTag = missIcon ? "[NO_ICON]" : ("[ICON " + ic.width + "x" + ic.height + "]");
                string trTag = untr ? " [UNTRANSLATED]" : "";
                sb.AppendLine(indent + "  [" + c + "] " + nm.Replace("\n", "\\n") + " <" + tpName + "> " + iconTag + trTag);

                if (tp == 103 && sm != null && depth < maxDepth)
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
        if (pArr != null && pArr.isArray)
        {
            for (int i = 0; i < pArr.arraySize; i++)
            {
                var el = pArr.GetArrayElementAtIndex(i);
                if (!el.FindPropertyRelative("networkSynced").boolValue) continue;
                int vt = el.FindPropertyRelative("valueType").intValue;
                syncedBits += (vt == 2) ? 1 : 8;
            }
        }
    }
}
finally
{
    if (clone != null) UnityEngine.Object.DestroyImmediate(clone);
}

sb.AppendLine("\n=== SUMMARY ===");
sb.AppendLine("Overflow=" + overflowCount + " | NoIcon=" + noIconCount + " | Untranslated=" + untranslatedCount + " | SyncedBits=" + syncedBits);
return sb.ToString();
