// Reusable CodeDom C# 6 snippet for MCP-for-Unity execute_code
// Purpose: Audit a target SkinnedMeshRenderer + Material before part extraction & VRAM optimization.
//          Reports: active weighted bones vs total bones, distinct UV regions & coverage %,
//          material texture VRAM footprint, and exact INSIDE-TRIANGLE pixel stats per texture slot.

// === CONFIGURE THESE TWO LINES ===
string sourcePrefabPath = "Assets/Path/To/SourceAvatar.prefab"; // Prefab asset path (works even if inactive in scene)
string rendererRelPath  = "Part_MeshName";                      // Relative path to target SkinnedMeshRenderer

var sb = new System.Text.StringBuilder();
var rootPrefab = UnityEditor.AssetDatabase.LoadAssetAtPath<UnityEngine.GameObject>(sourcePrefabPath);
if (rootPrefab == null) return "ERROR: Prefab not found at " + sourcePrefabPath;

var targetTf = rootPrefab.transform.Find(rendererRelPath);
if (targetTf == null) return "ERROR: Child not found: " + rendererRelPath;

var smr = targetTf.GetComponent<UnityEngine.SkinnedMeshRenderer>();
if (smr == null || smr.sharedMesh == null) return "ERROR: SkinnedMeshRenderer or sharedMesh missing on " + rendererRelPath;

var mesh = smr.sharedMesh;
var mat = smr.sharedMaterials.Length > 0 ? smr.sharedMaterials[0] : null;
sb.AppendLine("=== PART AUDIT: " + sourcePrefabPath + " :: " + rendererRelPath + " ===");
sb.AppendLine("Mesh: " + mesh.name + " (" + UnityEditor.AssetDatabase.GetAssetPath(mesh) + ")");
sb.AppendLine("Verts=" + mesh.vertexCount + ", Tris=" + (mesh.triangles.Length / 3) + ", SubMeshes=" + mesh.subMeshCount + ", BlendShapes=" + mesh.blendShapeCount + ", TotalBones=" + smr.bones.Length);

// 1. Actually weighted bones
var bw = mesh.boneWeights;
var usedVerts = new System.Collections.Generic.Dictionary<int, int>();
var maxW = new System.Collections.Generic.Dictionary<int, float>();
for (int i = 0; i < bw.Length; i++)
{
    var w = bw[i];
    int[] bi = new int[] { w.boneIndex0, w.boneIndex1, w.boneIndex2, w.boneIndex3 };
    float[] wf = new float[] { w.weight0, w.weight1, w.weight2, w.weight3 };
    for (int k = 0; k < 4; k++)
    {
        if (wf[k] > 0.0001f)
        {
            if (!usedVerts.ContainsKey(bi[k])) { usedVerts[bi[k]] = 0; maxW[bi[k]] = 0f; }
            usedVerts[bi[k]]++;
            if (wf[k] > maxW[bi[k]]) maxW[bi[k]] = wf[k];
        }
    }
}
sb.AppendLine("\n=== Weighted Bones (" + usedVerts.Count + " / " + smr.bones.Length + ") ===");
var sortedBones = new System.Collections.Generic.List<int>(usedVerts.Keys);
sortedBones.Sort();
for (int i = 0; i < sortedBones.Count; i++)
{
    int idx = sortedBones[i];
    var b = idx < smr.bones.Length ? smr.bones[idx] : null;
    string bpath = b != null ? UnityEditor.AnimationUtility.CalculateTransformPath(b, rootPrefab.transform) : "<NULL>";
    sb.AppendLine("  [" + idx + "] " + bpath + " verts=" + usedVerts[idx] + " maxW=" + maxW[idx].ToString("F3"));
}

