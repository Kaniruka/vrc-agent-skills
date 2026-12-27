# UV 切割重排、单品合图与 lilToon 实测指南

本文件对应主流程阶段 2 与阶段 4：当角色存在「大贴图极低 UV 填充」「同单品多碎材质球」「大画幅内仅局部条带有效」时，在**保持 1:1 或接近 1:1 有效像素密度**的前提下大幅压缩显存与材质槽位。

---

## 1. 风险分级门禁（从安全到高危，严格按级选用）

| 级别 | 手段 | 是否改网格 UV | 适用场景 | 风险与验收要求 |
| :--- | :--- | :---: | :--- | :--- |
| **安全级 S1** | **受控 ST 裁剪 / 半画幅叠层** | 否（100% 保护 BlendShape） | 眼色变体半画幅叠层（`_Main2ndTex` + ≥4 px 透明护边）、无 Mipmap 叠加层，或经 `uvBbox <= 100%` + `MainTex Clamp` + 远/近/斜角/口腔全视角验证的局部条带 | **零网格风险**；裁剪前必查 §2 lilToon `_ST` 与采样器共享规则，上下留 ≥4 px 纯黑/全透明护边；**禁止套用于开启 Mipmap 的全脸窄条带 MatCap/自发光遮罩（见 H0）** |
| **安全级 S2** | **纯轴向半画幅裁剪** | 线性缩放（不拆岛） | 仅用上半张或左半张的独立衣物（如打底裤 `V ∈ [0.49, 1.0]`） | **近零风险**；独立克隆网格后线性重映射至 `1024×512` 等 2 的幂次非方图，1:1 原密度显存直接砍半 |
| **安全级 S3** | **整图象限合并材质球** | 整体缩放入象限（不拆岛） | 同单品内多套小金属/配饰材质（如怀表 + 放大镜 + 纽扣 + 领尖 + 纯金 5 合 1） | **低风险高收益**；各材质原 `[0..1]` 完整缩入 `1024×1024` 四象限（1:1 保留 512/256 原清），砍材质槽位立竿见影 |
| **安全级 S4** | **主体 UV 不动 + 空白缝隙塞入合图** | 仅重排小配件，主体零改动 | 同一单品内「1 个大主件（如鞋袜 2K，空白占 35%+）+ 若干低填充小件（颈圈 14%、腿环 6%、金属扣）」 | **低风险**；光栅化主件占据网格并膨胀 ≥16 px 安全边，在空闲矩形自动塞入小件，**1 个材质球统管全单品** |
| **高危级 H0（慎用）** | **开 Mipmap 的全脸窄条带 ST+Clamp 遮罩裁剪** | 否（不动网格） | 开启 Mipmap 的全脸眼部 MatCap / 自发光窄条带遮罩（`_MatCapBlendMask`、`_MatCap2ndBlendMask`、`_Emission2ndMap`） | **Mipmap + Clamp 渗漏陷阱**：拉远或斜角降到 Mip 3–6 时，白色眼罩会穿透护边混成非零灰，经 `Clamp` 无限拉伸铺满眼眶、脸颊与舌头！此类全脸稀疏遮罩优先保留全 `[0..1]` 降尺至 `1024/512` `Default + DXT1`；确需尝试须单列确认并补验远距/斜角/张口视角 |
| **高危级 H1** | **复杂多 Mesh 拆岛紧凑重排** | 全量按岛重排 | 头发多发束（100+ 独立小岛）或废弃大半画布的大服装 | **高风险**；高频针织毛衣/含凹形大岛服装慎用，必须获用户单列确认，严格按 §3 执行且改完即单点拍图验收 |

---

## 2. lilToon 源码实测 `_ST` 与通道陷阱

基于 `Packages/jp.lilxyzw.liltoon/Shader/Includes/lil_common_frag.hlsl` 实测结论（动任何 ST 裁剪或单通道压缩前必核对）：

