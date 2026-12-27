# 透明底 3D 实物图标渲染与矢量 UI 规范

配合 [`../scripts/render_item_icons.cs`](../scripts/render_item_icons.cs) 与 [`../scripts/gen_ui_icons.ps1`](../scripts/gen_ui_icons.ps1)，零额度产出统一 `256×256` RGBA、深色轮盘边缘零白晕的菜单图标；若用户点名需要 AI 重绘 Q 版插画风图标，改用技能 [`vrc-ai-image-generation`](../../vrc-ai-image-generation/SKILL.md)（角色三视图采集用 [`../../vrc-avatar-editing/scripts/capture_avatar_views.cs`](../../vrc-avatar-editing/scripts/capture_avatar_views.cs)，组件图标绑定入口见 [`naming-and-l10n-rules.md`](naming-and-l10n-rules.md) §4.3）。

---

## 1. 症状 → 根因 → 解法速查表

| 症状 | 根因 | 解法 |
| :--- | :--- | :--- |
| 项链、项圈、兽耳或靴子拍出来只有几个像素马赛克 | 直接读取了 `Renderer.bounds`，被全身骨架或 Blendshape 隐藏的三角片拉大了包围盒 | 先烘培当前网格，跳过面积近似零的退化三角形重算精确世界包围盒，再用 §3 投影法求 `orthographicSize` |
| 按 Blendshape 隐藏无关部件后只拍出一张全透明空图 | 1）Edit Mode 下 `SetBlendShapeWeight` 后直接 `cam.Render()` 不会刷新 GPU 蒙皮；2）单网格内塌缩顶点仍留在原包围盒内 | 用 `BakeMesh(m, true)` 拷到临时 `MeshRenderer` 渲染；多配件合模走 §4「Blendshape 差分」筛选位移三角形 |
| 泡泡糖等局部形变单拍出来只有一个粉色扁圆球，看不出含义 | 脱离头部语境，单部件缺少识别特征 | 开启 `Gam_big` + `Gam_positon` 后，将 **头部以上 `Body` + `hair_base`** 一起烘焙同框拍摄 |
| 爪刀等薄长条道具斜拍时变成一条细黑棍，看不清弯刃与指环 | 默认世界斜视角未对齐物品平面 | 用 §4「最薄局部轴对齐」，比较本地包围盒三轴世界尺度后沿最短轴正对侧视拍摄 |
| 图标放进 VRChat 深色轮盘（`#1E222B`）外围出现一圈浅灰白晕 | 纯白/浅灰底直接按阈值抠图或非预乘插值缩放污染了半透明像素 RGB | 使用 §2 **黑白双底差分扣底** 反预乘还原前景本色，并以**预乘 Alpha 双线性**缩放到 `256×256` |
| 拍完图标后 Unity Console 报 `Releasing render texture that is set to be RenderTexture.active!` 或场景多出残留隐藏物体 | 销毁 `RenderTexture` 前未解绑 `cam.targetTexture`，或临时 `Camera`/`Mesh` 未加保护与清理 | `camGo.hideFlags = HideFlags.HideAndDontSave`，所有修改包入 `try/finally`，释放 `rt` 前强制置 `cam.targetTexture = null` |

---

## 2. 黑白双底差分透明渲染与预乘裁切

1. **双底采样**：使用 `512×512`（`rt.antiAliasing = 4`）正交相机，在同一机位与光照下，先后以纯黑背景 `(0,0,0,1)` 渲得 `B` 与纯白背景 `(1,1,1,1)` 渲得 `W`。
2. **精确反算透明度与本色**：
   - `alpha = clamp01(1 - ((W.r - B.r) + (W.g - B.g) + (W.b - B.b)) / 3)`；低于 `0.015` 视作纯透明 `(0,0,0,0)`。
   - 前景还原 RGB = `B / alpha`（反预乘）。该数学解天然保留半透明发光（如荧光棒光柱）与发丝/链条的抗锯齿边缘，零色边污染。
3. **方形紧裁与预乘缩放**：
   - 统计 `alpha > 0.05` 的像素包围盒，取最长边 `max(bw, bh) * 1.14` 作正方形裁剪框（保证四周留约 7% 安全边距）。
   - 用**预乘 Alpha（`r*a, g*a, b*a, a`）双线性插值**重采样至 `256×256` RGBA PNG 并还原 `rgb = premul / pa`，消除透明边缘黑边或白晕。

---

## 3. 紧凑取景与场景状态安全还原

- **紧凑世界包围盒投影**：
  1. 对待拍网格（`SkinnedMeshRenderer` 先 `BakeMesh`）遍历所有三角形，用 `Vector3.Cross(p1 - p0, p2 - p0).sqrMagnitude >= 1e-12f` 跳过被形态键缩成一点的隐藏三角形，累积精确世界 `Bounds`。
  2. 将相机置于 `bounds.center + dir * (bounds.size.magnitude * 3 + 0.3)` 并 `LookAt(center, upVec)`。
  3. 将世界 `Bounds` 的 8 个角点投影到相机的 `right` 与 `up` 向量上，取绝对值最大值 `max(maxR, maxU) * margin`（推荐 `margin = 1.15 ~ 1.20`）设为 `cam.orthographicSize`。
