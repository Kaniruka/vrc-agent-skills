---
name: vrc-avatar-styling
description: 将脑中的 VRChat 二次元角色形象感觉（氛围/穿搭/发型/异瞳等）通过 3D 素体锚定试穿对齐视觉共识，结合 VRCSeeker 视觉反搜与 BOOTH 真品核验，交付可在 Unity VRChat 复现的改模蓝图与装配清单。适用于从零构思改模形象、按氛围找真实 BOOTH 穿搭、或核查已有 BOOTH 链接的素体适配与复现方案。
---
# VRChat 改模形象共创与现实复现

把用户脑中的 **Vibe Brief**（角色感觉、氛围、发色、异瞳、穿搭方向）转化为**视觉共识**，并落地为 100% 真实可买、可在 Unity VRChat 复现的 **Reproducible Blueprint** 与 `assembly_manifest.json`（交付止于 Unity 开工前，不直接操作 Unity 工程）。

## 核心铁律

- **全链路参考锚定（严禁直出）**：每一次生图都必须基于本地 3D **Avatar Anchor**（或眼瞳 UV 底图）做参考编辑；只把 2D 灵感图转译为文字特征与配色描述。
- **39 款素体单一真源**：[`assets/anchors/anchor_index.json`](assets/anchors/anchor_index.json) 索引全部 39 款女性二次元人形 / 兽耳素体，开箱即用；造型选素体时查阅 [`references/avatar-base-catalog.md`](references/avatar-base-catalog.md)。规划预算时默认用户已拥有主流目标素体。
- **中文优先呈现**：将日文商品名、规格、标签与工程说明译为中文，括号保留日文原名与店铺名以便核对购买。
- **凭证安全**：`VRCSEEKER_API_KEY` 与 `BOOTH_COOKIE` 仅从环境变量或未入库的本地 `.env`（模板见 [`.env.example`](.env.example)）读取，不写入日志、蓝图或技能文件。

## 按意图分流

- **路径 A · 感性造人（默认主路，有 Vibe Brief / 灵感图）**：执行完整闭环 `Stage 0 → Stage 4`。
- **路径 B · 明确选品（已锁定素体 + 具体风格词，或无 VRCSeeker Key / 无生图能力）**：执行 `Stage 0` 后直入 `Stage 2`（Grounded-First 检索 + Contact Sheet 看版）→ `Stage 3` → `Stage 4`。
- **路径 C · 已有链接体检（用户直接贴 BOOTH 链接）**：直接运行 `python scripts/booth_fetch.py item <urls> --avatar <slug>`，对照 [`references/mochifitter-and-checks.md`](references/mochifitter-and-checks.md) 输出适配、改色与装配指引，并按需衔接 `Stage 3` 实装试穿。

## 工作流（Stage 0 – Stage 4）

### Stage 0：环境探测与素体锚点就位

1. 若本地存在 `vrc_curated_index.json`，先读取历史偏好店铺与 `seen_items`。
2. 按目标素体自动拉取并裁切干净的单人 3D **Avatar Anchor** 到本地缓存（索引外素体加传 `--booth-id <id>`）：
   ```bash
   python scripts/anchor_prep.py --slug <slug>
   ```
3. 探测 VRCSeeker 可用性（自动读取 `.env` 中的 `VRCSEEKER_API_KEY`）：
   ```bash
   python scripts/vrcseeker_client.py health
   ```
4. 确认当前宿主是否具备参考图编辑能力（有则启用 **Anchored Dressing**；无则在 Stage 3 自动降级为真图 Lookboard + 外部试穿提示词包）。

**完成标准**：本地 `.cache/anchors/<slug>/front_full.png` 与 `front_face.png` 均已就位，且已明确当前运行模式（完整双引擎 / 无 Key 降级 / 无生图降级）。

### Stage 1：Concept Dressing 视觉定调（完整双引擎路径）

*仅在具备 VRCSeeker Key、具备参考图编辑能力、且用户处于模糊灵感/感性造人阶段时执行；需求明确或降级模式直接跳至 Stage 2。*

1. 核齐核心 **Vibe Brief**（目标素体、气质氛围、发色/发型轮廓、眼瞳特征、衣装主题与使用场景），自动补全缺失配色细节。
2. 遵循 [`references/visual-style-prompts.md`](references/visual-style-prompts.md) 的 **Concept Dressing** 模板，严格锚定 `.cache/anchors/<slug>/front_full.png` 生成 1–2 套纯白底 Unity `lilToon` 3D 概念试穿图。
3. 展示概念图与用户快速对齐感觉，按反馈微调至方向明确。

**完成标准**：用户已认可 3D 概念试穿方向，产出可用于视觉反搜的 3D 概念图。

