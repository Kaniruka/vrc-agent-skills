// Reusable CodeDom C# 6 snippet for MCP-for-Unity execute_code
// Purpose: Scan active VRChat avatar's face SkinnedMeshRenderer BlendShapes and partition them into:
//          1) DESCRIPTOR_LOCKED (VRCAvatarDescriptor EyeLook eyelidsBlendshapes, LipSync Visemes/MouthOpen, FaceTracking)
//          2) ANIMATED_LOCKED (active Playable Layers, AnimatorOverrideController resolved overrides, MA MergeAnimator with Relative pathMode)
//          3) FACEEMO_EXCLUDED (AV3Setting.ExcludedBlendShapes)
//          4) SEPARATOR_SKIP (===EYE===, ────, etc.)
//          5) SPECIAL_TOGGLE (*_x, *_x_L/_R, *_off, Unicode ×)
//          6) SCULPT_SAFE grouped with fixed branch priority (Eyebrow/Highlight/Eyelid before Contour/Eyelash)

var sb = new System.Text.StringBuilder();
var scene = UnityEngine.SceneManagement.SceneManager.GetActiveScene();

// === 参数区 ===
string targetAvatarName = ""; // 留空则自动取首个激活的 VRCAvatarDescriptor
string faceMeshHint = "Body"; // 优先匹配名称，找不到则按 BlendShape 数量最多的网格兜底
// === 参数区结束 ===

UnityEngine.GameObject avatar = null;
var roots = scene.GetRootGameObjects();
for (int i = 0; i < roots.Length; i++)
{
    var descCheck = roots[i].GetComponent("VRCAvatarDescriptor");
    if (descCheck == null) continue;
    if (!string.IsNullOrEmpty(targetAvatarName))
    {
        if (roots[i].name == targetAvatarName) { avatar = roots[i]; break; }
    }
    else if (roots[i].activeSelf)
    {
        avatar = roots[i];
        break;
    }
}
if (avatar == null) return "ERROR: Target avatar with VRCAvatarDescriptor not found.";

sb.AppendLine("PROJECT_DATA_PATH=" + UnityEngine.Application.dataPath);
sb.AppendLine("AVATAR=" + avatar.name);

// 1. Locate face SkinnedMeshRenderer
var smrs = avatar.GetComponentsInChildren<UnityEngine.SkinnedMeshRenderer>(true);
UnityEngine.SkinnedMeshRenderer faceSmr = null;
int bestCount = -1;
for (int i = 0; i < smrs.Length; i++)
{
    var s = smrs[i];
    if (s.sharedMesh == null) continue;
    int bc = s.sharedMesh.blendShapeCount;
    if (bc == 0) continue;
    if (!string.IsNullOrEmpty(faceMeshHint) && s.name == faceMeshHint && bc >= 20)
    {
        faceSmr = s;
        break;
    }
    if (bc > bestCount)
    {
        bestCount = bc;
        faceSmr = s;
    }
}
if (faceSmr == null || faceSmr.sharedMesh == null) return "ERROR: No face SkinnedMeshRenderer with BlendShapes found.";

var faceMesh = faceSmr.sharedMesh;
string faceRelPath = "";
{
    var parts = new System.Collections.Generic.List<string>();
    var cur = faceSmr.transform;
    while (cur != null && cur != avatar.transform)
    {
        parts.Add(cur.name);
        cur = cur.parent;
    }
    parts.Reverse();
    faceRelPath = string.Join("/", parts.ToArray());
}
sb.AppendLine("FACE_SMR=" + faceRelPath + " (mesh=" + faceMesh.name + ", totalBlendShapes=" + faceMesh.blendShapeCount + ")");

var descriptorLocks = new System.Collections.Generic.HashSet<string>();
var animLocks = new System.Collections.Generic.HashSet<string>();
var faceEmoExcluded = new System.Collections.Generic.HashSet<string>();

