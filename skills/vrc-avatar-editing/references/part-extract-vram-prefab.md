# 跨角色拆件、UV 切割重排压缩显存与独立 MA Prefab 制作

用于将现有 VRChat 角色身上的某一部件（如骨头尾巴、配饰、角、翅膀、围巾等）从全身 FBX 与大尺寸图集中剥离，重排 UV 压低显存、制作单材质跨角色即拖即用的 **Modular Avatar Prefab**，并支持无冲突离线打包 `.unitypackage`。

---

## 六步标准拆件与压显存流程

### 第 1 步：实测审计部件（骨骼、物理、UV 岛、三角形内像素与显存）

运行 [`scripts/audit_part_vram_uv.cs`](../scripts/audit_part_vram_uv.cs)（在顶部填源角色/FBX 与目标 SMR 名），逐项核查：

1. **骨骼与权重**：统计所有权重大于 `0.0001` 的有效骨骼索引（常见全身 FBX 有 300+ 根骨骼，单个配件实际只用到十几根），识别尾根/接口处混入躯干（`Hips` / `Spine` / `Head`）的少量锚点顶点。
2. **关联物理与动画**：扫描源角色上所有引用该部件或其骨骼的 `VRCPhysBone`、`VRCPhysBoneCollider` 与 `AnimationClip`（找出需要保留的动骨参数、需清理的跨躯干碰撞体引用、以及仅服务原角色的反向碰撞体）。
3. **精确三角形内像素审计（核心）**：对目标 SMR 的每个连通 UV 区域，在源 PNG 原始分辨率上**按网格三角形重心坐标光栅化精确覆盖遮罩**，再统计每张材质贴图（主贴图、法线、透明遮罩、金属/MatCap 遮罩、边缘光遮罩）在**三角形内部像素**的 `min / max / mean / activePx`：
   - 仅看矩形包围盒会被紧邻的衣服 UV 岛污染（误把裙子法线或金属高光当成配件细节）；必须以三角形内像素为准。
   - **纯白不透明 AlphaMask（全 `255`）** → 切不透明 Shader 并移除 `_AlphaMask`。
   - **纯平法线 `(127,127,255)` 或仅边缘杂色串入** → 关闭 `_UseBumpMap = 0` 并移除 `_BumpMap`。
   - **恒定灰度遮罩（如 `_RimColorTex` 全为 `137/255`）** → 移除贴图，把 `v / 255f` 直接乘入对应标量颜色（如 `_RimColor`）。
   - **全黑或极弱无效遮罩（如金属/MatCap 仅占极小面积且实拍不可见）** → 关闭对应开关并移除遮罩与 MatCap，追求单材质单贴图；若确有肉眼可见的局部高光，再配极小尺寸（如 `64×32` / `128×128`）独立遮罩。

**完成判据**：所有有效骨骼索引全部落账、全部 UV 区域边界已测出、源材质每张贴图均依据三角形内像素明确归类为「重排保留 / 烘焙为标量 / 剔除」。

---

### 第 2 步：提取独立网格、裁剪骨架并重设枢轴

1. **定枢轴点 `pivotWorld`**：取部件与躯干交界处（如锚点封口顶点的中线中心，X 归零对齐角色中轴）作为新网格的 `(0, 0, 0)`，确保后续挂到不同身高/体型角色时，移动、旋转、缩放都绕**附着根部**发生，而不是绕地面原点飞出。
2. **裁剪骨骼并合并躯干锚点**：
   - 建立旧索引 → 新索引映射：`0 = <Part>_Root`（静态根骨，位于新局部原点），`1..N = 部件自身骨链`。
   - 将原网格上绑定到躯干骨（如 `Hips` / `Spine`）的锚点顶点权重合并归一化到新骨骼 `0`（`<Part>_Root`），其余顶点保持原始权重比例映射至 `1..N`。断言 `unmappedWeights == 0`。
