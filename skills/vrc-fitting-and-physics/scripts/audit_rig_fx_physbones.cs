// Reusable CodeDom C# 6 snippet for MCP-for-Unity execute_code
// Purpose: Deterministic guardrail audit for VRChat avatars ported from Blender/MMD.
// Checks: (1) Humanoid Rig & HumanDescription.skeleton vs Humanoid source FBX transforms + HumanPose upright check
//         (2) FX/Base AnimatorController non-base layer defaultWeight == 0 (distinguishes VRCAnimatorLayerControl vs muted WARN)
//         (3) Follow-Me eye lock status (VRCAvatarDescriptor EyeLook vs Humanoid LeftEye/RightEye)
//         (4) VRCPhysBone static lint (limitType==None, zero radius with colliders, low immobile, depth*angle)
// Zero disk/scene side effects.

var sb = new System.Text.StringBuilder();
var scene = UnityEngine.SceneManagement.SceneManager.GetActiveScene();
UnityEngine.GameObject avatar = null;
foreach (var r in scene.GetRootGameObjects())
{
    if (r.activeSelf && r.GetComponent("VRCAvatarDescriptor") != null) { avatar = r; break; }
}
if (avatar == null) return "ERROR: No active VRCAvatarDescriptor in scene " + scene.path;

int failCount = 0;
int warnCount = 0;
sb.AppendLine("=== RIG / FX / EYELOOK / PHYSBONE AUDIT: " + avatar.name + " ===");

