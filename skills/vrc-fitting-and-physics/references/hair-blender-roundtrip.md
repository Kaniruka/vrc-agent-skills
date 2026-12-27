# Unity ↔ Blender 发型局部改模闭环（穿模修整、补鬓角发束与无损回灌）

用于对 VRChat 角色既有发型（配合精灵耳等 BlendShape）在 Blender 中做局部防穿模修整、补建薄面贴脸发束，并无损回灌回 Unity（完整保留原发型的 BlendShape、骨骼权重、UV、PhysBone 与零额外显存）。共享 Unity/MCP 底座约束遵从 [`../../vrc-unity-core/SKILL.md`](../../vrc-unity-core/SKILL.md)。

---

## 一、Unity ↔ Blender 坐标系与绕序映射（必验）

Unity（左手系：`+Z` 前、`+Y` 上、`+X` 角色右侧）与 Blender 默认前视图（右手系：`-Y` 前、`+Z` 上、`-X` 角色右侧）严格双向映射：

- **Unity → Blender**：`(bx, by, bz) = (-ux, -uz, uy)`
- **Blender → Unity**：`(ux, uy, uz) = (-bx, bz, -by)`
- **三角面绕序必须反转**：导出或回灌跨左右手系网格时，每个三角形 `(a, b, c)` 改为 `(a, c, b)`，防止 `Head` / 脸颊法线朝内导致基于法线的贴面偏移把发束反向推入头部。
- **开场法线自检断言**：载入 `Head` 灰模后立即检查侧脸（如右颊 `x < 0`）面法线分量 `normal.x < 0`；不满足则重算外法线再建模。

**完成判据**：`Head` 与原发型在 Blender 中朝向 `-Y`、头顶 `+Z`，右颊外法线 `normal.x < 0`，与 Unity 原模型重合误差 `< 0.1 mm`。

---

## 二、局部调整既有发件（修穿模 / 衔接）

调整原版侧发、后发、编发等既有网格时优先保形，避免整段平移或粗暴拉伸：

1. **绕自然支点纯旋转优先（如扎发口 / 发根）**：
   - 当发束穿模精灵耳时，先按径向分层查看耳朵实际 `|X|`–`Y` 边界——精灵耳通常仅在远端耳尖（大 `|X|`）向后伸出，耳根后方与头骨间留有充足空间。
   - 以底端衔接圈重心（动态计算 `z_min = min(v.z)`，避免硬编码绝对高度）为轴心，用平滑权重过渡带（约 `20 mm`）绕局部横轴做刚性旋转，使发束自然贴于耳根后侧，再配合 `5–11 mm` 向头骨轻收。
   - **底端锁定与保长校验**：衔接区顶点最大位移 `< 1 mm`（锁死在发带/扎口接缝），统计全部边长比 `len_new / len_orig`——要求中位数 `p50 ≈ 0.95–1.05`、`p95 ≤ 1.10`，杜绝过度拉伸变形。
2. **局部 BVH 清零残余穿模**：
   - 旋转到位后，针对耳朵局部 BVH 对命中面及其 1–2 环邻域做小步迭代推离（同步乘底端锁定权重），直至 `remaining_overlaps == 0`。

**完成判据**：全部发型部件对耳朵 BVH 交叠数为 `0`，接缝锚点位移 `< 1 mm`，边长比 `p50` 落在 `0.95–1.05`。

---

## 三、补建贴脸鬓角发束（形态、重力、UV 与双面导出）

1. **造型与重力物理**：
   - 在颧骨/脸颊段贴合 `Head` 外表保留 `1.5–3 mm` 间距；**越过下颌线后切回纯重力垂直下垂（`-Z`）**，仅在发梢做柔和收尖与微弧，配合 `Head` + `Body_Base`（颈部/锁骨）双 BVH 避障，避免沿领口或围巾斜面把发束直线拉向半空。
2. **零新增显存与发丝 UV 选区**：
   - 直接复用原发型材质（`<原发型材质>.mat`），确保 `0` 额外显存；先核查材质的 `_AlphaMask` 不透明安全区（全白区域）与 `_Cull` 模式。
   - **切片放大选 UV**：在原发丝主贴图（`<原发丝主贴图>.png`）上导出局部放大图并标注 `u` 刻度，将每束新发片的 UV 严格落在细密发丝条带内部，绕开条带间的暗色沟槽（gutter）与空白稀疏区。
