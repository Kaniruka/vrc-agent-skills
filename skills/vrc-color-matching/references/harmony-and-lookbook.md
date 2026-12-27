# 色调协调诊断、Lookbook 排版、纯黑底 MatCap 与落盘规范

本页覆盖 Tier 1（既有材质编排）与 Tier 2（材质参数 / 分件拆分 / MatCap 质感精调），以及跨版本通用的 Lookbook 验收与眼部/双模型落盘规范。贴图级像素重映射与 UV 遮罩换色见 [`texture-recolor-and-gradient.md`](texture-recolor-and-gradient.md)。

---

## 1. 色调不搭快速诊断（症状 → 根因 → 调法）

| 症状 | 根因 | 正向调法 |
| :--- | :--- | :--- |
| 整套看起来“脏/乱/像拼凑的” | 头发、衣服、眼睛各自高饱和且无统一冷暖锚点 | 按 **60-30-10 配比**收束：60% 主底色（发/衣大面）+ 30% 同温辅色（内衬/裙/外套）+ 10% 点缀呼应（瞳色/发带/挑染/耳尖） |
| 淡黄/浅米色显得像“厚重奶油”没质感 | 纯靠提亮主贴图黄色通道或压暗叠加，缺金属/丝缎高频反光 | 保留克制低饱和原底，叠加 **纯黑底丝绸金属 MatCap**（`256×256`、`Clamp`、`Screen`）拉开明暗丝带 |
| 银色发/暗色发在 Unity 里发灰、偏蓝或背面发浅 | ① `Screen (2)` 混合公式为 `max(dst+src-dst*src, dst)`，底色非纯 `#000000` 会向暗部叠加 `src*(1-dst)` 抬亮（如旧 `satin_metal_matcap` 均值≈99）；② `_RimFresnelPower` 过宽（<3.0）泛白裹住背面；③ 银色色带残留蓝偏 | ① MatCap 背景强制压至纯黑 `#000000`（参考 `matcap_liquid_silver` 四角 `(0,0,0)`），必要时调 `_MatCapShadowMask`（`0`=阴影生效，`1`=屏蔽）；② 收紧 `_RimFresnelPower` 至 **`3.1–3.5`**；③ 银色校准为中性低蓝钛灰阶 |
| 纯黑皮鞋或深色衣服只乘目标色变成“一团泥” | 源图亮度过低（`lum ≈ 8..53`），线性乘法提不起中调层次 | 转入 Tier 3：按亮度分位数（`p03/p96`）归一化映射到三段式暗/主/高光色带 |
| 用户要求“两种风格分开”却仍把两色混在一套里 | 习惯性给银发加蓝挑染、蓝发加银尾，违背独立风格意图 | 分别建纯色家族候选（全头同色系深浅层次 + 对应同色系 MatCap），绝不强行互掺 |
| 换完发色，某款深色猫耳/狐耳内侧冒出一圈浅白边 | 耳尾贴图内耳绒毛区未随主体暗度收束或过渡阈值错误 | 针对黑耳/深耳检查内耳轮廓边界，单独压暗过渡或重调阈值后复拍特写 |

---

## 2. 基于已有组合的协调杠杆（Tier 1 → Tier 2）

1. **Tier 1 · 既有组合编排（0 新资产）**：
   - 收集服装多套配色、头发多材质球与眼包多色号（如 `Lumiere Ciel Drops` 19 色），先按风格气质（清冷月夜 / 暗夜绯红 / 晴空治愈 / 温柔香草 / 甜酷樱莓）搭出 **4–5 套完整全身 Lookbook**。
   - 眼睛与发色/服装的呼应策略：
     - **同温融合**：银白雾灰发 + 天蓝校服 + 雾冰蓝眼（最耐看、不易出错）；
     - **冷暖微点缀**：冷银灰主调 + 极轻暖香槟/金星辉下虹膜（提气色、衬腮红）；
     - **撞色锚点**：暗黑服装 + 黑红/深紫发 + 同系宝石瞳（压得住视觉重心）。
