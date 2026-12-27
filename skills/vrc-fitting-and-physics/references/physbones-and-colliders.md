# PhysBone 动骨、碰撞体布局与冷启动 3D 穿模验收规范

本页覆盖 Unity 端解包骨骼同步、动骨结构与曲线设计、解耦碰撞体排布，以及消除假阳性的冷启动 Play Mode 3D `BakeMesh` 穿模探针。

---

## 1. 解包 Prefab 骨骼 Bindpose 漂移陷阱（重导 FBX 后第一优先）

当 `.prefab` 包含解包的自定义物理骨（如 `FT_Hair_*`、`FT_Dress_*`、`FT_Sleeve_*`、`FT_ChestBow_*`）而非实时链接的 Model Prefab Variant 时：
- 重新导出 FBX 后，Unity 会更新 `Mesh` 顶点和 `bindposes`，但 `.prefab` 内解包骨骼的 `localPosition / localRotation / localScale` 仍冻结在旧坐标，导致运行态蒙皮被强行撕拉 **13–34 mm**（扣具陷进胸口、刘海悬空如帽檐、裙摆塌陷）。
- **标准修法**：每次 FBX 重导后立即运行 [`../scripts/audit_bindpose_drift.cs`](../scripts/audit_bindpose_drift.cs) 同步 FBX 骨骼局部变换至 `.prefab`，并断言全部带权重 SMR 的漂移量：
  $$\mathrm{drift}_i = \left\| \left(\mathbf{M}_{\text{mesh}\to\text{world}} \cdot \mathbf{B}_i^{-1}\right)_{\text{pos}} - \mathbf{p}_{\text{bone}, i} \right\| = 0.00\text{ mm}$$
- 同步核对多材质网格的 `smr.sharedMesh.subMeshCount == smr.sharedMaterials.Length` 与槽位顺序。

---

## 2. 动骨与碰撞体 7 条核心工程规律

| 现象 | 根因 | 正向解法 |
| :--- | :--- | :--- |
| **坐姿裙前缘越推碰撞体越往大腿里扎** | **枢轴跷跷板陷阱**：根骨（如 `L0_00`）低于裙片上缘 `55 mm`，前上角位于枢轴内侧，外翻旋转反而把上角压入大腿 | 将前/侧裙链根铰链沿骨切线抬升至腰部折痕内（对齐同高度铰链环），消除杠杆倒压 |
| **坐姿/AFK 裙前片出现 `┐` 型硬折或毛边交叉绞拧** | 原始独立的前缘竖边列与主面列被合为单根刚性长链，或相邻双链共用同一大腿胶囊导致前链反超压住中链 | 拆回独立前缘链（`L0F/R0F`）+ 主面链（`L0/R0`），并在 `UpperLeg_L/R` 设**解耦胶囊碰撞体**（`SkirtFront` 仅绑 `L0F`，`SkirtPaw` 后移至髋侧仅绑 `L0`），保证 `L0F → L0 → L1 → L2 → L3` 平行不交叉 |
| **裙摆/振袖一进游戏垂直塌贴大腿或压手背** | `gravityFalloff = 0` 且低 `pull`/`stiffness`，静止即受 100% 重力下拉 | 站立裙撑/振袖上拱顶链设 `gravityFalloff = 1.0` + 分区刚度（上顶链高 `pull`/`stiffness` + 极低 `gravity` 托住轮廓；底摆链适度放松保留自然垂感） |
| **AFK 后仰浮空时裙摆反翻钻进骨盆** | 整链使用高常值 `gravity` 与低 `gravityFalloff` | 使用 `gravityCurve`（根段 `t = 0..0.15` 重力置 `0`、强 `pull` 锁稳腰根，中下段再平缓放开重力） |
| **前行走路时刘海整片陷进脑门；侧后发枝冻结无物理** | ① 头发 PhysBone `colliders` 为空且 `limitType = Angle` 允许后拍入颅骨；② 分叉骨骼（如 `SHair_02` 下两条分支）设 `multiChildType = Ignore` 冻结次枝 | ① 在 `Head`（额头/颅骨）、`Neck`（围脖挡板）、`Chest`（胸前挡板）配置碰撞体并绑给全部头发 PhysBone，刘海改用 `LimitType.Polar` / `limitRotation` 封死 `-Z` 后摆；② 多分支发链核查 `multiChildType` 或拆独立 PhysBone |
| **VR 抓握胸部扭腕时罩杯拧变形** | 胸部 `VRCPhysBone` 沿用 SDK 默认 `maxAngleZ = 45°`（远大于 `maxAngleX = 15°`） | 将胸部 `maxAngleZ` 收紧至与 `maxAngleX` 同级（如 `≤ 15°`），并配合运行态胸围权重传递与 `X = 0` 中缝焊接 |
| **编译后裙链/发链末节物理丢失** | 未设 `endpointPosition`，AAO 优化把无子物体的末骨当成空末骨合并或裁剪 | 为全部物理链显式设置合理 `endpointPosition`（如 `(0, 0.05, 0)`），并在 NDMF 编译态核对最终保留骨数 |

### 2.1 防飞四杠杆、按链深限角与裙摆避让协同

