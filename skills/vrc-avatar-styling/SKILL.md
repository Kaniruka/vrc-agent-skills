---
name: vrc-avatar-styling
description: VRChat 改模造型共创与 BOOTH 选品（止于 Unity 开工前）：3D 素体锚定试穿对齐视觉共识、VRCSeeker 视觉反搜与 BOOTH 真品核验，交付可复现蓝图与装配清单，或体检已有 BOOTH 链接。
---
# VRChat 改模形象共创与现实复现

把用户脑中的 **Vibe Brief**（角色感觉、氛围、发色、异瞳、穿搭方向）转化为**视觉共识**，并落地为 100% 真实可买、可在 Unity VRChat 复现的 **Reproducible Blueprint** 与 `assembly_manifest.json`（交付止于 Unity 开工前，不直接操作 Unity 工程）。

## 核心铁律

- **全链路参考锚定（严禁直出）**：每一次生图都必须基于本地 3D **Avatar Anchor**（或眼瞳 UV 底图）做参考编辑；只把 2D 灵感图转译为文字特征与配色描述。
- **按阶段按需读取（控制上下文）**：`scripts/*.py` 作为黑盒 CLI 使用 `--help` 查阅参数，无需通读源码；39 款素体清单用 `python scripts/anchor_prep.py --list` 查询，无需整文件读取 `anchor_index.json`（造型选素体时查阅 [`references/avatar-base-catalog.md`](references/avatar-base-catalog.md)）。规划预算时默认用户已拥有主流目标素体。
- **中文优先呈现**：将日文商品名、规格、标签与工程说明译为中文，括号保留日文原名与店铺名以便核对购买。
- **凭证安全**：`VRCSEEKER_API_KEY` 与 `BOOTH_COOKIE` 仅从环境变量或未入库的本地 `.env`（模板见 [`.env.example`](.env.example)）读取，不写入日志、蓝图或技能文件；缺 Key 时指引用户直接粘贴到本地 `.env` 文件中后回复“已配置”，引导用户避免在聊天框发送明文密钥。

## 按意图分流

- **路径 A · 感性造人（默认主路，有 Vibe Brief / 灵感图 / 角色复刻）**：执行完整闭环 `Stage 0 → Stage 4`。
- **路径 B · 明确选品（已锁定素体 + 具体风格词，或无 VRCSeeker Key / 无生图能力）**：执行 `Stage 0` 后直入 `Stage 2`（Grounded-First 检索 + Contact Sheet 看版）→ `Stage 3` → `Stage 4`。
- **路径 C · 已有链接体检（用户直接贴 BOOTH 链接）**：直接运行 `python scripts/booth_fetch.py item <urls> --avatar <slug> --full-description`，对照 [`references/mochifitter-and-checks.md`](references/mochifitter-and-checks.md) 输出适配、改色与装配指引，并按需衔接 `Stage 3` 实装试穿。

## 工作流（Stage 0 – Stage 4）

### Stage 0：环境探测与素体锚点就位

1. 若本地存在 `vrc_curated_index.json`，先读取历史偏好店铺与 `seen_items`。
2. 按目标素体自动拉取并裁切干净的单人 3D **Avatar Anchor** 到本地缓存（索引外素体加传 `--booth-id <id>`）：
   ```bash
   python scripts/anchor_prep.py --slug <slug>
   ```
   若返回 `error: "cloudflare_challenge"`（HTTP 403），直接提示用户切换代理节点后重试，勿尝试绕过或通读脚本排查。
3. 探测 VRCSeeker 可用性（自动读取 `.env` 中的 `VRCSEEKER_API_KEY`）：
   ```bash
   python scripts/vrcseeker_client.py health --summary
   ```
   若 `auth_configured: false`，告知用户本地 `.env` 的绝对路径和 `VRCSEEKER_API_KEY=...` 模板行，由用户自行写入 `.env` 或选择降级为路径 B。
4. 确认当前宿主是否具备参考图编辑能力（有则启用 **Anchored Dressing**；无则在 Stage 3 自动降级为真图 Lookboard + 外部试穿提示词包）。

**完成标准**：本地 `.cache/anchors/<slug>/front_full.png` 与 `front_face.png` 均已就位，且已明确当前运行模式（完整双引擎 / 无 Key 降级 / 无生图降级）。

### Stage 1：Concept Dressing 视觉定调（完整双引擎路径）

*仅在具备 VRCSeeker Key、具备参考图编辑能力、且用户处于模糊灵感/感性造人/原设角色复刻阶段时执行；需求明确或降级模式直接跳至 Stage 2。*

