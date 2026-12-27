# 透明底 3D 实物图标渲染与矢量 UI 规范

配合 [`../scripts/render_item_icons.cs`](../scripts/render_item_icons.cs) 与 [`../scripts/gen_ui_icons.ps1`](../scripts/gen_ui_icons.ps1)，零额度产出统一 `256×256` RGBA、深色轮盘边缘零白晕的菜单图标；若用户明确点名 AI 重绘 Q 版插画风图标，手动调用 `/vrc-ai-image-generation`（三视图采集用 [`../../vrc-unity-core/scripts/capture_avatar_views.cs`](../../vrc-unity-core/scripts/capture_avatar_views.cs)，绑定入口见 [`naming-and-l10n-rules.md`](naming-and-l10n-rules.md) §4.3）。

---

## 1. 症状 → 根因 → 解法速查表

| 症状 | 根因 | 正向解法 |
| :--- | :--- | :--- |
| 项链、项圈、兽耳或靴子拍出来只有几像素马赛克 | 直接用了 `Renderer.bounds`，被全身骨架或形态键隐藏的退化三角拉偏机位 | 烘焙网格后跳过面积近似零的退化三角重算紧凑世界包围盒，再用 §3 投影法算 `orthographicSize` |
| 改 BlendShape 隐藏无关件后拍出全透明空图 | Edit Mode 下 `SetBlendShapeWeight` 后同步 `cam.Render()` 不刷新蒙皮；且塌缩顶点仍在原包围盒内 | `BakeMesh(m, true)` 写入临时 `MeshRenderer` 渲染；多配件合模走 §4「BlendShape 差分」筛选位移三角形 |
| 泡泡糖等局部形变单拍成无语境圆球 | 脱离头部语境缺少识别特征 | 开启形变键后连同头部以上 `Body` + `hair_base` 同框烘焙拍摄 |
| 爪刀等薄长道具斜拍成细黑棍 | 默认斜视角未对齐物品平面 | 用 §4「最薄局部轴对齐」沿最短世界轴正对侧视拍摄 |
| 图标放进深色轮盘（`#1E222B`）外围冒一圈浅灰白晕 | 纯白底阈值抠图或非预乘缩放污染半透明边缘 RGB | 使用 §2 **黑白双底差分扣底** 反预乘还原前景本色，并以**预乘 Alpha 双线性**缩放到 `256×256` |

---

## 2. 黑白双底差分透明渲染与预乘裁切

1. **双底采样**：`512×512`（`rt.antiAliasing = 4`）正交相机，同机位光照下先后以纯黑 `(0,0,0,1)` 渲 `B` 与纯白 `(1,1,1,1)` 渲 `W`。
2. **反算透明度与本色**：
   - `alpha = clamp01(1 - ((W.r - B.r) + (W.g - B.g) + (W.b - B.b)) / 3)`；低于 `0.015` 置 `(0,0,0,0)`。
   - 前景还原 `rgb = B / alpha`，自然保留半透明发光与发丝抗锯齿，零色边污染。
3. **方形紧裁与预乘缩放**：统计 `alpha > 0.05` 包围盒，取 `max(bw, bh) * 1.14` 留约 7% 安全边距；按预乘 Alpha `(r*a, g*a, b*a, a)` 双线性重采样至 `256×256` 并还原 `rgb = premul / pa`。

---

## 3. 紧凑取景与 `try/finally` 安全还原

- 遍历烘焙网格三角形，以 `Vector3.Cross(p1 - p0, p2 - p0).sqrMagnitude >= 1e-12f` 跳过隐藏退化三角累积世界 `Bounds`。
- 相机置 `bounds.center + dir * (bounds.size.magnitude * 3 + 0.3)` 并 `LookAt(center, upVec)`；把世界包围盒 8 角点投影到相机 `right`/`up`，取 `max(maxR, maxU) * margin`（`margin = 1.15~1.20`）设为 `orthographicSize`。
- `camGo.hideFlags = HideFlags.HideAndDontSave`，拍摄前快照所有 `Renderer.enabled`、激活父链 `activeSelf` 与 BlendShape 权重，`finally` 完整还原并按 `vrc-unity-core` 安全释放 `RenderTexture`。

---

## 4. 零件孤立手法速查与常用机位

| 场景特征 | 孤立算法 | 典型应用 |
| :--- | :--- | :--- |
| 单网格多配件自带 `<部件>_off` 形态键 | **BlendShape 差分**：全 0 烘 `m0` → 仅目标 `_off = 100` 烘 `m1` → 保留位移平方 `> 1e-6f` 的三角形 | 左/右鬓发、护腕、口罩 |
| 左右成对跨距大的穿戴物 | **世界坐标过滤**：按三角形质心 `p.x > 0` 仅留单侧斜角特写 | 袖套、手套 |
| 极薄狭长道具 | **最薄局部轴对齐**：比较 `mesh.bounds.size * lossyScale` 沿最短轴正对侧视 | 爪刀、剑/扇 |
| 依赖佩戴语境的开关 | 开对应形态键并连同头部基准网格裁剪同框 | 掀刘海、泡泡糖 |
| 含独立光效子网格 | 本体与光效渲染器一并传入目标数组与包围盒 | 荧光棒 + 光柱 |

- **常用机位方向（目标指向相机）**：正前平视 `(0, 0.05, 1)`、3/4 正面 `(0.32, 0.14, 1)`、3/4 背面 `(0.35, 0.12, -1)`。

---

## 5. 白色矢量 UI 图标规范（`gen_ui_icons.ps1`）

- 内部 `512×512` 抗锯齿绘制，双三次超采样输出 `256×256` RGBA；主色 `(250,250,252)`、辅色 `(215,240,244,255)`、角标深底圆托 `(235,32,38,52)`。
- 左右或编号变体统一复用主体图形，右下角 `(386,386)` 半径 `72px` 深底白边圆徽标 `L`/`R`/`1`/`2`。
- 扩展绘制原语时确认全部 `Draw-*` 已定义，顶部保持 `$ErrorActionPreference = 'Stop'`，文件保存为 **UTF-8 BOM**；运行：
  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File gen_ui_icons.ps1 -OutDir <目录> -PreviewDir <预览目录>
  ```
  并用 `read_file` 验收 `#1E222B` + `#2E3442` 深色底联系表 `sheet_ui_icons.png`。
