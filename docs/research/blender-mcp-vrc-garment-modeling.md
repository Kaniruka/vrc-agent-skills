# Blender MCP 用于 VRChat 精细二次元衣装建模的真实边界与全链路工作流调研

> **调研目标**：在 **Manuka（マヌカ，[BOOTH 5058077](https://booth.pm/ja/items/5058077)）+ Unity `lilToon` + Modular Avatar** 的 VRChat 改模管线中，以复现《蓝色星原：旅谣》枫糖（Fengtang）定制无肩带心形抹胸（贴身哑光白心形罩杯、浅天蓝弧形上沿包边 + 水平桥接带与中央小镂空、扇贝波浪下摆、海蓝/金星形扣具 + 蓬松白毛球 + 非对称钴蓝/金黄叶尖短飘带，并兼容 PhysBone 与胸围形态键）为具体检验标尺，基于一手源码与官方文档回答：
> 1. **Blender MCP 到底能做到几成？**（按路线与部件类型量化拆解）
> 2. **完整端到端工作流需要什么？**（2D 生图拆图、拆件分级路由、视觉反馈闭环、UV/贴图去光、权重/形态键迁移与 Unity VRChat 落地）
>
> **一手证据基线**：直接核验 [`ahujasid/mcp-for-blender`](https://github.com/ahujasid/mcp-for-blender)（原 `blender-mcp`）最新 `server.py` / `addon.py` 源码、[`Tencent-Hunyuan/Hunyuan3D-2`](https://github.com/Tencent-Hunyuan/Hunyuan3D-2) / [`2.1`](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1) / [`Omni`](https://github.com/Tencent-Hunyuan/Hunyuan3D-Omni) / [`Part`](https://github.com/Tencent-Hunyuan/Hunyuan3D-Part)、[`microsoft/TRELLIS.2`](https://github.com/microsoft/TRELLIS.2)、[`wgsxm/PartCrafter`](https://github.com/wgsxm/PartCrafter)、[`VAST-AI-Research/HoloPart`](https://github.com/VAST-AI-Research/HoloPart)、[`HKU-MMLab/OmniPart`](https://github.com/HKU-MMLab/OmniPart)、[`Tripo-Developer/tripo-3d-for-blender`](https://github.com/Tripo-Developer/tripo-3d-for-blender)、[`meshy-dev/meshy-mcp-server`](https://github.com/meshy-dev/meshy-mcp-server)、[`SentFromSpaceVR/robust-weight-transfer`](https://github.com/SentFromSpaceVR/robust-weight-transfer)，以及 [Modular Avatar](https://modular-avatar.nadena.dev/)、[lilToon](https://lilxyzw.github.io/lilToon/)、[VRChat Creator Docs](https://creators.vrchat.com/)、[Blender Python API](https://docs.blender.org/api/current/) 与 [VN3 License](https://www.vn3.org/) 官方文档。

---

## 1. 核心结论：Blender MCP 到底能做到几成？

**一句话定论**：
- 如果指望「丢一张角色图或几句提示词让 Blender MCP 自己凭空建出能直接穿在 Manuka 身上不穿模的精美抹胸」，现实完成度只有 **1.5–3.5 成**（纯代码盲写 1.5–2.5 成，AI 生 3D 整图直出 2–3.5 成）——**基本不可用**。
- 如果改用 **「2D 生图拆图 + 拆件分级 + 素体网格锚定」混合 Blender MCP 工作流**，**无人值守纯 MCP** 可以做到 **6.5–7.5 成**（做出贴合 Manuka 胸型的干净四边结构、规范飘带骨链与初版权重/形态键）；再叠加 **15–30 分钟人工 Blender 精修**（Sculpt 推平局部穿模、修补胸沟权重与 `Breast_big_PLUS` 极限形态键、手修接缝），最终可达 **8.5–9.2 成**——足以作为 VRChat 日常稳定穿戴的成品交付。

### 1.1 四条技术路线量化对比矩阵

| 路线 | 技术路径简述 | 几何轮廓还原 | 拓扑与物理可用性 | Manuka 贴合 / 形态键 / 防穿模 | 总体 VRChat 成品度 | 适用结论 |
|---|---|---:|---:|---:|---:|---|
| **(a) 纯 LLM + MCP `execute_blender_code` 从零盲写** | 零素体锚定、零 Image-to-3D，让 LLM 靠想象手写坐标生成抹胸 | 15%–25% | 30%–40% | 0%–10% | **15%–25%（1.5–2.5 成）** | 仅适合硬表面几何积木；有机人体贴身衣必然浮空、错位、穿模 |
| **(b1) Image-to-3D 整身图直出** | 直接把游戏截图/全身立绘喂给 Rodin / Hunyuan3D / Tripo / Meshy / TRELLIS.2 | 25%–40% | 10%–20% | 0%–10% | **20%–35%（2–3.5 成）** | 衣服与皮肤粘死成实心块、背面幻觉、烘焙死阴影毁 `lilToon`，返工大于重做 |
| **(b2) Image-to-3D 单件拆图直出** | 先 2D 拆出无皮肤正交三视图，再调多视图 3D 生成（Rodin / Tripo V3 / Hunyuan3D-2mv / Meshy） | 60%–75% | 30%–50% | 15%–30% | **45%–60%（4.5–6 成）** | **静态刚性微件可达 7–8 成**，但贴身抹胸依然缺乏素体曲率贴合与变形环线，装到 Manuka 上动起来极易穿模撕裂 |
| **(c1) 混合「素体锚定 + 拆件分级」纯 MCP 自动执行** | Manuka 真实胸部表面抽取/`Shrinkwrap` + `bpy` 程序化四边飘带与星扣 + 2D 拆图贴图 + `look` 多视角闭环 + 自动权重/形态键脚本 | 70%–80% | 75%–85% | 60%–70% | **65%–75%（6.5–7.5 成）** | 能把最枯燥的 75% 骨架、布线、UV、初版绑骨和形态键全自动跑通 |
| **(c2) 路线 (c1) + 15–30 分钟人工 Blender 精修** | MCP 交付 75% 工程白模与初版蒙皮后，人工做胸沟/镂空/极限胸围穿模精修与 UV/贴图收口 | 85%–92% | 88%–95% | 85%–92% | **85%–92%（8.5–9.2 成）** | **性价比最优生产路线**：零 3D API 费（或微件 <\$1），质量接近 BOOTH 中上水平定制衣 |
| **(d) 纯手工 Blender 建模（基准线）** | 资深 3D 服装作者纯手工拓扑、雕刻、展 UV、画贴图、刷权重、做形态键 | 95%–100% | 95%–100% | 95%–100% | **95%–100%（9.5–10 成）** | 质量上限最高，但熟练者亦需 3–6 小时，新手需 6–15+ 小时 |

### 1.2 枫糖心形抹胸 6 大子结构专项可达度拆解

将目标抹胸拆解为 6 个独立工程部件，可以看到 **Blender MCP 的真实强项与短板呈极端分化**：

| # | 枫糖抹胸子结构 | 最优实现方式（路线 c） | 纯 MCP 无人值守 | MCP + 人工精修（15–30 min） | 核心瓶颈与现实说明 |
|---|---|---|---:|---:|---|
| 1 | **贴身哑光白心形罩杯主体** | 读取 Manuka `Body` 胸部顶点组坐标 → 复制/新建贴合网格 → `Shrinkwrap (ABOVE_SURFACE)` + `Solidify` | 80%–85% | **95%** | 直接锚定素体表面，天然吻合 Manuka 胸距与曲率；人工只需顺滑下胸缘微折 |
| 2 | **浅天蓝弧形上沿包边 + 水平桥接带 + 中央小镂空** | 沿心形上沿边循环 `Extrude + Bevel/Solidify` 做立体镶边；读取左右胸内缘顶点坐标用 `bmesh` 桥接跨带并留出小镂空 | 65%–75% | **90%–92%** | VLM 在 768px 视口截图中难以判断 2–3 mm 镂空间隙是否完美对称与贴肤，人工拖点 5 分钟即可精准收口 |
| 3 | **扇贝波浪下摆（Scalloped Hem）** | 在底边环形边循环（Edge Loop）按周向角度叠加正弦/半圆弧数学偏移并细分（**禁止用布尔切割**） | 75%–80% | **92%–95%** | `bpy` 数学参数生成波浪弧度极均匀且保持纯四边流线；人工微调波谷深度与身体间隙 |
| 4 | **蓬松白色毛球（Fluffy Pom-pom）** | Blender 中仅建 200–400 三角面的低面球体底座并独立分材质槽 → **Unity 中切 `lilToon` Fur 渲染模式** | 80%–85% | **92%–95%** | 切忌用 3D 生成或高面雕刻做毛绒（既费面又像菜花）；[`lilToon` Fur](https://lilxyzw.github.io/lilToon/) 用 Shell 渲染几分钟即可出顶级日系蓬松感 |
| 5 | **非对称钴蓝 & 金黄叶尖短飘带 + PhysBone** | `bpy` 沿贝塞尔曲线程序化生成 2 条低面纯四边带（Quad Strip）+ 直拉矩形 UV + 3–4 节独立骨骼链挂 `VRCPhysBone` | 80%–85% | **95%** | **绝对不能用 Image-to-3D**（会把双飘带粘死成不可弯曲的硬块）；纯 `bpy` 生成完美适合 PhysBone 摆动 |
| 6 | **海蓝/金色星形扣具 + Manuka 胸围形态键与权重** | 星扣用 `bpy` 硬表面倒角（或微件单图 3D 生成后减面）配刚性单点跟随；布料用 `Data Transfer` / `Robust Weight Transfer` + `Surface Deform` 批转 `Breast_big` / `Breast_big_PLUS` | 65%–75% | **88%–93%** | 自动权重在双乳中缝（胸沟）与 `Breast_big_PLUS` 叠加极限态仍易有 1–3 mm 穿模，几乎必然需要 10–15 分钟人工 Weight Paint / Sculpt 修正 |

---

## 2. 一手源码与官方文档核查：Blender MCP 与 3D 生成生态现状

### 2.1 `ahujasid/mcp-for-blender`（原 `blender-mcp`）源码级审计

直接查阅 [`ahujasid/mcp-for-blender`](https://github.com/ahujasid/mcp-for-blender) 仓库的 `README.md`、`src/blender_mcp/server.py` 与 `addon.py`（注：PyPI 包名已由 `blender-mcp` 更名为 [`mcp-for-blender`](https://pypi.org/project/mcp-for-blender/)，v2.4.0 起许可证由 MIT 改为 **GPLv3**）：

1. **双进程通信与执行模型（`addon.py`）**：
   - `addon.py` 在 Blender 进程内启动本地 TCP Socket 服务（默认 `localhost:9876`，无鉴权、无加密），客户端线程把 JSON 指令压入 `queue.Queue`，由注册在主线程的持久化定时器 `bpy.app.timers` 回调（`_drain_command_queue`）单线程消费，以规避 Blender 多线程操作 `bpy` 崩溃问题。
   - `execute_code`（`addon.py` L2672–2707）在 `bpy.app.timers` 内通过 `exec(code, {"bpy": bpy})` 执行任意 Python 代码，并用 `_script_context()`（`addon.py` L1444–1466）自动构造 `bpy.context.temp_override(window=..., area=VIEW_3D, region=WINDOW)`，解决了旧版 timer 回调下 `bpy.ops` 缺少视口上下文而报错的痛点，且捕获 `BaseException` 防止 `sys.exit()` 直接杀掉 Blender。
   - **关键隐患（源码实证）**：通篇检索 `addon.py` **不存在任何 `bpy.ops.ed.undo_push()` 调用**（`addon.py` L3321 注释亦直言 `# with no undo step to recover them`）。因此 `execute_blender_code` 对网格/权重/形态键的破坏性修改**默认不会生成独立的 Blender Undo 撤销节点**，一旦脚本写坏网格，`Ctrl+Z` 往往无法精准回退。另可通过环境变量 `BLENDER_MCP_SAFE_MODE=1` 开启静态代码检查（拦截直接文件读写、子进程、网络访问）。

2. **真实暴露的 14 个核心工具（`src/blender_mcp/server.py`）**：
   - **核心建模与感知**：`execute_blender_code`（运行 `bpy`/`bmesh`/`mathutils`）、`get_scene_info`（文本化查询层级/包围盒/材质/拓扑/权重健康度；插件底层另提供 `bpy_api_lookup` 与 `describe_node_type`）、**`look`**（已取代旧版单一 `get_viewport_screenshot`——支持 `mode="viewport"|"camera"|"angles"|"frames"|"image"` 与 `shading="rendered"|"material"|"solid"|"wireframe"|"xray"`，`angles` 模式可自动构图生成最多 6 个方向或自定义 `[x,y,z]` 视角的拼图）。
   - **生成与素材工具**：`generate_3d`（统一封装 Hyper3D Rodin、Hunyuan3D、Tripo、Meshy）、`rig_model`（调用 Tripo/Meshy 自动绑骨或返回 Blender 绑骨指南）、`generate_image`（通过 fal.ai 或 Premium 调用 Google Nano Banana 生图/改图，可用于就地生成 2D 参考图）、`generate_video`（MiniMax H3 Max）、`generate_gaussian_world`（World Labs Atlas，需 Blender 5.3+）、`search_assets` / `import_asset`（Poly Haven / Sketchfab / Poly Pizza）、`render_cloud`（RenderBoy）、`get_addon_status`、`disable_telemetry`、`record_trajectory_feedback`。

3. **极易被忽略的源码级限制：`mcp-for-blender` 对 4 大 3D 生成引擎的「参数阉割」**

   直接审阅 `addon.py` 中各引擎的请求载荷代码，发现**通过 `mcp-for-blender` 的 `generate_3d` 调用 3D 生成，功能显著弱于各家原生 API/官方插件**：

   | 3D 引擎 | `mcp-for-blender` `addon.py` 源码实际发送的参数 | 被封装层隐藏/缺失的关键原生能力 |
   |---|---|---|
   | **Hyper3D Rodin** | `create_rodin_job_main_site`（L3937–3971）：支持传入最多 5 张图的目录（仅自有 Key；Premium 只发第 1 张）及 `bbox_condition`；**硬编码 `tier="Gen-2.5-Medium"`、`mesh_mode="Raw"`（纯三角面）、`texture_mode="high"`** | 未暴露原生 API v2 的 **`mesh_mode="Quad"`**、**`material="PBR"\|"Shaded"\|"None"`**、**`condition_mode="concat"\|"fuse"`** 与 **`addons="HighPack"`** |
   | **Hunyuan3D** | `create_hunyuan_job_main_site`（L5173–5240）：调腾讯云 `ai3d`（大陆 `ap-guangzhou`, `2025-05-13`）或 `hunyuan`（国际 `ap-singapore`, `2023-09-01`）；`local_site`（L5242–5320）：仅发单图到 `POST /generate`，默认 `octree_resolution=256`、`texture=False` | 未暴露 **`Hunyuan3D-2mv` 多视图**、**现有白模重绘贴图**（对比官方 [`Hunyuan3D-2/blender_addon.py`](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/main/blender_addon.py) 支持选中现有 Mesh 上传仅生成贴图）、**`Hunyuan3D-Delight`** 去光照与 **`Hunyuan3D-Part`** 拆件 |
   | **Tripo3D** | `create_tripo_job`（L5601–5636）：调单图/文生 `/generation/image-to-model`，模型可选 `H3.5` / `H3.1` / `P2.0`，强制 `"texture": True, "pbr": True` | 未暴露 Tripo V3 API 的 **`POST /v3/generation/multiview-to-model`**、**`POST /v3/mesh/segment`**（拆件）、**`POST /v3/mesh/complete`**（部件补全）与 **`quad=true`** |
   | **Meshy** | `create_meshy_job`（L5806–5832）：调 `/v2/image-to-3d`（单图），可选 `Meshy 7.5` / `7.1` / `6` / `Meshy T3 Preview`，强制 `enable_pbr=True`；**亮点**：选用 `meshy-t3-preview`（`MESHY_QUAD_MODELS`, L99）时专门下载 `.fbx` 保留四边面（避免 GLB 强制三角化） | 未暴露 Meshy 原生 API/MCP 的 **`multi_image_to_3d`**（2–4 图）、**`meshy-n1`**（纯参考图 2K Base Color 贴图，无 PBR 金属/粗糙）、**`smart-topology`** 与 **`auto_split`** |
   | **自动绑骨 `rig_model`** | `addon.py` L131 注释明确写明：Tripo / Meshy 绑骨**统一输出 Mixamo 骨骼命名** | **对 VRChat 衣装完全不可用**：Manuka 衣服必须严格绑定 Manuka 原生骨骼层级与顶点组，绝对不能生成一套新的 Mixamo 骨架 |

### 2.2 独立 3D 生成与 3D 拆件生态一手能力对照表

若某个刚性微件（如复杂金属雕花扣具）确实需要调用 3D 生成，直接对照各家官方 API / 开源仓的真实能力（而非依赖 `mcp-for-blender` 的默认封装）：

| 平台 / 项目（一手官方源） | 多视图正交输入 | 四边重拓扑（Quad） | 3D 拆件 / 部件级生成 | 去光照 / 纯 Albedo 贴图控制 | 开放曲面（薄布料） | 硬件要求或参考单价 |
|---|---|---|---|---|---|---|
| **Hyper3D Rodin API v2** ([developer.hyper3d.ai](https://developer.hyper3d.ai)) | 支持（最多 5 张，含 `condition_mode`） | 支持（`mesh_mode=Quad`） | 无原生语义拆件 | 支持（`material=PBR/Shaded/All/None`） | 弱（仍偏水密实体） | 标准 ~\$0.40/次，HighPack ~\$1.20+/次；API 需商业订阅或 fal.ai 路由 |
| **Tencent Hunyuan3D-2 / 2.1 / Omni / Part** ([2](https://github.com/Tencent-Hunyuan/Hunyuan3D-2) / [2.1](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1) / [Omni](https://github.com/Tencent-Hunyuan/Hunyuan3D-Omni) / [Part](https://github.com/Tencent-Hunyuan/Hunyuan3D-Part)) | `Hunyuan3D-2mv` 支持多图；注意 **`2.1` 开源 Shape 权重仅单图** | 开源默认三角网（需另行重拓扑） | **`Hunyuan3D-Part`**（`P3-SAM` 分割 + `X-Part` 补全；开源为轻量版，完整版在 Studio） | **`Hunyuan3D-Delight-v2-0`**（1.3B 专职去阴影）+ `2.1` 全开源 PBR；官方 `blender_addon.py` 可对**手工白模投影贴图** | 弱（等值面偏实体） | 开源本地免费：`2.0` 需 6GB（几何）/16GB（全套）；`2.1` 需 10GB/29GB；`Omni` 需 10GB |
| **Tripo3D V3 API + 官方插件** ([platform.tripo3d.ai](https://platform.tripo3d.ai) / [Blender 插件](https://github.com/Tripo-Developer/tripo-3d-for-blender) / [tripo-mcp](https://github.com/Tripo-Developer/tripo-mcp)) | 支持（`/v3/generation/multiview-to-model`；Blender 插件支持前/左/右/后 4 图） | 支持（`quad: true`，限 v3.0/v3.1 等兼容版本，面数约 25k 内） | 支持（`/v3/mesh/segment` 拆件 + `/v3/mesh/complete` 补全；注 V2 API 已于 2026-11-01 退役） | 支持 PBR 拆分（Base Color 可分离），但无专门二次元无阴影模式 | 弱（易封口） | 标准带贴图 ~\$0.15–\$0.30/次；分割/补全 ~\$0.40–\$0.50/次 |
| **Meshy API + 官方托管 MCP** ([meshy-mcp-server](https://github.com/meshy-dev/meshy-mcp-server) / [meshy-dcc-adapters](https://github.com/meshy-dev/meshy-dcc-adapters)) | 支持（`multi_image_to_3d` 2–4 图；多视角重绘 `multiview_image_urls`） | 支持（`meshy-t3-preview` 输出 FBX 四边面；`smart-topology` `meshy-t2.5` 为游戏向低面分件三角网） | 支持 `auto_split`（按部件/颜色拆，偏 3D 打印）与 `smart-topology` 分件 | **`meshy-n1` 贴图模型仅输出 2K Base Color**（禁用 PBR 粗糙/金属，适合还原平涂参考图） | 弱 | API 需 Pro 套餐起；约 15–35 积分/模型（`meshy-6-lite`/`t2.5` 低至 5–15 积分） |
| **Microsoft TRELLIS.2** ([microsoft/TRELLIS.2](https://github.com/microsoft/TRELLIS.2)) | 单图（4B 参数，MIT 协议） | 默认高密三角网（经 CuMesh 减面） | 无原生拆件（衍生研究 [`OmniPart`](https://github.com/HKU-MMLab/OmniPart) 基于 TRELLIS 做 2D mask 引导拆件） | 输出完整 PBR 属性体（Base Color / Roughness / Metallic / Opacity） | **强**：**O-Voxel 原生支持开放曲面（如薄布料/树叶）与非流形结构** | 开源免费，但目前官方仅测试 **Linux + ≥24GB VRAM**（A100/H100 验证） |
| **学术开源拆件三件套** ([PartCrafter](https://github.com/wgsxm/PartCrafter) / [HoloPart](https://github.com/VAST-AI-Research/HoloPart) / [OmniPart](https://github.com/HKU-MMLab/OmniPart)) | 单图（OmniPart 另需 2D 部件 `.exr` mask） | 否（三角网） | **专职部件级生成/非模态补全**（PartCrafter 一次出多部件；HoloPart 补全遮挡面） | 偏几何生成，多数无生产级二次元 UV 贴图 | 一般 | PartCrafter ≥8GB VRAM；面向通用道具/家具拆件，尚无法保证人体服装变形环线 |

> **核查总结**：哪怕把 2025–2026 最新的 **TRELLIS.2（O-Voxel 开放曲面）**、**Tripo V3 拆件补全**、**Hunyuan3D-Part** 和 **PartCrafter / OmniPart** 全部算上，AI 3D 生成依然解决的是「独立静态物体/通用部件」，**无法凭空理解 Manuka 的胸部曲率、不能沿胸型生成支持 `Breast_big_PLUS` 拉伸的四边变形环线，也无法输出可直接套用 `VRCPhysBone` 的带状低面飘带**。因此，**主体紧身衣与飘带必须走 Blender MCP 素体锚定 + 程序化 `bpy`/`bmesh`，AI 3D 仅退居为刚性微件的可选辅助**。

---

## 3. 为什么「生图拆图 + 拆件」是刚需：完整端到端工程工作流

```mermaid
flowchart TD
    A["角色参考图 / 枫糖设定"] --> B["Phase 1: 2D 生图拆图<br/>(无皮肤正交三视图 + 平光 Albedo 展开图 + 微件特写卡)"]
    B --> C{"Phase 2: 拆件分级路由"}
    M["Manuka 素体 FBX/Blend<br/>(Body 网格 + 骨骼 + Breast_big 形态键)"] --> C1
    C -->|"Type 1: 紧身变形主体布<br/>(心形罩杯/天蓝包边/桥接带镂空/波浪下摆)"| C1["素体锚定抽取 + Shrinkwrap(ABOVE_SURFACE)<br/>+ BMesh 参数化裁剪/桥接 + Solidify"]
    C -->|"Type 2: 物理软飘带 & 毛球<br/>(双色叶尖飘带 / 白毛球)"| C2["bpy 纯四边条(Quad Strip) + 独立 3~4 节骨骼链<br/>低面毛球基底 + lilToon Fur 材质槽"]
    C -->|"Type 3: 刚性微件<br/>(海蓝/金星形扣具)"| C3["优先 bpy 倒角硬表面脚本<br/>复杂雕花才调单图 3D 生成 + Decimate"]
    C1 --> D["Phase 3: Blender MCP 视觉+定量闭环<br/>execute_blender_code + BVHTree 穿透检测 + look(angles/wireframe)"]
    C2 --> D
    C3 --> D
    D --> E["Phase 4A: UV / 无光平涂 Albedo<br/>+ Data Transfer / Robust Weight Transfer<br/>+ Surface Deform 批转 Breast_big 形态键"]
    E --> F["人工精修 15-30 分钟<br/>(Sculpt 推穿模 / 胸沟权重 / 极限态检查)"]
    F --> G["Phase 4B: 规范 FBX 导出<br/>(FBX_SCALE_ALL / 无叶骨 / 仅导出衣物+骨架)"]
    G --> H["Unity + Modular Avatar (Setup Outfit + Blendshape Sync)<br/>+ VRCPhysBone (仅飘带) + lilToon (含 Fur 毛球)"]
```

### 3.1 Phase 1：2D 生图拆图（Garment Isolation & Turnaround + Part Sheet）

**为什么绝对不能把游戏截图或全身立绘直接喂给 3D 生成或直接照着写代码？**
1. **皮肤与布料边界粘连**：角色全身图里抹胸与胸口皮肤、长发、手臂交叠，AI 3D 会把衣领与胸部皮肤融成一个无法剥离的整体网格。
2. **背面与遮挡区「自由发挥」**：枫糖立绘重点展示正面，若不先在 2D 确定背面是平口松紧、交叉系带还是隐形搭扣，3D 阶段极易出现不合理接缝或左右不对称。
3. **硬阴影与赛璐璐高光污染贴图**：游戏/插画自带方向光阴影与胸部高光；如果不先转成平光无影图，后期套入 Unity `lilToon` 时会与实时阴影叠加产生「脏黑双影」。
4. **多材质软硬部件糊成一团**：星形硬扣、蓬松毛球、柔软叶尖飘带在原图紧挨在胸口正中，不拆开就会被 3D 模型糊成一个不可动、无法分别赋 `lilToon` Fur 与 `PhysBone` 的实心疙瘩。

**开工前必须产出的 3 张 2D 工程图**（可直接利用本仓库现有 2D 锚定编辑流，或使用 `mcp-for-blender` 内置的 `generate_image` 调用 Nano Banana 生成）：
1. **隐形人台正交三视图（Front / Side / Back Orthographic Turnaround）**：白底/纯灰底、无角色皮肤躯干（隐形人台支撑出饱满弧度）、严格零透视正交、均匀平光无硬阴影；明确拍板正面心形弧度、浅天蓝包边宽度、水平桥接带高度与镂空大小、扇贝波浪个数（建议每侧 4–6 瓣严格左右对称）及**背面收口结构**。
2. **平光无影 Albedo 展开参考图（Flat Unshaded Albedo & Ribbon Strip Sheet）**：单独把钴蓝飘带与金黄飘带拉直摊平画成正反两面平铺图（标清叶尖轮廓与色块边界），直接作为 `bpy` 纯四边飘带的直拉 UV 贴图源。若被迫从带光影原图取材，可先用 [`Hunyuan3D-Delight-v2-0`](https://huggingface.co/tencent/Hunyuan3D-2/tree/main/hunyuan3d-delight-v2-0) 执行一次去光照预处理。
3. **刚性微件独立卡片（Part Card）**：仅当扣具带有复杂浮雕时，将海蓝/金色星形扣具单独生成一张 1:1 正面平光白底特写图。

### 3.2 Phase 2：拆件分级路由（为什么必须按变形物理属性拆 3 类）

在 Blender 中先导入 **Manuka 官方素体（`Body` 网格 + `Armature`）**，所有 MCP 建模指令**严格读取 Manuka 真实网格坐标与边界**，严禁拍脑袋编坐标：

#### Type 1：紧身变形主体布料（心形罩杯、天蓝上沿镶边、桥接带与镂空、扇贝波浪下摆）
- **核心原则**：**素体表面锚定提取 + 参数化四边拓扑**（禁止使用 Image-to-3D 实心块，禁止使用 Boolean 布尔切割破坏布线）。
- **MCP 自动化构建步骤**：
  1. **读取精确锚点**：用 `execute_blender_code` 遍历 Manuka `Body` 中 `Breast_L`、`Breast_R`、`Chest` 顶点组权重 > 0.05 的顶点，打印胸部前凸极值、乳沟中心 X=0 的 Y/Z 坐标、胸下围 Z 高度与胸围周长。
  2. **构建贴身基面**：以胸部包围盒为中心生成高规整度柱面/弧面四边栅格（或直接以 Manuka `Body` 胸部局部面片为起点做干净四边重布线副本，注意个人私用授权边界见 §4.3），确保沿胸围方向与上下方向均有均匀环形边（Edge Loops）以承载后续胸围形变。
  3. **曲线塑形（心形上沿 + 扇贝波浪下摆）**：利用局部柱面角 $\theta$ 参数方程，将最上排边循环沿 $\theta$ 调制出中央下凹、双峰上扬的心形轮廓；将最下排边循环按周期半波函数 $|\sin(k\theta)|$ 调制出均匀扇贝波浪下摆，并通过均匀环切保证波谷处为纯四边面（不产生长条三角或 N-gon）。
  4. **表面贴合与加厚**：
     - 添加 [`ShrinkwrapModifier`](https://docs.blender.org/api/current/bpy.types.ShrinkwrapModifier.html)：`wrap_method = 'NEAREST_SURFACEPOINT'`、`wrap_mode = 'ABOVE_SURFACE'`、`offset = 0.0025`（2.5 mm，既贴身又防 Z-fighting 与默认动作微穿模）。
     - 沿心形上沿选中顶部边循环向外略微 `Extrude` + `Bevel` 做出立体浅天蓝镶边，并赋予独立 UV 区域或材质索引。
     - **水平桥接带与中央镂空**：读取左右罩杯内上缘对称顶点，用 `bmesh` 单独拉出一条跨胸沟的 4–6 段水平四边桥接带（切忌贴死在凹陷胸沟底，应沿左右胸内侧切线微架空 1–2 mm，下方自然形成清晰心形小镂空）。
     - 添加 [`SolidifyModifier`](https://docs.blender.org/api/current/bpy.types.SolidifyModifier.html)：`offset = 1.0`（纯向外增厚，绝不向内吃肉）、`thickness = 0.0018`（1.8 mm）、`use_even_offset = True`、`use_rim = True`。应用后**可删除完全不可见的内壁面，仅保留外表面 + 边缘折边（Rim）**——既减半面数，又根除双层布料互相穿模！

#### Type 2：物理驱动软飘带与毛球（非对称钴蓝/金黄叶尖短飘带、蓬松白毛球）
- **非对称双色叶尖飘带**：
  - 用 `bpy` 沿两条不同长度与微卷曲度的 3D 贝塞尔曲线，生成宽 2–4 段、长 10–14 段的**纯四边薄带（Quad Strip）**；
  - 根部精确锚定在星形扣具/桥接带正下方坐标，略微朝前偏移 5–8 mm 避开胸下皮肤；
  - 末端做成尖叶轮廓（通过网格顶点收尖，或直接矩形直拉 UV + `lilToon` Cutout Alpha 裁剪叶尖，前者抗锯齿更干净，后者迭代改形更快）；
  - 在 Manuka `Armature` 的 `Chest`（或 `UpperChest`）下用 `bpy` 为左钴蓝带、右金黄带各新建 **3–4 节连续骨骼链**（如 `Ribbon_Blue_01`→`02`→`03`、`Ribbon_Gold_01`→`02`→`03`），沿飘带长度线性渐变刷权重，供 Unity 挂 `VRCPhysBone`。
- **蓬松白色毛球**：
  - 在 Blender 中仅用 `bpy` 在胸口桥接带中央偏下位置生成一个 **Icosphere / Quad Sphere（200–400 三角面）**，加微小随机顶点噪声破除机械圆润感，**单独分配一个材质槽（如 `Mat_Pompom_Fur`）**；
  - **不要在 Blender 里硬雕成几万面绒毛**——留到 Unity 中直接套用 [`lilToon` Fur 渲染模式](https://lilxyzw.github.io/lilToon/)，通过 Shell 多层渲染轻松做出蓬松毛绒感。

#### Type 3：刚性微件（海蓝/金色星形扣具）
- **首选方案（零外部 API，推荐）**：直接让 MCP 用 `bpy`/`bmesh` 写参数化星形截面 + 倒角挤出（`Bevel`）生成立体五角/四角星扣与外圈金边（约 100–250 三角面），边缘锐利、绝对对称、UV 极简、零脏面。
- **备选方案（复杂雕花徽章）**：若后续扩展到复杂花纹金属扣，可将 Phase 1 的 Part Card 发送给原生 **Tripo3D V3 / Meshy T3 / Hyper3D Rodin / Hunyuan3D-2** 生成，导入 Blender 后执行 `Decimate` 压到 300–800 三角面，对齐胸口坐标并清理多余内部面。
- **绑定铁律**：星形扣具与毛球**绝不可直接插值胸部软权重**（否则角色呼吸、胸晃或拉 `Breast_big` 时，硬质星扣会被拉长扭扁！），必须统一赋予胸口单一刚性跟随权重（或拆分为随中央锚点平滑平移的刚性子块）。

### 3.3 Phase 3：Blender MCP「定量检测 + 视觉闭环」迭代协议

切忌只靠 VLM 看截图猜有没有穿模。最佳实践是**代码硬断言 + 多视角 `look` 交叉复查**：

1. **每执行完一个建模阶段，先跑代码定量体检（`execute_blender_code`）**：
   - 使用 `mathutils.bvhtree.BVHTree.FromObject(manuka_body, depsgraph)` 计算衣物所有顶点到 `Manuka_Body` 表面的有符号距离，直接打印**穿透顶点数量、最大穿入深度（mm）与穿模顶点坐标**；
   - 用 `bmesh` 统计总三角面数、非流形边数（`not e.is_manifold`）、法线朝向一致性、孤立顶点与零权重顶点数。
2. **再调用 `look` 做多模态视觉验收**（利用 `mcp-for-blender` 现成的 [`look`](https://github.com/ahujasid/mcp-for-blender/blob/main/src/blender_mcp/server.py) 工具）：
   - 结构与穿模验收：`look(mode="angles", target=["Body", "Fengtang_Bra"], views=["front", "right", "three_quarter", "back"], shading="solid", max_size=1024)`；
   - 布线与四边流线验收：`look(mode="angles", target=["Fengtang_Bra"], views=["front", "three_quarter"], shading="wireframe")`；
   - 骨架与飘带骨链验收：`look(mode="angles", target=["Armature", "Fengtang_Bra"], views=["front", "right"], shading="xray")`；
   - 配色与剪影边界验收：`look(mode="angles", target=["Body", "Fengtang_Bra"], views=["front", "three_quarter"], shading="material")`。
3. **清醒认识 VLM 视觉判断的物理上限**：
   - 768–1024 px 拼图中，多模态模型能可靠揪出**轮廓比例失真、桥接带高度跑偏、波浪不对称、肉眼可见的大块穿模**；
   - 但对 **< 1.5 mm 级细微贴面穿模、局部平滑着色法线黑斑、胸沟深处夹角交叉、以及双臂上举/极端弯腰时的权重崩坏** 经常视而不见——必须靠上面的 `BVHTree` 数值检测兜底，并预留最后 15–30 分钟人工视口检视。

### 3.4 Phase 4：VRChat 生产化落地（UV/贴图、权重、形态键、FBX 与 Unity 对接）

#### A. UV 展开与「无光平涂 Albedo」策略（适配 `lilToon`）
- **UV 布局**：主布料接缝（Seam）藏在后背中心与两侧腋下；天蓝镶边与双色飘带各自独立成直条 UV 岛（方便在 Photoshop/CSP 中拉渐变、改色与对齐花边纹理）；星扣与毛球单独分组，全件尽量合进 **1 张 2K 贴图集（Atlas）**（仅毛球因切换 `lilToon` Fur 着色器需要独立材质槽）。
- **严禁烘焙硬阴影**：[`lilToon`](https://lilxyzw.github.io/lilToon/) 内建最多 3 阶实时卡通阴影（1st / 2nd / 3rd Shadow）、独立 AO Map（RGB 通道分别控制 1/2/3 影权重）以及 VRChat `VRC Light Volumes` 间接光响应。如果把 AI 生成的强 PBR 阴影/方向光高光直接当 Albedo 贴上去，进 VRChat 后一旦换到背光或暖光世界，衣物就会出现「死阴影叠加实时阴影」的脏黑塑料感。Albedo 贴图必须保持**纯平底色 + 极克制的细微结构线/暗部渐变**。

#### B. 骨骼权重迁移（标准 API + 胸沟防撕裂进阶）
- **Blender 原生 `bpy` 自动迁移代码骨架**（依据 [`bpy.types.DataTransferModifier`](https://docs.blender.org/api/current/bpy.types.DataTransferModifier.html) 规范）：
  ```python
  import bpy

  bra = bpy.data.objects["Fengtang_Bra"]
  body = bpy.data.objects["Body"]  # Manuka 本体网格

  # 1. 添加并配置 Data Transfer 权重迁移修改器
  dt = bra.modifiers.new(name="TransferWeights", type='DATA_TRANSFER')
  dt.object = body
  dt.use_vert_data = True
  dt.data_types_verts = {'VGROUP_WEIGHTS'}
  dt.vert_mapping = 'POLYINTERP_NEAREST'  # 最近面插值，比最近点更顺滑

  # 2. 生成对应空顶点组并应用
  bpy.context.view_layer.objects.active = bra
  bpy.ops.object.datalayout_transfer(modifier=dt.name)
  bpy.ops.object.modifier_apply(modifier=dt.name)

  # 3. Unity 蒙皮硬规约：限制每顶点最多 4 根骨骼影响并归一化
  bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
  bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=4)
  bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL', lock_active=False)
  bpy.ops.object.mode_set(mode='OBJECT')
  ```
- **胸沟高危区进阶解**：原生 `POLYINTERP_NEAREST` 在双乳紧贴的沟壑处容易把左胸的权重串插到右胸布料上，导致胸部 PhysBone 晃动时中缝剧烈拉扯。强烈推荐配合开源插件 [**Robust Weight Transfer**](https://github.com/SentFromSpaceVR/robust-weight-transfer)（基于 SIGGRAPH Asia 2023 *Robust Skin Weights Transfer via Weight Inpainting*），其点云拉普拉斯补全算法专门解决胸沟/腋下权重窜色，且已适配带厚度衣物的翻转法线。

#### C. Manuka 胸围形态键批量迁移（`Breast_big` / `Breast_big_PLUS`）
- **Manuka 官方形态键设计坑点**（核验自 [BOOTH 5058077](https://booth.pm/ja/items/5058077)）：Manuka 为保证中间数值胸型自然，将增大胸围拆成两段——`Breast_big`（基础增大）与 **`Breast_big_PLUS`（必须在 `Breast_big=100%` 基础上叠加使用，不可单独拉满）**，且官方明确提示开启 `Breast_big_PLUS` 时连原装衣装都容易出现形变穿模。
- **Blender MCP 自动化批量迁移流程**（使用 [`SurfaceDeformModifier`](https://docs.blender.org/api/current/bpy.types.SurfaceDeformModifier.html) + `modifier_apply_as_shapekey`）：
  1. **规避 `Surface Deform` 绑定失败铁律**：Blender 官方要求目标网格不得含凹多边形、共线边或重叠退化面，否则 `surfacedeform_bind` 直接报错。先复制一份临时的 `Body_SD_Proxy`，在栈底添加 **`Triangulate` 修改器**将所有多边形转为安全三角面。
  2. 在 `Body_SD_Proxy` 所有形态键归零（`Basis`）时，给抹胸添加 `SurfaceDeform` 修改器指向该代理网格并执行 `bpy.ops.object.surfacedeform_bind(modifier="SurfaceDeform")`。
  3. 依次遍历 `["Breast_big", ...]`，将代理网格对应形态键设为 `1.0` → 调用 `bpy.ops.object.modifier_apply_as_shapekey(keep_modifier=True, modifier="SurfaceDeform")` → 重命名生成的形态键与 Manuka 完全一致 → 复位代理键为 `0.0`。
  4. **对 `Breast_big_PLUS` 的专项校验**：在 Blender 中把 `Body` 和 `Fengtang_Bra` 的 `Breast_big` 与 `Breast_big_PLUS` **同时拉到 `1.0`**，跑一次 `BVHTree` 穿透检测 + `look` 截图，将残余穿模点直接用 Sculpt Grab 修正到 `Breast_big_PLUS` 形态键中。

#### D. Unity / VRChat 规范 FBX 导出参数
执行 [`bpy.ops.export_scene.fbx`](https://docs.blender.org/api/current/bpy.ops.export_scene.html) 前，先确认衣物与骨架的 `Scale=(1,1,1)`、`Rotation=(0,0,0)`，且**仅选中衣物 Mesh 与骨架（绝不连带导出 Manuka 肉体 Mesh）**：
```python
bpy.ops.export_scene.fbx(
    filepath="F:/Exports/Fengtang_Bra_Manuka.fbx",
    use_selection=True,
    object_types={'ARMATURE', 'MESH'},
    apply_scale_options='FBX_SCALE_ALL',  # 防止 Unity 出现 100x 缩放与 PhysBone 半径错乱
    add_leaf_bones=False,                 # 严禁生成无用末端叶骨（浪费 PhysBone Transform 计数）
    use_armature_deform_only=True,        # 仅导出实际参与蒙皮的骨骼
    bake_anim=False,
    mesh_smooth_type='FACE',              # 保留平滑组与干净法线
    path_mode='AUTO',
)
```

#### E. Unity + Modular Avatar + `lilToon` + VRChat 性能指标对接
1. **FBX Import 必查项**：在 Unity Inspector 的 Model 页务必勾选 **Read/Write Enabled**（根据 [VRChat Avatar Performance Ranking](https://creators.vrchat.com/avatars/avatar-performance-ranking-system/) 硬规则，任意网格关闭 Read/Write 将直接把整套 Avatar 判为 **Very Poor**），Rig 页设 `None` 或与主模型一致（由 Modular Avatar 负责合并）。
2. **Modular Avatar 无损穿戴**：将衣物 Prefab 拖入 Manuka 根节点 → 右键 **`[ModularAvatar] → Setup Outfit`**（依据 [Modular Avatar 官方文档](https://modular-avatar.nadena.dev/docs/tutorials/clothing)，它会自动配置 [`MA Merge Armature`](https://modular-avatar.nadena.dev/docs/reference/merge-armature) 按同名合并骨骼，并添加 [`MA Mesh Settings`](https://modular-avatar.nadena.dev/docs/reference/mesh-settings) 继承统一 Bounds 与 Light Probe Anchor Override，防止衣服在边缘视角突然消失或出现光照色差）。**切勿用 [`MA Bone Proxy`](https://modular-avatar.nadena.dev/docs/reference/bone-proxy) 替代衣物穿戴**（MA 官方明确提示 `Bone Proxy` 仅用于挂载静态小物件/接触器）。
3. **胸围形态键联动**：在抹胸网格上添加 [`MA Blendshape Sync`](https://modular-avatar.nadena.dev/docs/reference/blendshape-sync)，绑定 Manuka `Body` 的 `Breast_big`、`Breast_big_PLUS` 及缩胸键（注意官方约束：不可链式传递 A→B→C，且仅支持 Animator 驱动的形态键）。
4. **PhysBone 配置**：仅在非对称飘带的 `Ribbon_Blue_01` 与 `Ribbon_Gold_01` 根骨上挂 **`VRCPhysBone`**（勾选适当重力 `Gravity`、拉回力 `Pull`、阻尼 `Immobility`，并绑定 Manuka 胸部碰撞体防飘带甩进身体）；抹胸本体跟随 Manuka 既有的胸部 PhysBone 骨骼，无需新建额外 PhysBone。
5. **材质与毛球着色**：所有材质统一使用 [`lilToon`](https://lilxyzw.github.io/lilToon/) 防止与 Manuka 皮肤割裂；毛球材质在 Advanced Settings 切换为 **Fur** 渲染模式，调节 Length、Tiling、Noise、Layer 数与 Shading 阴影衰减。
6. **VRChat PC 官方性能评级硬门槛参考**（核验自 [VRChat Creator Docs](https://creators.vrchat.com/avatars/avatar-performance-ranking-system/)）：

| 指标（PC 端全量含隐藏物体） | Excellent | Good | Medium | Poor | Very Poor | 本件枫糖抹胸推荐预算 |
|---|---:|---:|---:|---:|---:|---|
| **Triangles（三角面数）** | ≤ 32,000 | ≤ 70,000 | ≤ 70,000 | ≤ 70,000 | > 70,000 | **3,000 – 6,000 tris** |
| **Material Slots（材质槽）** | ≤ 4 | ≤ 8 | ≤ 16 | ≤ 32 | > 32 | **2 个**（主体+飘带+星扣合 1 张 Atlas；毛球 Fur 占 1 个） |
| **Skinned Meshes** | ≤ 1 | ≤ 2 | ≤ 8 | ≤ 16 | > 16 | **1 个**（全件合并为单 Skinned Mesh） |
| **PhysBone Components** | ≤ 4 | ≤ 8 | ≤ 16 | ≤ 32 | > 32 | **1 – 2 个**（仅飘带链） |
| **PhysBone Affected Transforms** | ≤ 16 | ≤ 64 | ≤ 128 | ≤ 256 | > 256 | **6 – 8 根**（每条飘带 3–4 节） |
| **PhysBone Colliders / Checks** | ≤ 4 / 32 | ≤ 8 / 128 | ≤ 16 / 256 | ≤ 32 / 512 | > 32 / 512 | **复用 Manuka 既有胸骨碰撞体，不新增** |

---

## 4. 真实技术坑点、时间/资金成本与授权红线

### 4.1 七大高频翻车现场与排雷

1. **AI 生成的非流形/实心封闭块**：Rodin / Hunyuan3D / Tripo / Meshy 对薄布料默认产出闭合实心块或内部杂面，一旦用 `Solidify` 或 `Data Transfer` 就会炸面或内外翻转；必须坚决按 §3.2 走素体锚定 + 程序化四边面。
2. **三角面汤在胸部 PhysBone 下起皱塌陷**：未做四边环线规划的高密三角网在 Manuka 走路/蹦跳触发胸部 PhysBone 晃动时，表面法线会出现「揉皱锡纸」般的锯齿闪烁。
3. **`mcp-for-blender` 无 `undo_push` 导致误操作不可逆**：如 §2.1 源码审计所证，`execute_code` 跑在 `bpy.app.timers` 中且**无 Undo 栈压入**。实战铁律：**每完成一个子部件，强制让脚本另存版本快照（`bpy.ops.wm.save_as_mainfile(filepath="..._v01.blend")`）**，绝不在未保存的工程里连跑长脚本。
4. **VLM 截图的毫米级穿模盲区**：仅靠 `look` 看图极易漏掉乳沟、腋下或下摆边缘 1 mm 级的半穿透；必须结合 `BVHTree` 数值断言与人工旋转视口检查。
5. **烘焙硬阴影毁掉 `lilToon`**：直接拿 Image-to-3D 吐出的 PBR/Shaded 贴图进 Unity，在暗世界或逆光环境下衣服会发灰发黑且与 Manuka 皮肤格格不入；必须做平光无影 Albedo 并在 `lilToon` 里交由实时 1st/2nd Shadow 着色。
6. **`Surface Deform` 绑定报错与 `Breast_big_PLUS` 穿模**：直接绑定含凹多边形的原始 `Body` 会报 `Target contains invalid polygons`；必须挂一层临时 `Triangulate` 代理网格，且必须在 `Breast_big=1.0 + Breast_big_PLUS=1.0` 双开态下复核防穿模。
7. **Unity 导入缩放 100x / 未开 Read/Write / 多出叶骨**：忘加 `apply_scale_options='FBX_SCALE_ALL'` 会导致骨架在 Unity 里缩放为 `100` 引发 `VRCPhysBone` 碰撞球体爆炸；忘关 `add_leaf_bones` 会让飘带骨骼计数凭空翻倍；忘勾 `Read/Write Enabled` 直接秒变 `Very Poor`。

### 4.2 真实时间与资金成本账本

| 方案组合 | 外部 3D API 资金成本 | 显卡要求 | 预计端到端耗时（熟悉管线后） | 备注 |
|---|---:|---|---|---|
| **推荐：零 3D-API 路线 C**（2D 拆图 + Manuka 锚定 + 纯 `bpy` 主体/飘带/星扣 + `lilToon` Fur 毛球） | **\$0**（仅常规 LLM 对话与 2D 拆图额度） | 普通可流畅开 Blender/Unity 集显或独显即可 | **1.5 – 3 小时**（2D 拆图 15 min + MCP 迭代 45–90 min + 人工精修 15–30 min + Unity 装配 20 min） | 拓扑最干净、零额外订阅门槛 |
| **路线 C+（含 1 个复杂雕花微件调云端 3D API）** | **\$0.20 – \$1.20 / 微件**（Tripo ~\$0.15–0.30、Meshy 15–35 积分、Rodin ~\$0.40–1.20；注意 Meshy/Rodin API 本身需月度付费套餐或经 fal.ai/Premium 代理） | 同上 | 同上 + 15 分钟减面与清洗 | 仅当徽章含复杂浮雕/植物镂空时值得启用 |
| **本地开源 3D 辅助（Hunyuan3D-2 / PartCrafter / TRELLIS.2）** | **\$0** | Hunyuan3D-2 需 6–16GB VRAM；2.1 需 10–29GB；TRELLIS.2 需 Linux + ≥24GB VRAM | 首次搭环境 1–3 小时，后续单件数分钟 | 对本抹胸属于杀鸡用牛刀，除非后续有大量复杂刚性挂件需求 |

### 4.3 授权与隐私合规红线（VN3 License & BOOTH 改模规范）

1. **Manuka 本体授权边界（[VN3 License](https://www.vn3.org/)）**：
   - Manuka（BOOTH `5058077`, STUDIO JINGO）采用 **VN3 License** 协议模板。VN3 将「个人改変（J 项）」「他数据流用（K 项）」「未改変/改変后数据再配布（M/N 项）」与「**转用素体网格/权重制作衣装（S 项）**」「不转用网格仅按规格原创衣装（T 项）」严格区分。
   - **关键实操红线**：路线 C 若从 Manuka `Body` 直接复制抽取胸部面片或迁移原素体权重，即构成 VN3 **S 项衍生数据**——在绝大多数日系素体条款下**仅允许购买者本人私用上传 VRChat，严禁将改模 FBX/模型再配布、分享给未购入者或商用售卖**（操作前务必查阅所购 Manuka ZIP 包内最新版条款全文的 J/K/M/N/S 勾选及 AI 专项条款）。
2. **禁止把付费素体模型喂给云端 AI 服务与遥测**：
   - 切勿使用 `rig_model` 等功能把 Manuka 本体网格上传至 Tripo / Meshy / Hyper3D 等第三方云端服务器；
   - 配置 `mcp-for-blender` 时，务必在 MCP 配置中加入 **`DISABLE_TELEMETRY=true`**（源码默认关闭内容遥测，但会发匿名工具统计；设置该变量可彻底关闭所有遥测，避免误勾选 Opt-in 将本地付费资产截图与场景数据上传）。
3. **基于现有 BOOTH 抹胸二次改模时的双重约束**：若在路线 C 中改用另一件已购 BOOTH 原生抹胸作为底胚而非从零做主体，必须**同时遵守 Manuka 与该衣装双方各自的 VN3 規約**（重点检查对方 K 项「パーツ流用」是否允许）。

---

## 5. 针对「枫糖 × Manuka」的落地执行建议

### 5.1 明确结论：要不要用 Blender MCP？
- **Slot 1（枫糖心形抹胸）：强烈建议采用「零 3D-API 的路线 C」**。这件抹胸的 6 个子结构中，主体与波浪下摆最看重**贴合 Manuka 胸型和干净四边拓扑**，飘带最看重**纯四边带与 PhysBone 骨链**，毛球靠 **`lilToon` Fur** 取胜，星扣本身是简洁硬表面——**没有一个部件真正依赖付费 Image-to-3D**！用 Blender MCP 驱动 `bpy`/`bmesh` 锚定 Manuka 素体自动搭建 75% 工程骨架，再人工精修 15–30 分钟，性价比和可控性远超强拼不合身的 BOOTH 凑合款，也远超昂贵的 3D AI 盲生。
- **延伸评估 Slot 3（臀部皮草围裙/毛绒裙摆）**：可完全复用同一套「素体锚定 + 拆件分级」范式——围裙主体从 Manuka 胯部/臀部表面抽取加厚并配 4–6 条垂直 `PhysBone` 骨链，毛绒滚边直接挂 `lilToon` Fur 材质；仅当腰侧有非常复杂的立体绳结/金属雕花吊坠时，才按需给那一个微件单独调 1 次 Tripo/Hunyuan3D。

### 5.2 最小前置环境清单
1. **Blender 4.2 LTS 或 4.5+**（确保完整支持 `bpy.context.temp_override`、`Surface Deform`、`Data Transfer` 与新版 FBX 导出）。
2. **安装 [`mcp-for-blender`](https://github.com/ahujasid/mcp-for-blender)**：`uvx mcp-for-blender setup`（在客户端配置中显式加入 `DISABLE_TELEMETRY=true`；若担心破坏场景可同时评估是否开启 `BLENDER_MCP_SAFE_MODE=1`，注意开启后无法用脚本直接读写外部磁盘贴图文件，需要平衡）。
3. **（强烈推荐）安装免费开源插件 [`Robust Weight Transfer`](https://github.com/SentFromSpaceVR/robust-weight-transfer)**：一键解决胸沟权重窜色，比手刷省下 30–60 分钟。
4. **准备本地输入资产**：正版购入的 Manuka `.fbx` / `.blend` 素体文件 + Phase 1 生成的 2D 拆图（无皮肤正交三视图 + 飘带平铺 Albedo）。
5. **Unity 落地环境**：Unity 2022.3 LTS（VRChat SDK3）+ [Modular Avatar](https://modular-avatar.nadena.dev/) + [`lilToon`](https://github.com/lilxyzw/lilToon)。

### 5.3 现实人工投入预期
- **AI + MCP 承担（~75% 工作量）**：探查 Manuka 胸部精确坐标 → 参数化生成心形抹胸、包边、桥接带、扇贝下摆、四边飘带与星扣 → `BVHTree` 自动检测并外推穿模顶点 → 多视角 `look` 检视对齐 → 展 UV、自动迁移权重、批量烘焙 `Breast_big` / `Breast_big_PLUS` 形态键、按规范导出 FBX。
- **用户亲手收口（15–30 分钟「最后一公里」）**：
  1. 在 Blender 中切到 Sculpt Mode（`Grab` 笔刷），花 5–10 分钟把心形中央镂空弧度、下摆波浪贴肤细节和 `Breast_big + Breast_big_PLUS` 极限态微穿模推顺；
  2. 切到 Pose Mode 转动 Manuka 胸骨/肩骨，花 5–10 分钟用 Weight Paint `Blur` 顺滑胸沟与腋下过渡；
  3. 进 Unity 拖入 Manuka 右键 `Setup Outfit`、绑好 `MA Blendshape Sync`、调 2 组飘带 `VRCPhysBone` 参数与 1 个 `lilToon` Fur 毛球材质（约 10 分钟），即可上传 VRChat 实机测试。

---

## 6. 核查范围说明（Verification Notes）

- 本报告中关于 `ahujasid/mcp-for-blender`（`server.py` / `addon.py`）、`Tencent-Hunyuan/Hunyuan3D-2` / `2.1` / `Omni` / `Part`、`microsoft/TRELLIS.2`、`wgsxm/PartCrafter`、`VAST-AI-Research/HoloPart`、`HKU-MMLab/OmniPart`、`Tripo-Developer/tripo-3d-for-blender`、`meshy-dev/meshy-mcp-server`、`SentFromSpaceVR/robust-weight-transfer` 及 `Modular Avatar` 文档的技术事实，均直接下载审阅了原始仓库源码、官方文档 HTML 或 README。
- 两项受网络访问边界影响的条目如实说明：`docs.blender.org` 对直接脚本请求返回 HTTP 403、`creators.vrchat.com` 直接抓取超时，其具体 API 枚举值与 VRChat PC 性能评级阈值均已通过定向索引检索核验自官方域名页面；Manuka（`booth.pm/ja/items/5058077`）最新 VN3 逐条勾选明细位于其商品页外链及购买后 ZIP 内附条款文档，执行涉及素体网格抽取或云端 AI 交互的流程前，请直接以您手头正版安装包内的最新条款为准。