// 2. Group connected UV islands into non-overlapping UV regions
var uvs = mesh.uv;
var tris = mesh.triangles;
int nVerts = uvs.Length;
int[] uf = new int[nVerts];
for (int i = 0; i < nVerts; i++) uf[i] = i;
for (int t = 0; t < tris.Length; t += 3)
{
    int a = tris[t]; while (uf[a] != a) { uf[a] = uf[uf[a]]; a = uf[a]; }
    int b = tris[t + 1]; while (uf[b] != b) { uf[b] = uf[uf[b]]; b = uf[b]; }
    int c = tris[t + 2]; while (uf[c] != c) { uf[c] = uf[uf[c]]; c = uf[c]; }
    if (a != b) uf[b] = a;
    if (a != c) uf[c] = a;
}
var cMin = new System.Collections.Generic.Dictionary<int, UnityEngine.Vector2>();
var cMax = new System.Collections.Generic.Dictionary<int, UnityEngine.Vector2>();
var cVerts = new System.Collections.Generic.Dictionary<int, int>();
for (int i = 0; i < nVerts; i++)
{
    int r = i; while (uf[r] != r) { uf[r] = uf[uf[r]]; r = uf[r]; }
    if (!cMin.ContainsKey(r)) { cMin[r] = uvs[i]; cMax[r] = uvs[i]; cVerts[r] = 0; }
    else { cMin[r] = UnityEngine.Vector2.Min(cMin[r], uvs[i]); cMax[r] = UnityEngine.Vector2.Max(cMax[r], uvs[i]); }
    cVerts[r]++;
}
var regions = new System.Collections.Generic.List<UnityEngine.Rect>();
var regVerts = new System.Collections.Generic.List<int>();
foreach (var kv in cMin)
{
    int r = kv.Key;
    var rect = UnityEngine.Rect.MinMaxRect(cMin[r].x, cMin[r].y, cMax[r].x, cMax[r].y);
    var pad = UnityEngine.Rect.MinMaxRect(rect.xMin - 0.002f, rect.yMin - 0.002f, rect.xMax + 0.002f, rect.yMax + 0.002f);
    var hits = new System.Collections.Generic.List<int>();
    for (int i = 0; i < regions.Count; i++) if (regions[i].Overlaps(pad)) hits.Add(i);
    if (hits.Count == 0) { regions.Add(rect); regVerts.Add(cVerts[r]); }
    else
    {
        int p0 = hits[0];
        var m = UnityEngine.Rect.MinMaxRect(
            UnityEngine.Mathf.Min(regions[p0].xMin, rect.xMin), UnityEngine.Mathf.Min(regions[p0].yMin, rect.yMin),
            UnityEngine.Mathf.Max(regions[p0].xMax, rect.xMax), UnityEngine.Mathf.Max(regions[p0].yMax, rect.yMax));
        int vc = regVerts[p0] + cVerts[r];
        for (int h = hits.Count - 1; h >= 1; h--)
        {
            int idx = hits[h];
            m = UnityEngine.Rect.MinMaxRect(
                UnityEngine.Mathf.Min(m.xMin, regions[idx].xMin), UnityEngine.Mathf.Min(m.yMin, regions[idx].yMin),
                UnityEngine.Mathf.Max(m.xMax, regions[idx].xMax), UnityEngine.Mathf.Max(m.yMax, regions[idx].yMax));
            vc += regVerts[idx];
            regions.RemoveAt(idx);
            regVerts.RemoveAt(idx);
        }
        regions[p0] = m;
        regVerts[p0] = vc;
    }
}
sb.AppendLine("\n=== Distinct UV Regions (" + regions.Count + ") ===");
float covPct = 0f;
for (int i = 0; i < regions.Count; i++)
{
    var r = regions[i];
    covPct += r.width * r.height * 100f;
    sb.AppendLine("  R" + i + ": U=[" + r.xMin.ToString("F4") + ".." + r.xMax.ToString("F4") + "] V=[" + r.yMin.ToString("F4") + ".." + r.yMax.ToString("F4") + "] "
        + "4K_px=(" + (r.width * 4096f).ToString("F0") + "x" + (r.height * 4096f).ToString("F0") + ") verts=" + regVerts[i]);
}
sb.AppendLine("Total bbox atlas coverage: " + covPct.ToString("F2") + "%");

