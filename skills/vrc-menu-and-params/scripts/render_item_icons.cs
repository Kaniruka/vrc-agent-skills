// Reusable CodeDom C# 6 snippet for MCP-for-Unity execute_code
// Purpose: Render 256x256 transparent RGBA 3D item icons via black/white difference keying, tight ortho framing, blendshape/spatial isolation, and build a dark-background contact sheet.

// === 参数区 ===
// 留空默认使用当前激活角色；需操作未激活角色（如 Eku_Another_FBT）时填其根节点名称
string targetAvatarName = "";
// 默认写入当前工程下的安全预览子目录避免误覆盖正式图标；正式落盘时改为 Assets\<作者根>\<Global>\ExMenu\Icons
string projectRoot = System.IO.Path.GetDirectoryName(UnityEngine.Application.dataPath);
string iconRoot = System.IO.Path.Combine(projectRoot, @"_预览输出\menu_icons\rendered_icons");
string previewDir = System.IO.Path.Combine(projectRoot, @"_预览输出\menu_icons");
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

System.IO.Directory.CreateDirectory(iconRoot);
System.IO.Directory.CreateDirectory(previewDir);

// Snapshot all Renderer.enabled & touched SMR blendshapes for clean restoration
var allRends = avatar.GetComponentsInChildren<UnityEngine.Renderer>(true);
var origEnabled = new bool[allRends.Length];
for (int i = 0; i < allRends.Length; i++) origEnabled[i] = allRends[i].enabled;
var origActive = new System.Collections.Generic.Dictionary<UnityEngine.GameObject, bool>();

var smrBackups = new System.Collections.Generic.Dictionary<UnityEngine.SkinnedMeshRenderer, float[]>();
var ensureBackup = new System.Action<UnityEngine.SkinnedMeshRenderer>(delegate(UnityEngine.SkinnedMeshRenderer smr)
{
    if (smr == null || smr.sharedMesh == null || smrBackups.ContainsKey(smr)) return;
    int n = smr.sharedMesh.blendShapeCount;
    var w = new float[n];
    for (int k = 0; k < n; k++) w[k] = smr.GetBlendShapeWeight(k);
    smrBackups[smr] = w;
});
var restoreAllBS = new System.Action(delegate()
{
    foreach (var kv in smrBackups)
    {
        var s = kv.Key;
        var w = kv.Value;
        for (int k = 0; k < w.Length; k++) s.SetBlendShapeWeight(k, w[k]);
    }
});

UnityEngine.GameObject camGo = null;
UnityEngine.RenderTexture rt = null;
UnityEngine.Texture2D texB = null;
UnityEngine.Texture2D texW = null;
var tempGos = new System.Collections.Generic.List<UnityEngine.GameObject>();
var tempMeshes = new System.Collections.Generic.List<UnityEngine.Mesh>();
var renderedFiles = new System.Collections.Generic.List<string>();

