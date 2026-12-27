# VRCSeeker × BOOTH 双引擎检索、并发核验与视觉排雷规范

本规范定义 `vrc-avatar-styling` 的商品召回、并发核验、排序与视觉质检机制，替代旧版低效串行抓包与已废弃的静态 HTML 2-Hop 跨店爬虫（见 `docs/vrc-avatar-styling/adr/0004`、`docs/vrc-avatar-styling/adr/0005`）。

## 1. 检索架构：VRCSeeker 视觉/语义路 + BOOTH 并发词法路

### 路 A：VRCSeeker 直连脚本（`scripts/vrcseeker_client.py`）
- **凭证配置**：从环境变量或本地 `.env`（参考 `.env.example`）读取 `VRCSEEKER_API_KEY`（格式 `bl_live_...`，在 `https://booth.catlee.fun/` 账号菜单创建），通过 Streamable HTTP 直连 `https://booth.catlee.fun/mcp/`，免宿主 MCP 配置。
- **三池覆盖**：`clothing`（服装）、`hair`（发型）、`accessories`（配饰），全池启用 Patch 级视觉重排；**不覆盖** 2D 眼瞳/妆容贴图。
- **核心子命令与分工**：
  - `decompose <3d_concept_img> --detail full --top-k 12`：自动将 3D **Concept Dressing** 拆解为服装、发型、鞋靴/配饰等部位并分池反搜，擅长锁定**版型剪影、发型轮廓与饰品细节**。
  - `text "<自然语言>" --pool clothing|hair|accessories --top-k 12`：支持中/英/日自然语言（约 0.5–2s），零素体污染，擅长锁定**色彩与整体氛围**。
  - `image-url <booth_thumb_url> --pool <pool>`：替代旧版静态 `expand`，拿用户喜欢的某件真实 BOOTH 3D 图直接反搜同风格视觉近邻。
  - `point --query-id <id> --x <0..1> --y <0..1> --pool clothing|hair|accessories`：调用服务端 SAM 2 点选分割单件细节反搜，脚本自动对 `parts` 做素体过滤并同步产出 `items` 与 `slots`（可直接喂给 `verify-ids`）。
  - 所有子命令均支持 `--summary`（终端打印一行一条的紧凑摘要，同时可配合 `-o` 落盘完整 JSON）。
- **素体混池防护**：VRCSeeker 的 `clothing` 池混入部分 `オリジナル3Dモデル` 素体本体；`vrcseeker_client.py` 默认自动加量拉取并按标题预过滤，送入 `booth_fetch.py verify-ids` 后再按 BOOTH 官方 `category == "3Dキャラクター"` 彻底清零。

### 路 B：并发 BOOTH 原生检索与核验（`scripts/booth_fetch.py`）
- **`verify-ids`（VRCSeeker 候选核验主入口）**：接收一个或多个 VRCSeeker JSON（支持 `decompose --slot`、`text`、`image`），使用 6 线程并发调用 `/ja/items/{id}.json`（约 3–6 秒）：
  - 剔除 `category == "3Dキャラクター"`（除非 `--keep-avatars`）、`is_end_of_sale`、`is_sold_out`、未授权 `is_adult` 与低质/VRoid 漏网项；
  - 优先解析 `variations[].name` 并排除 `追加対応予定` / `非対応` / `未対応` 否定语境，精确判定 `native` 适配与目标素体真实规格价 `target_avatar_price_jpy`；
  - 遇到 `category == "3Dテクスチャ"` 时严禁标为 MochiFitter 可转，改为区分 `native` / `universal_texture` / `uv_mismatch`。
- **`discover`（眼瞳/妆容贴图检索 & 无 Key 降级主入口）**：
  - 默认 `hybrid` 时间窗口（`365d` 主池 + `30d` 新锐扫榜），支持 `7d/30d/180d/365d/all`，双轨素体召回（原生绑素体轨 + 无绑定 MochiFitter 广度轨）+ 6 线程并发核验（单槽位约 6–12 秒）。
  - 按 **大众稳妥 40% / 小众宝藏 40% / 新锐或跨素体惊喜 20%** 动态分桶（免费品单列 `free_items`），内置良品率底线（常规 `>= 150` 心；30 天新锐 `>= 5.0 心/天且 >= 40 心` 或 `>= 80 心`）与常青豁免（`>= 1500` 心原生老爆款），且保护主流桶不被刚上架的短时新品倒挂。
- **`item <ids> --avatar <slug> --full-description --gallery-sheet <out.png>`**：核查入围单品完整日文说明（绕开 1200 字截断以查看部件表/Mesh 开关），并将该单品全部商品图渲染为带编号索引的图集 PNG，再配合 `download --indices 0,14,15`（单次支持最多 24 件）精准拉取干净配色图或部件拆解图。
- **`shop <subdomain> <query> --fallback-list`**：发现宝藏店铺后带关键词定向扫店内同系列单品；加 `--fallback-list` 时，若关键词返回 0 条会自动回退拉取店铺首页全量商品列表供本地筛选。
- 所有 `booth_fetch.py` 子命令均支持 `--summary` 紧凑终端输出；遇 BOOTH `HTTP 403` 人机验证时直接输出结构化 `cloudflare_challenge` 诊断 JSON。

## 2. 统一精排公式与防固化

所有经过核验的候选统一按以下权重排序：

$$\text{Score} = 0.50 \times S_{\text{rel}} + 0.15 \times S_{\text{qual}} + 0.20 \times S_{\text{compat}} + 0.15 \times S_{\text{rep/vel}}$$

- **$S_{\text{rel}}$（视觉/语义相关性 50%）**：优先取 VRCSeeker 相似度；纯本地检索时取多路 RRF 归一化分。
- **$S_{\text{qual}}$（工程卫生分 15%）**：`lilToon`（+0.30）+ `Modular Avatar`（+0.25）+ `PSD/CLIP/Mask`（+0.25）+ 明确素体说明（+0.20）；极简简介的高赞实力店保留 0.40–0.50 中性保底。
- **$S_{\text{compat}}$（素体适配分 20%）**：`native` = `1.0`；`universal_texture` = `0.65–0.75`；39 款目录素体 `mochifitter_hot` = `0.70`；其他素体 = `0.30`；贴图 `uv_mismatch` = `0.20`。
- **$S_{\text{rep/vel}}$（口碑/增速 15%）**：结合对数归一化スキ数与日均增速。
- **跨次软轮换**：命中 `vrc_curated_index.json` 中 `seen_items` 时乘以 `0.78` 软降权；`rejected` / `blacklist_*` 硬过滤。

## 3. Contact Sheet 低成本视觉一票否决

交付或组套试穿前，使用脚本将每个槽位的候选拼成 **1 张带编号、真实规格价、スキ数与适配标牌的 Contact Sheet PNG**：

```bash
python scripts/booth_fetch.py contact-sheet --from-json <verified.json> --out <tmp>/sheet_clothing.png --title "Clothing"
```

Agent 仅读取这 **1 张拼图** 即可完成视觉质检：淘汰跑题（如把泳装/旗袍误召回进日常穿搭）、渲染粗糙或版型严重偏离 **Vibe Brief** 的条目；宁可只保留 2–3 件高颜值真品，也绝不凑数。