// 3. Material textures, VRAM & exact inside-triangle pixel check
if (mat != null)
{
    sb.AppendLine("\n=== Material: " + mat.name + " (Shader=" + mat.shader.name + ", Queue=" + mat.renderQueue + ") ===");
    var so = new UnityEditor.SerializedObject(mat);
    var texEnvs = so.FindProperty("m_SavedProperties.m_TexEnvs");
    var uniqueTex = new System.Collections.Generic.Dictionary<string, string>();
    double totalMB = 0.0;
    for (int i = 0; i < texEnvs.arraySize; i++)
    {
        var el = texEnvs.GetArrayElementAtIndex(i);
        string key = el.FindPropertyRelative("first").stringValue;
        var tex = el.FindPropertyRelative("second.m_Texture").objectReferenceValue as UnityEngine.Texture;
        if (tex == null) continue;
        string path = UnityEditor.AssetDatabase.GetAssetPath(tex);
        var t2d = tex as UnityEngine.Texture2D;
        double bpp = 8.0;
        bool hasMip = true;
        int faces = (tex is UnityEngine.Cubemap) ? 6 : 1;
        string fmt = t2d != null ? t2d.format.ToString() : tex.GetType().Name;
        if (t2d != null)
        {
            hasMip = t2d.mipmapCount > 1;
            if (fmt.Contains("DXT1") || fmt.Contains("BC4")) bpp = 4.0;
            else if (fmt.Contains("DXT5") || fmt.Contains("BC5") || fmt.Contains("BC7")) bpp = 8.0;
            else if (fmt.Contains("RGBAHalf")) bpp = 64.0;
            else if (fmt.Contains("RGBA32") || fmt.Contains("ARGB32") || fmt.Contains("BGRA32")) bpp = 32.0;
            else if (fmt.Contains("RGB24")) bpp = 24.0;
            else if (fmt.Contains("R8") || fmt.Contains("Alpha8")) bpp = 8.0;
        }
        double mb = (double)tex.width * tex.height * (bpp / 8.0) * (hasMip ? (4.0 / 3.0) : 1.0) * faces / (1024.0 * 1024.0);
        sb.AppendLine("  Slot " + key + " -> " + path + " (" + tex.width + "x" + tex.height + " " + fmt + ", " + mb.ToString("F2") + " MB)");
        if (!uniqueTex.ContainsKey(path)) { uniqueTex[path] = key; totalMB += mb; }
    }
    sb.AppendLine("Total Unique Texture VRAM (Analytic): " + totalMB.ToString("F2") + " MB (" + uniqueTex.Count + " textures)");

    // Rasterize triangle masks once at 1024x1024 for fast inside-triangle sampling of each disk PNG
    const int MW = 1024, MH = 1024;
    int[] maskReg = new int[MW * MH];
    for (int i = 0; i < maskReg.Length; i++) maskReg[i] = -1;
    for (int t = 0; t < tris.Length; t += 3)
    {
        var u0 = uvs[tris[t]]; var u1 = uvs[tris[t + 1]]; var u2 = uvs[tris[t + 2]];
        var cen = (u0 + u1 + u2) / 3f;
        int ri = -1;
        for (int k = 0; k < regions.Count; k++) if (regions[k].Contains(cen)) { ri = k; break; }
        if (ri < 0) continue;
        var p0 = new UnityEngine.Vector2(u0.x * (MW - 1), u0.y * (MH - 1));
        var p1 = new UnityEngine.Vector2(u1.x * (MW - 1), u1.y * (MH - 1));
        var p2 = new UnityEngine.Vector2(u2.x * (MW - 1), u2.y * (MH - 1));
        int minX = UnityEngine.Mathf.Clamp(UnityEngine.Mathf.FloorToInt(UnityEngine.Mathf.Min(p0.x, UnityEngine.Mathf.Min(p1.x, p2.x))), 0, MW - 1);
        int maxX = UnityEngine.Mathf.Clamp(UnityEngine.Mathf.CeilToInt(UnityEngine.Mathf.Max(p0.x, UnityEngine.Mathf.Max(p1.x, p2.x))), 0, MW - 1);
        int minY = UnityEngine.Mathf.Clamp(UnityEngine.Mathf.FloorToInt(UnityEngine.Mathf.Min(p0.y, UnityEngine.Mathf.Min(p1.y, p2.y))), 0, MH - 1);
        int maxY = UnityEngine.Mathf.Clamp(UnityEngine.Mathf.CeilToInt(UnityEngine.Mathf.Max(p0.y, UnityEngine.Mathf.Max(p1.y, p2.y))), 0, MH - 1);
        float denom = (p1.y - p2.y) * (p0.x - p2.x) + (p2.x - p1.x) * (p0.y - p2.y);
        if (UnityEngine.Mathf.Abs(denom) < 1e-6f) continue;
        float invD = 1f / denom;
        for (int y = minY; y <= maxY; y++)
            for (int x = minX; x <= maxX; x++)
            {
                float a = ((p1.y - p2.y) * (x - p2.x) + (p2.x - p1.x) * (y - p2.y)) * invD;
                float b = ((p2.y - p0.y) * (x - p2.x) + (p0.x - p2.x) * (y - p2.y)) * invD;
                float c = 1f - a - b;
                if (a >= -0.005f && b >= -0.005f && c >= -0.005f) maskReg[y * MW + x] = ri;
            }
    }

    sb.AppendLine("\n=== Inside-Triangle Pixel Stats (Disk Source PNGs) ===");
    string projectRoot = UnityEngine.Application.dataPath.Substring(0, UnityEngine.Application.dataPath.Length - 6);
    foreach (var kv in uniqueTex)
    {
        string assetPath = kv.Key;
        string slot = kv.Value;
        if (slot.Contains("MatCapTex") || !assetPath.StartsWith("Assets/")) continue;
        string fullPath = projectRoot + assetPath;
        if (!System.IO.File.Exists(fullPath)) continue;
        var tmp = new UnityEngine.Texture2D(2, 2, UnityEngine.TextureFormat.RGBA32, false, true);
        if (!UnityEngine.ImageConversion.LoadImage(tmp, System.IO.File.ReadAllBytes(fullPath))) { UnityEngine.Object.DestroyImmediate(tmp); continue; }
        int W = tmp.width, H = tmp.height;
        var px = tmp.GetPixels32();
        sb.AppendLine("  " + slot + " (" + assetPath + ", " + W + "x" + H + "):");
        for (int ri = 0; ri < regions.Count; ri++)
        {
            int minR = 255, minG = 255, minB = 255, maxR = 0, maxG = 0, maxB = 0, cnt = 0;
            double sR = 0, sG = 0, sB = 0;
            for (int y = 0; y < MH; y++)
                for (int x = 0; x < MW; x++)
                {
                    if (maskReg[y * MW + x] != ri) continue;
                    int sx = UnityEngine.Mathf.Clamp((int)((x + 0.5f) / MW * W), 0, W - 1);
                    int sy = UnityEngine.Mathf.Clamp((int)((y + 0.5f) / MH * H), 0, H - 1);
                    var c = px[sy * W + sx];
                    if (c.r < minR) minR = c.r; if (c.r > maxR) maxR = c.r;
                    if (c.g < minG) minG = c.g; if (c.g > maxG) maxG = c.g;
                    if (c.b < minB) minB = c.b; if (c.b > maxB) maxB = c.b;
                    sR += c.r; sG += c.g; sB += c.b;
                    cnt++;
                }
            if (cnt > 0)
                sb.AppendLine("    R" + ri + " (n=" + cnt + "): min=(" + minR + "," + minG + "," + minB + ") max=(" + maxR + "," + maxG + "," + maxB + ") mean=(" + (sR / cnt).ToString("F1") + "," + (sG / cnt).ToString("F1") + "," + (sB / cnt).ToString("F1") + ")");
        }
        UnityEngine.Object.DestroyImmediate(tmp);
    }
}

return sb.ToString();