- **完整状态快照与 `finally` 还原**：
  - 拍摄前记录角色下所有 `Renderer.enabled`、沿途被激活父链物体的 `activeSelf`（针对默认隐藏的 `outer`、`hat`、`glass`、`candy`、`knife`）以及被改动的 `SkinnedMeshRenderer` 全部 Blendshape 权重。
  - 所有临时相机、网格、临时 `Texture2D`（含 `texB`、`texW`）与 `RenderTexture` 必须在 `finally` 块中恢复并 `DestroyImmediate`，释放 `rt` 前先置 `cam.targetTexture = null` 且 `if (RenderTexture.active == rt) RenderTexture.active = null;`。

---

## 4. 零件孤立手法速查表

| 场景特征 | 孤立算法与操作 | 实际应用示例 |
| :--- | :--- | :--- |
| 单网格合并多饰品/多发片，且自带 `<部件>_off` 形态键 | **Blendshape 差分**：权重全归 `0` 烘 `m0` → 仅把目标 `_off` 设 `100` 烘 `m1` → 仅保留至少一个顶点位移平方 `> 1e-6f` 的三角形（`isolateByBlendshape`） | `hair_base` 配合 `short_L_off` / `short_R_off` 孤立左/右鬓发；`acce` 配合 `listband_off` / `mask_off` 孤立护腕与口罩 |
| 左右成对或跨距极大的穿戴物（双袖套、双手套） | **世界坐标过滤**：`bakeFiltered` 按三角形质心 `p.x > 0` 仅留右侧单只，配合斜角特写占满画幅 | `arm cover`（袖套）、`gloves`（手套） |
| 极薄、狭长或扁平刀具道具 | **最薄局部轴对齐**：比较 `mesh.bounds.size` 各分量乘以 `lossyScale` 的实际世界长度，沿最短轴方向垂直拍摄（`renderBroadside`） | `Karambit knife`（爪刀 1 / 2 侧面完全展开刀锋与指环） |
| 依赖局部表情或佩戴语境的开关 | 设置相应形态键后连同关联基准部件一起烘焙（局部裁剪 `p.y > 头部底线`） | 掀刘海（`ponpa_on=100` + `hair_base`）；泡泡糖（`Gam_big` + `Gam_positon` + 头部 `Body` + `hair_base`） |
| 含独立光源/特效子网格的组合道具 | 目标数组与包围盒同时传入本体和光效渲染器 | 荧光棒本体 `penlight` + 光柱子网格 `light` |
| 同一物品的佩戴位置切换 | 保持相同裁剪网格，改用低视角/俯仰角区分上下位差 | 眼镜（`Glasses` 斜正前） vs 眼镜上推（`GlassesUp` 微仰拍角度区分） |

---

## 5. 常用机位方向向量（目标中心指向相机）

- **正前平视**：`new Vector3(0f, 0.05f, 1f)` — 全套发型、全套服装、外套/T恤/裤子
- **3/4 正面斜侧**：`new Vector3(0.32f, 0.14f, 1f)` — 耳尾组合、项圈/面罩、泡泡糖特写、眼镜
- **3/4 背面斜侧**：`new Vector3(0.35f, 0.12f, -1f)` — 长发背面、尾巴、尾巴绑带

---

## 6. 白色矢量 UI 图标规范（`gen_ui_icons.ps1`）

当菜单条目属于功能分类、抽象状态、左右切换或参数调节时，使用 [`../scripts/gen_ui_icons.ps1`](../scripts/gen_ui_icons.ps1) 生成全套风格一致的白色极简剪影图标：

- **规格与配色**：内部在 `512×512` 透明画布抗锯齿绘制，双三次超采样输出 `256×256` RGBA PNG；主色 `(250,250,252)`、次层辅色 `(215,240,244,255)`、角标深色圆托 `(235,32,38,52)`。
- **对称与序号复用规范**：左右开关（`左手小刀`/`右手小刀`、`左手世界固定`/`右手世界固定`、`左手荧光棒`/`右手荧光棒`）及编号变体（`手势变体 1`/`2`）统一复用主体图形，仅在右下角 `(386,386)` 绘制半径 `72px` 深底白边圆形徽章标识 `L` / `R` / `1` / `2`。
- **新增或扩展图标步骤**：
  1. 在脚本末尾追加绘图块并调用 `Save-Icon $bmp $g 'UI_<Name>.png'`（可复用 `New-Canvas`、`New-Pen`、`Draw-Badge`、`Draw-Sparkle` 等原语），运行前确认全部被调用的 `Draw-*` 助手函数均已定义（如扩充 `Draw-Gear`、`Draw-Cardigan` 等），脚本顶部保持 `$ErrorActionPreference = 'Stop'` 防止缺失函数后仍伪报生成成功；同步更新文件头注释清单。
  2. 运行验证：`powershell -NoProfile -ExecutionPolicy Bypass -File gen_ui_icons.ps1 -OutDir <目录> -PreviewDir <预览目录>`。
  3. 用 `read_file` 验收脚本生成的 `#1E222B` + `#2E3442` 圆托联系表 `sheet_ui_icons.png`，确认视觉权重均衡、徽章清晰不压主体。
  4. 脚本保存时务必保留 **UTF-8 BOM**（若后续混入非 ASCII 字符，无 BOM 会触发 PowerShell 5.1 解析异常）。
