# 穿模几何拟合、权重传递与 Blender/PMX 跨素体移植规范

本页覆盖从外部 PMX/MMD 或第三方服装向目标 VRChat 素体（如 Manuka）进行几何贴合、权重迁移、形态键转换与材质解码的全部确定性规约。

---

## 1. PMX / 外部模型预处理与贴图解码（进 Blender/Unity 前必查）

1. **确定性语义拆件**：PMX 服装通常与肉体（`Cloth_Skin`）拓扑分离；用「Material 名 + 坐标焊接（`1e-4`）连通岛 + 主导骨骼」可自动分离紧身布、刚性扣具、软飘带与毛绒件。
2. **双通道 XY 法线贴图 Z 重构**：若法线图 `B` 通道在多数像素为 `0`，直接连入 `lilToon` 会因 $N_z = -1$ 发黑翻转。先重构：
   $$B_{\text{out}} = \mathrm{round}\!\left(\left(\frac{\sqrt{\max(0, 1 - n_x^2 - n_y^2)}}{2} + 0.5\right)\times 255\right)$$
   再对高度场斜率做无旋度校验（Curl Test）判定 OpenGL (+Y) vs DirectX (-Y)：Unity `lilToon` 与 Blender 均为 **OpenGL (+Y)**，OpenGL 贴图重构 B 并去 Alpha 即可，保留原 G 通道。
3. **游戏 ILM 与脸部 SDF 接入 `lilToon`**：
   - 解包类 PBR `ILM`（如 `G` = 高光/金属遮罩、`255 - B` = Smoothness、`A` = Baked AO），`*_ao.png` 设 Linear (`sRGB=false`) 接 `_ShadowBorderMask`。
   - **避免把 `ILM.G` 高光遮罩直连 `lilToon` `_Metallic`**：白色丝缎布料会乘以 `1 - metallic` 变暗发灰；常规布料保持 `_Metallic = 0`、`_ApplyReflection = 0`。
   - 头发天使环透明片（如 `Hair+`）用 `Hidden/lilToonTransparent` + Additive 混合（`_SrcBlend = SrcAlpha`, `_DstBlend = One`, `_ZWrite = 0`, 轻度 `_Color.a`），消除透明黑边。
4. **A-Pose → T-Pose 烘焙**：先测源骨架手臂下垂角 $\Delta\theta$（如 `35.47°`），移植袖子/袖环/手套前先用源骨架抬臂 $+\Delta\theta$ 烘焙成 T-Pose，再进行网格贴合。

---

## 2. 几何贴合防穿模与防畸变铁律

| 风险点 | 症状与根因 | 正向工程解法 |
| :--- | :--- | :--- |
| **PMX 未焊接 UV 缝撕裂** | `mmd_tools` 导入网格在 UV 缝处存在 `< 0.3 mm` 重合分裂顶点；逐顶点平滑/外推直接撕出 `6–15 mm` 破洞 | 用 Union-Find 按 `tol = 0.3 mm` 构建重合顶点组（`seam_lock=True`），组内强制施加同一位移向量，断言最大缝裂 `0.0000 mm` |
| **弦切面穿模漏检** | 粗网格三角形横切小腿迎面骨或裆部锐棱时，全部顶点有符号距离仍为正（`+2.5 mm`） | 顶点 SD 检测之外，紧身件（热裤/过膝袜/颈结）强制断言 **`len(cloth_bvh.overlap(body_bvh)) == 0`**（精确三角面-三角面求交） |
| **滑窗分位虚增假厚度** | 滑窗 15% 分位在胸尖高曲率处向后凹陷，凭空给罩杯增加 `+9 mm` 假海绵垫 | 改用**精确外向 BVH 射线层厚**计算每顶点真实外偏移（`p50 = 0.00 mm`, `max ≤ 4.5 mm`），还原 1:1 原版胸廓前凸比 |
| **金属扣具/徽章拉伸悬浮** | 刚性硬件直接随布料非刚性贴合会拉扁，或用单标量偏移悬空 10–20 mm | 按连通岛提取周围布料锚点，用 **Kabsch 刚体旋转+平移** 同步定位，保持零形变且贴面 `≤ 1 mm` |
| **发丝锯齿折弯或压扁** | 对薄发片跑逐顶点外推会折出 S 形锯齿；非等比压前额（`sy_front < sy_back`）把 C 字卷拍扁 | 头发保持**纯等比缩放**（`sx == sy == sz`）按眉线对齐；后颈避让毛领使用平滑 **$C^\infty$ 空间让位曲线**，同步变换高光片与全部发骨（饰品毛球独立保持纯等比防拉椭圆） |
| **振袖上翘或弯曲撕裂** | 为让袖口居中强加竖直抬升（`+25 mm`）会把直上沿顶成上翘香蕉弧；把上臂扭转骨（`腕/腕捩*`）塞给 `LowerArm` 导致坐姿/AFK 肘部撬飞 | 振袖做**零竖直抬升**的纯各向同性径向缩放（仅前后对称居中）；网格骨抽稀时用 `extra_bone_map` 将 `腕/腕捩*` 映射回 `UpperArm`、`BackForeArm` 映射 `55% Upper + 45% Lower`、`ひじ` 归 `LowerArm` |
| **躯干缩体形态键断崖** | 如 Manuka `Shrink_Hips` 在下臀边界有 `82 mm` 断崖跳变，拉 `25%` 就在臀底切出直角台阶 | 弃用带断崖的躯干 `Shrink_*` 形态键，通过贴身曲面包裹 + UV 锁缝解决贴合；仅在平滑区小幅使用安全缩脚键（如 `Shrink_Foot`） |

