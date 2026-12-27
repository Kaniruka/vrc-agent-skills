# 插件目录搬家红线、Edit Mode 着色器盲区与 Write Defaults (WD) 规则

本页沉淀跨角色通用插件的安装搬家安全边界与手势/抚摸插件的 Write Defaults 兼容性实测结论。

---

## 1. 插件目录搬家与硬编码路径红线

将第三方插件归入 `Assets/<作者根>/5.Addon/` 前，先检索文本源码（`.cs`/`.hlsl`/`.shader`）中的 `Assets/` 硬编码（跳过二进制 `.dll` 以免 UTF-16 NUL 污染日志）：

| 插件 | 路径硬编码现状 | 处理方式与验证要点 |
| :--- | :--- | :--- |
| **`FaceEmo`** | 4 个编辑器类硬编码 `Assets/Suzuryg/FaceEmo/` 下 `AutoBackup`/`Generated`/`Prefabs`/`Imported` | 保留在原位 |
| **`Avatar Blink Fix`** | `LEMONERU.ABF.Core.dll` 硬编码 `Assets/LEMONERU/Avatar Blink Fix/` | 保留在原位 |
| **`おててストッパー (HandStopper)`** | 5 个文件硬编码 `Assets/Mag-Works/おててストッパー/`（`HandStopperLilInsert.hlsl`、`HandStopperVertexInput.hlsl`、`HandStopperSupport.cs`、`HandStopperPoiyomiShaders.cs`、`HandStopperPcssShaders.cs`） | 优先留原位；确需搬家则同步改齐 5 处并重编全部 shader（升级插件会重建原目录） |
| **`Triturbo/Shinano_FT`** | 可配置（`m_AvatarAssetFolders` 仅作 `AddonDiscovery` 兜底） | 可安全搬迁，同步更新 `m_AvatarAssetFolders` |

### Edit Mode 着色器盲区
`HandStopper` 等 NDMF 插件在 Edit Mode 下仍显示原版 `lilToon`，直到 Play Mode / Build 阶段才把材质切到 `Hidden/MagWorks/HandStopper/ltspass_opaque`。硬编码路径失效时 Edit Mode 下 `pinkPixels = 0`，进游戏全身紫红。搬家或删除此类插件后，务必在 NDMF 编译克隆体或 Play Mode 下离屏渲染验证零紫红像素。

---

## 2. 手部 / 抚摸插件 Write Defaults (WD) 与参数兼容表

VRChat 角色 FX 层应保持整体 WD 一致（如全 `WD ON`），但存在**必须显式例外的空状态插件**：

| 插件 | 同步参数 | WD 与实测核心规约 |
| :--- | :--- | :--- |
| **`SoftFingers` 2.02（ふにゃ指）** | 9 bit | 压缩包内乱码子目录含旧版 `1.01/2.00/2.01`，仅导入外层 `2.02`；`SoftFingers_OnRadial` / `Initialize` 含空状态 `_`，**保持 `matchAvatarWriteDefaults = false`（WD OFF）**——强改 `WD ON` 会把 10 根手指 PhysBone 重置回启用导致开关失效 |
| **`おててストッパー` v1.1.15** | 9 bit | NDMF `Optimizing` 阶段跑在 AAO 与 `FuwaShadow` 之后；根及父链须正均匀缩放；`Menu destination` 只收已挂载的 `VRCExpressionsMenu` 资产且角色须有 ≥1 启用 MA MenuInstaller；保持同步参数启用避免锁死游戏内开关 |
| **`NadeSystem` V4.4** | ~22–25 bit | 单装 V4.4（勿与 V1.0 并装）；检查内部 `NadeSystemFX` / `NadeSystem_FootFX` 混用的少量 `WD OFF` 状态并统一，7 个 `MA MergeAnimator` 可安全设为 `matchAvatarWriteDefaults = true` |
| **`HeartKiss`** | — | 全状态关键帧齐全，可安全设为 `matchAvatarWriteDefaults = true` |
| **`HandGestureEX` v1.0** | 16 bit | Gesture 层；关闭时以 `VRCAnimatorLayerControl` 归零 L1–L8 权重；内部 WD 混合（25 ON / 71 OFF） |
| **`massage_hand_geture` v1.2.1** | 10 bit | Gesture 层；默认 `New State`（`dummy.anim`）为 `WD = 1` 且关闭时不归零层权重，与其他手势包共存易把手指拉回默认态 |
| **`F_ふかなで` 1.00** | 1 bit | Gesture 层；含 Shinano 内置 CHS 预设 |
| **自定义 MA `Gesture` 持物层** | 0–1 bit | 经 `VRCFury` 统一 `WD ON` 后空 `Idle` 会覆盖正常右手手势；为该层全部状态挂 `VRCAnimatorLayerControl`（`Idle = 0` / 持物状态 = `1`，`defaultWeight = 0`） |

### WriteDefaults Off 多层动画单一所有权
在 `WD OFF` 控制器体系中，同一物体路径的 `m_IsActive` 或材质属性仅由单个 Animator Layer 驱动，避免多层写穿导致状态卡死。需同时兼容多种触发途径（如体感动作与轮盘直切）的瞬态爆发特效，拆为独立状态机层监听状态参数的边沿变化，防止进场或拔出时误触。

---

## 3. 反向缩放容器下 `ModularAvatarBoneProxy` 比例校验

挂在反向缩放父容器（如 `Chibi_Mao/Toys = 1.8182`）下的 `ModularAvatarBoneProxy` 会在编译时保留世界缩放 `1.0`，导致道具相对子体型手部暴胀（如 `1.87×`）。装配任何手持道具或跨体型挂件后，在 Play Mode 校验编译态世界缩放并校正本地缩放（同时维持特效锚点如嘴部烟雾的世界坐标不变）。
