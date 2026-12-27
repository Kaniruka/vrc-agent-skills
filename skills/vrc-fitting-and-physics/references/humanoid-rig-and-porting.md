# Blender / MMD 整模移植 VRChat：无损导出、Humanoid Rig、类追视眼与 Play Mode 压测

用于将 Blender / MMD 源工程（`.blend`）无损移植为可直接上传的 VRChat Humanoid Avatar，覆盖导出断言门禁、Humanoid 骨架清洁重建、类追视眼双层锁定、FX 静音层校验与 Play Mode / GestureManager 自动化压测。共享 Unity/MCP 底座约束遵从 [`../../vrc-unity-core/SKILL.md`](../../vrc-unity-core/SKILL.md)，PhysBone 防飞与裙摆避让参数见 [`physbones-and-colliders.md`](physbones-and-colliders.md)。

---

## 1. Blender 无损导出门禁（只读源 `.blend`，零保存覆盖）

1. **只读临时副本导出**：使用无头命令行执行导出脚本，在临时集合 `TEMP_EXPORT_*` 中复制骨架与网格处理，结束后清理临时数据且全程不调用 `save_mainfile`：
   ```bash
   blender --background <src.blend> --factory-startup --disable-autoexec --python-exit-code 1 --python <export.py>
   ```
2. **导出前必过断言（缺一即红灯停工）**：
   - **0 缺失骨骼权重**：先将 `足D/足首D/肩P/肩C/腕捩/手捩/腰キャンセル/手先` 等 MMD 辅助骨权重合并到父/目标变形骨再删骨，断言全部有效权重顶点组均存在于导出后的 `Armature` 中。
   - **0 未赋权顶点（关键门禁）**：逐网格检查每个顶点至少有一组有效骨骼权重 `> 1e-4`。源 `.blend` 常见仅含非骨骼组（如遮罩辅助组）的大片未赋权区域（例如整条裙摆）；带入 Unity 后 FBX 导入器会将其静默绑定到附近的 A-Pose 手臂/肘部骨骼，进 Play Mode 手臂一下垂即爆出大面积尖刺。对缺权重裙摆，按周向 8 条裙骨链双线性插值赋权（`Limit Total = 4` 归一化，腰线平滑过渡到骨盆/下半身）。
   - **保形态键 A-Pose → 水平 T-Pose 烘焙**：含 ShapeKey 的网格先缓存每个形态键相对 `Basis` 的顶点差值 `delta`，从 `evaluated_get(depsgraph).to_mesh()` 取变形后坐标覆写 `Basis`，再逐形态键加回 `delta`；随后执行 `pose.armature_apply(selected=False)`。
   - **归一化后强制刷新 Pose**：对骨架执行平移/缩放后切换一次 `EDIT -> OBJECT` 并 `view_layer.update()`，再解析导出 FBX 的 `Lcl Translation` 校验 `Hips` 高度（如约 `0.7 m`，确认无未缩放残留）。
3. **语义化头部子根与网格拆分（优先于整块合并）**：
   - 在 `Head`（或 `頭`）下建立 `Hair_Root`（下分 `Hair_Bangs` / `Hair_Side` / `Hair_Back` / `Hair_Ahoge`）、`Ears_Root`、`HeadAcc_Root`，将对应网格的头部权重迁至各自子根，便于后续独立调比例、拆件与换发型。
   - 按功能拆分网格（`Hair_Front`、`Hair_Back`、`Hair_Braids`、`Hair_Ahoge`、`Ears`、`Tail`、`Head_Bow`），仅在眼区刘海网格（`Hair_Front`）保留 `UV2`（半透眉眼遮罩）并拆出独立透明材质槽。
   - **双 UV 眼区无缝渐变透发**：主发材质保持不透明 `Hidden/lilToonOutline`（`renderQueue = 2000`）确保额上与长鬓角实心，眼区刘海独立材质槽改用 `Hidden/lilToonTransparentOutline`（`renderQueue = 2460`，眼部高光设 `2455`）并以 `UV2`（`_Main2ndTex_UVMode = 1` + 垂直渐变 Alpha 贴图）实现发根 `1.00` 至眼区约 `0.85` 的无缝透发。

**完成判据**：导出脚本退出码为 `0`，源 `.blend` 未被保存修改，导出 FBX 通过 0 缺失骨权、0 未赋权顶点与 `Hips` 高度校验。

---

## 2. Humanoid Rig 清洁重建与外部烘焙 Avatar 同步陷阱

### 2.1 `HumanDescription.skeleton` 残留污染（Play Mode 趴地根因）
- Unity 首次对中日文骨骼自动映射 Humanoid 时常误把头发骨映射成手/指并执行 Enforce T-Pose，在 `.fbx.meta` 的 `humanDescription.skeleton` 中留下几十根旋转/位移错乱的骨骼（常见 `Hips` 旋转差 `90°`、高度差 `0.4 m+`）。**仅修正 `humanDescription.human` 映射表不会自动重置 `skeleton`！**
- **正向做法**：从 FBX 实际 T-Pose 层级遍历全部节点重建 `humanDescription.skeleton`（精确拷贝 `localPosition` / `localRotation` / `localScale`），保留目标 `HumanBone` 映射（不映射 `Jaw`），调用 `imp.SaveAndReimport()`。
- **验收红线（全部满足）**：
  - `ModelImporter` 的 `m_RigImportErrors` 与 `m_RigImportWarnings` 为空；
  - `humanDescription.skeleton` 与 FBX 实际骨骼 `0` 偏差（`posDiff < 0.0005 m`、`rotDiff < 0.1°`）；
  - `HumanPoseHandler.GetHumanPose()` 返回 `bodyRotation ≈ (0, 0, 0)`（误差 `< 1°`）、`bodyPosition.y ≈ 1.0`。

