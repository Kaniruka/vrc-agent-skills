# 锚定试穿提示词规范（Concept Dressing & Grounded Try-On）

本文件为所有参考锚定生图（**Anchored Dressing**）的唯一提示词规范源。

## 核心护栏

1. **严禁从零直出**：每一次生图必须以 `scripts/anchor_prep.py --slug <slug>` 准备好的本地 3D **Avatar Anchor**（`.cache/anchors/<slug>/front_full.png` 或 `front_face.png`）作为第 1 张参考图。
2. **2D 严格转译**：用户提供的 2D 立绘或灵感图仅提炼为文字描述（版型、色块、细节），不传入生图模型或 VRCSeeker。
3. **分层上限（≤ 3 图/次）**：将 **Full-Body Pass** 与 **Face/Eye Pass** 拆分为独立调用，确保脸模与眼瞳细节不糊化。
4. **纯正 Unity `lilToon` 棚拍质感**：纯白背景（`#FFFFFF`）配柔和地面投影，日系 BOOTH 官方 3D 模型质感（柔和淡色轮廓线、自然体积阴影、轻微 MatCap 高光、通透高调打光）；画面四角保持纯白，不含文字标题、水印、二维码或参数块。
5. **单张横向拼接与路径约定**：同时呈现 2 套方案或 A/B 眼瞳对比时，均锚定同一张素体基准图；调用生图子代理时明确要求在回复中返回**最终落盘文件的完整绝对路径**，随后直接调用 `python scripts/compose_images.py stitch <img_a> <img_b> --out <out.png>`（默认 4px `#EBEBEB` 分隔线）生成单张 PNG，无需手写 Pillow 脚本或猜测目录。
6. **选图避坑**：BOOTH 商品首图 `_0.jpg` 常含大字、多色条或内衣展示；先用 `booth_fetch.py item <id> --gallery-sheet <out.png>` 一次看全该商品所有图，再用 `booth_fetch.py download --ids <id> --indices <clean_idx>` 精准下载构图干净、正面无大字的商品图作为参考。

---

## 一、Stage 1 · Concept Dressing（3D 概念试穿对齐，1 图锚定）

用于把模糊的 **Vibe Brief** 快速具象为可反搜的 Unity `lilToon` 3D 穿搭图。约束服装设计贴近真实 BOOTH 3D 常见版型语言（便于 Stage 2 用 `vrcseeker_client.py decompose` 精准反搜）。涉及多件拼装或原设角色复刻时，在 Prompt 中显式写清三区结构边界（独立上装/抹胸下摆是否露腰、超短热裤与独立腰裙的层次、鞋型鞋跟与袜套高度），忠实保留分层结构。

- **`image_references`**：`[.cache/anchors/<slug>/front_full.png]`（单人正面全身锚点）
- **画幅**：`1:1`

```text
Edit the attached reference image (a single front-facing 3D VRChat base avatar [Base Name] rendered in Unity lilToon shader style).
Preserve her exact head-to-body proportions, face sculpt, eye shape, skin tone, kemonomimi ears/tail (if present), and relaxed front-facing standing pose.
Place her on a pure solid white studio background (#FFFFFF) with only a faint soft floor shadow beneath the shoes, removing any original tiled background, borders, text, or watermarks.
Hair: Change her hair to [specific hairstyle, hair color, translucent front bangs, subtle hair ribbons/clips].
Eyes: Style her eyes as [eye palette / heterochromia details / subtle pupil motif] in glossy 3D anime shader style.
Outfit: Dress her in a realistic Japanese VRChat BOOTH 3D [style theme] outfit built with real wearable garment layers: [concrete top/jacket, inner blouse, skirt/bottoms, socks/leg warmers/garter, platform boots/shoes, exact colors and ribbon/chain accents].
Render strictly in authentic Japanese BOOTH Unity lilToon 3D avatar style (clean polygon silhouettes, soft pale outlines, airy high-key studio lighting), NOT 2D illustration. Zero text, zero logos, zero QR codes.
```

---