// 2. Collect VRCAvatarDescriptor native locks + Playable Layer controllers
var ctrlSources = new System.Collections.Generic.List<System.Collections.Generic.KeyValuePair<UnityEngine.RuntimeAnimatorController, string>>();
var desc = avatar.GetComponent("VRCAvatarDescriptor");
if (desc != null)
{
    var dso = new UnityEditor.SerializedObject(desc);

    // 2a. EyeLook eyelidsBlendshapes (int[3]: Blink, LookingUp, LookingDown)
    var eyeLookEn = dso.FindProperty("enableEyeLook");
    var eyeType = dso.FindProperty("customEyeLookSettings.eyelidType");
    var eyeSmrProp = dso.FindProperty("customEyeLookSettings.eyelidsSkinnedMesh");
    var eyeArr = dso.FindProperty("customEyeLookSettings.eyelidsBlendshapes");
    if (eyeLookEn != null && eyeLookEn.boolValue && eyeType != null && eyeType.enumValueIndex >= 0 && eyeType.enumValueIndex < eyeType.enumDisplayNames.Length && eyeType.enumDisplayNames[eyeType.enumValueIndex] == "Blendshapes" && eyeSmrProp != null && eyeSmrProp.objectReferenceValue == faceSmr && eyeArr != null && eyeArr.isArray)
    {
        for (int ei = 0; ei < eyeArr.arraySize; ei++)
        {
            int idx = eyeArr.GetArrayElementAtIndex(ei).intValue;
            if (idx >= 0 && idx < faceMesh.blendShapeCount) descriptorLocks.Add(faceMesh.GetBlendShapeName(idx));
        }
    }

    // 2b. LipSync VisemeBlendShapes & MouthOpenBlendShapeName
    var lipStyle = dso.FindProperty("lipSync");
    var visSmrProp = dso.FindProperty("VisemeSkinnedMesh");
    if (lipStyle != null && visSmrProp != null && visSmrProp.objectReferenceValue == faceSmr)
    {
        int styleVal = lipStyle.intValue;
        if (styleVal == 3 || styleVal == 5) // VisemeBlendShape / VisemeBlendShapeFaceTracking
        {
            var visArr = dso.FindProperty("VisemeBlendShapes");
            if (visArr != null && visArr.isArray)
            {
                for (int vi = 0; vi < visArr.arraySize; vi++)
                {
                    string vname = visArr.GetArrayElementAtIndex(vi).stringValue;
                    if (!string.IsNullOrEmpty(vname)) descriptorLocks.Add(vname);
                }
            }
        }
        else if (styleVal == 1) // JawFlapBlendShape
        {
            var mo = dso.FindProperty("MouthOpenBlendShapeName");
            if (mo != null && !string.IsNullOrEmpty(mo.stringValue)) descriptorLocks.Add(mo.stringValue);
        }
    }

    // 2c. SDK native FaceTracking blendshape sets (best-effort)
    var ftEn = dso.FindProperty("enableFaceTracking");
    if (ftEn != null && ftEn.boolValue)
    {
        var ftList = dso.FindProperty("faceTrackingBlendshapesSetList");
        if (ftList != null && ftList.isArray && ftList.arraySize > 0)
            sb.AppendLine("NOTE: Native SDK faceTrackingBlendshapesSetList has " + ftList.arraySize + " entries (inspect manually).");
    }

    // 2d. Active Playable Layers (respect customizeAnimationLayers and per-layer isDefault)
    var custProp = dso.FindProperty("customizeAnimationLayers");
    bool useCustomLayers = (custProp == null || custProp.boolValue);
    if (useCustomLayers)
    {
        string[] layerProps = new string[] { "baseAnimationLayers", "specialAnimationLayers" };
        for (int lp = 0; lp < layerProps.Length; lp++)
        {
            var arr = dso.FindProperty(layerProps[lp]);
            if (arr == null || !arr.isArray) continue;
            for (int li = 0; li < arr.arraySize; li++)
            {
                var elem = arr.GetArrayElementAtIndex(li);
                var isDef = elem.FindPropertyRelative("isDefault");
                if (isDef != null && isDef.boolValue) continue;
                var ctrlProp = elem.FindPropertyRelative("animatorController");
                if (ctrlProp != null && ctrlProp.objectReferenceValue is UnityEngine.RuntimeAnimatorController)
                {
                    ctrlSources.Add(new System.Collections.Generic.KeyValuePair<UnityEngine.RuntimeAnimatorController, string>(
                        (UnityEngine.RuntimeAnimatorController)ctrlProp.objectReferenceValue, ""));
                }
            }
        }
    }
}