3. **平移顶点与重算 `bindposes`**：
   - 新顶点 `v_new = v_orig - pivotWorld`（保持法线、切线、三角形、Submesh、BlendShape 原样复制；先核对源 SMR 在场景处于身份变换且 `origBone.worldToLocalMatrix * origSMR.localToWorldMatrix` 与原 `bindposes` 误差 `< 1e-4`）。
   - 搭建新骨骼链：`<Part>_Root` 置零，首节骨取 `localPos = origFirst.position - pivotWorld` 与 `localRot = origFirst.rotation`（世界姿态），后续子骨原样保留 `localPosition / localRotation / localScale`。
   - 逐骨计算 `bindposes[k] = newBones[k].worldToLocalMatrix * newSMR.transform.localToWorldMatrix`，校验 `maxBindposeDiff < 1e-4`。
4. 保存为独立资产 `<OutFolder>/<Part>_Mesh.asset`（更新已有资产用 `EditorUtility.CopySerialized` 保留 GUID）。

**完成判据**：独立 `.asset` 网格无未映射权重、骨骼数精简为 `1 + 有效骨数`、枢轴位于附着根部、静息矩阵误差 `< 1e-4`。

---

### 第 3 步：切割重排 UV、BFS 扩边烘焙图集与单材质精简

1. **紧凑排布与重烘焙**：遵循 [`../../vrc-texture-opt/references/uv-repack-and-merge.md`](../../vrc-texture-opt/references/uv-repack-and-merge.md) §3.1 的 5 条通用硬约束（从纯净源 FBX 读取、禁止旋转 UV 岛、4×4 块对齐与 `≥ 16 px` 间距、单次 `O(N)` 一维队列 BFS Voronoi 扩边、`m_SavedProperties.m_TexEnvs` 清空隐藏槽位并保持 `Hidden/lilToonOutline` + `_OutlineTex` 复用）。
   - 分辨率按各 UV 区域原像素尺寸选最小 2 的幂次（非方图如 `1024×512` DXT1 仅 **0.42 MB**）；视觉主体保 1:1 清晰度，次要带状区 `3×1` 超采样抗锯齿。
   - 不透明模型贴图导入设 `alphaSource = None`、`mipmapEnabled = true`、`streamingMipmaps = true`、`maxTextureSize` 匹配长边（平滑渐变改用 `BC7` 无 Crunch）。
   - **彻底断联验收**：`renderQueue` 恢复 `-1` 并清残留 `RenderType`/`Queue` 标签，保证 `AssetDatabase.GetDependencies` 不再带出任何原 4K/2K 大贴图（如烟枪 `Tk_Pipe` 仅占 `UV4` 1.54%，重排 `512×512` 显存仅 `0.89 MB`）。

**完成判据**：`AssetDatabase.GetDependencies(prefabPath, true)` 显示材质数 = 1、无任何原版 4K/2K 贴图残留，且新贴图无黑边/串色。

---

### 第 4 步：组装自包含 Modular Avatar Prefab

推荐层级结构：

```text
<Part>_MA                         [MA Bone Proxy (AsChildAtRoot, matchScale=false)]
                                  [MA Menu Installer]
                                  [MA Menu Item (Toggle, isDefault=true, isSynced=true, isSaved=true)]
                                  [MA Object Toggle (m_inverted=true, Target=<Part>_Adjust, Active=false)]
└── <Part>_Adjust                 localPos = pivotWorld - origTargetBone.position, rot = identity, scale = 1
    ├── <Part>_Mesh               SkinnedMeshRenderer (rootBone=<Part>_Root, probeAnchor=<Part>_Root, 宽松 localBounds 如 2×2×2)
    └── <Part>_Root               Bone[0], local (0,0,0) identity
        └── <Bone_01>             Bone[1], VRCPhysBone (rootTransform=自身, colliders=[], ignoreTransforms=[])
            └── ... <Bone_N_end>
```

关键装配细则（全部为实测硬约束）：