1. **`immobileType = World` + 高 `immobile`（`0.86–0.94`）**：`AllMotion` 低 `immobile`（`0.10–0.25`）在 4 m/s 奔跑时会把头发与裙摆直接吹平；改用 `World` 高 `immobile` 抑制平移风压，同时保留转身/转头自然摆动。
2. **按链深计算单节限角 `maxAngleX`**：角度限制逐节叠加（`总偏转 ≈ maxAngleX × (depth - 1)`），全部物理链启用角度限制（禁止留 `None`）——7–11 节长链（后发/长发辫/尾巴/呆毛）用 `6°–8°`，2–5 节短链（刘海/侧发/耳朵/蝴蝶结）用 `9°–14°`。
3. **`gravity` + `gravityFalloff` 兼顾垂坠感与静止剪影**：低 `spring`（`0.08–0.14`）+ 中高 `pull`（`0.40–0.55`）+ `gravity`（`0.35–0.55`）搭配 `gravityFalloff = 0.72–0.85`，静止时重力趋近于 `0` 不压塌造型，运动倾斜时迅速拉回垂坠。
4. **参与碰撞的链均设非零 `radius`**：刘海/丝带 `0.006–0.008`，长发 `0.012–0.015`，尾巴/裙摆 `0.022–0.026`（静态红线可用 [`../scripts/audit_rig_fx_physbones.cs`](../scripts/audit_rig_fx_physbones.cs) 一键体检）。
5. **避开「限角卡死碰撞体」陷阱**：PhysBone 角度限制在碰撞之后强约束骨骼；若裙摆 `maxAngleX` 过小（如 `12°`），高抬腿/下蹲/坐姿时碰撞体推不动裙摆会导致大腿直接穿出裙面。防飞靠阻尼与重力（`immobile = 0.94 World`、`pull = 0.52`、`stiffness = 0.48`、`gravity = 0.55` / `falloff = 0.75`、`spring = 0.08`、`radius = 0.026`），防穿靠骨盆球体 + 左右大腿前置胶囊碰撞体（静止留 `~8 mm` 余量防鼓包）并将裙摆 `maxAngleX` 放宽至 `24°–28°`。

---

## 3. 冷启动 Play Mode 3D `BakeMesh` 穿模探针（根治假阳性）

仅凭骨骼间距或单张侧面图极易将「布片切入皮肤」误判为正常遮挡边。所有穿模与动骨修改必须满足以下验证协议：

1. **严格冷启动**：在摆姿态（Seated/AFK）下临时 `pb.enabled = false; pb.enabled = true;` 会把当前弯曲姿态重写为静息姿态导致假结果。每次改完 Prefab 必须退出 Play Mode → 保存 → **全新进入 Play Mode** 后再测试。
2. **精确 3D `BakeMesh` 有符号穿透检测**：
   - 同时对目标身体 SMR（按目标部位权重筛选三角面，如 `UpperLeg_L/R > 0.3` 或 `Breast_L/R` / `Head`）与衣物/头发 SMR 调用 `BakeMesh`。
   - 对衣物每个顶点查找身体最近三角面并按面/顶点法线计算有符号距离 `sd`（mm），统计穿透顶点数 `pen`、`minSd`、相交切面三角数 `slicingTris` 及穿透顶点主导骨骼权重分布。
   - **通过门槛**：目标接触区 **`pen == 0`**（且 `slicingTris == 0`、`minSd >= +1.5 mm`）。
3. **诊断视角组合**：
   - 除正/侧/前 3/4 外，必拍**沿接触面轴向特写**（如坐姿从膝盖沿大腿轴望向髋部、伸手沿前臂望进袖口、胸衣从正上方俯视乳沟与上沿、护踝从正上方俯视袖口间隙）。
4. **多动态包络必测项**：
   - 下装：`Standing Idle` + `Seated = true` + `AFK = true`（三态全绿防顾此失彼）；
   - 上衣/胸衣：静态 + `60` 姿态多向拨动/单侧不对称/正负扭转（在 `maxAngleX/Z` 边界实测）；
   - 头发：静态 + `3.8 m/s` 前行加速惯性 + 抬头 `20°` / 低头 `28°` / 左右转头 `42°`；
   - 振袖/手套：自然下垂 + 水平前伸/侧伸 + `Seated` / `AFK` 弯肘 + Fist / Point / Peace / Open 全手势。
5. **相对姿态旋转提醒**：在脚本中临时摆姿势时，切勿直接写 `hips.localRotation = Quaternion.identity`（许多 FBX Armature 带 `-90°` X 父旋转），改用基于当前骨向量的 `Quaternion.FromToRotation` 增量旋转。

---

## 4. 非破坏体态与服装预制件架构

将全套跨模移植服装打成一键式 Modular Avatar Prefab 时：
- **体态插件与顺序**：在 `BuildPhase.Resolving` 禁用冲突的旧服装 `CostumeChanger` / 待锁定体型开关；在 `BuildPhase.Transforming`（MA 之后、AAO 之前）应用等比身高/头身比缩放、自动脚底贴地、校准 `ViewPosition`、以匹配根名重建 Humanoid Avatar 并中和旧胸围 FX 层（保留层槽位防 `VRCAnimatorLayerControl` 错位）。
- **不锁死可调形态键**：需要保留游戏内可调胸围滑条时，用 `MA Parameters` 默认值 + FX 默认值同步，**勿挂 `MA ShapeChanger (Set)`** 覆盖；仅当用户明确要求锁定体型并移除菜单开关时，再静态烘焙并从克隆的 `VRCExpressionParameters` / 菜单移除对应项。
- **预制件自包含开关**：为衣装预制件内置 `MA MenuInstaller` + `MA MenuItem` + `MA ObjectToggle`（`Inverted = true, Active = false`）与自包含 `256×256` 图标目录，拖到任意同素体角色下零外部依赖即可工作。