## 二、Stage 3 · Grounded Try-On（真实 BOOTH 组件实装试穿）

### Full-Body Pass（全身实装，2–3 图）

- **`image_references`**：
  1. `.cache/anchors/<slug>/front_full.png`（必选，锁定素体头身比与脸模）
  2. `<tmp>/dl/<outfit_id>_<clean_idx>.jpg`（必选，真实 BOOTH 3D 衣装图）
  3. `<tmp>/dl/<hair_id>_<clean_idx>.jpg`（可选，真实 BOOTH 3D 发型图；沿用原发型时省略）

```text
Edit the first reference image (the locked 3D VRChat base avatar [Base Name] in Unity lilToon shader style) while preserving her exact head proportions, face sculpt, eyes, skin tone, body proportions, relaxed pose, airy high-key Unity studio lighting, and pure white studio background (#FFFFFF with subtle soft floor shadow). Remove any original background pattern, text, logos, watermarks, or QR codes from all references. Replace her outfit and footwear with the exact 3D clothing design, layers, fabrics, ribbons, and shoes shown in the second reference image ([Chinese/JP outfit name], using the [target color variant] colorway: [brief concrete details]). [If 3rd ref provided: Replace her hair with the exact 3D sculpted hairstyle shown in the third reference image ([brief hair color/silhouette]), ignoring the model's body/clothes in the third reference.] Place only a tiny minimal grey label "[A · Outfit Name]" centered at the top. Maintain authentic Japanese BOOTH 3D Unity lilToon polygon shading with soft pale contours and subtle matcap highlights.
```

### Face/Eye Pass（脸部与眼瞳特写，2–3 图）

- **`image_references`**：
  1. `.cache/anchors/<slug>/front_face.png`（必选，锁定素体脸型与眼眶）
  2. `<tmp>/dl/<eye_or_makeup_id>_<clean_idx>.jpg`（真实 BOOTH 眼瞳/妆容图）
  3. `<tmp>/dl/<hair_id>_<clean_idx>.jpg`（可选，核对刘海遮挡与脸周发丝）
- **构图防裁切边界**：含高耸兽耳/狐耳/头饰时，在画幅顶部强制预留约 `15%` 纯白留白，确保耳尖完整入镜；下缘收于锁骨/毛领中景处，保持干净棚拍构图以减少重绘。

```text
Edit the first reference image (close-up front portrait of the locked 3D VRChat base avatar [Base Name] in Unity lilToon shader style) while keeping her exact face sculpt, eye shape, nose, mouth, skin tone, and upper eyelashes faithful. Frame as a clean head-and-shoulders studio portrait ending at the collarbone/collar line with at least 15% pure white headroom above the top of the head/kemonomimi ear tips so ears and headwear are never cropped. Remove any title text, borders, patterned backgrounds, promo badges, watermarks, or foreground hands/sleeves from the first reference image, placing only the clean portrait on a pure white studio background (#FFFFFF) with airy Unity studio lighting. [If 3rd ref swaps hairstyle and original cover wears headwear: Remove original headwear.] Apply the iris style and shading from the second reference image with [exact left/right iris colors, heterochromia setup if any, pupil shape, specular highlights, and motif]. [If 3rd ref provided: Match the front bangs and side hair framing from the third reference image.] Place only a tiny minimal grey label "[Eye A]" centered at the top. Crisp close-up 3D Unity lilToon render with glossy multi-layered anime eyes.
```

---

## 三、无生图能力宿主优雅降级（Lookboard + 提示词包）

当当前运行宿主无内置图片编辑能力时：
1. 调用 `python scripts/compose_images.py lookboard --items-json <spec.json> --out <out>/lookboard.png` 将 `front_full.png` 与选定的真实 BOOTH 衣装/发型/眼瞳/配饰商品图拼成单张高清 **组合 Lookboard PNG** 展示给用户；
2. 同时输出已填好具体单品细节与本地图片路径的 **Grounded Try-On 英文提示词包**，供用户一键粘贴到外部生图工具（Gemini / Nano Banana 等）预览。