### 2.2 外部烘焙 Avatar（`*_Baked.asset`）旋转未同步陷阱
- 若工程使用了自定义骨骼偏移烘焙工具生成场景专属 `*_Baked.asset`，这类工具往往只更新 `position` / `scale` 而**跳过 `rotation`**。即使修好了源 FBX 的 Humanoid Avatar，场景角色若仍挂着旧版 `*_Baked.asset`，Play Mode 下仍会沿用旧资产里损坏的骨骼旋转。
- **正向做法**：修完 FBX Humanoid 后，以修复后的 FBX `humanDescription` 为底叠加上场景骨骼的比例微调（如颈部 `localScale.y`），重新调用 `AvatarBuilder.BuildHumanAvatar`，用 `EditorUtility.CopySerialized(rebuilt, existingBaked)` **原 GUID 原地覆写**并执行 `animator.Rebind()`，再验证场景实例 `HumanPose.bodyRotation == (0, 0, 0)`。

**完成判据**：FBX 与场景实际绑定的 Avatar 均满足 0 骨架漂移、`HumanPose` 误差 `< 1°`、`m_RigImportErrors` 为空。

---

## 3. 类追视眼（凹面 / 视差眼）双层锁定

对于依赖凹面或视差材质实现视觉追视的模型，需彻底禁止眼球骨骼转动并完整保留 VRChat 自动眨眼，必须同时完成两层锁定：

1. **`VRCAvatarDescriptor.customEyeLookSettings`**：
   - 保持 `enableEyeLook = true`、`eyelidType = Blendshapes`、`eyelidsSkinnedMesh = Body`、`eyelidsBlendshapes = [blinkIdx, -1, -1]`；
   - 置 `leftEye = null`、`rightEye = null`，将 `eyesLookingUp/Down/Left/Right` 对齐为 `eyesLookingStraight`；
   - 清理场景实例上对 `customEyeLookSettings` 的旧 Prefab Override（`RevertPropertyOverride`）。
2. **Humanoid Rig 移除 `LeftEye` / `RightEye` 映射**：
   - 仅清空 Descriptor 眼球槽位不够——只要 FBX（及烘焙 Avatar）的 `humanDescription.human` 仍映射着 `LeftEye` / `RightEye`，Locomotion / Pose 等 Humanoid 动画层在运行态仍会驱动眼球骨骼旋转。
   - 从 `humanDescription.human` 移除 `LeftEye` 与 `RightEye` 并同步更新烘焙 Avatar，Play Mode 实测眼球旋转偏移须为 **`0.0000°`**。

**完成判据**：Play Mode 下自动眨眼正常触发，左右眼球骨骼旋转偏移实测 `0.0000°`。

---

## 4. FX 静音层门禁与 Play Mode 自动化压测闭环

1. **一键静态体检**：修改 Rig、FX、EyeLook 或 PhysBone 后，先运行 [`../scripts/audit_rig_fx_physbones.cs`](../scripts/audit_rig_fx_physbones.cs)，一次扫清骨架偏差、非 `VRCAnimatorLayerControl` 驱动的零权重静音层告警（区分删参中和层与误静音层）、类追视眼双层一致性与 PhysBone 静态红线。
2. **Play Mode / GestureManager 四态压测**（遵循 `vrc-unity-core` 串行调用 `execute_code` 与 `manage_editor(play/stop)`，接管方式见 [`../../vrc-unity-core/references/unity-vrc-fundamentals.md`](../../vrc-unity-core/references/unity-vrc-fundamentals.md) §5）：
   - **静止站立**：核验鞋底贴地、无碰撞体鼓包、眼球旋转差 `0.0000°`；
   - **4.0 m/s 横向疾跑**：在 `EditorApplication.update` 中持续 `0.8 s` 以 `4.0 m/s` 横向平移角色并设 `VelocityX = 3.5`，抓拍跑动瞬间核验头发/尾巴/裙摆不吹飞、大腿不穿裙；
   - **下蹲 / 坐姿**：设 `Upright = 0.45` 与 `Seated = true`，核验裙摆顺腿掀起无穿透；
   - **手势与表情**：切换 `GestureLeft` / `GestureRight` 与开关参数，核验手指摆姿准确且目标 `SkinnedMeshRenderer.GetBlendShapeWeight` 真实生效。

**完成判据**：`audit_rig_fx_physbones.cs` 报告 `FAIL = 0` 且已复核全部 `WARN` 项无意外静音层，四态压测实拍目检全绿，退出 Play Mode 后 Console 零新增报错并保存场景。
