# PMX → Manuka VRChat 自动化移植脚本套件

本目录沉淀了一套可复用的「官方/开源 MMD (`PMX 2.0`) 模型 → Manuka (`MANUKA_ver1.02`) VRChat」全链路自动化移植工具链，基于 **Python 3.14 + Steam Blender 5.3.1 (`MMD Tools v4.5.14+` + 纯 C++ `Robust Weight Transfer v1.2.0`) + Unity (`lilToon 2.4.1` + `Modular Avatar 1.20.1` + `VRCPhysBone`)**。

## 脚本清单与执行顺序

| 步骤 | 脚本文件 | 功能说明 |
|---:|---|---|
| 1 | `pmx_preprocess.py` | 零 Blender 依赖的 PMX 2.0 二进制剖析器与 NPR 贴图预处理 CLI：解析 37 材质焊接连通岛与主导骨骼、自动检测双通道 XY 法线并重构 OpenGL (+Y) Z 通道（含旋度手性验证）、解包 ILM (`G=Specular/Metallic`, `255-B=Smoothness`, `A=AO`)、转换 `SDF` 为 `lilToon` RGBA 格式并生成校验拼图。 |
| 2 | `blender_port_lib.py` | Blender 5.3.1 通用移植库：纯净 PMX 导入（剔除刚体/关节与 `mmd_*` 辅助顶点组）、按材质+焊接连通岛+主导骨确定性抠件、双壁安全 `BVHTree` 穿透检测与拉普拉斯平滑外推、纯 C++ `RWT v1.2.0` 权重迁移、`Surface Deform` 纯增量 `Breast_big` / `Breast_big_PLUS` 形态键迁移（防双开叠加翻倍）、高密裙/袖网格骨抽稀权重合并、VRChat 规范 FBX 导出与内置多视角 Workbench 渲染。 |
| 3 | `run_wave1_bra.py` | **Wave 1（Slot 1）**：提取心形抹胸 + 桥接带 + 星扣/背扣 + 非对称双色胸飘带 + 胸口毛球；纯胸廓去臂测尺拟合、侧背贴合收腰、`RWT v1.2.0` 蒙皮、`ChestBow`/`Ball_01` 物理骨重挂与三态胸围形态键防穿模校验。 |
| 4 | `run_wave2_lower.py` | **Wave 2（Slot 2–3）**：提取低腰白热裤 + 双层腰带 + 金鱼扣 + 双开衩毛边胯裙；去手势干扰纯骨盆/腰臀渐变拟合、126→32 骨（8 条 4 节左右独立裙链）抽稀、`RWT v1.2.0` 蒙皮与 70° 坐姿测试。 |
| 5 | `run_wave3_arms_legs.py` | **Wave 3（Slot 4–7）**：手臂分段 A-pose (`+35.45°`) → T-pose (`0°`) 烘焙、144→36 振袖骨抽稀（左右各 6 链）、领毛/铃铛/颈结/后腰大蝴蝶结、露指手套逐指权重；以及分段腿长 (`0.694`/`0.830`) 过膝袜/麻花袜套与匹配 `Foot_heel=100` 的猫耳粗跟鞋对齐。 |
| 6 | `run_wave4_head_tail_eyes.py` | **Wave 4（Slot 8–9）**：独立测算 1:1 头骨比例（与 0.82× 躯干分离），同步变换双丸子头发 + `Hair+` 天使环高光 + 发饰 + 狐耳（合并 `*锤` 辅助骨权重并保留 40 根头发物理骨 + 6 根狐耳骨），以及挂载 `Hips` 的 11 节超大狐尾。 |
| 7 | `composite_manuka_eyes.py` | **Slot 10 眼瞳 UV 合成**：自动定位 `Manuka_face.png` 4K 主/副虹膜像素包围盒，无损合成 `eye_011_d` + `Hi01` + `Hi02` 星空眼瞳，输出独立副本 `Manuka_face_fengtang.png`（不覆盖原版贴图）。 |

## 典型运行命令

```powershell
# 1. PMX 解剖与贴图解码
python tools/pmx-to-manuka/pmx_preprocess.py `
  --pmx "<path>/枫糖.pmx" `
  --out-dir "<work_dir>/textures_processed"

# 2. 眼瞳 UV 合成
python tools/pmx-to-manuka/composite_manuka_eyes.py `
  --manuka-face "<unity_project>/Assets/0.Rukani/0.MANUKA/Texture/Manuka_face.png" `
  --ft-tex-dir "<work_dir>/textures_processed/textures" `
  --out "<work_dir>/textures_processed/textures/Manuka_face_fengtang.png"

# 3. 依次在 Steam Blender 5.3.1 后台跑通 Waves 1-4
$blender = "D:\Programs\Steam\steamapps\common\Blender\blender.exe"
foreach ($script in @("run_wave1_bra.py","run_wave2_lower.py","run_wave3_arms_legs.py","run_wave4_head_tail_eyes.py")) {
  & $blender --background "<path>/MANUKA.blend" --python "tools/pmx-to-manuka/$script" -- `
    --pmx "<path>/枫糖.pmx" --work-dir "<work_dir>"
}
```

## Unity 侧关键规约（防止踩坑）

1. **FBX Rig 必须设 `Generic` + `Read/Write Enabled = true`**（设 `None` 会剥离 `SkinnedMeshRenderer` 导致材质/蒙皮/形态键全部失效）。
2. **`lilToon` 材质切勿把游戏 `ILM.G` 高光遮罩直连 PBR `_Metallic`**（否则白色丝缎布料会乘以 `1 - metallic` 变暗发灰）；保持 `_Metallic = 0`、`_ApplyReflection = 0`，将 `*_n_gl.png` 设为 `NormalMap`（不勾选 Create from Grayscale）、`*_ao.png` 设为 Linear (`sRGB=false`) 接 `_ShadowBorderMask` 并配轻度 `_ShadowAOShift`。
3. **`Hair+` 天使环高光材质**使用 `Hidden/lilToonTransparent` + **Additive 混合（`_SrcBlend = SrcAlpha`, `_DstBlend = One`, `_ZWrite = 0`, `_Color.a ≈ 0.22`）**，彻底消除透明边缘黑三角。
4. **隐私与授权**：所有付费素体（`MANUKA.blend` / `.fbx`）与解包模型文件均保存在仓库外工作区目录，不进入 git 版本库；仅限个人私有 VRChat 上传使用。
