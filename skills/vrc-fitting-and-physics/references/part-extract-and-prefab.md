# 跨角色拆件、骨骼精简、独立 MA Prefab 制作与离线打包

用于将现有角色身上的某一部件（骨头尾巴、配饰、角、翅膀、烟枪等）从全身 FBX 与大图集中剥离，精简骨骼、压缩显存并制作为跨角色即拖即用的 **Modular Avatar Prefab**，按需无冲突离线打包 `.unitypackage`。

---

## 六步标准拆件与打包流程

### 第 1 步：实测审计部件（骨骼、物理、三角形内精确像素）
运行 [`../scripts/audit_part_vram_uv.cs`](../scripts/audit_part_vram_uv.cs)（未激活源角色直接按磁盘 Prefab/FBX 资产路径以 `AssetDatabase.LoadAssetAtPath` / `LoadAllAssetsAtPath` 加载，不依赖 `GameObject.Find`），逐项核查：
1. **有效骨骼**：统计权重大于 `0.0001` 的骨骼索引，识别接口处混入躯干（`Hips`/`Spine`/`Head`）的锚点顶点。
2. **关联物理与动画**：盘点需保留的 `VRCPhysBone` 参数、需清空的跨躯干碰撞体引用，以及仅服务原角色的反向碰撞体。
3. **三角形内精确像素审计**：在磁盘原 PNG 上按网格三角形重心坐标光栅化精确覆盖遮罩（避免矩形框被邻近衣服 UV 污染），据此决策贴图去留：
   - 纯白不透明 AlphaMask（全 `255`）→ 切不透明 Shader 并移除 `_AlphaMask`；
   - 纯平法线 `(127, 127, 255)` → 关 `_UseBumpMap` 并移除 `_BumpMap`；
   - 恒定灰度遮罩（如 `_RimColorTex` 恒为 `137/255`）→ 移入对应标量颜色并删贴图；
   - 极弱不可见金属/MatCap 遮罩 → 关闭对应层追求单材质单贴图。

**完成判据**：有效骨骼、UV 岛与每张贴图去留归类全部落账。

### 第 2 步：提取独立网格、裁剪骨架与重设枢轴
1. **定附着枢轴 `pivotWorld`**：取部件与躯干交界锚点中线中心（X 归零），使跨身高角色移动/旋转/缩放都绕附着根部发生。
2. **裁剪骨骼并归并锚点**：映射 `0 = <Part>_Root`、`1..N = 部件骨链`，将躯干锚点权重归并归一化至 `0`，断言 `unmappedWeights == 0`。
3. **平移顶点与重算 `bindposes`**：`v_new = v_orig - pivotWorld`（保留法线、切线、Submesh、BlendShape）；逐骨重算 `bindposes[k] = newBones[k].worldToLocalMatrix * newSMR.transform.localToWorldMatrix`，断言 `maxBindposeDiff < 1e-4`。
4. 保存为独立 `.asset`（更新既有资产用 `EditorUtility.CopySerialized` 保留 GUID）。

**完成判据**：独立网格无未映射权重、骨骼数精简为 `1 + 有效骨数`、`maxBindposeDiff < 1e-4`。

### 第 3 步：UV 重排、BFS 扩边烘焙与彻底断联
- 遵循 [`../../vrc-texture-opt/references/uv-repack-and-merge.md`](../../vrc-texture-opt/references/uv-repack-and-merge.md) §3.1（纯净源 FBX、不旋转 UV 岛、4×4 块对齐与 `≥ 16 px` 间距、单次 `O(N)` 一维队列 BFS 扩边、清空 `m_SavedProperties.m_TexEnvs` 隐藏槽位、保留 `Hidden/lilToonOutline` + `_OutlineTex` 复用）。
- 选最小 2 的幂次分辨率（如 `1024×512` DXT1 仅 `0.42 MB`），`renderQueue` 恢复 `-1` 并清残留标签，断言 `AssetDatabase.GetDependencies(prefabPath, true)` 材质数 = 1 且无原 4K/2K 贴图残留。

**完成判据**：Prefab 依赖树单材质且零原大贴图残留。

### 第 4 步：组装自包含 Modular Avatar Prefab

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

| 组件 / 节点 | 精确配置 | 原因 |
| :--- | :--- | :--- |
| `MA Bone Proxy` + `<Part>_Adjust` | 根挂 `AsChildAtRoot`，偏移放子物体 `<Part>_Adjust` | 跨身高角色自动吸附骨位，且用户可自由选中 `<Part>_Adjust` 绕附着枢轴微调 |
| `VRCPhysBone` | `CopyComponent` / `PasteComponentAsNew` 保留曲线，重指 `rootTransform`，清空 `colliders` / `ignoreTransforms` | 保留原手感并清除跨角色 Missing 引用 |
| `MA Object Toggle` | 默认显示项配 `m_inverted = true`、`Active = false` 指向 `<Part>_Adjust` | 关闭时连同 `VRCPhysBone` 一并停用省 CPU；同时写入非空 `Object.referencePath` 与 `Object.targetObject` 防独立 Prefab 开关静默失效 |
| `SkinnedMeshRenderer` | `probeAnchor = <Part>_Root`、宽松 `localBounds` | 无 `MA Mesh Settings` 时就近采光照探针，大包围盒防甩动裁剪 |

**完成判据**：`PrefabUtility.SaveAsPrefabAsset` 后回读确认 0 `null` 骨骼、0 Missing 动骨引用、MA 字段齐全。

### 第 5 步：异身高角色 NDMF 编译验证与双图目检
1. 克隆异身高角色实例化 Prefab，触发 `ModularAvatarBoneProxy.Update()` 并跑内存 `AvatarProcessor.ProcessAvatar` 确认重挂路径、完整骨骼、`nullBones == 0`、参数（Bool 默认 1）、菜单与编译后 FX 动画路径全对；挂载在反向缩放容器下的道具额外按 `vrc-unity-core` 校验编译态世界缩放。
2. 旋转中段骨骼 `+35° / -25°` 跑 `BakeMesh` 断言 0 `NaN/Infinity`/飞点；将原件与新 Prefab 并排渲染全身与近景，目检描边、接缝纹理、边缘光与弯曲顺滑度；清理临时物体并核查 Console `error == 0`。

**完成判据**：NDMF 编译全绿、弯曲无飞点、并排近景目检通过、临时物体清零。

### 第 6 步（按需）：无冲突离线打包 `.unitypackage`
运行 [`../scripts/export_unitypackage_offline.py`](../scripts/export_unitypackage_offline.py)（零 Unity 调用，自动生成 USTAR `.tar.gz` 并核查内部 `Assets/` GUID 完整性，排除 VPM `Packages/`）：

```powershell
python scripts/export_unitypackage_offline.py `
  --project "<unity_project_root>" `
  --out "<output_dir>/<Part>_MA.unitypackage" `
  --recurse `
  --scan-missing-dir "Assets/<Author>/<Avatar>" `
  --assets "Assets/<Author>/<Avatar>/<Part>_Prefab"
```

**完成判据**：`.unitypackage` 生成且内部 `Assets/` GUID 100% 闭环、不含 `Packages/` 冲突文件。
