// === 参数区 ===
// 1) targetPrefabPath: 包含解包骨骼的 Unity Prefab 资产路径（例如 "Assets/.../Outfit.prefab"）
// 2) sourceFbxPaths: 源 FBX 路径数组（用于比对或同步骨骼局部变换；为空时仅审计当前 Prefab 内 bindpose 漂移）
// 3) applySync: false = 只读审计漂移(mm)；true = 将源 FBX 中同名骨骼的 localPosition/Rotation/Scale 同步写入 Prefab 并保存
string targetPrefabPath = "";
string[] sourceFbxPaths = new string[0];
bool applySync = false;
float driftWarnMm = 0.10f;
// ==============

var sb = new System.Text.StringBuilder();
if (string.IsNullOrEmpty(targetPrefabPath))
{
    sb.AppendLine("ERROR: 请在顶部参数区填写 targetPrefabPath。");
    return sb.ToString();
}

var prefabRoot = UnityEditor.PrefabUtility.LoadPrefabContents(targetPrefabPath);
if (prefabRoot == null)
{
    sb.AppendLine("ERROR: 无法加载 Prefab: " + targetPrefabPath);
    return sb.ToString();
}

try
{
    // Build bone transform lookup from source FBXs if provided
    var fbxBones = new System.Collections.Generic.Dictionary<string, UnityEngine.Transform>();
    var loadedFbxRoots = new System.Collections.Generic.List<UnityEngine.GameObject>();
    try
    {
        for (int f = 0; f < sourceFbxPaths.Length; f++)
        {
            var fbxGo = UnityEditor.AssetDatabase.LoadAssetAtPath<UnityEngine.GameObject>(sourceFbxPaths[f]);
            if (fbxGo == null)
            {
                sb.AppendLine("WARN: 未找到源 FBX: " + sourceFbxPaths[f]);
                continue;
            }
            loadedFbxRoots.Add(fbxGo);
            var stack = new System.Collections.Generic.Stack<UnityEngine.Transform>();
            stack.Push(fbxGo.transform);
            while (stack.Count > 0)
            {
                var tr = stack.Pop();
                if (!fbxBones.ContainsKey(tr.name)) fbxBones[tr.name] = tr;
                for (int c = 0; c < tr.childCount; c++) stack.Push(tr.GetChild(c));
            }
        }

        if (applySync && fbxBones.Count > 0)
        {
            int syncedCount = 0;
            var pStack = new System.Collections.Generic.Stack<UnityEngine.Transform>();
            pStack.Push(prefabRoot.transform);
            while (pStack.Count > 0)
            {
                var tr = pStack.Pop();
                UnityEngine.Transform src;
                if (fbxBones.TryGetValue(tr.name, out src))
                {
                    if (UnityEngine.Vector3.Distance(tr.localPosition, src.localPosition) > 1e-6f
                        || UnityEngine.Quaternion.Angle(tr.localRotation, src.localRotation) > 1e-4f
                        || UnityEngine.Vector3.Distance(tr.localScale, src.localScale) > 1e-6f)
                    {
                        tr.localPosition = src.localPosition;
                        tr.localRotation = src.localRotation;
                        tr.localScale = src.localScale;
                        syncedCount++;
                    }
                }
                for (int c = 0; c < tr.childCount; c++) pStack.Push(tr.GetChild(c));
            }
            UnityEditor.PrefabUtility.SaveAsPrefabAsset(prefabRoot, targetPrefabPath);
            sb.AppendLine("SYNCED_BONES=" + syncedCount + " -> Saved " + targetPrefabPath);
        }

        var smrs = prefabRoot.GetComponentsInChildren<UnityEngine.SkinnedMeshRenderer>(true);
        sb.AppendLine("PREFAB=" + targetPrefabPath + " | SMR_COUNT=" + smrs.Length + " | APPLY_SYNC=" + applySync);
        float globalMaxMm = 0f;
        int matMismatchCount = 0;

        for (int s = 0; s < smrs.Length; s++)
        {
            var smr = smrs[s];
            var mesh = smr.sharedMesh;
            if (mesh == null)
            {
                sb.AppendLine("  [SKIP] " + smr.name + ": sharedMesh is null");
                continue;
            }
            var bones = smr.bones;
            var bps = mesh.bindposes;
            var used = new bool[bones != null ? bones.Length : 0];
            var bw = mesh.boneWeights;
            for (int w = 0; w < bw.Length; w++)
            {
                if (bw[w].weight0 > 1e-4f && bw[w].boneIndex0 < used.Length) used[bw[w].boneIndex0] = true;
                if (bw[w].weight1 > 1e-4f && bw[w].boneIndex1 < used.Length) used[bw[w].boneIndex1] = true;
                if (bw[w].weight2 > 1e-4f && bw[w].boneIndex2 < used.Length) used[bw[w].boneIndex2] = true;
                if (bw[w].weight3 > 1e-4f && bw[w].boneIndex3 < used.Length) used[bw[w].boneIndex3] = true;
            }

            float maxMm = 0f;
            string worstBone = "NONE";
            int nullBones = 0;
            var meshL2W = smr.transform.localToWorldMatrix;
            int count = System.Math.Min(bones != null ? bones.Length : 0, bps != null ? bps.Length : 0);
            for (int i = 0; i < count; i++)
            {
                if (!used[i]) continue;
                if (bones[i] == null) { nullBones++; continue; }
                var expectedWorld = (meshL2W * bps[i].inverse).GetColumn(3);
                var expectedPos = new UnityEngine.Vector3(expectedWorld.x, expectedWorld.y, expectedWorld.z);
                float mm = UnityEngine.Vector3.Distance(expectedPos, bones[i].position) * 1000f;
                if (mm > maxMm) { maxMm = mm; worstBone = bones[i].name; }
            }
            if (maxMm > globalMaxMm) globalMaxMm = maxMm;

            int subMeshes = mesh.subMeshCount;
            int matsLen = smr.sharedMaterials != null ? smr.sharedMaterials.Length : 0;
            string matFlag = (subMeshes == matsLen) ? "OK" : "MAT_MISMATCH";
            if (subMeshes != matsLen) matMismatchCount++;
            string driftFlag = (maxMm > driftWarnMm || nullBones > 0) ? "DRIFT" : "OK";

            sb.AppendLine("  [" + driftFlag + "/" + matFlag + "] " + smr.name
                + " | maxDrift=" + maxMm.ToString("F2") + "mm (" + worstBone + ")"
                + " | nullBones=" + nullBones
                + " | subMeshes=" + subMeshes + "/mats=" + matsLen);
        }
        sb.AppendLine("SUMMARY: globalMaxDrift=" + globalMaxMm.ToString("F2") + "mm | matMismatches=" + matMismatchCount);
    }
    finally
    {
        loadedFbxRoots.Clear();
    }
}
finally
{
    UnityEditor.PrefabUtility.UnloadPrefabContents(prefabRoot);
}

return sb.ToString();
