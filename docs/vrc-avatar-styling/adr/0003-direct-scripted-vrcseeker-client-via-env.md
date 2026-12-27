# 通过本地 `.env` 驱动的内置 VRCSeeker 客户端脚本

不在技能中假设每个宿主（Antigravity、Claude Code、Codex 等）都已手工注册远程 VRCSeeker MCP，而是随技能附带 Python 客户端脚本，直接读取环境变量或未入库本地 `.env` 中的 `VRCSEEKER_API_KEY`（及 `BOOTH_COOKIE`）对接接口；未配置密钥时无缝降级至本地 BOOTH 并发检索。

## 备选方案

- **仅依赖各宿主手工配置远程 MCP**：未采用。不同运行时的 Streamable HTTP 与 Bearer 鉴权写法各异，接入摩擦大且破坏跨宿主可移植性。

## 影响

- 技能内提供 `.env.example` 模板并在 `.gitignore` 与 `pre-commit` 中双重拦截真实 `.env` 入库。
- 不具备内置生图能力的宿主仍可通过脚本拼合 Lookboard 与外部试穿提示词包顺畅降级运行。