---

## 3. 运行态权重迁移与增量形态键

1. **Operating-Pose Weight Transfer（防触碰半杯穿模）**：
   - 在 **0% 平胸 Basis** 下传递胸衣权重，开启 `Breast_big = 50%` 胸廓下扩后，下半杯会滞留静态 `Chest` 权重（落后 `+0.38`），VR 触碰或拨胸 `15°` 即穿出大块皮肤。
   - **正向做法**：将目标身体形态键切到**实际穿戴默认态**（如锁定 `Breast_big = 50%`），在此形态下用 `Robust Weight Transfer v1.2.0`（纯 C++，无 `libigl` 依赖）或径向内向射线映射传递权重，随后执行 `Limit Total = 4` + `Normalize All`。
2. **`X = 0` 中缝权重焊接**：胸衣中桥、衣领正中等左右对称接缝处，将对称重合点权重平均焊接，防止单侧触碰时正中撕成两半。
3. **纯增量叠加形态键（如 `Breast_big` + `Breast_big_PLUS`）**：
   - Manuka `Breast_big_PLUS` 须在 `Breast_big = 1.0` 基础上叠加；迁移时以 `Basis` 为参考减去 `Breast_big` 位移，存为**纯增量**防止双开叠加翻倍。
   - 若 `Surface Deform` 逆推或跨宽核差值引发边长撕裂（锁骨/腋下飞片），改用剔除手臂权重（`arm_w < 0.12`）的**$C^\infty$ 柱面躯干径向包络映射**直接采样 `0% / 100% / 200%` 躯干半径。
   - 贴身手套优先用标定点校准包裹 + `DATA_TRANSFER (POLYINTERP_NEAREST)` 从身体网格迁移逐指权重，并在 Play Mode 实测 Fist / Point / Peace / Open 全手势。

---

## 4. Blender 5.3+ 工程与 FBX 导出硬坑

- **`materials.clear()` 清零材质索引**：调用 `mesh.materials.clear()` 会把全部 `poly.material_index` 归零；重组多材质前必须先快照旧索引表，清空并重建材质槽后再回写 `p.material_index`。
- **无头渲染防崩溃**：Windows NVIDIA 环境下 `blender --background` 运行 `BLENDER_WORKBENCH` 会触发 `nvoglv64.dll` 栈溢出；离线出参考图统一用 **Cycles CPU**（`samples = 16`, `512×512`, ~1.5s/帧），纯导出批处理设置 `$env:SKIP_BLENDER_PREVIEW = "1"`。
- **快照防无 Undo 丢失**：`mcp-for-blender` 的 `execute_blender_code` 运行在 `bpy.app.timers` 中且无 `undo_push`，每完成一个部件立即 `save_as_mainfile` 存版本快照。
- **规范 FBX 导出与 Unity 导入**：
  - 导出参数：`apply_scale_options='FBX_SCALE_ALL'`、`add_leaf_bones=False`、`use_armature_deform_only=True`、`mesh_smooth_type='FACE'`，仅导出衣物 Mesh 与骨架（不夹带付费素体肉体）。
  - Unity 导入设置：Rig 设 **`Generic`**（设 `None` 会剥离 `SkinnedMeshRenderer`），Model 页勾选 **`Read/Write Enabled = true`** 与 `Import BlendShapes = true`。
- **合规与隐私红线**：付费素体与解包模型严格留在 git 仓库外，配置 Blender MCP 保持 `DISABLE_TELEMETRY=true`，个人私用衍生遵守 VN3 条款。
