# 概念试穿 + VRCSeeker 拆解/语义双引擎视觉对齐闭环

同时具备 VRCSeeker Key 与参考图编辑能力时，主流程先在干净单人 3D **素体锚点**上执行**概念试穿**，随后并行调用 `decompose_by_image`（拉高 `top_k` 并自动过滤 `3Dキャラクター` 素体本体）与 `search_by_text`，再经并发 BOOTH JSON 真品核验与**实装试穿**锁定视觉共识。Manuka 实测表明：`decompose_by_image`（~4.5s）精准命中发型、腿饰与衣裙廓形，`search_by_text`（~0.5s）精准捕捉氛围色系且无素体污染，双路互补显著优于单路召回。

## 备选方案

- **仅靠纯日文关键词首搜（`booth_fetch.py discover`）**：未采用。实测单槽位耗时 ~41s 且易因起名差异召回高分跑题件（如搜 `水色界隈` 返回泳装与旗袍）。
- **单用 `decompose_by_image` 且不做素体过滤**：未采用。服装池混有完整 `オリジナル3Dモデル` 素体商品，不过滤会霸占前排结果。

## 影响

- `vrcseeker_client.py` 须携带浏览器 `User-Agent`（默认 Python UA 触发 Cloudflare `403`）并在服装池响应中剔除素体本体。
- 无 Key、无生图能力或用户已锁定明确链接/风格词时，无缝回退至并发真品检索 + **联系表看版**路径。