// 1. Humanoid Avatar & HumanPose upright check + Humanoid source FBX skeleton drift check
var anim = avatar.GetComponent<UnityEngine.Animator>();
if (anim == null || anim.avatar == null || !anim.avatar.isValid || !anim.avatar.isHuman)
{
    sb.AppendLine("[FAIL] Animator or Humanoid Avatar invalid!");
    failCount++;
}
else
{
    var avPath = UnityEditor.AssetDatabase.GetAssetPath(anim.avatar);
    sb.AppendLine("Avatar: " + anim.avatar.name + " (" + avPath + ") humanScale=" + anim.humanScale.ToString("F4"));
    var hph = new UnityEngine.HumanPoseHandler(anim.avatar, avatar.transform);
    var hp = new UnityEngine.HumanPose();
    hph.GetHumanPose(ref hp);
    hph.Dispose();
    float rotErr = UnityEngine.Quaternion.Angle(hp.bodyRotation, UnityEngine.Quaternion.identity);
    if (rotErr > 1.0f || hp.bodyPosition.y < 0.75f || hp.bodyPosition.y > 1.25f)
    {
        sb.AppendLine("[FAIL] HumanPose upright error! bodyPos=" + hp.bodyPosition.ToString("F4") + " bodyRotEuler=" + hp.bodyRotation.eulerAngles.ToString("F2") + " rotErr=" + rotErr.ToString("F2") + " deg");
        failCount++;
    }
    else
    {
        sb.AppendLine("[OK] HumanPose upright: bodyPos=" + hp.bodyPosition.ToString("F4") + " bodyRotErr=" + rotErr.ToString("F2") + " deg");
    }

    // Resolve authoritative Humanoid source FBX:
    // Priority 1: anim.avatar asset itself if it comes from a Humanoid FBX.
    // Priority 2: Humanoid FBX referenced by a SkinnedMeshRenderer (preferring Body/active), never a Generic clothing FBX.
    string fbxPath = null;
    if (!string.IsNullOrEmpty(avPath) && avPath.EndsWith(".fbx", System.StringComparison.OrdinalIgnoreCase))
    {
        var avImp = UnityEditor.AssetImporter.GetAtPath(avPath) as UnityEditor.ModelImporter;
        if (avImp != null && avImp.animationType == UnityEditor.ModelImporterAnimationType.Human &&
            avImp.humanDescription.skeleton != null && avImp.humanDescription.skeleton.Length > 0)
        {
            fbxPath = avPath;
        }
    }
    if (string.IsNullOrEmpty(fbxPath))
    {
        var seenFbx = new System.Collections.Generic.HashSet<string>(System.StringComparer.OrdinalIgnoreCase);
        string fallbackHumanFbx = null;
        foreach (var smr in avatar.GetComponentsInChildren<UnityEngine.SkinnedMeshRenderer>(true))
        {
            if (smr.sharedMesh == null) continue;
            var mp = UnityEditor.AssetDatabase.GetAssetPath(smr.sharedMesh);
            if (string.IsNullOrEmpty(mp) || !mp.EndsWith(".fbx", System.StringComparison.OrdinalIgnoreCase)) continue;
            if (!seenFbx.Add(mp)) continue;
            var candImp = UnityEditor.AssetImporter.GetAtPath(mp) as UnityEditor.ModelImporter;
            if (candImp == null || candImp.animationType != UnityEditor.ModelImporterAnimationType.Human) continue;
            if (candImp.humanDescription.skeleton == null || candImp.humanDescription.skeleton.Length == 0) continue;
            if (smr.gameObject.activeInHierarchy && smr.name.IndexOf("Body", System.StringComparison.OrdinalIgnoreCase) >= 0)
            {
                fbxPath = mp;
                break;
            }
            if (fallbackHumanFbx == null) fallbackHumanFbx = mp;
        }
        if (string.IsNullOrEmpty(fbxPath)) fbxPath = fallbackHumanFbx;
    }

    if (string.IsNullOrEmpty(fbxPath))
    {
        sb.AppendLine("[WARN] No Humanoid source FBX resolved (avatar asset may be external/baked); skipped FBX skeleton drift check.");
        warnCount++;
    }
    else
    {
        var imp = UnityEditor.AssetImporter.GetAtPath(fbxPath) as UnityEditor.ModelImporter;
        var fbxGo = UnityEditor.AssetDatabase.LoadAssetAtPath<UnityEngine.GameObject>(fbxPath);
        if (imp != null && fbxGo != null)
        {
            var iso = new UnityEditor.SerializedObject(imp);
            var rigErrProp = iso.FindProperty("m_RigImportErrors");
            var rigErr = rigErrProp != null ? rigErrProp.stringValue : "";
            if (!string.IsNullOrEmpty(rigErr)) { sb.AppendLine("[FAIL] FBX rigImportErrors: " + rigErr); failCount++; }

            var actual = new System.Collections.Generic.Dictionary<string, UnityEngine.Transform>();
            var st = new System.Collections.Generic.Stack<UnityEngine.Transform>();
            st.Push(fbxGo.transform);
            while (st.Count > 0)
            {
                var t = st.Pop();
                if (!actual.ContainsKey(t.name)) actual[t.name] = t;
                for (int i = t.childCount - 1; i >= 0; i--) st.Push(t.GetChild(i));
            }
            int skelDrift = 0;
            var skel = imp.humanDescription.skeleton;
            for (int i = 0; i < skel.Length; i++)
            {
                var sk = skel[i];
                UnityEngine.Transform tr;
                if (!actual.TryGetValue(sk.name, out tr) ||
                    UnityEngine.Vector3.Distance(sk.position, tr.localPosition) > 0.001f ||
                    UnityEngine.Quaternion.Angle(sk.rotation, tr.localRotation) > 0.5f)
                {
                    skelDrift++;
                }
            }
            if (skelDrift > 0) { sb.AppendLine("[FAIL] FBX humanDescription.skeleton has " + skelDrift + " drifted bones vs actual FBX!"); failCount++; }
            else sb.AppendLine("[OK] FBX skeleton matches actual transforms (0 drift, " + skel.Length + " bones, path=" + fbxPath + ")");
        }
    }
}