1. 核齐核心 **Vibe Brief**（目标素体、气质氛围、发色/发型轮廓、眼瞳特征、衣装主题与使用场景），自动补全缺失配色细节；涉及**角色复刻或多件拼装（Kitbash）**时，逐项锁定三区轮廓再动笔：
   - **上装结构与下摆边界**（独立抹胸/短上衣 vs 连体服、露腰/露背边界）；
   - **下装与腰部层次**（热裤/短裙剪裁、腰带层数、独立开衩腰裙）；
   - **鞋型与袜套高度**（鞋跟/鞋头特征、过膝袜/脚踝袜套高度）。
2. 读取 [`references/visual-style-prompts.md`](references/visual-style-prompts.md)，按 **Concept Dressing** 模板严格锚定 `.cache/anchors/<slug>/front_full.png` 生成 1–2 套纯白底 Unity `lilToon` 3D 概念试穿图（要求生图子代理返回最终文件的绝对路径）。
3. **强制停顿对齐**：向用户展示 3D 概念图与三区轮廓拆解，**立即结束当前回合等待用户回复**；按用户反馈微调，直到用户明确认可概念方向后再启动 Stage 2。

**完成标准（硬停顿门禁）**：用户已在本回合之后的回复中明确认可 3D 概念试穿方向（未获用户确认前，不得提前启动 Stage 2 反搜或 Stage 3 实装试穿）。

### Stage 2：双引擎真实组件召回、核验与 Contact Sheet 排雷

进入本阶段再读取 [`references/search-algorithm.md`](references/search-algorithm.md) 与日文词典 [`references/jp-style-dictionary.md`](references/jp-style-dictionary.md)。检索与核验命令统一附加 `--summary` 直接查看终端精简列表（完整 JSON 用 `-o` 落盘，避免手写 JSON 解析脚本）。

1. **三类 3D 网格资产（衣装 / 发型 / 配饰）召回**：
   - **有 Concept 图 + VRCSeeker Key**：并行调用整图拆解反搜、自然语言语义搜及（按需）SAM 2 点选单件反搜；多件拼装场景按细分槽位（如上装/下装/外套/鞋袜/耳尾）拆池召回：
     ```bash
     python scripts/vrcseeker_client.py decompose <concept_img> --detail full --top-k 12 --summary -o <tmp>/decompose.json
     python scripts/vrcseeker_client.py text "<中文/日文氛围描述>" --pool clothing --top-k 12 --summary -o <tmp>/lens_text.json
     python scripts/vrcseeker_client.py point --query-id <qid> --x <0..1> --y <0..1> --pool clothing --summary -o <tmp>/pt.json
     ```
   - **无 Concept 图但有 Key**：使用 `vrcseeker_client.py text`（分 `clothing`/`hair`/`accessories` 池）配合 `booth_fetch.py discover`。
   - **无 Key 降级**：直接运行并发提速后的 `python scripts/booth_fetch.py discover "<日文词>" --category <3D分类> --avatar <slug> --index <curated_index> --summary`。
2. **并发真品核验与素体/停售过滤**：
   - 将 VRCSeeker 候选（支持 `decompose`、`point`、`text`、`image` 全部输出结构）送入 `booth_fetch.py verify-ids`（自动剔除 `3Dキャラクター` 素体本体、`is_end_of_sale` / `is_sold_out` 停售件，按 `variations[]` 精确核验目标素体原生支持与真实规格价格）：
     ```bash
     python scripts/booth_fetch.py verify-ids --from-json <tmp>/decompose.json --from-json <tmp>/lens_text.json --slot clothing --avatar <slug> --category 3D衣装 --summary -o <tmp>/verified_clothing.json
     ```
3. **2D 贴图槽位（眼瞳必做 / 妆容按需）**：
   - 使用 `booth_fetch.py discover "アイテクスチャ <元素词>" --category 3Dテクスチャ --avatar <slug> --summary`（脚本已禁止对贴图误标 MochiFitter，优先匹配原生或通用眼瞳 UV；缺失特定元素时按 [`references/mochifitter-and-checks.md`](references/mochifitter-and-checks.md) 启用路径 B）。
4. **Contact Sheet 低成本视觉质检与单品精查**：
   - 每个槽位生成 **1 张带编号、真实价格、スキ数与适配标牌的 Contact Sheet PNG**，Agent 仅需读取这 1 张拼图即可完成视觉一票否决（拦截跑题/粗糙渲染，宁缺毋滥）：
     ```bash
     python scripts/booth_fetch.py contact-sheet --from-json <tmp>/verified_clothing.json --out <tmp>/sheet_clothing.png --title "Clothing"
     ```
   - 核查入围单品的完整部件清单 / Mesh 开关或所有多角度实拍图（如第 10–16 张部件拆解图）时，使用单品精查与全图集，勿手写爬虫：
     ```bash
     python scripts/booth_fetch.py item <id1> <id2> --avatar <slug> --full-description --gallery-sheet <tmp>/gallery.png --summary -o <tmp>/details.json
     ```

