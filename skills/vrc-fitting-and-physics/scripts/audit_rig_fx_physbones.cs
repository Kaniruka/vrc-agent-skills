// Reusable CodeDom C# 6 snippet for MCP-for-Unity execute_code
// Purpose: Deterministic guardrail audit for VRChat avatars ported from Blender/MMD.
// Checks: (1) Humanoid Rig & HumanDescription.skeleton vs FBX transforms + HumanPose upright check
//         (2) FX AnimatorController non-base layer defaultWeight == 0 (silent layer trap)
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

// 1. Humanoid Avatar & HumanPose upright check + FBX skeleton drift check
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

    // Check source FBX ModelImporter rigImportErrors & skeleton drift (resolve via first SkinnedMeshRenderer)
    string fbxPath = null;
    foreach (var smr in avatar.GetComponentsInChildren<UnityEngine.SkinnedMeshRenderer>(true))
    {
        if (smr.sharedMesh == null) continue;
        var mp = UnityEditor.AssetDatabase.GetAssetPath(smr.sharedMesh);
        if (!string.IsNullOrEmpty(mp) && mp.EndsWith(".fbx", System.StringComparison.OrdinalIgnoreCase)) { fbxPath = mp; break; }
    }
    if (!string.IsNullOrEmpty(fbxPath))
    {
        var imp = UnityEditor.AssetImporter.GetAtPath(fbxPath) as UnityEditor.ModelImporter;
        var fbxGo = UnityEditor.AssetDatabase.LoadAssetAtPath<UnityEngine.GameObject>(fbxPath);
        if (imp != null && fbxGo != null)
        {
            var iso = new UnityEditor.SerializedObject(imp);
            var rigErr = iso.FindProperty("m_RigImportErrors").stringValue;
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
            foreach (var sk in imp.humanDescription.skeleton)
            {
                UnityEngine.Transform tr;
                if (!actual.TryGetValue(sk.name, out tr) ||
                    UnityEngine.Vector3.Distance(sk.position, tr.localPosition) > 0.001f ||
                    UnityEngine.Quaternion.Angle(sk.rotation, tr.localRotation) > 0.5f)
                {
                    skelDrift++;
                }
            }
            if (skelDrift > 0) { sb.AppendLine("[FAIL] FBX humanDescription.skeleton has " + skelDrift + " drifted bones vs actual FBX!"); failCount++; }
            else sb.AppendLine("[OK] FBX skeleton matches actual transforms (0 drift, path=" + fbxPath + ")");
        }
    }
}

// 2. FX AnimatorController non-base layer defaultWeight check
var desc = avatar.GetComponent("VRCAvatarDescriptor");
var bLayers = desc.GetType().GetField("baseAnimationLayers").GetValue(desc) as System.Array;
foreach (var layer in bLayers)
{
    var lt = layer.GetType();
    var isDef = (bool)lt.GetField("isDefault").GetValue(layer);
    var ac = lt.GetField("animatorController").GetValue(layer) as UnityEditor.Animations.AnimatorController;
    if (isDef || ac == null) continue;
    for (int i = 1; i < ac.layers.Length; i++)
    {
        if (ac.layers[i].defaultWeight <= 0.001f)
        {
            sb.AppendLine("[FAIL] Controller '" + ac.name + "' Layer[" + i + "] '" + ac.layers[i].name + "' has defaultWeight=0 (silently muted!)");
            failCount++;
        }
    }
}
sb.AppendLine("[INFO] Checked custom baseAnimationLayers for defaultWeight==0.");

// 3. EyeLook & Follow-Me Eye consistency check
var dso = new UnityEditor.SerializedObject(desc);
bool enEye = dso.FindProperty("enableEyeLook").boolValue;
var le = dso.FindProperty("customEyeLookSettings.leftEye").objectReferenceValue;
var re = dso.FindProperty("customEyeLookSettings.rightEye").objectReferenceValue;
int blinkIdx = -1;
var ebs = dso.FindProperty("customEyeLookSettings.eyelidsBlendshapes");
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
var pbs = avatar.GetComponentsInChildren(pbType, true);
var cols = avatar.GetComponentsInChildren(colType, true);
int limNone = 0, zeroRadWithCol = 0, lowImmLong = 0, highArc = 0;
foreach (var pb in pbs)
{
    var pso = new UnityEditor.SerializedObject(pb);
    var rt = pso.FindProperty("rootTransform").objectReferenceValue as UnityEngine.Transform;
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
    int limIdx = pso.FindProperty("limitType").enumValueIndex;
    float maxAng = pso.FindProperty("maxAngleX").floatValue;
    float imm = pso.FindProperty("immobile").floatValue;
    int immType = pso.FindProperty("immobileType").enumValueIndex;
    float rad = pso.FindProperty("radius").floatValue;
    int colCnt = pso.FindProperty("colliders").arraySize;

    if (limIdx == 0) { limNone++; sb.AppendLine("[WARN] PB '" + rt.name + "' (depth=" + depth + ") limitType=None"); warnCount++; }
    if (colCnt > 0 && rad <= 0.0001f) { zeroRadWithCol++; sb.AppendLine("[WARN] PB '" + rt.name + "' has " + colCnt + " colliders but radius=0"); warnCount++; }
    if (depth >= 4 && (imm < 0.50f || immType == 0 && imm < 0.65f)) { lowImmLong++; sb.AppendLine("[WARN] PB '" + rt.name + "' (depth=" + depth + ") low immobile=" + imm.ToString("F2") + " (may fly while running)"); warnCount++; }
    if (limIdx != 0 && maxAng * System.Math.Max(1, depth - 1) > 140f) { highArc++; sb.AppendLine("[WARN] PB '" + rt.name + "' (depth=" + depth + ") cumulative maxAngle=" + (maxAng * System.Math.Max(1, depth - 1)).ToString("F0") + " deg"); warnCount++; }
}
sb.AppendLine("PhysBones=" + pbs.Length + " Colliders=" + cols.Length + " | limNone=" + limNone + " zeroRadWithCol=" + zeroRadWithCol + " lowImmLong=" + lowImmLong + " highArc=" + highArc);
sb.AppendLine("=== SUMMARY: FAIL=" + failCount + ", WARN=" + warnCount + " ===");
return sb.ToString();
