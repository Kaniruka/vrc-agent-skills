// Reusable CodeDom C# 6 snippet for MCP-for-Unity execute_code
// Purpose: Configure icon TextureImporters, copy/localize external VRCExpressionsMenu assets, and batch-apply normalized English GameObject names, Chinese labels, icons, and submenus (with dryRun support).

// === 参数区 ===
bool dryRun = true;
// 留空默认使用当前激活角色；需操作未激活角色时填其根节点名称
string targetAvatarName = "";
// 按工程实际路径调整（例如 Mao/Shinano: Assets/0.Rukani/0.Global/ExMenu；Eku: Assets/0.RuKani/PC/1.Global/ExMenu）
string globalRoot = "Assets/0.Rukani/0.Global/ExMenu";

// 节点表：{ 当前相对路径, 英文名(空=保持原名), 中文显示名(空=不改), Icons下相对路径(空=不改), 子菜单资产路径(空=不改) }
string[][] nodes = new string[][] {
    new string[] { "Avatar Menu/Preset/Hair/Original Hair/SideHair_L", "SideHair_L", "左侧鬓发", "Original Hair/SideHairL_icon.png", "" },
    new string[] { "Avatar Menu/Preset/Hair/Hair Color/B1_ChampagneCoral", "B1_ChampagneCoral", "淡香槟珊瑚红", "Hair Color/Icon_B1_CoralMetal.png", "" },
    new string[] { "Avatar Menu/Preset/Clothes/Original Clothes/Outer", "Outer", "外套", "Original Clothes/Outer_icon.png", "" },
    new string[] { "Avatar Menu/Preset/Accessory/Necklace", "Necklace", "项链", "Accessory/Necklace_icon.png", "" },
    new string[] { "Avatar Menu/Expression/Gimmick/Food", "Food", "零食道具", "UI/UI_Food.png", "Assets/0.Rukani/0.Global/ExMenu/Sub Menu/Gimmick_Food.asset" },
    new string[] { "Avatar Menu/Expression/Gimmick/Knife_Penlight/Knife", "Knife", "战术小刀", "Gimmick/KnifeType1_icon.png", "Assets/0.Rukani/0.Global/ExMenu/Sub Menu/Gimmick_Knife.asset" },
    new string[] { "Ochibichans/Hyozyo Menu/Wink", "Wink", "眨眼", "", "" },
    new string[] { "Addons/NadeSystem", "", "摸头系统", "", "" }
};

// 菜单资产表：{ 源asset, Sub Menu下副本文件名, control索引, 中文名(空=不改), 图标Icons相对路径(空=不改), 子菜单副本文件名(空=不改) }
string[][] menus = new string[][] {
    new string[] { "Assets/0.Rukani/0.Mao/Expression/Expressions_Menu/Menu/knife.asset", "Gimmick_Knife.asset", "7", "小刀设置", "UI/UI_KnifeOption.png", "Gimmick_KnifeOption.asset" },
    new string[] { "Assets/0.Rukani/0.Mao/Expression/Expressions_Menu/Menu_Sub/food.asset", "Gimmick_Food.asset", "0", "泡泡糖", "Gimmick/Bubblegum_icon.png", "" }
};
// ==============

var sb = new System.Text.StringBuilder();
sb.AppendLine("=== apply_menu_l10n (dryRun=" + dryRun + ") ===");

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

string iconsRoot = globalRoot + "/Icons";
string subMenuDir = globalRoot + "/Sub Menu";