- **多件拼装遇 BOOTH 无同款异形件**：经 2–3 轮视觉/词法检索确认无高还原现货时，坦诚告知差距，将该槽位标记为「Blender 轻改模/跨模移植」并在开工阶段移交 [`vrc-fitting-and-physics`](../vrc-fitting-and-physics/SKILL.md)，避免强拼失真套装。

**完成标准**：每个所需槽位均已通过真实 BOOTH JSON 核验与 Contact Sheet 视觉质检（或明确标记转 Blender 定制），产出高颜值、在售、适配明确的候选池。

### Stage 3：Grounded Try-On 实装试穿与视觉共识循环

1. **AI 主动组套试穿对齐**：从 Stage 2 过关真品中主动搭配 **1–2 套完整组合**，按需下载入围商品实拍图（最多 24 件；需要特定编号的配色/部件图时传 `--indices 0,14,15`）：
   ```bash
   python scripts/booth_fetch.py download --ids <id1,id2,...> --out <tmp>/dl --max-per-item 3
   ```
2. **执行双通道实装试穿（或优雅降级）**：
   - 按 [`references/visual-style-prompts.md`](references/visual-style-prompts.md) 分别执行 **Full-Body Pass**（`[front_full.png, BOOTH 衣装图, 可选 BOOTH 发型图]`）与 **Face/Eye Pass**（`[front_face.png, BOOTH 眼瞳/妆容图, 可选 BOOTH 发型图]`），要求图像编辑子代理返回落盘文件的**完整绝对路径**。
   - 多套对比或 A/B 眼瞳对比使用内置脚本横向拼成**单张 PNG**（4px `#EBEBEB` 分隔线），组件实拍拼版用 `lookboard` 生成，无需手写 Pillow 脚本：
     ```bash
     python scripts/compose_images.py stitch <img_a> <img_b> --labels "Set A,Set B" --out <out>/tryon_AB.png
     python scripts/compose_images.py lookboard --items-json <tmp>/lb_spec.json --title "BOOTH Lookboard" --out <out>/lookboard.png
     ```
   - **无生图能力宿主降级**：直接用 `compose_images.py lookboard` 把素体锚点与选定 BOOTH 真图拼成单张组合 Lookboard PNG，并附上整理好的外部试穿提示词包。
3. **按感性反馈迭代换件**：用户指出某部位不对味时，展示对应槽位的 **Contact Sheet**，或用 `vrcseeker_client.py image-url <liked_booth_img>` / `booth_fetch.py shop <subdomain> "<词>" --fallback-list` 找视觉近邻与同店单品替换后重试穿，直至用户确认达成 **Visual Consensus**。

**完成标准**：用户已明确认可最终实装组合与每件商品的 BOOTH ID。

### Stage 4：Reproducible Blueprint、Assembly Manifest 与索引交付

1. **Unity 复现核查**：进入本阶段读取 [`references/mochifitter-and-checks.md`](references/mochifitter-and-checks.md) 完成 5 维核查（Shader 统一、穿模高危区、MA/PhysBone 冲突、改色 PSD/Mask 齐备度、眼瞳/妆容 UV 绑定）。
2. **生成机器可读 `assembly_manifest.json`**：
   ```bash
   python scripts/booth_fetch.py manifest-init --avatar <slug> --outfit <id> --hair <id> --eyes <id> --accessories <ids> --out <out>/assembly_manifest.json
   ```
   按需补充异瞳左右色值、目标发色/衣色 Hex 与隐藏原素体 Mesh 备注（格式见 [`assets/assembly-manifest-template.json`](assets/assembly-manifest-template.json)）。
3. **交付完整定妆蓝图**：按 [`assets/blueprint-template.md`](assets/blueprint-template.md) 输出 Markdown 蓝图（视觉共识定妆图、精确规格采购表、配色改色配方、日文要点翻译与 Unity 开工指引）。
4. **自动更新本地品味索引**：
   ```bash
   python scripts/booth_fetch.py index-update --index <path>/vrc_curated_index.json --seen <shown_ids> --approved-json <tmp>/final_items.json
   ```

**完成标准**：Markdown 蓝图、`assembly_manifest.json` 已完整交付，且本地 `vrc_curated_index.json` 已同步更新。