// 3. Collect MA MergeAnimator (respecting Relative pathMode) & FaceEmo AV3Setting.ExcludedBlendShapes
var allComps = avatar.GetComponentsInChildren<UnityEngine.Component>(true);
for (int i = 0; i < allComps.Length; i++)
{
    var c = allComps[i];
    if (c == null) continue;
    string tn = c.GetType().Name;
    if (tn == "ModularAvatarMergeAnimator")
    {
        var mso = new UnityEditor.SerializedObject(c);
        var ap = mso.FindProperty("animator");
        if (ap == null || !(ap.objectReferenceValue is UnityEngine.RuntimeAnimatorController)) continue;

        string basePrefix = "";
        var pm = mso.FindProperty("pathMode");
        // MergeAnimatorPathMode: Relative=0, Absolute=1
        bool isRelative = (pm != null && pm.enumValueIndex == 0);
        if (isRelative)
        {
            UnityEngine.Transform relTf = c.transform;
            var rootObjProp = mso.FindProperty("relativePathRoot.targetObject");
            var rootPathProp = mso.FindProperty("relativePathRoot.referencePath");
            if (rootObjProp != null && rootObjProp.objectReferenceValue is UnityEngine.GameObject)
            {
                relTf = ((UnityEngine.GameObject)rootObjProp.objectReferenceValue).transform;
            }
            else if (rootPathProp != null && !string.IsNullOrEmpty(rootPathProp.stringValue))
            {
                if (rootPathProp.stringValue == "$$$AVATAR_ROOT$$$") relTf = avatar.transform;
                else
                {
                    var found = avatar.transform.Find(rootPathProp.stringValue);
                    if (found != null) relTf = found;
                }
            }
            if (relTf != null && relTf != avatar.transform)
            {
                var rparts = new System.Collections.Generic.List<string>();
                var walk = relTf;
                while (walk != null && walk != avatar.transform)
                {
                    rparts.Add(walk.name);
                    walk = walk.parent;
                }
                rparts.Reverse();
                basePrefix = string.Join("/", rparts.ToArray());
            }
        }
        ctrlSources.Add(new System.Collections.Generic.KeyValuePair<UnityEngine.RuntimeAnimatorController, string>(
            (UnityEngine.RuntimeAnimatorController)ap.objectReferenceValue, basePrefix));
    }
    else if (tn == "FaceEmoLauncherComponent")
    {
        var fso = new UnityEditor.SerializedObject(c);
        var av3Prop = fso.FindProperty("AV3Setting");
        if (av3Prop != null && av3Prop.objectReferenceValue != null)
        {
            var aso = new UnityEditor.SerializedObject(av3Prop.objectReferenceValue);
            var exclArr = aso.FindProperty("ExcludedBlendShapes");
            if (exclArr != null && exclArr.isArray)
            {
                for (int xi = 0; xi < exclArr.arraySize; xi++)
                {
                    var el = exclArr.GetArrayElementAtIndex(xi);
                    var pPath = el.FindPropertyRelative("_path");
                    var pName = el.FindPropertyRelative("_name");
                    if (pName != null && !string.IsNullOrEmpty(pName.stringValue))
                    {
                        if (pPath == null || string.IsNullOrEmpty(pPath.stringValue) || pPath.stringValue == faceRelPath)
                            faceEmoExcluded.Add(pName.stringValue);
                    }
                }
            }
        }
    }
}

