---
name: vrc-texture-opt
description: VRChat 贴图显存与材质球优化专项：NDMF+AAO 真账审计、档位降尺/提档、UV 重排合图与双轴视觉验收。
disable-model-invocation: true
---

# VRChat 角色贴图显存与材质球优化

以 **显示效果可控、真账可复算、每步可回滚** 为原则，通过 6 阶段规范工作流优化 VRChat 角色（Unity Built-in / Linear / lilToon / MA / NDMF / AAO）的贴图显存与材质槽位。通用 Unity/MCP 底座约束（隔离、单份备份、CodeDom、Console、保存门禁与 `manage_asset` 删除）遵从 [`vrc-unity-core`](../vrc-unity-core/SKILL.md)。

## 按需加载的参考与脚本

- **档位上限、退化基准、格式选型（BC7/BC5/DXT1/BC4）与提档反向路径**（唯一判据数值来源）→ 读 [`references/tiers.md`](references/tiers.md)
- **UV 切割重排、单品合图合并材质球、ST 局部裁剪与 lilToon 源码陷阱** → 读 [`references/uv-repack-and-merge.md`](references/uv-repack-and-merge.md)
- **双轴视觉校验（量化轴 + 细节轴）、固定机位与单模块短闭环验图** → 读 [`references/visual-verification.md`](references/visual-verification.md)
- **显存 bpp 解析式、NDMF+AAO 真账测算与格式底层原理** → 读 [`references/texture-vram-reference.md`](references/texture-vram-reference.md)
- **一键只读全景审计脚本（NDMF 真账 + 共享冲突 + 动画曲线 + UV/Alpha 统计）** → 运行 [`scripts/audit_avatar_vram.cs`](scripts/audit_avatar_vram.cs)

## 核心铁律

1. **真账以 NDMF+AAO 编译态为准**：原始场景扫描常含被 AAO 自动剥离的僵尸大贴图，也会漏掉 Light Limit Changer 生成副本；前后显存均以纯内存 `AvatarProcessor.ProcessAvatar` + `AvatarPerformance.CalculatePerformanceStats` 及实测格式 bpp 解析式为准。
2. **隔离或就地（开工先拍板）**：若场景存在其他角色共用材质/贴图/网格，推荐走**副本隔离**（新建 `_Optimized/<角色名>_VRAM_Opt/`）；单角色场景或用户明确要求**就地修改**时，列出影响面确认后直接就地改，**不擅自克隆角色或场景副本**。
3. **保留正确导入开关**：默认保留 `mipmap`、`sRGB`、`Read/Write`、`Streaming`、`textureType`；新建或重烘模型贴图必须开 `streamingMipmaps = true`（UI 图标除外）。**显式例外**：磁盘原 PNG 实测全图 `Alpha == 255` 且对应不透明 Shader 时，允许设 `alphaSource = None` 并关闭 `Crunch`（DXT5 → DXT1 显存直接减半）；改遮罩 `sRGB` 前先核对官方原 `.meta` 设置。
4. **单模块短闭环 + 随时汇报**：每完成 **1 个模块** 立刻做单点近景验图，并向用户简报本模块实测进展、省下显存与取舍点；出现异常立刻单模块隔离回退，保持每步可独立验证。
5. **双轴独立验收**：量化轴（固定机位像素差 + 连通域归属）与细节轴（发丝/毛衣织物/眼睛/描边 2×/4× 目检）各自独立判定，任一轴失败即该部位不通过。

---

## 六阶段规范工作流

### 阶段 1 · 实测探查（只读，零写入）

运行 [`scripts/audit_avatar_vram.cs`](scripts/audit_avatar_vram.cs) 并核查历史台账 `<project>/.ops/vrc-texture-opt/ledger.tsv`：