// 1. Folders & TextureImporter configuration
if (!dryRun)
{
    UnityEditor.AssetDatabase.Refresh(UnityEditor.ImportAssetOptions.ForceSynchronousImport);
    var parts = globalRoot.Split('/');
    string cur = parts[0];
    for (int i = 1; i < parts.Length; i++)
    {
        if (!UnityEditor.AssetDatabase.IsValidFolder(cur + "/" + parts[i]))
            UnityEditor.AssetDatabase.CreateFolder(cur, parts[i]);
        cur = cur + "/" + parts[i];
    }
    if (!UnityEditor.AssetDatabase.IsValidFolder(iconsRoot))
        UnityEditor.AssetDatabase.CreateFolder(globalRoot, "Icons");
    if (!UnityEditor.AssetDatabase.IsValidFolder(subMenuDir))
        UnityEditor.AssetDatabase.CreateFolder(globalRoot, "Sub Menu");

    var iconGuids = UnityEditor.AssetDatabase.FindAssets("t:Texture2D", new string[] { iconsRoot });
    int reimported = 0;
    for (int i = 0; i < iconGuids.Length; i++)
    {
        string ip = UnityEditor.AssetDatabase.GUIDToAssetPath(iconGuids[i]);
        var ti = UnityEditor.AssetImporter.GetAtPath(ip) as UnityEditor.TextureImporter;
        if (ti == null) continue;
        bool ch = false;
        if (ti.textureType != UnityEditor.TextureImporterType.Default) { ti.textureType = UnityEditor.TextureImporterType.Default; ch = true; }
        if (!ti.sRGBTexture) { ti.sRGBTexture = true; ch = true; }
        if (!ti.alphaIsTransparency) { ti.alphaIsTransparency = true; ch = true; }
        if (ti.mipmapEnabled) { ti.mipmapEnabled = false; ch = true; }
        if (ti.streamingMipmaps) { ti.streamingMipmaps = false; ch = true; }
        if (ti.maxTextureSize != 256) { ti.maxTextureSize = 256; ch = true; }
        if (ti.wrapMode != UnityEngine.TextureWrapMode.Clamp) { ti.wrapMode = UnityEngine.TextureWrapMode.Clamp; ch = true; }
        if (ti.textureCompression != UnityEditor.TextureImporterCompression.CompressedHQ) { ti.textureCompression = UnityEditor.TextureImporterCompression.CompressedHQ; ch = true; }
        if (ch) { ti.SaveAndReimport(); reimported++; }
    }
    sb.AppendLine("Icons checked=" + iconGuids.Length + " reimported=" + reimported);
}

// 2. Process external VRCExpressionsMenu copies & controls
int missingCount = 0;
var menuCache = new System.Collections.Generic.Dictionary<string, UnityEngine.Object>();

for (int i = 0; i < menus.Length; i++)
{
    var row = menus[i];
    string srcPath = row[0];
    string dstName = row[1];
    int idx = int.Parse(row[2]);
    string cnName = row[3];
    string iconRel = row[4];
    string subCopyName = row[5];
    string dstPath = subMenuDir + "/" + dstName;

    UnityEngine.Object menuObj = null;
    if (!menuCache.TryGetValue(dstPath, out menuObj))
    {
        menuObj = UnityEditor.AssetDatabase.LoadAssetAtPath<UnityEngine.Object>(dstPath);
        if (menuObj == null)
        {
            var srcObj = UnityEditor.AssetDatabase.LoadAssetAtPath<UnityEngine.Object>(srcPath);
            if (srcObj == null)
            {
                sb.AppendLine("MISSING menu src: " + srcPath);
                missingCount++;
                continue;
            }
            if (!dryRun)
            {
                if (!UnityEditor.AssetDatabase.CopyAsset(srcPath, dstPath))
                {
                    sb.AppendLine("ERROR CopyAsset: " + srcPath + " -> " + dstPath);
                    missingCount++;
                    continue;
                }
                menuObj = UnityEditor.AssetDatabase.LoadAssetAtPath<UnityEngine.Object>(dstPath);
            }
            else
            {
                menuObj = srcObj;
                sb.AppendLine("[DRY] would copy menu: " + srcPath + " -> " + dstPath);
            }
        }
        menuCache[dstPath] = menuObj;
    }

    UnityEngine.Texture2D iconTex = null;
    if (!string.IsNullOrEmpty(iconRel))
    {
        string iconPath = iconsRoot + "/" + iconRel;
        iconTex = UnityEditor.AssetDatabase.LoadAssetAtPath<UnityEngine.Texture2D>(iconPath);
        if (iconTex == null) { sb.AppendLine("MISSING menu icon: " + iconPath); missingCount++; }
    }

    UnityEngine.Object subObj = null;
    if (!string.IsNullOrEmpty(subCopyName))
    {
        string subFullPath = subCopyName.IndexOf('/') >= 0 ? subCopyName : (subMenuDir + "/" + subCopyName);
        subObj = UnityEditor.AssetDatabase.LoadAssetAtPath<UnityEngine.Object>(subFullPath);
        if (subObj == null && dryRun)
        {
            bool willCreate = false;
            for (int m = 0; m < menus.Length; m++) if (menus[m][1] == subCopyName) { willCreate = true; break; }
            if (!willCreate) { sb.AppendLine("MISSING menu subMenu target: " + subFullPath); missingCount++; }
        }
        else if (subObj == null)
        {
            sb.AppendLine("MISSING menu subMenu target: " + subFullPath);
            missingCount++;
        }
    }

    if (menuObj != null)
    {
        var so = new UnityEditor.SerializedObject(menuObj);
        var ctrls = so.FindProperty("controls");
        if (ctrls == null || idx < 0 || idx >= ctrls.arraySize)
        {
            sb.AppendLine("MISSING menu control idx " + idx + " on " + dstPath);
            missingCount++;
        }
        else if (!dryRun)
        {
            var el = ctrls.GetArrayElementAtIndex(idx);
            if (!string.IsNullOrEmpty(cnName)) el.FindPropertyRelative("name").stringValue = cnName;
            if (iconTex != null) el.FindPropertyRelative("icon").objectReferenceValue = iconTex;
            if (subObj != null) el.FindPropertyRelative("subMenu").objectReferenceValue = subObj;
            so.ApplyModifiedPropertiesWithoutUndo();
            UnityEditor.EditorUtility.SetDirty(menuObj);
        }
    }
}