| 组件 / 节点 | 正确配置 | 原因 |
| :--- | :--- | :--- |
| `MA Bone Proxy` + `<Part>_Adjust` | 根节点设 `AsChildAtRoot` 绑至对应 Humanoid 骨（如 `Spine` 或 `Hips`），偏移放在子物体 `<Part>_Adjust` | 拖入任意身高角色（成女/萝莉/Q版）瞬间自动吸附至正确骨位；因 `AsChildAtRoot` 在编辑模式会锁定根节点位置旋转，用户微调时选中 `<Part>_Adjust` 即可绕附着枢轴自由移动/旋转/缩放 |
| `VRCPhysBone` | 用 `ComponentUtility.CopyComponent / PasteComponentAsNew` 原样保留全部曲线，随后设 `rootTransform = 新首骨`、清空 `colliders` 与 `ignoreTransforms` | 保留原版动骨手感与角度限制曲线，消除指向源角色躯干的 Missing 引用；原部件上仅服务源角色头发的反向 `VRCPhysBoneCollider` 不予复制以省性能槽位 |
| `MA Object Toggle`（默认开启开关） | `m_inverted = true`，目标指向 `<Part>_Adjust`，`Active = false` | 场景中 `<Part>_Adjust` 默认激活；开启时反转条件不触发保持可见，关闭时反转触发把整个 `<Part>_Adjust` 置灰，连同 `VRCPhysBone` 一并停用省 CPU |
| `AvatarObjectReference`（独立 Prefab 必踩坑） | 同时写入非空 `Object.referencePath`（如 `"<Part>_MA/<Part>_Adjust"`）**与** `Object.targetObject = adjustGo` | MA 的 `AvatarObjectReference.Get()` 会先判 `string.IsNullOrEmpty(referencePath)` 才检查 `targetObject`；在角色外建 Prefab 若 `referencePath` 为空会导致开关静默失效 |
| `SkinnedMeshRenderer` | `probeAnchor = <Part>_Root`；`localBounds` 给足晃动余量（长尾用 `2×2×2`） | 目标角色无 `MA Mesh Settings` 时就近在附着骨位采样光照探针避免明暗割裂；有 `MA Mesh Settings` 时自动继承；大包围盒防止甩动或抓拍时被视锥裁剪 |

**完成判据**：`PrefabUtility.SaveAsPrefabAsset` 保存成功，回读 Prefab 确认 0 个 `null` 骨骼、0 个 Missing 动骨引用、MA 全部组件序列化字段齐全。

---

### 第 5 步：确定性 NDMF 编译验证 + 双图目视验收

1. **异身高角色 NDMF 构建测试**：在场景中临时克隆一个**与源角色身高不同**的角色，实例化新 Prefab 为其子物体，触发一次 `ModularAvatarBoneProxy.Update()` 确认自动吸附骨位，再对临时克隆体调用 `nadena.dev.ndmf.AvatarProcessor.ProcessAvatar` 验收：
   - 构建 0 异常；Prefab 成功重挂到目标角色 `Armature/.../<TargetBone>/<Part>_MA`；
   - 构建后 SMR 骨骼数完整且 `nullBones == 0`，`VRCPhysBone.rootTransform` 非空；
   - `expressionParameters` 新增预期 Bool 参数（`default=1, saved=True, synced=True`），`expressionsMenu` 含对应开关与图标，FX 控制器生成了指向**移动后完整路径**的 `m_IsActive = 1 / 0` 两条动画。
2. **弯曲蒙皮校验**：实例化独立副本并手动旋转中段骨骼（如 +35° / -25°），调用 `BakeMesh` 断言 `NaN / Infinity / 飞点` 数量为 0。
3. **并排近景对比图目检**：将源角色原部件（仅显示该部件）与新 Prefab 并排摆放，离屏渲染全身 + 近景特写图并用读图工具亲眼比对——专门检查**描边粗细、蝴蝶结/接缝纹理对齐、边缘光强度、弯曲处是否拉丝**。
4. **彻底清理**：删除全部 `_TEMP_*` 场景物体与临时截图，确认 Unity Console `error == 0`。