// 4. Scan clips from controllers (respecting AnimatorOverrideController overrides cleanly)
var clipCountTotal = 0;
var seenPair = new System.Collections.Generic.HashSet<string>();
for (int si = 0; si < ctrlSources.Count; si++)
{
    var rac = ctrlSources[si].Key;
    string prefix = ctrlSources[si].Value;
    var pairKey = rac.GetInstanceID() + "|" + prefix;
    if (!seenPair.Add(pairKey)) continue;

    var clipsToScan = new System.Collections.Generic.List<UnityEngine.AnimationClip>();
    if (rac is UnityEngine.AnimatorOverrideController)
    {
        var aoc = (UnityEngine.AnimatorOverrideController)rac;
        var overrides = new System.Collections.Generic.List<System.Collections.Generic.KeyValuePair<UnityEngine.AnimationClip, UnityEngine.AnimationClip>>();
        aoc.GetOverrides(overrides);
        for (int oi = 0; oi < overrides.Count; oi++)
        {
            var activeClip = overrides[oi].Value != null ? overrides[oi].Value : overrides[oi].Key;
            if (activeClip != null) clipsToScan.Add(activeClip);
        }
    }
    else if (rac.animationClips != null)
    {
        clipsToScan.AddRange(rac.animationClips);
    }

    for (int ci = 0; ci < clipsToScan.Count; ci++)
    {
        var clip = clipsToScan[ci];
        if (clip == null) continue;
        clipCountTotal++;
        var bindings = UnityEditor.AnimationUtility.GetCurveBindings(clip);
        for (int bi = 0; bi < bindings.Length; bi++)
        {
            var b = bindings[bi];
            if (b.type != typeof(UnityEngine.SkinnedMeshRenderer)) continue;
            if (b.propertyName == null || !b.propertyName.StartsWith("blendShape.")) continue;
            string resolvedPath = string.IsNullOrEmpty(prefix) ? (b.path ?? "") : (string.IsNullOrEmpty(b.path) ? prefix : (prefix + "/" + b.path));
            if (resolvedPath != faceRelPath) continue;
            animLocks.Add(b.propertyName.Substring("blendShape.".Length));
        }
    }
}

sb.AppendLine("SCANNED_CTRL_SOURCES=" + seenPair.Count + ", SCANNED_CLIP_REFS=" + clipCountTotal);
sb.AppendLine("DESCRIPTOR_LOCKED=" + descriptorLocks.Count + ", ANIMATED_LOCKED=" + animLocks.Count + ", FACEEMO_EXCLUDED=" + faceEmoExcluded.Count);

// 5. Non-zero live baseline
sb.AppendLine("\n--- NON_ZERO_BASELINE ---");
for (int i = 0; i < faceMesh.blendShapeCount; i++)
{
    float w = faceSmr.GetBlendShapeWeight(i);
    if (UnityEngine.Mathf.Abs(w) <= 0.01f) continue;
    string nm = faceMesh.GetBlendShapeName(i);
    string tag = descriptorLocks.Contains(nm) ? " [DESC_LOCKED]" : (animLocks.Contains(nm) ? " [ANIM_LOCKED]" : " [SAFE]");
    if (faceEmoExcluded.Contains(nm)) tag += "[FE_EXCL]";
    sb.AppendLine("  " + nm + " = " + w.ToString("0.##") + tag);
}

// 6. Partition safe shapes (fixed priority order + separator skip + real Booth stems)
var groups = new System.Collections.Generic.Dictionary<string, System.Collections.Generic.List<string>>();
string[] groupOrder = new string[] { "SPECIAL_TOGGLE", "EYEBROW", "PUPIL_HIGHLIGHT", "EYELASH_LINER", "EYELID_EYE", "CONTOUR_JAW", "MOUTH_LIP", "BLUSH_OTHER", "OTHER_SAFE" };
for (int gi = 0; gi < groupOrder.Length; gi++)
    groups[groupOrder[gi]] = new System.Collections.Generic.List<string>();