### Stage 2：双引擎真实组件召回、核验与 Contact Sheet 排雷

详见 [`references/search-algorithm.md`](references/search-algorithm.md) 与日文词典 [`references/jp-style-dictionary.md`](references/jp-style-dictionary.md)。

1. **三类 3D 网格资产（衣装 / 发型 / 配饰）召回**：
   - **有 Concept 图 + VRCSeeker Key**：并行调用整图拆解反搜与自然语言语义搜：
     ```bash
     python scripts/vrcseeker_client.py decompose <concept_img> --detail full --top-k 12 -o <tmp>/decompose.json
     python scripts/vrcseeker_client.py text "<中文/日文氛围描述>" --pool clothing --top-k 12 -o <tmp>/lens_text.json
     ```
   - **无 Concept 图但有 Key**：使用 `vrcseeker_client.py text`（分 `clothing`/`hair`/`accessories` 池）配合 `booth_fetch.py discover`。
   - **无 Key 降级**：直接运行并发提速后的 `python scripts/booth_fetch.py discover "<日文词>" --category <3D分类> --avatar <slug> --index <curated_index>`。
2. **并发真品核验与素体/停售过滤**：
   - 将 VRCSeeker 候选送入 `booth_fetch.py verify-ids`（自动剔除 `3Dキャラクター` 素体本体、`is_end_of_sale` / `is_sold_out` 停售件，按 `variations[]` 精确核验目标素体原生支持与真实规格价格）：
     ```bash
     python scripts/booth_fetch.py verify-ids --from-json <tmp>/decompose.json --from-json <tmp>/lens_text.json --slot clothing --avatar <slug> --category 3D衣装 -o <tmp>/verified_clothing.json
     ```
3. **2D 贴图槽位（眼瞳必做 / 妆容按需）**：
   - 使用 `booth_fetch.py discover "アイテクスチャ <元素词>" --category 3Dテクスチャ --avatar <slug>`（脚本已禁止对贴图误标 MochiFitter，优先匹配原生或通用眼瞳 UV；缺失特定元素时按 [`references/mochifitter-and-checks.md`](references/mochifitter-and-checks.md) 启用路径 B）。
4. **Contact Sheet 低成本视觉质检**：
   - 每个槽位生成 **1 张带编号、真实价格、スキ数与适配标牌的 Contact Sheet PNG**，Agent 仅需读取这 1 张拼图即可完成视觉一票否决（拦截跑题/粗糙渲染，宁缺毋滥）：
     ```bash
     python scripts/booth_fetch.py contact-sheet --from-json <tmp>/verified_clothing.json --out <tmp>/sheet_clothing.png --title "Clothing"
     ```

**完成标准**：每个所需槽位均已通过真实 BOOTH JSON 核验与 Contact Sheet 视觉质检，产出高颜值、在售、适配明确的候选池。

### Stage 3：Grounded Try-On 实装试穿与视觉共识循环

1. **AI 主动组套试穿对齐**：从 Stage 2 过关真品中主动搭配 **1–2 套完整组合**，按需下载入围商品实拍图：
   ```bash
   python scripts/booth_fetch.py download --ids <id1,id2,...> --out <tmp>/dl --max-per-item 3
   ```
2. **执行双通道实装试穿（或优雅降级）**：
   - 按 [`references/visual-style-prompts.md`](references/visual-style-prompts.md) 分别执行 **Full-Body Pass**（`[front_full.png, BOOTH 衣装图, 可选 BOOTH 发型图]`）与 **Face/Eye Pass**（`[front_face.png, BOOTH 眼瞳/妆容图, 可选 BOOTH 发型图]`），多套或 A/B 眼瞳对比用 PIL 横向拼成**单张 PNG** 展示给用户。
   - **无生图能力宿主降级**：把素体锚点与选定 BOOTH 真图拼成单张组合 Lookboard PNG，并附上整理好的外部试穿提示词包。
3. **按感性反馈迭代换件**：用户指出某部位不对味时，展示对应槽位的 **Contact Sheet** 或用 `vrcseeker_client.py image-url <liked_booth_img>` / `booth_fetch.py shop <subdomain>` 找视觉近邻替换后重试穿，直至用户确认达成 **Visual Consensus**。

**完成标准**：用户已明确认可最终实装组合与每件商品的 BOOTH ID。

### Stage 4：Reproducible Blueprint、Assembly Manifest 与索引交付

1. **Unity 复现核查**：按 [`references/mochifitter-and-checks.md`](references/mochifitter-and-checks.md) 完成 5 维核查（Shader 统一、穿模高危区、MA/PhysBone 冲突、改色 PSD/Mask 齐备度、眼瞳/妆容 UV 绑定）。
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