3. **Blender 可编辑源文件 vs Unity 双面导出**：
   - Blender 源 `.blend` 保持开放单层四边面、保留未应用的 `SUBSURF`（`levels = 1`），并用 BVH 交叠检测（或已安装的外部头发拓扑检查工具）验证笼模/视图/渲染细分级别均满足 `0` 自交、`0` 互穿、`0` 穿头。
   - 若目标 Unity 材质为 `lilToon` 默认背面剔除（`_Cull = 2`），仅在导出 Unity 网格阶段生成带 `0.25 mm` 法向偏移与反转绕序的背面层，保证各视角不透空且不破坏 Blender 可编辑源网格。

**完成判据**：拓扑与 BVH 检出 `0` 穿插；Unity 侧视图下颌以下发梢自然垂落、发丝密度与原版一致、无暗沟串色与背面透空。

---

## 四、无损回灌 Unity（保 BlendShape / 权重 / GUID）与补发束绑骨物理

1. **原版改形网格无损回灌**：
   - 核验静息骨骼变换无旋转误差后，将 Blender 导出的世界坐标增量 `worldDelta` 乘以 `worldToLocal = (bones[0].localToWorldMatrix * bindposes[0]).inverse` 叠加到复制自原版发件网格的顶点上，随后 `RecalculateNormals / Tangents / Bounds`。
   - **原地覆写保 GUID**：更新已存在的自定义网格（`<自定义发件>_Mesh.asset`）时，调用 `dstMesh.Clear()` 后逐项回填顶点、骨骼权重、Bindposes、UV 与全部 BlendShape 帧，再 `EditorUtility.SetDirty` + `AssetDatabase.SaveAssets()`——所有关联 Prefab 与 Variant 自动同步生效。
   - **动态定位当前激活发型**：脚本查找场景发型根节点时按关键词匹配当前 `activeInHierarchy` 的发型对象，避免硬编码旧 Prefab 名称导致切换变体后空引用。
2. **新增贴脸发束骨骼与轻物理基线**：
   - 在 `Armature/Hair Root` 下左右对称各建 2 节沿重力向下（`-Y`）的短骨链（如 `CheekLock.R` → `CheekLock.R.001`，`CheekLock.L` → `CheekLock.L.001`）：发根及脸颊上半段 `100%` 绑 `Hair Root`（锁死贴脸不穿脸），下颌线以下平滑过渡至短骨链。
   - 挂载轻限位 `VRCPhysBone` 参考基线：`pull = 0.42`、`spring = 0.25`、`stiffness = 0.65`、`immobile = 0.55`、`gravity = 0.02`、`limitType = Angle`、`maxAngleX = 14`，并绑定头部 `Hair Collider`。

**完成判据**：原版网格与原始 FBX/Prefab SHA256 一字未改；改形网格 BlendShape 数与原版一致；交付摘要明确列出新增骨骼名、父节点、`VRCPhysBone` 参数与碰撞体状态。

---

## 五、视觉验收门禁（剥离对照图与真材质近景）

1. **剥离对照图（Isolation Shot）**：
   - 使用 [`../../vrc-unity-core/scripts/capture_avatar_views.cs`](../../vrc-unity-core/scripts/capture_avatar_views.cs) 的 `tempHidePartNames` 能力，在 `try/finally` 中临时隐藏外层遮挡件：修耳后编发时隐藏外层侧发拍正侧与后斜 3/4 近景；补贴脸鬓角时隐藏围巾/高领拍裸侧视图，直观看清底层发束走势、扎发口衔接与下颌以下重力曲线。
2. **先真材质抽检再批量落盘**：
   - 灰模定大形后、批量生成多变体前，先在 Unity 真材质下拍近景核验发丝线密度、UV 暗沟与 `_Cull = 2` 双面遮挡。
3. **同原点多角色隔离**：
   - 离屏抓拍前在 `try/finally` 中自动暂隐场景内除目标角色与灯光外的其余激活根物体（已内置于 `capture_avatar_views.cs`），防止同原点对比角色遮挡后视图。

---

## 六、Blender 3.6 LTS 与跨端脚本高频避坑

- **无头安全启动参数**：使用 `--background --factory-startup --disable-autoexec --python-exit-code 1` 隔离前台 Blender GUI 与自动脚本执行。
- **JSON UTF-8 BOM**：Unity C# 默认写出带 BOM 的 UTF-8 文件，Python 读取时统一使用 `open(..., encoding="utf-8-sig")`。
- **`mathutils.Vector` 进集合**：去重前调用 `v.freeze()` 或转为元组，不可直接加入 `set`。
- **Blender 3.6 UV 渲染激活属性**：设为当前渲染 UV 层应操作具体层对象的 `uv_layer.active_render = True`（而非 `mesh.uv_layers.active_render`）。
- **外部检查报告不覆盖**：部分外部拓扑检查脚本拒绝覆写已存在的报告 JSON，重跑前先清理旧报告或换用新输出文件名。