1. 通过 `VRCAvatarDescriptor` 定位当前激活角色，扫描同场景其余角色识别共享材质/贴图/网格。
2. **纯内存模拟 NDMF + AAO 构建**：测出真实上传态 `textureMegabytes`、`materialCount`、唯一贴图 VRAM Top-10 与超规格贴图（≥4096）。若场景内有默认关闭的服装/换色变体（如 `CostumeChanger` 下的 `Stryde`/`Syzygy` 或 `MaterialSwap` 银发），**额外补报全服装开启态与全量依赖口径**，避免把默认态 `0.00 MB` 变化误判成无优化空间。
3. 扫描全部 `AnimationClip` 的 `material.*` 曲线与材质切换绑定，标记运行时动态切换的属性以完整保留对应贴图。
4. 对高占比与低 UV 填充候选，**直接从磁盘读原始 PNG**（绕开 Unity 已压缩图）统计：真实 UV 填充率、有效非零像素外接盒、`Alpha < 255` 占比、法线非平占比。

**完成判据**：激活角色与共享冲突清单落账、NDMF 编译态真实显存与 Top-10 已测出、动画材质属性与磁盘像素审计全部完成、零资产被修改。

### 阶段 2 · 方案与拍板（决策门禁）

基于阶段 1 真账，向用户呈现量化方案并确认四项决策（任一未确认不进入写入）：

1. **方向**：压缩（高显存 → 低显存）或提档（低显存 → 视觉更好，细则见 `references/tiers.md` §7）。
2. **目标档位**：**B 保值（视觉优先）** / **A 平衡** / **C 极致**（各档绝对上限与退化基准见 `references/tiers.md` §2–§4）。
3. **落盘策略**：**副本隔离**（共享场景默认推荐）或 **就地修改**（须附受影响角色清单）。
4. **优化范围与风险分级**：明确区分**安全级**手段（格式/分辨率/无效 Alpha 清理/符合门禁的 S1 半画幅叠层与受控 ST 裁剪/纯半画幅/四象限合并/主体不动塞缝合图）与**高危级**手段（开 Mipmap 的全脸窄条带 ST+Clamp 遮罩裁剪 H0，以及多 Mesh 复杂凹形岛全图拆岛重排 H1，尤其是毛衣针织等高频细节材质）；高危项须单独获准。

**完成判据**：方向、档位、策略、范围与高危项许可全部获用户明确拍板，预演前后显存与操作计划写入 `.ops/vrc-texture-opt/plan.json`。

### 阶段 3 · 隔离、备份与固定机位基线抓拍（首次写入前最后门禁）

1. **精准备份**：按 `vrc-unity-core` 在目标工程根目录 `_存档/<YYYYMMDD>_vram_opt/` 保留 **Single Backup**（含 `.unity`、涉及材质球、待改贴图 `.meta` 与导入设置 JSON，不重复写入 `.ops/`）。
2. **锁定机位拍前图**：按 `references/visual-verification.md` 用 Humanoid `Head` 骨骼固定相机参数并存 `cameras.json`，在**首次写入任何资产前**拍完覆盖全身、脸/眼/脖颈、头发、织物/服装、配饰与鞋袜的「优化前」基准图，保存到用户可见目录（如 `_预览输出/vram_opt_before/`）。

**完成判据**：场景与 `.meta` 字节级快照齐全、`cameras.json` 已锁定、所有待改部位均有优化前基准图落盘。

### 阶段 4 · 单模块短闭环执行（Tight Per-Module Loop）

按**收益风险比从高到低**逐模块推进（推荐顺序：皮肤/脸部遮罩与 ST 裁剪 → 无效 Alpha 与僵尸清理 → 安全级单品合图/半画幅 → 头发/高危拆岛）：

1. **隔离与生成**：共享资产先复制独立副本至 `_Optimized/<角色名>_VRAM_Opt/<模块>/`；需要 UV 重排或合图时严格遵守 `references/uv-repack-and-merge.md`（无旋转保切线、Union-Find 直接归属、精确三角形光栅化 + 单次 O(N) BFS 扩边、合图前核对 MatCap 互斥性）。
2. **分批导入防超时**：把「PNG 烘焙写盘 + 网格生成」与「`AssetDatabase.StartAssetEditing() / StopAssetEditing()` 批配置 `TextureImporter`」拆步执行（每批 ≤15 张），同步写入平台覆盖的 `maxTextureSize` 与 `format`（法线写 `BC5` 或无 Crunch `DXT5`，毛衣/平滑渐变禁用 Crunch），随后逐张回读核验命中。
3. **本模块单点即验即报**：每做完 **1 个模块**，立刻复现对应机位抓拍近景并**亲眼读图**比对基准图（必要时算 ROI 像素差）；向用户简报本模块实测省显存、目检结果及遇到的疑惑点。任一瑕疵立刻单模块隔离回退或定向修正，确认绿灯后再进入下一模块。

