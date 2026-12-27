---
name: vrc-fitting-and-physics
description: VRChat 服装/发型穿模与局部改模、Blender/MMD 整模移植（Humanoid Rig/追视眼）、PhysBone 与可缩放道具特效调优，以及跨角色拆件制独立 MA Prefab 与离线打包（Blender + Unity MCP）。
---

# VRChat 穿模、动骨碰撞、跨素体/整模适配与拆件打包

面向 **Blender 3.6 LTS+（跨素体 `MMD Tools` + 纯 C++ `Robust Weight Transfer v1.2.0` 管线推荐 5.3+）+ Unity（Modular Avatar / NDMF / AAO / `VRCPhysBone`）** 的服装、发型、整模移植与配件贴合闭环。共享 Unity/MCP 底座约束（隔离、单份备份、CodeDom、Console、保存门禁）遵从 [`vrc-unity-core`](../vrc-unity-core/SKILL.md)。

## 按需加载的知识库与脚本

- **穿模几何拟合、Blender/PMX 跨素体移植（UV 锁缝、运行态权重、Kabsch 刚性扣具、发丝/振袖 $C^\infty$ 映射、法线 Z 重构与 ILM 解码）** → 读 [`references/clipping-and-blender-fitting.md`](references/clipping-and-blender-fitting.md)
- **Blender/MMD 整模无损导出、Humanoid `skeleton` 清洁重建、外部烘焙 Avatar 同步、类追视眼双层锁定与 Play Mode 四态压测** → 读 [`references/humanoid-rig-and-porting.md`](references/humanoid-rig-and-porting.md)
- **Unity ↔ Blender 发型局部改模（绕支点修精灵耳穿模、补重力贴脸鬓角、无损回灌保 BlendShape 与剥离对照图）** → 读 [`references/hair-blender-roundtrip.md`](references/hair-blender-roundtrip.md)
- **PhysBone 动骨与碰撞体调优（防飞四杠杆、按链深限角、枢轴跷跷板、解耦碰撞体与冷启动 `BakeMesh` 穿模探针）** → 读 [`references/physbones-and-colliders.md`](references/physbones-and-colliders.md)
- **可缩放道具 / 武器 VFX（`ParticleSystem` 丝带取代 `TrailRenderer`、`Hierarchy` 缩放、Shader 乘法防方片与世界地板 Raycast 兜底）** → 读 [`references/prop-vfx-and-scaling.md`](references/prop-vfx-and-scaling.md)
- **跨角色拆配件、骨骼精简、独立 MA Prefab 制作与离线打包 `.unitypackage`** → 读 [`references/part-extract-and-prefab.md`](references/part-extract-and-prefab.md)
- **一键体检 Humanoid 骨架偏差与直立度、FX 静音层、类追视眼双层锁眼与 PhysBone 静态红线** → 运行 [`scripts/audit_rig_fx_physbones.cs`](scripts/audit_rig_fx_physbones.cs)
- **一键核查/同步解包 Prefab 骨骼与 FBX `bindposes` 漂移（`0.00 mm` 门禁）** → 运行 [`scripts/audit_bindpose_drift.cs`](scripts/audit_bindpose_drift.cs)
- **只读审计拆件目标的有效骨骼、UV 连通岛与三角形内精确像素** → 运行 [`scripts/audit_part_vram_uv.cs`](scripts/audit_part_vram_uv.cs)
- **零 Unity 冲突离线打包 `.unitypackage`（自动校验内部 `Assets/` GUID 闭环）** → 运行 [`scripts/export_unitypackage_offline.py`](scripts/export_unitypackage_offline.py)

---

## 核心工作节奏：Single-Region Deep Loop

每次只锁定 **1 个解剖区域**（如胸衣 / 下装坐姿 / 振袖与手套 / 头发系统 / 鞋袜），跑完「测红 → 根因定位 → 修复 → 骨骼漂移清零 → 冷启动全姿态测绿 → 用户确认」后再动下一个区域，避免跨区混改互相掩盖根因。