| lilToon 属性槽 | 是否支持独立 `_ST` | 采样通道 | 安全优化写法 |
| :--- | :---: | :---: | :--- |
| `_Main3rdTex`（如星星眼） | **支持** (`LIL_GET_SUBTEX`) | RGBA | 符合 S1 门禁时可窄条带 ST 裁剪（`Clamp` + ≥4 px 透明护边 + `BC7`；若开启 Mipmap 须补验远距/斜角无边缘渗漏），不动面部网格 |
| `_Main3rdBlendMask` | **不支持**（直接采 `fd.uvMain`） | `.r` | **不可做 ST 裁剪**；保留全 `[0..1]` 降尺至 `1024`/`512` DXT1 |
| `_MatCapBlendMask` | **支持** (`LIL_SAMPLE_2D_ST`，注：`lts.shader` 标 `[NoScaleOffset]` 故 Inspector 不显 ST 框) | **`.rgb`** | **优先保留全 `[0..1]` 降尺至 `1024/512` `Default + DXT1`**（**禁 `SingleChannel BC4`** 否则丢 G/B 变纯红；开 Mipmap 时做窄条带 ST+Clamp 属 **H0 高危**，易在远距/斜角 Mip 3–6 渗漏铺满全脸与口腔） |
| `_MatCap2ndBlendMask` | **支持** (`LIL_SAMPLE_2D_ST`，同上 `[NoScaleOffset]`) | **`.rgb`** | 同上：优先保留全 `[0..1]` 降尺 `Default + DXT1`（开 Mipmap 窄条带 ST+Clamp 属 **H0 高危**，且共用 `sampler_MainTex` 需兼顾下文 `uvBbox` 门禁） |
| `_Emission2ndMap` | **支持** (`LIL_SAMPLE_2D_ST`) | RGB | 优先保留全 `[0..1]` 降尺 `DXT1`；开 Mipmap 做窄条带 ST+Clamp 属 **H0 高危**（易在远距/斜角渗出全脸泛光），须经远距/斜角/口腔实拍确认 |
| `_RimColorTex` / `_ReflectionColorTex` | — | **RGBA** | 先查原 PNG 是否有 `Alpha < 255`（如脖颈淡出）；有 Alpha 留 `BC7` |

**ST 变换公式（仅裁 V 轴区间 `[vMin, vMax]` 为例）**：
- `scaleY = 1 / (vMax - vMin)`，`offsetY = -vMin * scaleY`；
- 烘焙目标图顶部与底部各强制写入 ≥2 px（推荐 4 px）全零像素（RGB=0，带 Alpha 时 A=0），保证区间外严格采样为零不串色。
- **横向滚动贴图保 U 轴**：类似 `_Main3rdTex` 云层/流光（如 `ciel-eyes_shinano.png` `2048×512 DXT1`），设 **`wrapModeU = Repeat` / `wrapModeV = Clamp`**，既减半 V 显存又保留横向滚动。
- **lilToon 采样器共享与 `uvBbox` 门禁（Shinano 实测）**：`_GlitterColorTex` 与 `_MatCap2ndBlendMask` 共用 `sampler_MainTex` 的寻址模式——裁剪遮罩后必须确认网格 UV 全在 `[0, 1]` 内，再同步把 `_MainTex` 设为 `Clamp`，否则亮片/高光会从 `Repeat` 边缘溢到睫毛；反之，若部件存在 **`uvBbox > 100%`**（如 `ROSA` 的 `Ribbon acc`），放弃 `MainTex Clamp` 与遮罩裁剪，只做分辨率与格式优化。
- **眼色变体 S1 半画幅叠层法（Mao 实测）**：当眼部网格仅占下半/上半条带（如 `V ∈ [0.460, 0.990]`），复用原 `body.png` 于 `_MainTex`，将眼色变体裁为 `2048×1024 BC7`（`Clamp` + 4 px 透明护边）挂进 `_Main2ndTex` + `_EmissionMap`，单张省一半显存（`10.67 → 5.33 MB`）；跨工程迁移此类 `.mat` 时须同时保留 `body.png` 与半画幅图两个引用。

**降尺前先做两项零损减法**（比降分辨率收益更干净）：
1. **清理隐藏僵尸槽位**：妆容/替换材质（如 `CoolMakeup`）常在 `_BaseMap` / `_BaseColorMap` / `_OutlineTex` 残留旧底图，统一同步或置 `null`（Mao 实测直省 `10.67 MB`，`pct>8 = 0.00000%`）。
2. **无损重复贴图合并**：排查内容相同的法线/色图副本（如 `UV3_Normal` 3→1、`3.Black` 2→1），合并引用（Mao 实测直省 `12.00 MB`）。

**眼部合成色彩空间、`sRGB` 与渲染队列**：已收敛至 [`../../vrc-shading-and-color/references/liltoon-skin-and-eyes.md`](../../vrc-shading-and-color/references/liltoon-skin-and-eyes.md) §7（Linear 空间合成、查原 `.meta` `sRGBTexture`、保存后直读 YAML `m_CustomRenderQueue: 2450`）。

---

## 3. 安全级合图与高危拆岛实现规范

### 3.1 通用 5 条硬约束（违反即出画质事故）