// 2. FX / Base AnimatorController non-base layer defaultWeight check
// Note: Layers driven by VRCAnimatorLayerControl (e.g. Gesture held-item layers) or intentionally neutralized FX layers
//       legitimately use defaultWeight=0, so unmanaged zero-weight layers emit [WARN] rather than hard [FAIL].
var desc = avatar.GetComponent("VRCAvatarDescriptor");
var bLayersField = desc != null ? desc.GetType().GetField("baseAnimationLayers") : null;
var bLayers = bLayersField != null ? (bLayersField.GetValue(desc) as System.Array) : null;
if (bLayers == null)
{
    sb.AppendLine("[WARN] Could not read VRCAvatarDescriptor.baseAnimationLayers.");
    warnCount++;
}
else
{
    foreach (var layer in bLayers)
    {
        var lt = layer.GetType();
        var fDef = lt.GetField("isDefault");
        var fAc = lt.GetField("animatorController");
        if (fDef == null || fAc == null) continue;
        var isDef = (bool)fDef.GetValue(layer);
        var ac = fAc.GetValue(layer) as UnityEditor.Animations.AnimatorController;
        if (isDef || ac == null) continue;

        // Collect layer indices dynamically activated by VRCAnimatorLayerControl behaviours
        var controlledLayers = new System.Collections.Generic.HashSet<int>();
        for (int li = 0; li < ac.layers.Length; li++)
        {
            var smStack = new System.Collections.Generic.Stack<UnityEditor.Animations.AnimatorStateMachine>();
            if (ac.layers[li].stateMachine != null) smStack.Push(ac.layers[li].stateMachine);
            while (smStack.Count > 0)
            {
                var sm = smStack.Pop();
                foreach (var cs in sm.states)
                {
                    if (cs.state == null || cs.state.behaviours == null) continue;
                    foreach (var bh in cs.state.behaviours)
                    {
                        if (bh == null || bh.GetType().Name != "VRCAnimatorLayerControl") continue;
                        var fLayer = bh.GetType().GetField("layer");
                        var fGoal = bh.GetType().GetField("goalWeight");
                        if (fLayer != null && fGoal != null && (float)fGoal.GetValue(bh) > 0.001f)
                        {
                            controlledLayers.Add((int)fLayer.GetValue(bh));
                        }
                    }
                }
                foreach (var sub in sm.stateMachines)
                {
                    if (sub.stateMachine != null) smStack.Push(sub.stateMachine);
                }
            }
        }

        for (int i = 1; i < ac.layers.Length; i++)
        {
            if (ac.layers[i].defaultWeight <= 0.001f)
            {
                if (controlledLayers.Contains(i))
                {
                    sb.AppendLine("[INFO] Controller '" + ac.name + "' Layer[" + i + "] '" + ac.layers[i].name + "' has defaultWeight=0 (driven by VRCAnimatorLayerControl).");
                }
                else
                {
                    sb.AppendLine("[WARN] Controller '" + ac.name + "' Layer[" + i + "] '" + ac.layers[i].name + "' has defaultWeight=0 (muted; verify intentional neutralization vs accidental mute).");
                    warnCount++;
                }
            }
        }
    }
    sb.AppendLine("[INFO] Checked custom baseAnimationLayers for defaultWeight==0.");
}

// 3. EyeLook & Follow-Me Eye consistency check
var dso = new UnityEditor.SerializedObject(desc);
var pEnEye = dso.FindProperty("enableEyeLook");
var pLe = dso.FindProperty("customEyeLookSettings.leftEye");
var pRe = dso.FindProperty("customEyeLookSettings.rightEye");
var ebs = dso.FindProperty("customEyeLookSettings.eyelidsBlendshapes");
bool enEye = pEnEye != null && pEnEye.boolValue;
var le = pLe != null ? pLe.objectReferenceValue : null;
var re = pRe != null ? pRe.objectReferenceValue : null;
int blinkIdx = -1;
if (ebs != null && ebs.arraySize > 0) blinkIdx = ebs.GetArrayElementAtIndex(0).intValue;
bool rigHasEyes = false;
if (anim != null && anim.avatar != null && anim.avatar.isHuman)
{
    foreach (var hb in anim.avatar.humanDescription.human)
        if (hb.humanName == "LeftEye" || hb.humanName == "RightEye") rigHasEyes = true;
}
if (enEye && le == null && re == null && rigHasEyes)
{
    sb.AppendLine("[WARN] Descriptor eye bones are null (follow-me eye mode), but Humanoid Rig still maps LeftEye/RightEye (animations may still rotate eyes!).");
    warnCount++;
}
else
{
    sb.AppendLine("[OK] EyeLook: enable=" + enEye + " descEyes=" + (le != null || re != null) + " rigEyes=" + rigHasEyes + " blinkIdx=" + blinkIdx);
}