**完成判据**：所有计划模块均走完「落地 → 回读命中 → 单点目检通过 → 进度同步」闭环，每个失败或放弃的模块均已彻底回滚至原网格/原材质。

### 阶段 5 · 全量双轴复查与真账验收

1. **NDMF + AAO 终态真账**：纯内存重跑 `AvatarProcessor.ProcessAvatar` + `AvatarPerformance.CalculatePerformanceStats`，核对最终 `textureMegabytes`、`materialCount`、唯一贴图清单，确认无隐藏旧槽位残留（`_BaseMap` / `_BaseColorMap` / `_OutlineTex` 等）。
2. **双轴校验**：对全部固定机位拍完「优化后」图（保存到 `_预览输出/vram_opt_after/`），按目标档基准独立完成量化轴（连通域归属）与细节轴（发丝、眼睛、脖颈接缝、毛衣织物、金属饰品、描边 2×/4× 目检）。
3. **隔离与零副作用门禁**：断言同场景其余角色引用 `_Optimized` 目录数量 `== 0`；读取 Unity Console 确认无本次引入的 Error/Warning。

**完成判据**：NDMF 真账可复算、双轴均达目标档（或有用户书面接受记录）、他角色受影响数 = 0、Console 无新增报错。

### 阶段 6 · 清理、台账与交付

1. **清理零引用草稿**：按 `vrc-unity-core` 通过 MCP `manage_asset(action="delete")` 删净中途放弃的未引用网格/贴图与临时缓存文件。
2. **更新台账与保存**：逐张追加本次变动（含回退行）至 `<project>/.ops/vrc-texture-opt/ledger.tsv`，执行 `vrc-unity-core` Closing Gate 保存场景。
3. **交付报告**：输出固定结构摘要——方向与档位 → 前后 NDMF 真账对照 → 逐模块改动与合并明细 → 双轴验收结论与前后对比图目录 → 备份与回滚路径。

**完成判据**：零引用草稿已清、`ledger.tsv` 已更新、场景已保存（`isDirty == false`）、交付报告七项齐全。

---

## 高频踩坑速查（精选硬坑）