var lockedList = new System.Collections.Generic.List<string>();
int separatorSkipped = 0;
for (int i = 0; i < faceMesh.blendShapeCount; i++)
{
    string nm = faceMesh.GetBlendShapeName(i);
    string low = nm.ToLowerInvariant();
    if (nm.Contains("===") || nm.Contains("───") || nm.Contains("---") || nm.StartsWith("___"))
    {
        separatorSkipped++;
        continue;
    }
    if (descriptorLocks.Contains(nm) || animLocks.Contains(nm))
    {
        lockedList.Add(nm);
        continue;
    }
    if (low.EndsWith("_x") || low.EndsWith("_x_l") || low.EndsWith("_x_r") || low.EndsWith("_off") || low.Contains("all_x") || nm.Contains("×"))
        groups["SPECIAL_TOGGLE"].Add(nm);
    else if (low.Contains("eyebrow") || low.Contains("brow_") || low.StartsWith("brow"))
        groups["EYEBROW"].Add(nm);
    else if (low.Contains("pupil") || low.Contains("highlight") || low.StartsWith("h_") || low.Contains("iris") || low.Contains("eye_big") || low.Contains("eye_size") || low.Contains("eye_vertical") || low.Contains("eye_position"))
        groups["PUPIL_HIGHLIGHT"].Add(nm);
    else if (low.Contains("eyelash") || low.Contains("lash") || low.Contains("eyeline") || low.Contains("liner"))
        groups["EYELASH_LINER"].Add(nm);
    else if (low.Contains("eyelid") || low.Contains("face_eye_") || low.Contains("eye_under_") || low.Contains("eye_op_") || low.Contains("tare") || low.Contains("turi") || low.Contains("tsuri") || low.Contains("jito") || low.Contains("corner_") || low.StartsWith("eye_"))
        groups["EYELID_EYE"].Add(nm);
    else if (low.Contains("contour") || low.Contains("jaw") || low.Contains("chin") || low.Contains("loli") || low.Contains("otona"))
        groups["CONTOUR_JAW"].Add(nm);
    else if (low.Contains("mouth") || low.StartsWith("m_") || low.Contains("lip") || low.Contains("beak") || low.Contains("fang") || low.Contains("tooth") || low.StartsWith("t_upper_") || low.StartsWith("t_lower_") || low.StartsWith("tang_"))
        groups["MOUTH_LIP"].Add(nm);
    else if (low.Contains("cheek") || low.Contains("hoppe") || low.Contains("blush"))
        groups["BLUSH_OTHER"].Add(nm);
    else
        groups["OTHER_SAFE"].Add(nm);
}

sb.AppendLine("\nSEPARATOR_SKIPPED=" + separatorSkipped);
sb.AppendLine("\n--- SCULPT_SAFE_GROUPS ---");
for (int gi = 0; gi < groupOrder.Length; gi++)
{
    string gk = groupOrder[gi];
    var list = groups[gk];
    if (list.Count == 0) continue;
    sb.AppendLine("[" + gk + "] (" + list.Count + "): " + string.Join(", ", list.ToArray()));
}

sb.AppendLine("\n--- LOCKED_SAMPLE (up to 40 of " + lockedList.Count + ") ---");
int showMax = UnityEngine.Mathf.Min(40, lockedList.Count);
var headSlice = new string[showMax];
for (int i = 0; i < showMax; i++) headSlice[i] = lockedList[i];
sb.AppendLine(string.Join(", ", headSlice) + (lockedList.Count > 40 ? " ... (+" + (lockedList.Count - 40) + ")" : ""));

return sb.ToString();