// 3. Resolve ALL scene node paths BEFORE renaming any parent
var resolvedTrs = new UnityEngine.Transform[nodes.Length];
var resolvedIcons = new UnityEngine.Texture2D[nodes.Length];
var resolvedSubs = new UnityEngine.Object[nodes.Length];

for (int i = 0; i < nodes.Length; i++)
{
    var row = nodes[i];
    string nodePath = row[0];
    string iconRel = row[3];
    string subPath = row[4];

    var tr = string.IsNullOrEmpty(nodePath) ? avatar.transform : avatar.transform.Find(nodePath);
    if (tr == null)
    {
        sb.AppendLine("MISSING node: " + nodePath);
        missingCount++;
    }
    resolvedTrs[i] = tr;

    if (!string.IsNullOrEmpty(iconRel))
    {
        string iconFull = iconsRoot + "/" + iconRel;
        var tex = UnityEditor.AssetDatabase.LoadAssetAtPath<UnityEngine.Texture2D>(iconFull);
        if (tex == null) { sb.AppendLine("MISSING node icon: " + iconFull); missingCount++; }
        resolvedIcons[i] = tex;
    }

    if (!string.IsNullOrEmpty(subPath))
    {
        string subFull = subPath.IndexOf('/') >= 0 ? subPath : (subMenuDir + "/" + subPath);
        var sm = UnityEditor.AssetDatabase.LoadAssetAtPath<UnityEngine.Object>(subFull);
        if (sm == null) { sb.AppendLine("MISSING node subMenu: " + subFull); missingCount++; }
        resolvedSubs[i] = sm;
    }
}

// 4. Apply scene node updates (only when dryRun == false)
int updatedNodes = 0;
if (!dryRun)
{
    for (int i = 0; i < nodes.Length; i++)
    {
        var tr = resolvedTrs[i];
        if (tr == null) continue;
        var row = nodes[i];
        string engName = row[1];
        string cnLabel = row[2];
        var iconTex = resolvedIcons[i];
        var subObj = resolvedSubs[i];

        if (!string.IsNullOrEmpty(engName) && tr.name != engName) tr.name = engName;

        var mi = tr.GetComponent("ModularAvatarMenuItem");
        if (mi != null)
        {
            var so = new UnityEditor.SerializedObject(mi);
            if (!string.IsNullOrEmpty(cnLabel))
            {
                var lp = so.FindProperty("label"); if (lp != null) lp.stringValue = cnLabel;
                var cn = so.FindProperty("Control.name"); if (cn != null) cn.stringValue = cnLabel;
            }
            if (iconTex != null)
            {
                var ic = so.FindProperty("Control.icon"); if (ic != null) ic.objectReferenceValue = iconTex;
            }
            if (subObj != null)
            {
                var sm = so.FindProperty("Control.subMenu"); if (sm != null) sm.objectReferenceValue = subObj;
            }
            so.ApplyModifiedPropertiesWithoutUndo();
            UnityEditor.EditorUtility.SetDirty(mi);
        }

        var mf = tr.GetComponent("MenuFolder");
        if (mf != null)
        {
            var so = new UnityEditor.SerializedObject(mf);
            if (!string.IsNullOrEmpty(cnLabel))
            {
                var mn = so.FindProperty("menuName"); if (mn != null) mn.stringValue = cnLabel;
            }
            if (iconTex != null)
            {
                var ic = so.FindProperty("icon"); if (ic != null) ic.objectReferenceValue = iconTex;
            }
            so.ApplyModifiedPropertiesWithoutUndo();
            UnityEditor.EditorUtility.SetDirty(mf);
        }
        updatedNodes++;
    }
    UnityEditor.AssetDatabase.SaveAssets();
}

sb.AppendLine("Resolved nodes=" + nodes.Length + ", menus=" + menus.Length + ", updatedNodes=" + updatedNodes + ", MISSING=" + missingCount);
return sb.ToString();