| 踩坑现象 | 根因 | 正向做法 |
| :--- | :--- | :--- |
| 遮罩改 `SingleChannel + BC4` 后 MatCap 变纯红 | DX11 下 `BC4` 采 `.rgb` 返回 `(r,0,0)`，lilToon `_MatCapBlendMask` 读 `.rgb` | 仅 Shader 明确只采 `.r` 时用 BC4；lilToon 采 `.rgb` 用 `Default + DXT1`（同 4 bpp 且中性灰） |
| 眼部 MatCap/自发光遮罩做了开 Mipmap 的 ST+Clamp 窄条带裁剪后，远距或斜角眼眶/脸颊/舌头透出反光 | 开启 Mipmap 时，远距/斜角降到 Mip 3–6 会将护边与白色眼罩平均成非零灰，经 `Clamp` 无限拉伸铺满全脸与口腔 | 全脸稀疏眼部遮罩优先保留完整 `[0..1]` 降尺至 `1024/512` `Default + DXT1`；确需窄条带 ST 裁剪归入 H0 并经远距/斜角/口腔实拍验收 |
| 裁了脸部 `_MatCap2ndBlendMask` 后睫毛沾上亮片 | `_GlitterColorTex` / `_MatCap2ndBlendMask` 共用 `sampler_MainTex` 的 `Repeat` | 确认网格 UV 全在 `[0, 1]` 后同步把 `_MainTex` 设为 `Clamp`；若 `uvBbox > 100%`（如配饰丝带），放弃裁图与 `Clamp` |
| 细条纹/字母遮罩降到 1K 后 B 档目检失败 | 高对比细线遮罩（袖口条纹、帽字、袜口）在 1K 处出现 `pct>8 > 0.5%` | 细线高对比遮罩保留 `2048 DXT1`（仍可去无效 Alpha 省一半显存） |
| 官方发光/透明遮罩强改 Linear 后发雾/羽化偏移，或保存后 `m_CustomRenderQueue` 撞到 `2460` | 作者原包 `.meta` 按 `sRGBTexture=true` 制作，或 `SaveAssets()` 重置队列为 `-1` | 按 [`vrc-shading-and-color/references/liltoon-skin-and-eyes.md`](../vrc-shading-and-color/references/liltoon-skin-and-eyes.md) §7 先查原 `.meta` 并在保存后直读磁盘 YAML 核对队列 |
| 某材质明明复用主贴图，编译后显存却凭空多出 `4–8 MB` | 材质修改了 `_MainTexHSVG != (0, 1, 1, 1)`，触发 `Light Limit Changer` 构建期额外烘焙 `*_llc_*` 贴图副本 | 审计时核查 `*_llc_*` 副本来源；需兼顾显存时评估将色偏直接合入原图或维持默认 HSVG |
| 脸部遮罩做了 ST 裁剪后瞳孔变淡/错位 | `lil_common_frag.hlsl` 中 `_Main3rdBlendMask` 直接采 `fd.uvMain` 忽略 `_ST` | 裁剪前查 `references/uv-repack-and-merge.md` 的 lilToon `_ST` 实测表，仅对支持 `_ST` 的槽位裁剪 |
| 皮肤遮罩改 DXT1 后脖颈出现明显色差接缝 | `neck_fade` / `refl_seamless` 等灰度图暗藏 1–2% 脖颈淡出 Alpha | 改格式前先磁盘实测 `Alpha < 255` 占比；有 Alpha 的平滑渐变遮罩保留 `BC7` |
| 毛衣复杂拆岛重排扯出黑条或整件贴图错套 | `bbox.Contains` 误吸凹槽内小岛，或原地 `CopySerialized` 与 NDMF Preview 缓存脱节 | 复杂凹形岛/毛衣列为高危级；拆岛用 Union-Find 岛 ID + 精确三角形光栅化，或保留原 UV 仅去无效 Alpha 与 Crunch |
| 金饰多材质合 1 后怀表白色表盘变黑 | 共用了另一材质的深色 `_MatCap2ndTex` 污染纯白高光象限 | 合图前核对所有材质的 `MatCap1/2` 贴图与 Mask 象限互斥性，互不兼容时清零无关象限 Mask |
| 原始扫描省了 20 MB，上传 VRChat 却没省那么多 | AAO 在构建时本来就会剥离关着开关的僵尸贴图 | 始终以纯内存 NDMF+AAO 编译后的 VRCSDK 数据作前后真账 |
| 单次脚本连续导入多张 2K BC7 触发 MCP 超时 | Unity CPU 同步 BC7 编码耗时长，超过 30s 桥接超时 | 将 PNG 写盘与 `StartAssetEditing/StopAssetEditing` 批导入拆成独立短步骤 |
| 删掉大贴图引用后显存仍居高不下 | `_BaseMap` / `_BaseColorMap` / `_OutlineTex` 等隐藏序列化槽位残留旧引用（如妆容包） | 降尺前先做无损去重与 `m_SavedProperties.m_TexEnvs` 逐槽清理，以 NDMF 依赖表验收 |
| 用 Crunch 当降显存手段，或关闭 mipmap 省显存 | Crunch 运行时仍解压为 DXT1/DXT5（显存零下降且损画质）；关 mipmap 远近皆糊且伤性能 | 降显存只靠分辨率、格式与 UV/合图；保留 mipmap，高质量材质关闭 Crunch |
| 旋转 UV 岛 90° 后法线明暗翻转 | 原 FBX 切线 `mesh.tangents` 按原 +U/+V 计算 | 带法线的网格重排仅做纯平移与等比缩放（`rotation = false`），100% 保留原切线 |