// 4. VRCPhysBone static lint
var pbType = System.Type.GetType("VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone, VRC.SDK3.Dynamics.PhysBone");
var colType = System.Type.GetType("VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBoneCollider, VRC.SDK3.Dynamics.PhysBone");
if (pbType == null || colType == null)
{
    sb.AppendLine("[WARN] VRCPhysBone/VRCPhysBoneCollider types not resolved; skipped PhysBone lint.");
    warnCount++;
}
else
{
    var pbs = avatar.GetComponentsInChildren(pbType, true);
    var cols = avatar.GetComponentsInChildren(colType, true);
    int limNone = 0, zeroRadWithCol = 0, lowImmLong = 0, highArc = 0;
    foreach (var pb in pbs)
    {
        var pso = new UnityEditor.SerializedObject(pb);
        var pRt = pso.FindProperty("rootTransform");
        var rt = pRt != null ? (pRt.objectReferenceValue as UnityEngine.Transform) : null;
        if (rt == null) rt = pb.transform;
        int depth = 0;
        var q = new System.Collections.Generic.Queue<UnityEngine.Transform>();
        var dq = new System.Collections.Generic.Queue<int>();
        q.Enqueue(rt); dq.Enqueue(1);
        while (q.Count > 0)
        {
            var t = q.Dequeue(); int d = dq.Dequeue();
            if (d > depth) depth = d;
            for (int i = 0; i < t.childCount; i++) { q.Enqueue(t.GetChild(i)); dq.Enqueue(d + 1); }
        }
        var pLim = pso.FindProperty("limitType");
        var pAng = pso.FindProperty("maxAngleX");
        var pImm = pso.FindProperty("immobile");
        var pImmType = pso.FindProperty("immobileType");
        var pRad = pso.FindProperty("radius");
        var pCols = pso.FindProperty("colliders");
        int limIdx = pLim != null ? pLim.enumValueIndex : 0;
        float maxAng = pAng != null ? pAng.floatValue : 0f;
        float imm = pImm != null ? pImm.floatValue : 0f;
        int immType = pImmType != null ? pImmType.enumValueIndex : 0;
        float rad = pRad != null ? pRad.floatValue : 0f;
        int colCnt = pCols != null ? pCols.arraySize : 0;

        if (limIdx == 0) { limNone++; sb.AppendLine("[WARN] PB '" + rt.name + "' (depth=" + depth + ") limitType=None"); warnCount++; }
        if (colCnt > 0 && rad <= 0.0001f) { zeroRadWithCol++; sb.AppendLine("[WARN] PB '" + rt.name + "' has " + colCnt + " colliders but radius=0"); warnCount++; }
        if (depth >= 4 && (imm < 0.50f || (immType == 0 && imm < 0.65f)))
        {
            lowImmLong++;
            sb.AppendLine("[WARN] PB '" + rt.name + "' (depth=" + depth + ") low immobile=" + imm.ToString("F2") + " (" + (immType == 0 ? "AllMotion" : "World") + ", may fly while running)");
            warnCount++;
        }
        if (limIdx != 0 && maxAng * System.Math.Max(1, depth - 1) > 140f) { highArc++; sb.AppendLine("[WARN] PB '" + rt.name + "' (depth=" + depth + ") cumulative maxAngle=" + (maxAng * System.Math.Max(1, depth - 1)).ToString("F0") + " deg"); warnCount++; }
    }
    sb.AppendLine("PhysBones=" + pbs.Length + " Colliders=" + cols.Length + " | limNone=" + limNone + " zeroRadWithCol=" + zeroRadWithCol + " lowImmLong=" + lowImmLong + " highArc=" + highArc);
}
sb.AppendLine("=== SUMMARY: FAIL=" + failCount + ", WARN=" + warnCount + " ===");
return sb.ToString();
