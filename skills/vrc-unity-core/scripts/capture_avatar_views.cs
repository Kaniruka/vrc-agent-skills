// Reusable CodeDom C# 6 snippet for MCP-for-Unity execute_code
// Purpose: Capture crisp Front, Back, and Head Close-Up PNGs of the active VRChat avatar
//          using Head-bone framing (immune to helper-plugin bounding box inflation)
//          and clean RenderTexture teardown (zero Unity Console warnings).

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

// Output directory (defaults to <CurrentProject>\_预览输出\avatar_3view)
string projectRoot = System.IO.Path.GetDirectoryName(UnityEngine.Application.dataPath);
string outDir = System.IO.Path.Combine(projectRoot, @"_预览输出\avatar_3view");
System.IO.Directory.CreateDirectory(outDir);

// Optional: if an MA isDefault=true outfit is inactive in Editor scene, temporarily enable it here and restore in finally
UnityEngine.Transform tempOutfit = null; // e.g., avatar.transform.Find("Outfit_Default");
bool prevOutfitActive = tempOutfit != null ? tempOutfit.gameObject.activeSelf : false;

// Optional: part names to temporarily hide for unobstructed isolation shots (e.g., new string[] { "Side Hair", "Scarf" })
string[] tempHidePartNames = new string[0];
var hiddenOtherRoots = new System.Collections.Generic.List<UnityEngine.GameObject>();
var hiddenParts = new System.Collections.Generic.List<UnityEngine.GameObject>();

UnityEngine.GameObject camGo = null;
UnityEngine.RenderTexture rt = null;

try
{
    // Hide all other active non-light scene roots so overlapping avatars/previews at origin never occlude views
    for (int i = 0; i < roots.Length; i++)
    {
        var r = roots[i];
        if (r == avatar || !r.activeSelf) continue;
        if (r.GetComponentInChildren<UnityEngine.Light>(true) != null) continue;
        r.SetActive(false);
        hiddenOtherRoots.Add(r);
    }

    if (tempOutfit != null) tempOutfit.gameObject.SetActive(true);

    if (tempHidePartNames.Length > 0)
    {
        foreach (UnityEngine.Transform t in avatar.GetComponentsInChildren<UnityEngine.Transform>(true))
        {
            if (!t.gameObject.activeSelf) continue;
            for (int k = 0; k < tempHidePartNames.Length; k++)
            {
                if (t.name == tempHidePartNames[k])
                {
                    t.gameObject.SetActive(false);
                    hiddenParts.Add(t.gameObject);
                    break;
                }
            }
        }
    }

    // Frame using Humanoid Head bone (or fallback to transform.position + 1.25m)
    UnityEngine.Transform headBone = null;
    var anim = avatar.GetComponent<UnityEngine.Animator>();
    if (anim != null && anim.isHuman) headBone = anim.GetBoneTransform(UnityEngine.HumanBodyBones.Head);

    UnityEngine.Vector3 fwd = avatar.transform.forward;
    UnityEngine.Vector3 basePos = avatar.transform.position;
    UnityEngine.Vector3 headPos = headBone != null ? headBone.position + new UnityEngine.Vector3(0f, 0.08f, 0f) : basePos + new UnityEngine.Vector3(0f, 1.25f, 0f);
    float avHeight = (headPos.y - basePos.y) + 0.25f;
    UnityEngine.Vector3 bodyCenter = new UnityEngine.Vector3(basePos.x, basePos.y + avHeight * 0.50f, basePos.z);
    float fullDist = avHeight * 2.25f;

    camGo = new UnityEngine.GameObject("__TEMP_3VIEW_CAM__");
    camGo.hideFlags = UnityEngine.HideFlags.HideAndDontSave;
    var cam = camGo.AddComponent<UnityEngine.Camera>();
    cam.clearFlags = UnityEngine.CameraClearFlags.SolidColor;
    cam.backgroundColor = new UnityEngine.Color(0.88f, 0.90f, 0.94f, 1f);
    cam.fieldOfView = 26f;
    cam.nearClipPlane = 0.05f;
    cam.farClipPlane = 20f;
    cam.allowHDR = false;

    int w = 640, h = 860;
    rt = new UnityEngine.RenderTexture(w, h, 24, UnityEngine.RenderTextureFormat.ARGB32, UnityEngine.RenderTextureReadWrite.sRGB);
    rt.antiAliasing = 4;
    cam.targetTexture = rt;

    string[] paths = new string[] {
        outDir + @"\front.png",
        outDir + @"\back.png",
        outDir + @"\head_closeup.png"
    };
    UnityEngine.Vector3[] camPos = new UnityEngine.Vector3[] {
        bodyCenter + fwd * fullDist + new UnityEngine.Vector3(0f, 0.02f, 0f),
        bodyCenter - fwd * fullDist + new UnityEngine.Vector3(0f, 0.02f, 0f),
        headPos + fwd * 1.10f + new UnityEngine.Vector3(0f, -0.04f, 0f)
    };
    UnityEngine.Vector3[] lookAt = new UnityEngine.Vector3[] {
        bodyCenter,
        bodyCenter,
        headPos + new UnityEngine.Vector3(0f, -0.05f, 0f)
    };

    var prevActiveRt = UnityEngine.RenderTexture.active;
    var tex = new UnityEngine.Texture2D(w, h, UnityEngine.TextureFormat.RGB24, false);
    try
    {
        for (int s = 0; s < 3; s++)
        {
            camGo.transform.position = camPos[s];
            camGo.transform.LookAt(lookAt[s]);
            cam.Render();
            UnityEngine.RenderTexture.active = rt;
            tex.ReadPixels(new UnityEngine.Rect(0, 0, w, h), 0, 0);
            tex.Apply();
            byte[] png = UnityEngine.ImageConversion.EncodeToPNG(tex);
            System.IO.File.WriteAllBytes(paths[s], png);
            sb.AppendLine("Captured: " + paths[s] + " (" + png.Length + " bytes)");
        }
    }
    finally
    {
        UnityEngine.RenderTexture.active = prevActiveRt;
        UnityEngine.Object.DestroyImmediate(tex);
    }
}
finally
{
    for (int i = hiddenParts.Count - 1; i >= 0; i--)
    {
        if (hiddenParts[i] != null) hiddenParts[i].SetActive(true);
    }
    if (tempOutfit != null) tempOutfit.gameObject.SetActive(prevOutfitActive);
    for (int i = 0; i < hiddenOtherRoots.Count; i++)
    {
        if (hiddenOtherRoots[i] != null) hiddenOtherRoots[i].SetActive(true);
    }
    if (camGo != null)
    {
        var c = camGo.GetComponent<UnityEngine.Camera>();
        if (c != null) c.targetTexture = null; // CRITICAL: detach before releasing RT!
        UnityEngine.Object.DestroyImmediate(camGo);
    }
    if (rt != null)
    {
        if (UnityEngine.RenderTexture.active == rt) UnityEngine.RenderTexture.active = null;
        rt.Release();
        UnityEngine.Object.DestroyImmediate(rt);
    }
}

return sb.ToString();