### 第 1 步：冷启动测红（RED）与一手基准对照
1. **定位真源**：有源模型（PMX/FBX）或官方展示视频时，先在 Blender **Cycles CPU**（Windows NVIDIA 无头模式绕开 `BLENDER_WORKBENCH`）或视频关键帧中提取同角度基准图并测出毫米级截面尺寸。
2. **构造 3D `BakeMesh` 穿模探针**：在 **Cold-Start Play Mode** 下切入问题姿态（Standing / Seated / AFK / 手势 / 行走加速 / 胸部拨动），同时烘焙身体与衣物 `Mesh`，计算精确**逐三角面有符号距离**与**相交三角形数**，并抓取含**沿接触面轴向特写**的多角度诊断图。

**完成判据**：复现出可量化穿模数（`pen > 0`、`minSd < 0` 或明确形变指标）及主导骨骼权重明细，且已锁定单一目标区域。

### 第 2 步：按根因分层修复（几何 / 权重 / 动骨碰撞）
- **几何与静态穿模**：在 Blender 中执行 **Seam-Locked Deformation**（`0.3 mm` Union-Find 锁 UV 缝），紧身件断言 `cloth_bvh.overlap(body_bvh) == 0`；发丝用纯等比 + $C^\infty$ 空间让位；金属刚性扣具走 Kabsch 刚性跟随。
- **动态权重穿模**：在**运行态目标体型**（如锁定 `Breast_big = 50%`，非 0% 平胸）传递权重并焊接 `X = 0` 中缝；振袖上臂扭转骨回绑 `UpperArm`。
- **动骨与碰撞穿模**：先排查根铰链高度（消除 **Pivot Seesaw Trap**）与合链死锁，再配置分段 `gravityCurve` / `pullCurve` / `stiffnessCurve`、`endpointPosition`、`multiChildType`、`LimitType.Polar` 与 **Decoupled Chain Collider**。
- **单份备份覆盖保护**：覆写已验收 FBX 前，将其单份备份至 `_存档\<YYYYMMDD>_<阶段>\`；多波次脚本只拷贝本区目标 FBX，保持已验收部件文件零变动。

**完成判据**：目标区域几何/权重/动骨改动已落盘，未波及无关区域资产。

### 第 3 步：解包 Prefab 骨骼漂移清零与静态红线体检（FBX 重导必做）
- 每次从 Blender 重导 FBX 至含解包骨骼（如 `FT_*`）的 Unity `.prefab` 后，立即运行 [`scripts/audit_bindpose_drift.cs`](scripts/audit_bindpose_drift.cs) 将 FBX 骨骼 `localPosition/Rotation/Scale` 同步回 `.prefab`，并确认全部受影响 SMR 的 **`maxDrift == 0.00 mm`** 与多材质槽顺序（`subMeshCount == sharedMaterials.Length`）。
- 涉及 Humanoid 整模移植、FX 层、类追视眼或 PhysBone 参数改动时，同步运行 [`scripts/audit_rig_fx_physbones.cs`](scripts/audit_rig_fx_physbones.cs) 确认 `FAIL = 0`。

**完成判据**：目标 Prefab 全 SMR `maxDrift == 0.00 mm`、材质槽 1:1 对齐，且 Rig/FX/PhysBone 静态体检 `FAIL = 0`。

### 第 4 步：冷启动 Play Mode 全姿态验收（GREEN）与收尾
1. **退出并冷启动 Play Mode**：从已保存的 Prefab/场景全新进入 Play Mode（绝不在摆姿中开关 `pb.enabled` 复用污染静息姿）。
2. **多姿态回归 + 多角度目检**：同步验证 Standing、Seated、AFK 及该区专属动态（手势/拨胸/抬头低头/3.8 m/s 前行），确认接触区穿透顶点 **`pen == 0`**、无新折痕/反翻，并用 `read_file` 亲眼检查侧面、前 3/4 与**沿表面轴向特写**。
3. **执行 Closing Gate**：按 [`vrc-unity-core`](../vrc-unity-core/SKILL.md) 退出 Play Mode、核查 Console 零新增报错、共享原文件 SHA256 一致并保存场景，呈交对比图等待用户确认后推进下一区域。

**完成判据**：全姿态 3D `BakeMesh` 穿模为 `0`、轴向特写目检通过、无跨姿态回归、场景已保存。