try
{
    int RW = 512, RH = 512;
    rt = new UnityEngine.RenderTexture(RW, RH, 24, UnityEngine.RenderTextureFormat.ARGB32);
    rt.antiAliasing = 4;
    camGo = new UnityEngine.GameObject("__TMP_SKILL_ICON_CAM__");
    camGo.hideFlags = UnityEngine.HideFlags.HideAndDontSave;
    var cam = camGo.AddComponent<UnityEngine.Camera>();
    cam.clearFlags = UnityEngine.CameraClearFlags.SolidColor;
    cam.orthographic = true;
    cam.nearClipPlane = 0.005f;
    cam.farClipPlane = 20f;
    cam.targetTexture = rt;

    texB = new UnityEngine.Texture2D(RW, RH, UnityEngine.TextureFormat.RGBA32, false);
    texW = new UnityEngine.Texture2D(RW, RH, UnityEngine.TextureFormat.RGBA32, false);

    var getR = new System.Func<string, UnityEngine.Renderer>(delegate(string path)
    {
        var t = avatar.transform.Find(path);
        return t != null ? t.GetComponent<UnityEngine.Renderer>() : null;
    });

    var hideAll = new System.Action(delegate()
    {
        for (int i = 0; i < allRends.Length; i++) allRends[i].enabled = false;
    });

    var activateChain = new System.Action<UnityEngine.Transform>(delegate(UnityEngine.Transform tr)
    {
        var cur = tr;
        while (cur != null && cur != avatar.transform)
        {
            if (!origActive.ContainsKey(cur.gameObject)) origActive[cur.gameObject] = cur.gameObject.activeSelf;
            cur.gameObject.SetActive(true);
            cur = cur.parent;
        }
    });

    var setBS = new System.Action<UnityEngine.SkinnedMeshRenderer, string, float>(delegate(UnityEngine.SkinnedMeshRenderer smr, string name, float val)
    {
        if (smr == null || smr.sharedMesh == null) return;
        ensureBackup(smr);
        int idx = smr.sharedMesh.GetBlendShapeIndex(name);
        if (idx >= 0) smr.SetBlendShapeWeight(idx, val);
    });

    var tightBounds = new System.Func<UnityEngine.Renderer, UnityEngine.Bounds>(delegate(UnityEngine.Renderer r)
    {
        UnityEngine.Mesh m = null;
        bool own = false;
        var smr = r as UnityEngine.SkinnedMeshRenderer;
        if (smr != null) { m = new UnityEngine.Mesh(); smr.BakeMesh(m, true); own = true; }
        else { var mf = r.GetComponent<UnityEngine.MeshFilter>(); if (mf != null) m = mf.sharedMesh; }
        var b = new UnityEngine.Bounds();
        bool has = false;
        if (m != null)
        {
            var vs = m.vertices;
            var tr = r.transform;
            for (int sm = 0; sm < m.subMeshCount; sm++)
            {
                var tris = m.GetTriangles(sm);
                for (int t = 0; t + 2 < tris.Length; t += 3)
                {
                    var p0 = tr.TransformPoint(vs[tris[t]]);
                    var p1 = tr.TransformPoint(vs[tris[t + 1]]);
                    var p2 = tr.TransformPoint(vs[tris[t + 2]]);
                    if (UnityEngine.Vector3.Cross(p1 - p0, p2 - p0).sqrMagnitude < 1e-12f) continue;
                    if (!has) { b = new UnityEngine.Bounds(p0, UnityEngine.Vector3.zero); has = true; }
                    b.Encapsulate(p0); b.Encapsulate(p1); b.Encapsulate(p2);
                }
            }
            if (own) UnityEngine.Object.DestroyImmediate(m);
        }
        return has ? b : r.bounds;
    });

    var bakeFiltered = new System.Func<UnityEngine.SkinnedMeshRenderer, System.Func<UnityEngine.Vector3, bool>, UnityEngine.Renderer>(
        delegate(UnityEngine.SkinnedMeshRenderer smr, System.Func<UnityEngine.Vector3, bool> filter)
    {
        var m = new UnityEngine.Mesh();
        smr.BakeMesh(m, true);
        var vs = m.vertices;
        var tr = smr.transform;
        for (int sm = 0; sm < m.subMeshCount; sm++)
        {
            var tris = m.GetTriangles(sm);
            var keep = new System.Collections.Generic.List<int>(tris.Length);
            for (int t = 0; t + 2 < tris.Length; t += 3)
            {
                var p0 = tr.TransformPoint(vs[tris[t]]);
                var p1 = tr.TransformPoint(vs[tris[t + 1]]);
                var p2 = tr.TransformPoint(vs[tris[t + 2]]);
                if (UnityEngine.Vector3.Cross(p1 - p0, p2 - p0).sqrMagnitude < 1e-12f) continue;
                var c = (p0 + p1 + p2) / 3f;
                if (filter != null && !filter(c)) continue;
                keep.Add(tris[t]); keep.Add(tris[t + 1]); keep.Add(tris[t + 2]);
            }
            m.SetTriangles(keep.ToArray(), sm);
        }
        m.RecalculateBounds();
        tempMeshes.Add(m);
        var go = new UnityEngine.GameObject("__TMP_BAKED_FILTERED__");
        go.transform.SetParent(smr.transform.parent, false);
        go.transform.localPosition = smr.transform.localPosition;
        go.transform.localRotation = smr.transform.localRotation;
        go.transform.localScale = smr.transform.localScale;
        go.AddComponent<UnityEngine.MeshFilter>().sharedMesh = m;
        var mr = go.AddComponent<UnityEngine.MeshRenderer>();
        mr.sharedMaterials = smr.sharedMaterials;
        tempGos.Add(go);
        return mr;
    });

    var isolateByBlendshape = new System.Func<UnityEngine.SkinnedMeshRenderer, string, UnityEngine.Renderer>(
        delegate(UnityEngine.SkinnedMeshRenderer smr, string bsName)
    {
        ensureBackup(smr);
        int n = smr.sharedMesh.blendShapeCount;
        for (int k = 0; k < n; k++) smr.SetBlendShapeWeight(k, 0f);
        var m0 = new UnityEngine.Mesh();
        smr.BakeMesh(m0, true);

        int idx = smr.sharedMesh.GetBlendShapeIndex(bsName);
        if (idx >= 0) smr.SetBlendShapeWeight(idx, 100f);
        var m1 = new UnityEngine.Mesh();
        smr.BakeMesh(m1, true);
        restoreAllBS();

        var v0 = m0.vertices;
        var v1 = m1.vertices;
        for (int sm = 0; sm < m0.subMeshCount; sm++)
        {
            var tris = m0.GetTriangles(sm);
            var keep = new System.Collections.Generic.List<int>();
            for (int t = 0; t + 2 < tris.Length; t += 3)
            {
                int a = tris[t], b = tris[t + 1], c = tris[t + 2];
                if ((v0[a] - v1[a]).sqrMagnitude > 1e-6f || (v0[b] - v1[b]).sqrMagnitude > 1e-6f || (v0[c] - v1[c]).sqrMagnitude > 1e-6f)
                {
                    keep.Add(a); keep.Add(b); keep.Add(c);
                }
            }
            m0.SetTriangles(keep.ToArray(), sm);
        }
        m0.RecalculateBounds();
        UnityEngine.Object.DestroyImmediate(m1);
        tempMeshes.Add(m0);

        var go = new UnityEngine.GameObject("__TMP_BS_ISO_" + bsName);
        go.transform.SetParent(smr.transform.parent, false);
        go.transform.localPosition = smr.transform.localPosition;
        go.transform.localRotation = smr.transform.localRotation;
        go.transform.localScale = smr.transform.localScale;
        go.AddComponent<UnityEngine.MeshFilter>().sharedMesh = m0;
        var mr = go.AddComponent<UnityEngine.MeshRenderer>();
        mr.sharedMaterials = smr.sharedMaterials;
        tempGos.Add(go);
        return mr;
    });

    var renderTight = new System.Action<string, UnityEngine.Renderer[], UnityEngine.Bounds, UnityEngine.Vector3, UnityEngine.Vector3, float>(
        delegate(string outFile, UnityEngine.Renderer[] targets, UnityEngine.Bounds b, UnityEngine.Vector3 viewDir, UnityEngine.Vector3 upVec, float margin)
    {
        System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(outFile));
        hideAll();
        for (int i = 0; i < targets.Length; i++)
        {
            if (targets[i] == null) continue;
            activateChain(targets[i].transform);
            targets[i].enabled = true;
        }
        var center = b.center;
        var dir = viewDir.normalized;
        camGo.transform.position = center + dir * (b.size.magnitude * 3f + 0.3f);
        camGo.transform.LookAt(center, upVec);

        var rVec = camGo.transform.right;
        var uVec = camGo.transform.up;
        float maxR = 0f, maxU = 0f;
        var e = b.extents;
        for (int sx = -1; sx <= 1; sx += 2)
            for (int sy = -1; sy <= 1; sy += 2)
                for (int sz = -1; sz <= 1; sz += 2)
                {
                    var v = new UnityEngine.Vector3(e.x * sx, e.y * sy, e.z * sz);
                    float pr = UnityEngine.Mathf.Abs(UnityEngine.Vector3.Dot(v, rVec));
                    float pu = UnityEngine.Mathf.Abs(UnityEngine.Vector3.Dot(v, uVec));
                    if (pr > maxR) maxR = pr;
                    if (pu > maxU) maxU = pu;
                }
        cam.orthographicSize = UnityEngine.Mathf.Max(maxR, maxU) * margin;
        if (cam.orthographicSize < 0.005f) cam.orthographicSize = 0.05f;

        var prev = UnityEngine.RenderTexture.active;
        cam.backgroundColor = new UnityEngine.Color(0f, 0f, 0f, 1f);
        cam.Render();
        UnityEngine.RenderTexture.active = rt;
        texB.ReadPixels(new UnityEngine.Rect(0, 0, RW, RH), 0, 0);
        texB.Apply();

        cam.backgroundColor = new UnityEngine.Color(1f, 1f, 1f, 1f);
        cam.Render();
        texW.ReadPixels(new UnityEngine.Rect(0, 0, RW, RH), 0, 0);
        texW.Apply();
        UnityEngine.RenderTexture.active = prev;

        var pB = texB.GetPixels();
        var pW = texW.GetPixels();
        var rgba = new UnityEngine.Color[pB.Length];
        int minX = RW, maxX = -1, minY = RH, maxY = -1;
        for (int y = 0; y < RH; y++)
            for (int x = 0; x < RW; x++)
            {
                int idx = y * RW + x;
                var cb = pB[idx]; var cw = pW[idx];
                float a = UnityEngine.Mathf.Clamp01(1f - ((cw.r - cb.r) + (cw.g - cb.g) + (cw.b - cb.b)) / 3f);
                if (a < 0.015f)
                {
                    rgba[idx] = new UnityEngine.Color(0f, 0f, 0f, 0f);
                }
                else
                {
                    float inv = 1f / a;
                    rgba[idx] = new UnityEngine.Color(
                        UnityEngine.Mathf.Clamp01(cb.r * inv),
                        UnityEngine.Mathf.Clamp01(cb.g * inv),
                        UnityEngine.Mathf.Clamp01(cb.b * inv),
                        a);
                    if (a > 0.05f)
                    {
                        if (x < minX) minX = x; if (x > maxX) maxX = x;
                        if (y < minY) minY = y; if (y > maxY) maxY = y;
                    }
                }
            }

        int outSz = 256;
        var outTex = new UnityEngine.Texture2D(outSz, outSz, UnityEngine.TextureFormat.RGBA32, false);
        var outPx = new UnityEngine.Color[outSz * outSz];
        if (maxX > minX && maxY > minY)
        {
            float side = UnityEngine.Mathf.Max(maxX - minX + 1, maxY - minY + 1) * 1.14f;
            float x0 = (minX + maxX) * 0.5f - side * 0.5f;
            float y0 = (minY + maxY) * 0.5f - side * 0.5f;
            for (int oy = 0; oy < outSz; oy++)
            {
                float sy = y0 + (oy + 0.5f) * side / outSz - 0.5f;
                int iy0 = UnityEngine.Mathf.FloorToInt(sy);
                float fy = sy - iy0;
                for (int ox = 0; ox < outSz; ox++)
                {
                    float sx = x0 + (ox + 0.5f) * side / outSz - 0.5f;
                    int ix0 = UnityEngine.Mathf.FloorToInt(sx);
                    float fx = sx - ix0;
                    float pr = 0f, pg = 0f, pb = 0f, pa = 0f;
                    for (int dy = 0; dy <= 1; dy++)
                    {
                        int yy = iy0 + dy;
                        float wy = dy == 0 ? (1f - fy) : fy;
                        for (int dx = 0; dx <= 1; dx++)
                        {
                            int xx = ix0 + dx;
                            float w = wy * (dx == 0 ? (1f - fx) : fx);
                            if (xx >= 0 && xx < RW && yy >= 0 && yy < RH)
                            {
                                var c = rgba[yy * RW + xx];
                                pr += c.r * c.a * w; pg += c.g * c.a * w; pb += c.b * c.a * w; pa += c.a * w;
                            }
                        }
                    }
                    outPx[oy * outSz + ox] = pa > 0.005f
                        ? new UnityEngine.Color(UnityEngine.Mathf.Clamp01(pr / pa), UnityEngine.Mathf.Clamp01(pg / pa), UnityEngine.Mathf.Clamp01(pb / pa), UnityEngine.Mathf.Clamp01(pa))
                        : new UnityEngine.Color(0f, 0f, 0f, 0f);
                }
            }
        }
        outTex.SetPixels(outPx);
        outTex.Apply();
        System.IO.File.WriteAllBytes(outFile, outTex.EncodeToPNG());
        UnityEngine.Object.DestroyImmediate(outTex);
        renderedFiles.Add(outFile);
        for (int i = 0; i < targets.Length; i++) if (targets[i] != null) targets[i].enabled = false;
    });

    var renderBroadside = new System.Action<string, string>(delegate(string path, string outFile)
    {
        var r = getR(path);
        if (r == null) return;
        activateChain(r.transform);
        var mf = r.GetComponent<UnityEngine.MeshFilter>();
        var lb = mf != null && mf.sharedMesh != null ? mf.sharedMesh.bounds.size : r.bounds.size;
        var ls = r.transform.lossyScale;
        float sx = lb.x * UnityEngine.Mathf.Abs(ls.x);
        float sy = lb.y * UnityEngine.Mathf.Abs(ls.y);
        float sz = lb.z * UnityEngine.Mathf.Abs(ls.z);
        UnityEngine.Vector3 vDir, vUp;
        if (sx <= sy && sx <= sz) { vDir = r.transform.right; vUp = r.transform.up + r.transform.forward; }
        else if (sy <= sx && sy <= sz) { vDir = r.transform.up; vUp = r.transform.right + r.transform.forward; }
        else { vDir = r.transform.forward; vUp = r.transform.up + r.transform.right; }
        renderTight(outFile, new UnityEngine.Renderer[] { r }, tightBounds(r), vDir, vUp, 1.18f);
    });

    // === ICON JOBS（按条目填写）===
    var up = UnityEngine.Vector3.up;

    // 1. Ear (whole renderer)
    var earR = getR("ear");
    renderTight(System.IO.Path.Combine(iconRoot, "Original Hair\\Ear_icon.png"),
        new UnityEngine.Renderer[] { earR }, tightBounds(earR), new UnityEngine.Vector3(0f, 0.12f, 1f), up, 1.15f);

    // 2. Necklace (tightBounds)
    var neckR = getR("necklace");
    renderTight(System.IO.Path.Combine(iconRoot, "Accessory\\Necklace_icon.png"),
        new UnityEngine.Renderer[] { neckR }, tightBounds(neckR), new UnityEngine.Vector3(0.05f, 0.12f, 1f), up, 1.15f);

    // 3. SideHair_L (isolateByBlendshape short_L_off)
    var hbSmr = getR("hair_base") as UnityEngine.SkinnedMeshRenderer;
    var sideL = isolateByBlendshape(hbSmr, "short_L_off");
    renderTight(System.IO.Path.Combine(iconRoot, "Original Hair\\SideHairL_icon.png"),
        new UnityEngine.Renderer[] { sideL }, tightBounds(sideL), new UnityEngine.Vector3(-0.35f, 0.08f, 1f), up, 1.18f);

    // 4. Gloves (bakeFiltered x > 0)
    var glvSmr = getR("gloves") as UnityEngine.SkinnedMeshRenderer;
    var glvRight = bakeFiltered(glvSmr, delegate(UnityEngine.Vector3 p) { return p.x > 0f; });
    renderTight(System.IO.Path.Combine(iconRoot, "Original Clothes\\Gloves_icon.png"),
        new UnityEngine.Renderer[] { glvRight }, tightBounds(glvRight), new UnityEngine.Vector3(0.1f, 0.65f, 0.75f), new UnityEngine.Vector3(-0.5f, 0.85f, 0f), 1.18f);
    // ==============================

    cam.targetTexture = null;

    // Build dark-background contact sheet (#1E222B bg + #2E3442 tile)
    if (renderedFiles.Count > 0)
    {
        int cols = UnityEngine.Mathf.Min(4, renderedFiles.Count);
        int rows = (renderedFiles.Count + cols - 1) / cols;
        int cell = 200;
        var sheet = new UnityEngine.Texture2D(cols * cell, rows * cell, UnityEngine.TextureFormat.RGB24, false);
        var bgCol = new UnityEngine.Color(0.118f, 0.133f, 0.169f, 1f);
        var tileCol = new UnityEngine.Color(0.180f, 0.204f, 0.259f, 1f);
        var px = new UnityEngine.Color[cols * cell * rows * cell];
        for (int i = 0; i < px.Length; i++) px[i] = bgCol;
        sheet.SetPixels(px);

        for (int i = 0; i < renderedFiles.Count; i++)
        {
            var t = new UnityEngine.Texture2D(2, 2, UnityEngine.TextureFormat.RGBA32, false);
            UnityEngine.ImageConversion.LoadImage(t, System.IO.File.ReadAllBytes(renderedFiles[i]));
            int c = i % cols;
            int r = i / cols;
            int ox0 = c * cell + 16;
            int oy0 = (rows - 1 - r) * cell + 16;
            int drawSz = cell - 32;
            for (int y = 0; y < drawSz; y++)
                for (int x = 0; x < drawSz; x++)
                {
                    var sc = t.GetPixelBilinear((x + 0.5f) / drawSz, (y + 0.5f) / drawSz);
                    sheet.SetPixel(ox0 + x, oy0 + y, UnityEngine.Color.Lerp(tileCol, sc, sc.a));
                }
            UnityEngine.Object.DestroyImmediate(t);
        }
        sheet.Apply();
        string sheetPath = System.IO.Path.Combine(previewDir, "sheet_item_icons.png");
        System.IO.File.WriteAllBytes(sheetPath, sheet.EncodeToPNG());
        UnityEngine.Object.DestroyImmediate(sheet);
        sb.AppendLine("Contact sheet: " + sheetPath);
    }
    for (int i = 0; i < renderedFiles.Count; i++) sb.AppendLine("  [" + i + "] " + renderedFiles[i]);
}
finally
{
    restoreAllBS();
    foreach (var kv in origActive) if (kv.Key != null) kv.Key.SetActive(kv.Value);
    for (int i = 0; i < allRends.Length; i++) if (allRends[i] != null) allRends[i].enabled = origEnabled[i];
    if (camGo != null)
    {
        var c = camGo.GetComponent<UnityEngine.Camera>();
        if (c != null) c.targetTexture = null;
        UnityEngine.Object.DestroyImmediate(camGo);
    }
    if (texB != null) UnityEngine.Object.DestroyImmediate(texB);
    if (texW != null) UnityEngine.Object.DestroyImmediate(texW);
    if (rt != null)
    {
        if (UnityEngine.RenderTexture.active == rt) UnityEngine.RenderTexture.active = null;
        rt.Release();
        UnityEngine.Object.DestroyImmediate(rt);
    }
    for (int i = 0; i < tempGos.Count; i++) if (tempGos[i] != null) UnityEngine.Object.DestroyImmediate(tempGos[i]);
    for (int i = 0; i < tempMeshes.Count; i++) if (tempMeshes[i] != null) UnityEngine.Object.DestroyImmediate(tempMeshes[i]);
}
return sb.ToString();
