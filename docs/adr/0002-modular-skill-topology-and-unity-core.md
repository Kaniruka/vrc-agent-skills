# 模块化 8 技能拓扑与共享 `vrc-unity-core` 底座

将原本承担过多弱相关职责的 `vrc-avatar-editing` 拆解为精简的共享底座技能（`vrc-unity-core`）与独立的穿模/动骨/适配技能（`vrc-fitting-and-physics`）；合并三组高度耦合的专项技能（`vrc-face-and-expressions`、`vrc-shading-and-color`、`vrc-menu-and-params`）；保留精修 `vrc-texture-opt` 与 `vrc-avatar-styling`；并将偏通用的 `vrc-ai-image-generation` 设为 `disable-model-invocation: true`。此举彻底消除跨技能来回跳转与 11 条重复潜规则，同时将每轮常驻上下文描述总长度压降约 40%。

## 备选方案

- **保留 `vrc-avatar-editing` 作总包并继续塞入穿模/动骨内容**：未采用。其描述已达 311 字并横跨 6 个域，导致每次处理菜单、面捕或 lilToon 材质都要同时打开两个技能。
- **把共享 Unity 规约放进 `skills/` 外的普通 Markdown 文件**：未采用。单个技能会被独立联接进不同 Unity 工作区；做成自动可发现的 `vrc-unity-core` 参考技能既随 `skills/` 一起分发，又能被 Agent 与兄弟技能稳定调用。
- **保留 `vrc-ai-image-generation` 自动触发**：未采用。日常 Unity 改模极少需要自动触发 AI 生图，设为手动调用（`/vrc-ai-image-generation`）可在零闲置上下文开销下保持一键可用。

## 影响

- 退役技能名（`vrc-avatar-editing`、`vrc-color-matching`、`vrc-face-sculpting`、`vrc-menu-localization`）从全部运行时技能、索引与本地工作区联接中清零。
- 全部 Unity 专项技能用一行指针委托 `vrc-unity-core` 承担共享安全护栏，不再各自重复备份、CodeDom、Console、离屏相机等底座说明。
- `vrc-fitting-and-physics` 承接全部通用穿模、动骨、碰撞、跨模适配与独立 MA Prefab 规范，具体单角色的移植脚本仍留在 `tools/` 下。