**完成判据**：NDMF 构建实测全绿、弯曲无飞点、并排近景肉眼无退化、临时物与 Console 均归零。

---

### 第 6 步（按需）：无冲突离线打包 `.unitypackage`

当需要将独立 Prefab 分发或导入其他工程（尤其当**另一个会话正在操作 Unity 编辑器**时），直接运行 [`scripts/export_unitypackage_offline.py`](../scripts/export_unitypackage_offline.py)，全程离线读取磁盘资产与 `.meta`，零 Unity API 调用、零并发冲突：

```powershell
python scripts/export_unitypackage_offline.py `
  --project "F:\alcom\project\bulid" `
  --out "F:\alcom\Wendy_BoneTail_MA.unitypackage" `
  --recurse `
  --scan-missing-dir "Assets/Kaerimichi/Wendy" `
  --assets `
    "Assets/Kaerimichi/Wendy/BoneTail_Prefab" `
    "Assets/Kaerimichi/Wendy/Animation/Expression/Icons/body/tail.png"
```

- 脚本以标准 `USTAR` `.tar.gz` 格式写入 `<guid>/pathname`、`<guid>/asset.meta`、`<guid>/asset`，自动扫描 `.prefab` / `.mat` 内部全部 YAML `guid:` 并核验：除 VPM 插件包（VRCSDK / Modular Avatar / lilToon，**排除在包外以防覆盖目标工程插件**）外，没有任何 `Assets/` 依赖遗漏。
- 完成后自动回读压缩包列出全部条目并确认完整性。

**完成判据**：`.unitypackage` 成功生成、所有内部 `Assets/` GUID 100% 闭环、不含 `Packages/` 冲突文件、回读校验通过。

---

## 高频踩坑速查表

| 现象 | 根因 | 正向做法 |
| :--- | :--- | :--- |
| 隐藏槽位残留旧大贴图、去透明丢描边、扩边超时 | 与 `vrc-texture-opt` 通用 UV 坑同源 | 详见 [`../../vrc-texture-opt/references/uv-repack-and-merge.md`](../../vrc-texture-opt/references/uv-repack-and-merge.md) §3.1（`m_TexEnvs` 清槽、`Hidden/lilToonOutline`、一维队列 BFS） |
| 独立 Prefab 里的 `MA Object Toggle` 编译后失效 | 角色外建 Prefab 时 `AvatarObjectReference.referencePath` 为空，触发 MA 早退返回 `null` | 始终同时序列化非空 `referencePath` 与 `targetObject` |
| 挂在反向缩放父物体（如 `Chibi_Mao/Toys=1.8182`）下编译后道具暴胀 1.87× | `ModularAvatarBoneProxy` 保留道具原世界缩放 `1.0`，未对齐目标手部缩放 `0.5335` | 校正子体型节点本地缩放并在 Play Mode 实测编译后世界缩放（同时保持嘴部烟雾等独立锚点原位） |
| 手持道具自定义 MA `Gesture` 层导致收起道具后正常手势被锁死 | `VRCFury` 将空 `Idle` 统一为 `WD=true`，压平右手原手势 | 给该层所有状态挂 `VRCAnimatorLayerControl`（`Idle=0` / 持物状态=`1`，`defaultWeight=0`），MA 会自动重映射层索引 |
| 菜单开关点关闭后物体不消失 | 物体在场景中默认激活，但 `MA Object Toggle` 错配成了 `m_inverted=false, Active=true` | 默认显示的物体配 `isDefault=true` + `m_inverted=true` + `Active=false` |
| 用 `GameObject.Find` 找不到源角色或部件 | 目标角色在场景中被取消勾选（未激活） | 网格与材质直接从磁盘 FBX/Prefab 资产加载（`AssetDatabase.LoadAllAssetsAtPath`），不依赖场景激活状态 |