1. **永远从原始 FBX / Prefab 读取纯净源网格**（`AssetDatabase.LoadAllAssetsAtPath`），保证脚本可幂等重跑，避免反复叠加映射或与 NDMF Preview 缓存错位。
2. **禁止旋转 UV 岛（`rotation = false`）**：仅做平移与等比缩放，数学保证原 FBX 切线 `mesh.tangents` 方向 100% 恒等不变，彻底杜绝法线贴图明暗翻转。
3. **像素坐标 4×4 块对齐与安全间距**：每个目标矩形的 `x, y, w, h` 均为 4 的倍数（对齐 DXT/BC 块边界），岛间留 ≥8–12 px 间距。
4. **单次 O(N) BFS Voronoi 全图扩边**：用一维定长数组队列 `int[] queue = new int[DW * DH]` 执行一次 8 邻域 BFS 填满所有空白像素（4096×2048 耗时 <0.5s），彻底消除 Mipmap 黑边渗色。
5. **彻底断联隐藏贴图槽位**：新材质球必须遍历 `SerializedObject(mat)` 的 `m_SavedProperties.m_TexEnvs`，同步更新 `_BaseMap` / `_BaseColorMap` / `_OutlineTex` 并将所有已关闭功能的旧贴图置 `null`（lilToon 保留描边时需保持 `Hidden/lilToonOutline` 并让 `_OutlineTex` 复用 `_MainTex`）。

### 3.2 高危级 H1 拆岛专用防护（防毛衣凹槽拉丝）

1. **Union-Find 连通岛 ID 直接映射顶点**：按三角形连通分量求出每个顶点的精确 `islandId` 并查表映射到对应 `(srcRect, dstRect)`；**严禁用 `bbox.Overlaps` 强行粘连凹槽岛，严禁用 `bbox.Contains(centroid)` 归属顶点**（否则 U 形/T 形大岛凹槽内的小岛会被错拉出黑条）。
2. **精确三角形重心光栅化填色**：遍历重映射后的每个三角形，只光栅化三角形内部像素（重心容差 `-0.02f`，采样原图时将重心权重钳回 `[0, 1]` 并对 UV 做 `Repeat` 包装），再执行 BFS 扩边。**严禁整块矩形直接 blit**（会把凹槽外黑底盖进目标图）。
3. **规避 NDMF Preview 原地缓存错套**：重做失败网格时优先新建独立文件名资产并显式重赋 `smr.sharedMesh`，或重新触发一次场景刷新后再拍图验差。
4. **多 SubMesh 网格防串顶**：若同一网格不同 SubMesh 使用不同材质（如衣身 + 金属扣），先校验两 SubMesh 顶点集合是否相交，严禁把 SubMesh B 的顶点误按 SubMesh A 的图集重映射。

### 3.3 同单品多材质合并核验表（防 MatCap 串台）

合并多个材质球前，逐项比对以下字段：

1. **Shader 变体兼容**：全部为不透明 `lilToon` / `Hidden/lilToonOutline`（透明、Refraction、Gem、Fur 独立保留，不强行并入不透明材质）。
2. **双层 MatCap 分配**：lilToon 天然支持 `_MatCapTex`（Layer 1）与 `_MatCap2ndTex`（Layer 2）各带独立 Mask——例如将银色金属扣放 Layer 2、哑光金属放 Layer 1，非金属区域 Mask 填黑即可 1 材质共存多种金属质感。
3. **MatCap 象限互斥核查（怀表表盘血的教训）**：若材质 A 用 `_MatCap2ndTex = null`（纯白提亮，如怀表白色表盘）而材质 B 用 `_MatCap2ndTex = 深色图`（如黑心纽扣），合并时必须检查共享的 `_MatCap2ndTex` 是否会污染材质 A 象限——若冲突，保留主视觉件的 MatCap 贴图并将次要件对应象限的 `_MatCap2ndBlendMask` 置黑（必要时把次要件暗度直接烘焙进主贴图）。
4. **SubMesh 折叠**：当一个网格上所有 SubMesh 合并后均指向同一新材质球时，将其三角形合并为单 SubMesh（`subMeshCount = 1`），直接减少 VRChat `materialCount` 槽位。

---

## 4. 工程执行防超时规范（Unity MCP）

- 单次 `execute_code` 避免同时执行“多张 4K PNG 像素烘焙 + 多次 BC7 同步 `SaveAndReimport`”（易触碰 30s MCP 超时）。
- **标准拆步**：
  - **步骤 A（纯写盘 + 建网格）**：读盘 PNG → 光栅化 + BFS → `File.WriteAllBytes` 写出全部 PNG + `CreateAsset` 生成独立网格（通常 5–12s）。
  - **步骤 B（批导入 + 绑定）**：`AssetDatabase.Refresh()` → `StartAssetEditing() / StopAssetEditing()` 批写 `TextureImporter` → 创建/更新独立材质球 → 绑定到目标 Renderer（通常 4–8s）。
- 删除废弃草稿资产优先使用 MCP 原生 `manage_asset(action="delete")`，避免触发 `execute_code` 安全拦截。
