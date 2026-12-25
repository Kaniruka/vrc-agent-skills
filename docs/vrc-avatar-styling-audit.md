# `vrc-avatar-styling` 技能一手实证深度审计报告

**审计日期**：2026-12-24  
**审计目标**：`f:\Workspace\Release\Skills\vrc-avatar-styling\` 全量代码、规范文档、本地锚点资产、外部在线接口（BOOTH API & BOOTH Lens MCP）及真实用户端到端链路  
**审计基准（用户真实产品愿景）**：
> 用户在脑中构想一套想要的 VRChat 角色形象（氛围、穿搭类型、异瞳/双马尾等二次元特征）→ **用户提感觉，AI 通过试穿视觉对齐最终达成共识** → **AI 匹配/拼出真实可采购的 BOOTH 组件并面向现实可复现的 Unity VRChat 模型落地**（而非仅为“买前排雷”）；且需明确 **BOOTH Lens MCP** 与 **AI 试穿** 在产品中的核心利用方式。

---

## 执行摘要（Executive Summary）

本次通过全量源码阅读、磁盘资产清点、在线 HTTP/MCP 协议探测、真实 BOOTH 端到端检索与缩略图视觉核查，得出 **5 项核心结论**：

| 严重度 | 核心发现 | 一手证据摘要 | 对用户真实愿景的影响 |
| :--- | :--- | :--- | :--- |
| **P0 架构错位** | **技能工作流与用户真实愿景完全倒置** | [`SKILL.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/SKILL.md#L13-L35) 明确禁止 Gate 1 使用 AI 生图、将试穿后置为可选“买前排雷”（Gate 4），且明确止步于“Unity 开工前” | 无法实现“用户提感觉 → AI 试穿对齐共识 → 反搜真实组件 → Unity 复现”的闭环 |
| **P0 流程死锁** | **Gate 0 / Gate 4 双锚点守卫在当前仓库下 100% 死锁** | [`avatar-whitelist.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/avatar-whitelist.md#L21-L23) 仅有 1 条 `manuka` 且状态为 `partial_anchors`（**0 款 `ready`**）；全目录 `assets/anchors/` 下 **`front_full.png` 数量为 0** | 严格执行 [`SKILL.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/SKILL.md#L12-L26) 规则时，**没有任何一款素体能进入 Gate 4 试穿** |
| **P0 工具失效** | **BOOTH Lens MCP 缺少鉴权文档；Stage 2 `expand` 静态抓取实质瘫痪** | `https://booth.catlee.fun/mcp/` 实测返回 `HTTP 401 missing_api_key`（需 `Bearer bl_live_...`）；`expand` 实测 **37.39s 产出 0 条跨店 Hop-2 结果**，把简介里的 `lilxyzw`/`komado`/`paryi` 和广告域 `s6.booth.pm` 误当关联店铺 | 技能最宣称的两大核心召回能力（语义/视觉反搜 + 2-Hop 小众挖宝）在开箱环境下均无法生效 |
| **P1 算法失真** | **`booth_fetch.py` 存在多处真实数据误判与高延迟** | 4 次 `discover` 单次耗时 **35.7s–48.0s**（文档宣称 5–15s）；将含 `追加対応予定 マヌカ` 的未支持眼瞳（`7564705`/`8168606`）误标为 `native`；对 2D 眼瞳贴图（`9416025`）误标 `mochifitter_hot`；`水色界隈` 主流桶第 2 名（`8513811`, `q=1.0`）实为**露肤比基尼** | 纯文本检索在“氛围→真实组件”场景下极易翻车，甚至引导用户买错不兼容贴图 |
| **P1 锚点瑕疵** | **本地 50.35 MB 锚点库冗余达 69.5%，且核心素体底图不适合作 AI 试穿基准** | `assets/anchors/` 共 262 文件 / 50.35 MB，仅 80 文件 / 15.36 MB 被引用（34.99 MB 冗余，29 个孤儿 `front_face.png`）；视觉核查 `manuka/raw/5058077_1.jpg` 为**三体并排含内衣+黄瓷砖底**，`front_face.png` 仅 **266×246 px** | 直接送入生图模型极易触发多人复制、NSFW 误判、文字残留与脸部糊化 |

---

## 一、全量代码、规范与资产一致性审计

### 1.1 规范文档与代码/磁盘的 9 处核心漂移对照表

| # | 审计维度 | 规范宣称（来源与行号） | 代码 / 磁盘实况（来源与行号） | 影响等级 |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **桶内精排权重** | [`SKILL.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/SKILL.md#L55)：**45% 相关性 + 25% 工程分 + 20% 素体适配 + 10% 反热门/增速** | [`search-algorithm.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/search-algorithm.md#L49) 与 [`booth_fetch.py`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/scripts/booth_fetch.py#L900-L905)：**50% 相关性 + 15% 工程分 + 20% 素体适配 + 15% 口碑/增速** | P2 文档漂移 |
| 2 | **白名单 `ready` 门禁** | [`SKILL.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/SKILL.md#L12) & [`avatar-whitelist.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/avatar-whitelist.md#L5)：仅白名单中状态为 `ready` 的素体参与默认推荐与 Gate 4 | [`avatar-whitelist.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/avatar-whitelist.md#L21-L23) 仅登记 1 款 `manuka` 且状态为 **`partial_anchors`**（并提示“可运行 `crop_face_anchors.py` 生成 `front_face.png`”，而该文件其实已存在）；同时 [`anchor_index.json`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/assets/anchors/anchor_index.json#L1-L822) 已完成全部 **39 款**素体索引 | **P0 流程死锁** |
| 3 | **`front_full.png` 文件路径** | [`SKILL.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/SKILL.md#L14) / [`L24`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/SKILL.md#L24) / [`L65`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/SKILL.md#L65)、[`visual-style-prompts.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/visual-style-prompts.md#L7) / [`L17`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/visual-style-prompts.md#L17) / [`L49`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/visual-style-prompts.md#L49)、[`manuka/README.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/assets/anchors/manuka/README.md#L5)：硬性要求本地存在 `front_full.png` | 磁盘全量扫描实测：`front_full.*` 文件数为 **0**；[`anchor_index.json`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/assets/anchors/anchor_index.json#L8) 全部 39 款均将 `full_body_ref` 指向 `raw/<id>_<n>.jpg` | **P0 流程死锁** |
| 4 | **BOOTH Lens MCP 覆盖池与鉴权** | [`SKILL.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/SKILL.md#L52) & [`search-algorithm.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/search-algorithm.md#L9)：仅覆盖“服装与发型”池；无任何 API Key 或客户端配置说明 | 实测 `https://booth.catlee.fun/mcp/` 返回 **`HTTP 401`** 强制要求 `Authorization: Bearer bl_live_...`；实测 `/api/health` 已运行 **`clothing` / `hair` / `accessories` 三池**（共 30,413 件） | **P0 接入阻断** |
| 5 | **Stage 1 搜索延迟预期** | [`search-algorithm.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/search-algorithm.md#L7)：Stage 1 快搜 **5–15 秒** | Windows 实测单次 `booth_fetch.py discover` 耗时 **35.69s – 47.95s**（6 次独立测试均值 **41.15s**） | P1 体验瓶颈 |
| 6 | **2D 贴图与 MochiFitter 规则** | [`mochifitter-and-checks.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/mochifitter-and-checks.md#L21)：皮肤与妆容贴图严格对应锁定素体原版 UV；眼瞳需匹配眼部 UV | [`booth_fetch.py`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/scripts/booth_fetch.py#L533-L547) 未按 `category` 区分 `3Dテクスチャ`，对非原生眼瞳贴图直接标 `mochifitter_hot`（`score=0.7`） | **P1 错误推荐** |
| 7 | **`vrc_curated_index.json` 生命周期** | [`SKILL.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/SKILL.md#L20) & [`L72`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/SKILL.md#L72)、[`search-algorithm.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/search-algorithm.md#L25)：启动前读取，Gate 5 同步回写 `shops`/`related_shops`/`seen_items` | [`booth_fetch.py`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/scripts/booth_fetch.py#L294-L329) **只实现了 `load_curated_index()` 只读接口**，无任何写入/合并 CLI；且工作区当前不存在任何 `vrc_curated_index.json` 实例，全靠 LLM 手工维护 JSON | P1 闭环断裂 |
| 8 | **素体目录与 `raw_manifest.json` 残留** | [`avatar-base-catalog.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/avatar-base-catalog.md#L1) 标题与表格为 **39 款**；[`anchor_index.json`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/assets/anchors/anchor_index.json) 为 **39 款** | [`avatar-base-catalog.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/avatar-base-catalog.md#L147-L148)（#20 与 #21 之间）与 [`L194-L195`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/avatar-base-catalog.md#L194-L195)（#31 与 #32 之间）残留 **2 段无标题孤儿描述**（被删素体遗留）；`assets/anchors/raw_manifest.json` 的 `count` 仍停留在 **41** | P2 文档脏数据 |
| 9 | **`MOCHIFITTER_HOT_AVATARS` 覆盖度** | [`avatar-base-catalog.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/avatar-base-catalog.md#L25-L64) 列出全部 39 款均有官方或第三方 MochiFitter 配置 | [`booth_fetch.py`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/scripts/booth_fetch.py#L121-L138) 硬编码仅收录 **16 款**（漏掉 `mamehinata`、`mizuki`、`mayo`、`kumaly`、`karin`、`plum`、`salt`、`ichigo`、`ramune` 等） | P2 召回偏置 |

### 1.2 本地锚点资产库（`assets/anchors/`）量化盘点

通过 Python 脚本对 `f:\Workspace\Release\Skills\vrc-avatar-styling\assets\anchors\` 全量扫描结果：

- **总体体量**：**262 个文件**，总计 **50.35 MB**（含 39 个素体目录 + `anchor_index.json` + `raw_manifest.json` + `manuka/README.md`）。
- **文件类型分布**：
  - `raw/*.jpg` 原始商品图：**224 个文件 / 46.68 MB**
  - `front_face.png` 局部裁切图：**35 个文件 / 3.61 MB**（其中仅 **6 个** 被 `anchor_index.json` 实际引用：`manuka`、`sio`、`lumina`、`marycia`、`ramune`、`shuan`；其余 **29 个** 属于策略切换为 `tier2_hd_cover` 后的孤儿残留文件）
  - `front_full.png`：**0 个文件**
- **实际引用率与空间浪费**：
  - `anchor_index.json` 全部 `full_body_ref` / `face_ref` / `back_ref` 实际指向 **80 个唯一图片文件（15.36 MB，仅占 30.5%）**。
  - **未引用冗余文件高达 34.99 MB（占比 69.5%）**——主要是表情九宫格、利用规约条款图、AFK 宣传图及 29 个未被引用的旧版 `front_face.png`。
- **索引状态分布（39 款）**：
  - 全身状态：`verified` 4 款（仅 `selestia`、`lapwing`、`nagi`、`zome`） / `full_body_verified` 15 款 / `needs_crop` 20 款。
  - 脸部层级：`tier1_clean` 7 款 / `tier2_hd_cover` 29 款（全部 `face_has_text: true`，即含封面大字/水印/遮挡） / `tier3_crop_fallback` 3 款（`manuka`、`ramune`、`shuan`）。
- **Slug 对齐核查**：`avatar-base-catalog.md`（39）== `anchor_index.json`（39）== `booth_fetch.py:AVATAR_JP_MAP`（39），三者 slug 集合完全一致（差集为空）。

### 1.3 `scripts/booth_fetch.py` 深层代码缺陷清单

1. **原生素体匹配误报（未解析 `variations[]`、无“予定/非対応”否定语境过滤）** — [`booth_fetch.py:L480-L500`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/scripts/booth_fetch.py#L480-L500), [`L533-L547`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/scripts/booth_fetch.py#L533-L547)
   - 代码仅用正则扫描整段 `description + tags` 中是否出现素体名，既不读取权威的 `variations[].name`，也不排除 `追加対応予定` / `非対応` / `未対応` 等语境。
   - **实证翻车**：场景 A 中眼瞳商品 `7564705` 与 `8168606` 在简介中明确写着 `追加対応予定↓ マヌカ`，实测均被错误判定为 `compat: native (1.0)`。
2. **未检查停售/售罄/R-18 字段** — [`booth_fetch.py:L555-L633`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/scripts/booth_fetch.py#L555-L633)
   - 实测 BOOTH `/ja/items/{id}.json` 原生返回 `is_end_of_sale`、`is_sold_out`、`is_adult`，但 `clean_item_json()` 完全丢弃了这三个字段，可能导致向用户推荐已下架（`is_end_of_sale: true`）商品。
3. **价格展示被特价/单素体/配件变体扭曲** — [`booth_fetch.py:L599-L610`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/scripts/booth_fetch.py#L599-L610)
   - `price_min_jpy` 直接取所有 `variations` 的最小值。实证场景 A 中 `8394549`（`ODEKAKE TRACKSUIT`）报告 `price_min_jpy=800`，实际 `800` 仅为 `URARA` 规格价，Manuka/Shinano 实际标价为 `1500 JPY`。
4. **主流桶 Fallback 阈值崩塌导致新品倒挂** — [`booth_fetch.py:L928-L936`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/scripts/booth_fetch.py#L928-L936)
   - 当 `hearts >= max(q80_hearts, niche_min_hearts)` 的候选不足 `q_main`（5 件）时，代码直接将 `main_pool` 放宽至**全部 `hearts >= 150` 的商品**，再按 `score_main` 排序。
   - **实证翻车**：场景 A `水色界隈` 中 `q80=3984`，仅 3 件达标，触发 fallback 后，仅上架 **0.5 天、335 心**的 `9496558` 凭借多轨 RRF 高分冲到 **`mainstream` 桶第 1 名**（压过 6,641 心的老牌经典 `6959079`）。
5. **Stage 2 `expand` 的 HTML 抓取机制存在根本性设计缺陷** — [`booth_fetch.py:L688-L705`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/scripts/booth_fetch.py#L688-L705), [`L1301-L1354`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/scripts/booth_fetch.py#L1301-L1354)
   - `parse_related_shops_from_html()` 未定位任何推荐区块，而是对整页 HTML 全局正则匹配 `https://<sub >.booth.pm`。
   - `RESERVED_SUBDOMAINS`（[`L42-L45`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/scripts/booth_fetch.py#L42-L45)）包含 `s2` 却遗漏了 BOOTH 广告图片域 **`s6`**（`https://s6.booth.pm/advertisement/image/...`）。
   - BOOTH 商品页的跨店“相关推荐 / 关注该店的人还关注了”在未登录无 JS 的静态 HTML 中并不存在，静态 HTML 仅有**同店其他商品**与**商品描述中引用的素体/Shader 链接**（详见 3.1 节实证）。
6. **串行同步 I/O 导致严重延迟** — [`booth_fetch.py:L1228-L1254`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/scripts/booth_fetch.py#L1228-L1254)
   - `cmd_discover()` 使用无连接池的 `urllib.request.urlopen` 逐条串行验证最多 36 件商品 + 每条 `time.sleep(0.12)`，叠加多轨分页抓取，单槽位耗时 36–48 秒；四槽位串行搜索需 **2.7 分钟**。
7. **图片下载与试穿默认锁定 `_0.jpg`** — [`visual-style-prompts.md:L18-L19`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/visual-style-prompts.md#L18-L19)
   - 提示词规范硬编码引用 `<outfit_id>_0.jpg` 与 `<hair_id>_0.jpg`，而 BOOTH 卖家首图 `_0.jpg` 往往带大字标题、多色圆圈列表、斜角特写或内衣底模（见 4.1 节视觉核查）。

---

## 二、外部工具链与运行时实测审计

### 2.1 BOOTH Lens MCP（VRCSeeker：`https://booth.catlee.fun/`）在线探测

于 2026-12-24 09:53–09:54 UTC 对 `https://booth.catlee.fun` 发起真实 HTTP / MCP JSON-RPC 探测（脚本保存于 `audit_sim/probe_lens.py`，原始响应保存于 `audit_sim/lens_probe_result.json` 与 `audit_sim/lens_health.json`）：

1. **MCP 端点鉴权实况（`https://booth.catlee.fun/mcp/`）**：
   - `GET /mcp/` → `HTTP 401 Unauthorized`（耗时 <1s），响应头 `www-authenticate: Bearer realm="booth-lens"`
   - `POST /mcp/` (`initialize`, `protocolVersion: "2025-03-26"`) → `HTTP 401 Unauthorized`（0.99s）
   - `POST /mcp/` (`tools/list`) → `HTTP 401 Unauthorized`（0.97s）
   - 服务端返回精确错误体：
     ```json
     {"error":"missing_api_key","message":"VRCSeeker MCP requires an API key. Create one at https://booth.catlee.fun/ and send Authorization: Bearer bl_live_..."}
     ```
   - `/.well-known/oauth-protected-resource` 与 `/.well-known/oauth-authorization-server` 均返回 `HTTP 404`（非 OAuth 动态发现，而是站点登录后手动创建 `bl_live_...` Bearer Key）。
   - 站点首页 `https://booth.catlee.fun/` 返回 `HTTP 200`，前端标题已更名为 **`VRCSeeker · 衣装以图搜图`**。

2. **公开健康接口实况（`GET https://booth.catlee.fun/api/health`，`HTTP 200`）**：
   服务在线运行（CUDA GPU 推理，版本 `0.5.0`），底层模型与索引远强于当前技能文档描述：

   | 搜索池 (`pool`) | 模型检查点 (`name`) | 已索引商品数 (`n_items`) | 索引图像行 (`n_rows`) | 输入分辨率 | Patch 精细重排 (`patch_rerank`) |
   | :--- | :--- | :---: | :---: | :---: | :--- |
   | **`clothing`**（服装） | `EXP-188-v2a` (LoRA r=8) | **18,823** | 245,810 | 448px | 开启（int8, 37,470 图, 2.74 GB） |
   | **`hair`**（发型） | `EXP-189-3039` (LoRA r=8) | **3,039** | 36,362 | 512px | 开启（int8, 9,026 图, 661 MB） |
   | **`accessories`**（配饰） | `EXP-194-accessories` | **8,551** | 51,042 | 448px | 开启（int8, 16,674 图） |
   | **合计** | 3 个专精视觉-文本向量池 | **30,413 件** | **333,214 行** | 448–512px | **全池开启 Patch 级精排** |

3. **服务活跃度实况（`GET https://booth.catlee.fun/api/stats`，`HTTP 200`）**：
   - 近 7 天（2026-12-18 至 2026-12-24）：`unique_visitors: 2612`，`searches: 1675`，累计用户 `total_users: 10910`，中日港台流量占绝对主力（JP 搜索 1,001 次、HK 430 次、CN 108 次、TW 67 次）。
   - 结论：**VRCSeeker（BOOTH Lens MCP）是一个成熟、高活跃、具备 30,413 件 3D 商品与 Patch 级视觉重排能力的强基础设施**，当前无法在技能中自动生效的唯一前置障碍是**缺少 API Key 配置指引与环境变量/客户端接入说明**。

### 2.2 BOOTH 官方 `/ja/items/{id}.json` 实测结构核验

实测 `GET https://booth.pm/ja/items/5058077.json`（`HTTP 200`，耗时 **0.41s**）：
- 顶层返回 34 个键，关键可用字段包括：`id`, `name`, `price`, `wish_lists_count` (`52949`), `published_at` (`2023-08-31T20:59:57.000+09:00`), `is_adult` (`false`), `is_end_of_sale` (`false`), `is_sold_out` (`false`), `category` (`id: 208, name: "3Dキャラクター"`), `shop`（**直接自带 `subdomain: "jingo1016"`**，无需仅靠正则解析 URL）, `tags`（9 项）, `images`（5 张，含 `original` 1024px 与 `resized` 72px）, `variations`（含 `name`, `price`, `type`, `is_empty_stock`）, `description`。
- 实测发现：`5058077`（Manuka 本体）的 `description` 仅有 **81 字符**（仅作者与 Blender 2.83 声明），不包含任何 Shader/面数信息，侧面印证了 `booth_fetch.py` 为老店加设中性分保底的合理性，也说明**仅靠文字说明无法判断商品视觉风格**。

### 2.3 Windows PowerShell 5.1 运行时审计

- **运行环境**：Python `3.14.7` (MSC v.1944 64 bit)，Pillow 可用，**Playwright 未安装**（`ImportError`）。
- **UTF-8 输出编码**：[`booth_fetch.py:L1631-L1634`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/scripts/booth_fetch.py#L1631-L1634) 调用 `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` 并提供 `-o/--output` 落盘参数。实测 PowerShell 5.1 直接输出含日文（`オリジナル3Dモデル「マヌカ」`）未乱码；但当使用 `| Select-Object -First 25` 截断管道时，Python 因未捕获 `BrokenPipeError` 退出码返回 `1`（建议脚本显式忽略 `BrokenPipeError` 或文档强调优先用 `-o`）。

---

## 三、真实用户端到端仿真测试

### 3.1 场景 A：Vibe-to-Real-Avatar（Manuka · 清冷病娇 · 白发双马尾 · 红蓝异瞳 · 水色/地雷系带丝带小外套短裙）

#### A.1 Stage 1 四路 `discover` 实测耗时与召回统计

| 槽位 / 命令参数 | 实测耗时 | 原始候选 | 核验数 | 过滤后 | 分桶输出（主流/小众/新锐/免费） | 典型问题实证 |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| 衣装 1：`discover "水色界隈" --category "3D衣装" --avatar manuka` | **35.69s** | 31 | 31 | 13 | `5 / 1 / 1 / 2` | 主流第 1 名为上架 0.5 天/335 心新品 `9496558`（fallback 倒挂）；**主流第 2 名 `8513811` 实为露肤比基尼**；小众唯一 1 件 `7742198` 为**中华旗袍** |
| 衣装 2：`discover "地雷系" --category "3D衣装" --avatar manuka` | **47.95s** | 254 | 36 | 33 | `5 / 5 / 2 / 0` | 整体命中较好（如 `8818352`、`9211802`、`8127596`），但 `8394549` 最低价 `800` 仅限冷门素体，`9145079` 标价 `200` 疑似饰品/低价件 |
| 发型：`discover "ツインテール" --category "3D髪型" --avatar manuka` | **43.20s** | 254 | 36 | 33 | `5 / 5 / 2 / 3` | 命中高颜值低双马尾 `9472177`（2.3 天 2,830 心）与半双马尾 `9323434`，但无法按“清冷白发”视觉筛色 |
| 眼瞳：`discover "アイテクスチャ オッドアイ" --category "3Dテクスチャ" --avatar manuka` | **37.57s** | 257 | 36 | 34 | `5 / 2 / 1 / 4` | **严重误判**：`7564705`、`8168606` 写着 **`追加対応予定 マヌカ`** 却标 `native (1.0)`；`9416025`（2D 眼瞳）被标 `mochifitter_hot (0.7)`；主流多为多色套装非专门红蓝异瞳 |
| **合计（4 路）** | **164.41s** | 796 | 139 | 113 | — | 无 Lens 语义/视觉路时，仅靠日文关键词需多次试错且极度依赖人工看图否决 |

#### A.2 Stage 2 `expand` 实测瘫痪取证

执行命令：
```powershell
python scripts/booth_fetch.py -o scenA_expand_jirai.json expand --seeds "9211802,8394549,8818352" --query "地雷系" --category "3D衣装" --avatar manuka
```
- **实测耗时**：**37.39s**。
- **Hop-2 跨店挖宝结果：完全归零（0 条）**：
  - 脚本扫描的 `scanned_shops` 全部为种子描述里的**素体作者店铺**：`komado`（0 条）、`paryi`（0 条）、`s0m0ss0m0`（0 条）、`mukumi`（0 条）；
  - 发现的 `discovered_shop_edges` 还混入了 **`lilxyzw`**（lilToon 着色器作者店铺）、**`jingo1016`**（Manuka 素体店铺）以及 **`s6`**（实测来自 `<img src="https://s6.booth.pm/advertisement/image/20261217/...">`，BOOTH 站内广告图服务器，且因 3 个种子页均带广告横幅，以 `hits=3` 荣登关联店权重第 1！）。
  - 静态 HTML 取证（`9211802`，151,414 字节）：页面中 `lilxyzw`、`komado`、`paryi`、`s0m0ss0m0` 全部出自商品正文 `✧ shader：lilToon(...)` 与 `[共通素体]` 链接，静态 HTML 中 `フォロー` 出现 **0 次**，`recommended` 出现 **0 次**。
- **Hop-1 结果：100% 退化为同店推荐 + 品类逃逸**：
  - 输出的 12 件商品（5 主流 + 5 小众 + 2 新锐）**全部**来自原 3 家种子店铺（`killnya`、`nanamiandusagi`、`dearmylove`）自身页面页脚，没有任何跨店发现；
  - 其中 `7622359`（`♡2WAY TWINTAIL♡`）与 `7819345`（`♡ MESSY BUN HAIR ♡`）实际为**发型**，但因店主上架时选了 `category="3D衣装"` 而穿透了 `--category "3D衣装"` 过滤器。

#### A.3 Shortlist 下载与视觉审查实况

执行 `booth_fetch.py download --ids "8513811,8818352,9472177,8358600" --out shortlist_dl --max-per-item 2`（耗时 **10.49s**，8 张原图全部成功落地），通过 `read_file` 直接肉眼审图发现：

| 商品 ID | 剧本定位与脚本得分 | 肉眼看图实况（`_0.jpg` / `_1.jpg`） | 结论 |
| :--- | :--- | :--- | :--- |
| **`8513811`** (`Icey Angel`) | `水色界隈` 主流 **#2**，`q=1.0`, `score=0.8892`, `2,186` 心 | 实为**金属蓝系比基尼泳装 + 露胸拉链超短罩衫 + 腿环**，完全没有“小外套短裙”，与清冷地雷/水色日常穿搭严重偏题 | **脚本高分 ≠ 视觉符合**；证明纯关键词检索必须有视觉反搜或强视觉审查 |
| **`8818352`** (`Ribbon Sailor Setup`) | `地雷系` 主流 #5，`score=0.8095`, `3,604` 心 | 视觉高度契合！格纹蝴蝶结水手服套装，含 9 种配色（左栏第 5 个即为**水色**）；但 `_0.jpg` 为大斜角构图+大字标题+9 色缩略条，`_1.jpg` 同样带大字与遮挡手势 | 选品优秀，但 `_0.jpg` 与 `_1.jpg` 均**极不干净**，直接喂给 AI 试穿易产生文字与多色混淆 |
| **`9472177`** (`ローツインテールヘア`) | `ツインテール` 新锐 #2，`score=0.9014`, 2.3 天 2,830 心 | 质感极佳的丝滑白粉渐层低双马尾配白色蝴蝶结；但 `_0.jpg`/`_1.jpg` 展示模特穿着**白色内衣/比基尼上装**且带兽耳和灰色边框文字 | 选品优秀，但直接当发型试穿图存在**内衣污染全身服饰**的风险 |
| **`8358600`** (`LumiereCielDrops`) | 眼瞳主流 #3，`score=0.8044`, `6,349` 心 | 高透动态云朵眼瞳（含 15 色可自组异瞳），但首图本身为双蓝同色且被巨大竖排日文（`空色を映す瞳`）、`lilToon` Logo、飘云和前景手指大面积覆盖 | 需搭配明确左右眼色指令或裁切底部色球，直接原图试穿无法呈现“红蓝异瞳” |

### 3.2 场景 B：非白名单素体实测（Milltina 哥特 & Shinano 赛博）

| 测试用例 | 实测耗时 | 原始/核验/通过 | Top 12 适配分布 | 关键观察 |
| :--- | :---: | :---: | :---: | :--- |
| `discover "ゴシック" --category "3D衣装" --avatar milltina` | **43.78s** | 307 / 36 / 34 | `native: 12`（100%） | 哥特精品丰富（`6397984` 1.85 万心、`7002606` 1.93 万心、`9216028` 29 天 3,412 心），但小众桶混入明显跑题的 `9089538`（`探検カーゴ` 探险工装裤） |
| `discover "サイバー" --category "3D衣装" --avatar shinano` | **38.73s** | 310 / 36 / 32 | `native: 10`, `mochifitter_hot: 1`, `other: 1` | 赛博精品强（`6974365` TrackChina、`8875799` GIGA+TEC、`7808479` EDGE-DOLL），但小众桶混入 `9462652`（`メカ羽衣 扇子`，实为单件饰品/道具） |

- **白名单摩擦实证**：Milltina（8,063 对应件）与 Shinano（10,701 对应件）是 BOOTH 热度 Top 3 素体，且本地 [`anchor_index.json`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/assets/anchors/anchor_index.json#L30-L79) 早已下载并标注了它们的原图；却因 [`avatar-whitelist.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/avatar-whitelist.md#L21-L23) 未登记它们，按当前 Gate 0 规范必须被当作“白名单外素体”阻断试穿。

---

## 四、AI 试穿与 BOOTH Lens MCP 的技术可行性与产品重构分析

### 4.1 现有本地锚点图用于 AI 试穿的实拍硬伤

通过 `read_file` 直接审查代表性素体的本地锚点文件后，确认当前 `anchor_index.json` 的图片资产**尚未达到“可直接喂给 `image_gen` 稳定试穿”的工程标准**：

| 素体 | 索引路径与分辨率 | 实拍视觉核查发现的致命缺陷 | 对 AI 试穿的实际破坏 |
| :--- | :--- | :--- | :--- |
| **Manuka** (`full_body_ref`) | `assets/anchors/manuka/raw/5058077_1.jpg` (`1024×1024`) | **3 个 Manuka 并排**（左围裙、中衬衫短裤、**右白色比基尼内衣**）+ **高饱和黄白斜纹瓷砖背景** | 生图模型容易输出 3 人图、受黄背景偏色影响，或因右侧内衣体触发安全策略拒生 |
| **Manuka** (`face_ref`) | `assets/anchors/manuka/front_face.png` (`266×246`) | 仅 **266×246 像素**低清局部裁切；黄瓷砖背景；左边缘残留相邻人物的发髻杂边 | 脸眼特写Pass 放大到 `1024×1024`（近 4 倍上采样）时眼部线条与睫毛细节易漂移失真 |
| **Shinano** (`full_body_ref`) | `assets/anchors/shinano/raw/6106863_2.jpg` (`1024×1024`) | **正背面双人并排** + 左下角二维码与面数参数块 + 右下角巨幅 `PONDEROnium` Logo + 左上 `Sweater` 文字 | 需反复靠 Prompt 去双人/去字，不稳定 |
| **Shinano** (`face_ref`) | `assets/anchors/shinano/raw/6106863_0.jpg` (`1024×1024`) | 底部巨型 `SHINANO` 艺术字贯穿全宽 + **角色双手举在双颊前大面积遮挡脸廓** + 顶部二维码与 Logo | 属 `tier2_hd_cover`（全库 **29/39 款**均为此类），靠单句英文提示词抹除手部与大字极易改坏脸型 |
| **Milltina** (`full_body_ref`) | `assets/anchors/milltina/raw/6538026_1.jpg` (`1024×1024`) | 灰底无字，但为**正背面双人并排** + 极蓬松长款女仆大裙摆 | 换装短裙/紧身裤时，大裙摆强轮廓惯性与背面角色极易残留 |

**解决根因**：锚点库不应继续存放 50 MB 杂乱 `raw/` 封面图并寄希望于生图时临场“去字去双人”，而应**一次性离线预处理**出每款核心素体的标准化、单人正面、纯白底、高分辨率 `front_full_clean.png`（1024px，中性紧身/素服单人正面）与 `front_face_clean.png`（1024px，无字无手正面大头），彻底消除生图时的多体/文字/内衣噪声，同时把仓库体积从 50.35 MB 压减至 ~15 MB 以内。

### 4.2 匹配用户真实产品愿景的双引擎架构：AI 试穿 × BOOTH Lens MCP（VRCSeeker）

用户明确了真正想做的产品不是“买前防踩雷清单工具”，而是：
> **「脑中氛围描述 → AI 试穿达成视觉共识 → 寻找现实最贴近的 BOOTH 3D 组件 → 输出可复现的 Unity VRChat 模型」**

结合本次实测的 VRCSeeker 能力（`clothing` 18,823 件 + `hair` 3,039 件 + `accessories` 8,551 件，全池开启 Patch 级视觉精排），**AI 试穿与 BOOTH Lens MCP 恰恰构成一条天然的双向闭环桥梁**，而非互相割裂：

```mermaid
flowchart LR
    U["用户脑中描述<br/>(氛围/穿搭/异瞳双马尾)"] --> P1["Stage 1: 概念试穿对齐<br/>AI 在素体干净单人 3D 锚点上<br/>生成 2-3 套 lilToon 3D 概念定妆"]
    P1 -->|多轮微调至视觉共识| C["达成共识的 3D 概念图<br/>(已处于 Unity lilToon 3D 域)"]
    C -->|按槽位自动裁切<br/>衣服/发型/配饰区域| P2["Stage 2: 视觉反搜现实组件<br/>BOOTH Lens MCP search_by_image<br/>(clothing/hair/accessories 3池)<br/>+ search_by_text 互补"]
    P2 --> V["Stage 3: 工程与真品核验<br/>booth_fetch.py 并发校验<br/>variations[]原生适配/真实价格/停售状态"]
    V --> P3["Stage 4: 真实组件实装试穿<br/>将选定真实 BOOTH 商品穿回素体<br/>(全身Pass + 脸眼异瞳Pass) 确认最终还原度"]
    P3 -->|用户最终拍板| M["Stage 5: 可复现交付物<br/>1. 采购清单 + 改色方案<br/>2. 机器可读 assembly_manifest.json<br/>(供 Unity / Modular Avatar / unityMCP 装配)"]
```

#### 为什么这套架构在技术上高度可行且直击当前所有痛点？

1. **打破“2D 严格隔离”的教条，释放 VRCSeeker `search_by_image` 的真正威力**：
   - 旧规矩禁止 Stage 1 生图，是因为担心把“2D 插画”喂给 BOOTH Lens 出现跨域检索漂移。
   - **但若 Stage 1 直接锚定目标素体的干净 3D `lilToon` 棚拍底图生成“3D 概念试穿图”**，产出图本身就在 **Unity `lilToon` 3D 渲染域**内！
   - 将概念图用 Python PIL 按人体先验区域裁切出 **服装区（躯干+下装）**、**发型区（头部+发尾）**、**配饰区（头饰/颈饰/背饰）**，直接调用 VRCSeeker MCP 的 `search_by_image`（利用其 448–512px LoRA 模型 + Patch 级重排），可以**跨过日文起名玄学**（彻底避免搜 `水色界隈` 搜出比基尼与旗袍），直接反搜出 BOOTH 上版型、蝴蝶结位置、轮廓剪影最接近脑中画面的真实 3D 商品！
2. **明确分工：VRCSeeker 管“像不像（视觉召回）”，`booth_fetch.py` 管“能不能穿（工程核验）”**：
   - **VRCSeeker（BOOTH Lens MCP）负责三类核心 3D 网格资产**：服装（18,823 件）、发型（3,039 件）、配饰（8,551 件）的**以图反搜**与中/英/日自然语言语义召回；
   - **`booth_fetch.py` 退位聚焦为高速并发核验器与非网格品类检索器**：
     - 对 Lens 返回的 Top-N 候选用多线程（`ThreadPoolExecutor`，耗时可从 40s 压缩至 **3–5s**）批量校验 `/ja/items/{id}.json`；
     - 精确解析 `variations[].name` 判断目标素体是否真正原生支持（并提取该素体对应规格的真实价格），严格拦截 `is_end_of_sale` / `is_sold_out`；
     - 承接 VRCSeeker 未覆盖的 **`3Dテクスチャ`（眼瞳/妆容/皮肤贴图）** 检索，并对眼瞳强制执行 UV 原生校验或启用路径 B（自定义异瞳/色板贴图生成）。
3. **AI 试穿从“买前排雷”升级为“双阶段视觉共识引擎”**：
   - **试穿 #1（概念对齐 Pass，前置到最开头）**：零 BOOTH 约束，低摩擦快速把用户模糊的“清冷病娇、红蓝异瞳、水色带丝带小外套短裙”具象成 2–3 套基于目标素体脸模的 3D 棚拍图，用户直接指着图说“要左边那套的外套、右边那套的马尾”。
   - **试穿 #2（现实落地 Pass，替换真实商品）**：把视觉反搜 + 工程核验锁定下来的真实 BOOTH 服装、发型、眼瞳贴图换穿到同一张干净素体底图上，让用户直观验收“现实可买到的拼装版本”与“脑中概念图”的差距，并可迭代替换单件直到满意。
4. **打通最后一公里：输出面向 Unity 的机器可读装配清单（`assembly_manifest.json`）**：
   - 当前 [`blueprint-template.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/assets/blueprint-template.md) 仅输出给人类阅读的 Markdown 采购表，无法直接驱动 Unity 复现。
   - 新增结构化 `assembly_manifest.json`（记录：素体 BOOTH ID 与资产路径、每槽位选定商品 ID + 精确 `variation_name`、适配路径 `native` vs `mochifitter(src->dst)`、目标发色/衣色 Hex 与 lilToon 主色/阴影色参数、左右眼异瞳独立材质分配、需隐藏的原素体衣物/发型/兽耳 Mesh 开关、PhysBone 冲突规避项），即可无缝衔接下游 Unity 自动化装配技能或 `unityMCP` 实操执行。

#### 必须正视的技术边界与风险控制

| 风险点 | 具体技术限制 | 工程应对方案 |
| :--- | :--- | :--- |
| **VRCSeeker 鉴权门槛** | `/mcp/` 强制要求 `bl_live_...` API Key，无免密匿名模式 | 在技能文档与 Gate 0 显式增加 MCP 接入检查与 `booth.catlee.fun` 领 Key 指引；无 Key 时明确提示“当前处于纯词法降级模式，视觉反搜不可用” |
| **概念图→现实货物的“存在性鸿沟”** | AI 概念图可能画出 BOOTH 上并不存在的特定细节（如特定花纹袖口） | 在 Stage 1 概念提示词中约束为“主流 VRChat BOOTH 3D 常见版型语言”；在 Stage 4 实装试穿时如实展示真实商品替换后的差异 |
| **眼瞳异瞳与 UV 贴图复现** | 多数 BOOTH 眼瞳包是单色或 15 色套包，Unity 中实现异瞳需要双材质或改贴图 | 在 `assembly_manifest.json` 明确标注“路径 A 买多色包在 Unity 拆分左右眼材质/拼接异瞳 UV”或“路径 B 基于素体原版眼瞳 UV 生成双色贴图” |
| **Stage 2 图谱扩散缺 Playwright** | BOOTH 推荐轮播为客户端 JS 渲染，静态 HTTP 无法抓跨店关联 | 在无 Playwright 环境下明确禁用/跳过 `expand` 的 Hop-2 静态正则扫店，或改为用 **VRCSeeker `search_by_image` 对用户喜欢的某件真实 BOOTH 3D 图做“以图搜同款风格店”**——这比爬网页静态 HTML 精准且快 10 倍！ |

---

## 五、分优先级整改路线图（Action Plan）

### P0（立即修复 — 解除死锁与核心链路断层）
1. **解除 Gate 0 / Gate 4 死锁**：
   - 统一以 [`anchor_index.json`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/assets/anchors/anchor_index.json) 为唯一锚点真源（废除 [`SKILL.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/SKILL.md#L14) / [`visual-style-prompts.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/visual-style-prompts.md#L17) 中硬编码不存在的 `front_full.png`），并将已备齐锚点的核心主流素体（如 `manuka`, `shinano`, `milltina`, `selestia`, `chocolat`, `rurune`, `kikyo`, `sio`, `milfy`, `lime` 等）同步登记为 [`avatar-whitelist.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/avatar-whitelist.md) 中的 `ready`。
2. **补齐 BOOTH Lens MCP（VRCSeeker）鉴权配置与三池说明**：
   - 更新 [`SKILL.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/SKILL.md) 与 [`search-algorithm.md`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/search-algorithm.md)，写明 `https://booth.catlee.fun/` 注册获取 `bl_live_...` API Key 及 `Authorization: Bearer` 配置方法，并将覆盖池更新为 **`clothing` / `hair` / `accessories`** 三池。
3. **重构工作流对齐用户真实愿景**：
   - 将 Gate 1 改造为**“概念试穿对齐（3D Concept Dressing）”**，在干净单人素体底图上先对齐脑中形象；
   - 新增**“概念图裁切 → VRCSeeker `search_by_image` 视觉反搜真实 3D 商品”**作为 Stage 2 核心主路；
   - 在 Gate 5 新增机器可读 **`assembly_manifest.json`** 输出，为下游 Unity / Modular Avatar / `unityMCP` 复现提供直接输入。

### P1（高优工程修复 — 解决准确度、性能与底图质量）
4. **修复 [`scripts/booth_fetch.py`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/scripts/booth_fetch.py) 关键 Bug**：
   - `compute_quality_and_compat()` 改为优先解析 `variations[].name`，过滤 `追加対応予定` / `非対応` / `未対応` 误报；对 `category == "3Dテクスチャ"` 严禁触发 `mochifitter_hot`；
   - `clean_item_json()` 补齐并过滤 `is_end_of_sale`、`is_sold_out`、`is_adult`，并提取命中目标素体规格的 `target_avatar_price_jpy`；
   - 修复 `mainstream` 桶 fallback 逻辑（防止 0.5 天新品借 RRF 压倒老牌爆款）；
   - 将 `fetch_item_meta` 批量校验改为 `ThreadPoolExecutor(max_workers=6)` 并发请求（预计单次 `discover` 耗时从 **36–48s 降至 5–8s**）；
   - 将 `s6` 加入 `RESERVED_SUBDOMAINS`，并在无 `--playwright` 时对 `expand` 显式报错/提示降级，避免把 `lilxyzw`/`komado` 当关联穿搭店白扫。
5. **离线清洗核心素体锚点并瘦身仓库**：
   - 对首批 Top 10–15 常用素体生成**单人正面、纯白底、无字无手无内衣**的标准 `front_full.png`（1024px）与 `front_face.png`（1024px）；
   - 清理 `assets/anchors/` 下 34.99 MB 未引用 `raw/` 杂图与 29 个孤儿 `front_face.png`，仓库瘦身 ~70%。

### P2（文档与可维护性收口）
6. 修正 [`SKILL.md:L55`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/SKILL.md#L55) 权重笔误（`45/25/20/10` → `50/15/20/15`）。
7. 清理 [`avatar-base-catalog.md:L147-L148`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/avatar-base-catalog.md#L147-L148) 与 [`L194-L195`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/references/avatar-base-catalog.md#L194-L195) 两处孤儿条目，重建 `raw_manifest.json` 使其与 39 款目录一致。
8. 在 [`booth_fetch.py`](file:///f:/Workspace/Release/Skills/vrc-avatar-styling/scripts/booth_fetch.py) 中补充 `index-update` 子命令，自动维护 `vrc_curated_index.json` 的 `seen_items` 与 `shops` 图谱，消除手工改 JSON 断层。

---

## 附录：实测证据索引（Scratch Artifacts）

本次审计的所有原始探测与仿真输出均保存在 `C:\Users\Stray\.gemini\antigravity\brain\a629f4c4-c732-4138-ae02-f159541c1d71\scratch\audit_sim\`（未改动 `vrc-avatar-styling/` 内任何文件）：
- `lens_probe_result.json` & `lens_health.json`：VRCSeeker MCP `HTTP 401` 原始头/体与 `/api/health` 三池完整响应
- `scenA_outfit_mizuiro.json`（35.69s）、`scenA_outfit_jirai.json`（47.95s）、`scenA_hair_twintail.json`（43.20s）、`scenA_eye_odd.json`（37.57s）
- `scenA_expand_jirai.json`（37.39s）& `scenA_related_test.json`（0.72s）：Stage 2 静态抓取 0 Hop-2 产出取证
- `scenB_milltina_gothic.json`（43.78s）& `scenB_shinano_cyber.json`（38.73s）
- `shortlist_dl/` & `scenA_download_manifest.json`（10.49s）：8 张实测下载 BOOTH 商品原图
