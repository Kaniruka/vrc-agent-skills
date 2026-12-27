# 模块化 8 技能拓扑、共享 `vrc-unity-core` 底座与 4 自动 / 4 手动触发边界

将原本承担过多弱相关职责的 `vrc-avatar-editing` 拆解为精简的共享底座技能（`vrc-unity-core`）与独立的穿模/动骨/适配技能（`vrc-fitting-and-physics`）；合并三组高度耦合的专项技能（`vrc-face-and-expressions`、`vrc-shading-and-color`、`vrc-menu-and-params`）；保留精修 `vrc-texture-opt` 与 `vrc-avatar-styling`。在触发机制上遵循「共享底座 + 日常高频排障留自动，独立专项战役 + 耗额度工作流改手动」的 **4 自动 + 4 手动** 分界：
- **自动触发（4 个）**：`vrc-unity-core`、`vrc-fitting-and-physics`、`vrc-face-and-expressions`、`vrc-shading-and-color`。
- **手动触发（`disable-model-invocation: true`，4 个）**：`/vrc-avatar-styling`、`/vrc-menu-and-params`、`/vrc-texture-opt`、`/vrc-ai-image-generation`。

此举彻底消除跨技能来回跳转与 11 条重复潜规则，并将每轮常驻上下文描述总长度从重构前的 `1,278` 字压降至 `444` 字（降幅约 65%）。

## 备选方案

- **保留 `vrc-avatar-editing` 作总包并继续塞入穿模/动骨内容**：未采用。其描述已达 311 字并横跨 6 个域，导致每次处理菜单、面捕或 lilToon 材质都要同时打开两个技能。
- **把共享 Unity 规约放进 `skills/` 外的普通 Markdown 文件**：未采用。单个技能会被独立联接进不同 Unity 工作区；做成自动可发现的 `vrc-unity-core` 参考技能既随 `skills/` 一起分发，又能被 Agent 与兄弟技能稳定调用。
- **除 AI 生图外其余 7 个技能全部自动触发**：未采用。`vrc-avatar-styling`（开工前独立共创与外部 API 检索）、`vrc-texture-opt`（临上传前的重型显存瘦身批处理）与 `vrc-menu-and-params`（收尾阶段轮盘重构、全量汉化与参数整理）均属有意识发起的独立专项战役，设为手动可彻底避免日常改模期误触发并释放常驻上下文。

## 影响

- 退役技能名（`vrc-avatar-editing`、`vrc-color-matching`、`vrc-face-sculpting`、`vrc-menu-localization`）从全部运行时技能、索引与本地工作区联接中清零。
- 全部 Unity 专项技能用一行指针委托 `vrc-unity-core` 承担共享安全护栏，不再各自重复备份、CodeDom、Console、离屏相机等底座说明；跨技能引用 `vrc-texture-opt` 的 UV/档位规则改为相对路径直读其 `references/` 文件，不依赖自动技能唤起。
- 手动技能控制在 4 个以内，认知负担低，暂无需额外部署路由技能；所有手动技能的 `description` 收敛为面向人类的一句话摘要。
- `vrc-fitting-and-physics` 承接全部通用穿模、动骨、碰撞、跨模适配与独立 MA Prefab 规范，具体单角色的移植脚本仍留在 `tools/` 下。