2. **Tier 2 · 材质分件拆分与参数精调**：
   - **内衬与发带分色（`C1–C4` 模式）**：多数日系发型把 `Back/Bangs/Top`、`In Hair/Under Side`、`Ribbon` 拆为独立 Renderer 或材质槽——优先只换这些部件的既有材质（如纯白外发 × 雾蓝内衬与发带），零画新贴图即可极大拓展层次感。
   - **材质球轻量微调（lilToon 精确枚举与零 PNG 强杠杆）**：
     - 混合模式枚举（`lil_common_functions.hlsl:325-335`）：**`0 = Normal`、`1 = Add`、`2 = Screen`、`3 = Multiply`**（`Multiply` 建议关 `_MatCapEnableLighting`）；
     - **内置 `_MainTexHSVG` 调色**（`lts.shader:47`，默认 `(0,1,1,1)`，`H [-0.5,0.5] / S [0,2] / V [0,2] / G [0.01,2]`，可配 `_MainColorAdjustMask` `.r` 及 `_OutlineTexHSVG`）：**直接运行在线性 RGB 空间**（无 `lilLinearToSRGB`，仅在 ForwardNormal pass 执行），且 **不存在** `_Main2ndTexHSVG`/`_Main3rdTexHSVG`/`_EmissionHSVG`；
     - **Hue Shifting（色相偏移阴影）**：避免单纯压暗导致发泥，暖主调配微冷紫/蓝 `_ShadowColor` / `_Shadow2ndColor`，冷主调配清冷蓝灰或微粉灰阴影（配合 `_RimFresnelPower 3.1–3.5` 与 `_MatCapTex` / `_MatCapBlend 0.22–0.46`）。

---

## 3. Lookbook 预览状态覆盖与排版规范

- **开拍前必查的可变造型状态**：
  - 长发 / 短发切换（如 `mao_HairLong` 是否分别挂不同材质）；
  - 刘海放下 / 掀刘海（如 `mao_ponpa off.anim` — 放下刘海后才能真正看清前发尾渐变与脸颊色差）；
  - 耳朵、尾巴与鞋袜等共用/关联部件（确认全身比例重心，绝不只看头部特写）。
- **机位与留白**：
  - 统一使用 `Animator.GetBoneTransform(HumanBodyBones.Head)` 算机位（规避辅助体撑大包围盒）；
  - 四视角标准组合：**`head_short`（头部特写留足耳尖） / `long_front` / `long_back`（留足尾尖） / `short_back`**；鞋袜/下装改色加拍**局部近景 + 全身正面**；
  - 输出结构：总览对比板（含四色色卡）+ 既有款 vs 新增款全家福板 + 单款独立四视角卡；用户需要自己二次排版时同步保留无字原图到 `_预览输出\<任务>\renders\`。

---

## 4. 隔离落盘、眼部合成与双模型分叉（单一事实源）

1. **定制眼图合并与官方设置（SSOT）**：
   - 独立眼贴图合进脸部 `_MainTex` 时在 **Linear 色彩空间**合成，导出无 Alpha 的 `2048 BC7` 供 `face` 与 `face_alpha` 共用，同步更新 `_MainTex` / `_BaseMap` / `_BaseColorMap` 并置空 `_Main2ndTex`（留空给后期皮肤/妆容）。
   - 改任何作者原包遮罩前先查原始 `.meta` 的 **`sRGBTexture`**（如 `Berrixy` 的 `Alpha`/`Emission`/`Emission3` 保持 `true`，强改 Linear 会把眼部误差抬到 `p99 = 25/23`）。
   - 眼包自带瞳孔/高光时锁定 `pupil_x = 100`（`Lumiere Ciel Drops` 另需 `highlight_ALL_x = 100`）。
   - **渲染队列 YAML 校验**：保存后直接检查磁盘 `.mat` YAML 的 `m_CustomRenderQueue`（Unity `SaveAssets()` 可能重置为 `-1` 退回 `2460` 撞到半透明刘海；Shinano 透明脸需显式保持 **`2450`**）。
   - `oishii_hada` 皮肤与 `Lumiere Ciel Drops` 的 `_MatCap2nd` 碰撞处理见 [`../../vrc-avatar-editing/references/addon-install-and-li.md`](../../vrc-avatar-editing/references/addon-install-and-li.md) §4.1。
2. **双模型 / 妆容分叉隔离**：
   - 共用发色/耳尾材质可放同一变体目录（如 `HairColorVariants/Materials/`）；
   - 只要涉及**瞳色/脸图切换**，带妆模型（如普通 `Mao` 用 `body_CoolMakeup`）与原版脸模型（如 `Chibi_Mao` 用 `body`）**必须各自克隆独立眼部材质**，严禁共用导致妆容被抹掉或串妆。
3. **零额外同步 bit 扩容与图标一致性**：
   - 既有同步 `Int`（如 `Mao_HairColor`）默认占 `8 bits`（支持 `0..255`，VRChat 新版 SDK 亦可自定义缩减至 `2–8 bits`，`localOnly` 占 `0 bits`），追加新发色只需分配新整数（`4, 5, ...`），**新增同步 bit = `0`**；同时核对子菜单页数（≤8 格避免 `More` 翻页）。
   - 菜单头像图标统一 `256×256`、`mipmap=false`、`streamingMipmaps=false`、`Clamp`、`CompressedHQ`，与同组既有图标保持相同背景色（如 `#DCE1E9`）并归档至 `0.Global/ExMenu/Icons/`。
