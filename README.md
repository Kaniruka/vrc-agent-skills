# VRChat Skills 合集

面向 VRChat 角色造型设计、Unity 改模、配色、捏脸、菜单汉化与贴图优化的 AI Agent 技能合集。

## 技能索引

| 技能 | 入口 | 简介 |
| --- | --- | --- |
| `vrc-avatar-styling` | [SKILL.md](skills/vrc-avatar-styling/SKILL.md) | 3D 素体锚定试穿与 VRCSeeker/BOOTH 真品核验，交付可复现的改模蓝图与装配清单（止于 Unity 开工前）。 |
| `vrc-avatar-editing` | [SKILL.md](skills/vrc-avatar-editing/SKILL.md) | Unity + MCP 改模基础与跨插件工作流：资产隔离、lilToon 皮肤/接缝调优、MA/NDMF 菜单、面捕排坑与拆件打包。 |
| `vrc-color-matching` | [SKILL.md](skills/vrc-color-matching/SKILL.md) | Unity + MCP 角色色调搭配与配色改造：材质 Lookbook、纯黑底 MatCap、发尾渐变、UV 遮罩换色与 MA MaterialSwap。 |
| `vrc-face-sculpting` | [SKILL.md](skills/vrc-face-sculpting/SKILL.md) | Unity + MCP 角色捏脸与多风格面型拓展：FX 安全常驻 BlendShape 画廊、五官混搭与 ABF/FaceEmo 回归门禁。 |
| `vrc-menu-localization` | [SKILL.md](skills/vrc-menu-localization/SKILL.md) | Unity + MCP 轮盘菜单汉化与图标补全：物体英文/菜单中文、外部子菜单隔离汉化、零额度 3D/矢量图标与归档。 |
| `vrc-texture-opt` | [SKILL.md](skills/vrc-texture-opt/SKILL.md) | Unity + MCP 贴图显存与材质球优化：档位降尺、UV 重排、单品合图、ST 裁剪、NDMF+AAO 显存审计与视觉验收。 |
| `vrc-ai-image-generation` | [SKILL.md](skills/vrc-ai-image-generation/SKILL.md) | AI 绘图与角色画风锁定：参考图采集、2×2 风格校准、锚点链式批量出图、429 止损、透明底抠图与深色底验收。 |

## 目录结构

```text
VRChat/
├── README.md                     # 合集索引
├── GLOSSARY-MAP.md               # 各技能术语表索引
├── skills/                       # 运行时内容（SKILL.md / references / scripts / assets）
│   ├── vrc-ai-image-generation/
│   ├── vrc-avatar-editing/
│   ├── vrc-avatar-styling/
│   ├── vrc-color-matching/
│   ├── vrc-face-sculpting/
│   ├── vrc-menu-localization/
│   └── vrc-texture-opt/
├── docs/
│   ├── adr/                      # 整个合集的架构决策
│   ├── research/                 # 专题调研报告
│   └── vrc-avatar-styling/       # 单个技能的开发文档（按需创建）
│       ├── GLOSSARY.md
│       ├── adr/
│       └── audits/
├── tests/
│   └── vrc-avatar-styling/       # 单个技能的自动化测试
└── tools/
    └── pmx-to-manuka/            # 非技能工具脚本（PMX → Manuka 移植）
```

## 约定

- `skills/` 只放 agent 运行时需要的东西（`SKILL.md`、`references/`、`scripts/`、`assets/`）。
- 单个技能的开发文档放在 `docs/<skill>/`（`GLOSSARY.md`、`adr/`、`audits/`），用到时再建，不预建空目录。
- 单个技能的测试放在 `tests/<skill>/`。
- 整个合集的架构决策放在 `docs/adr/`。
- 所有技能统一使用 `vrc-` 前缀。

## 安装方式

将 `skills/<name>` 复制或建立目录联接（Junction）到全局 `~/.gemini/config/skills/` 或目标工作区的 `.agents/skills/`。Windows 示例（PowerShell）：

```powershell
cmd /c mklink /J "<目标目录>\<name>" "F:\Workspace\Release\Skills\VRChat\skills\<name>"
```

## 凭证提示

`vrc-avatar-styling` 使用本地 `.env` 读取 `VRCSEEKER_API_KEY`（以及可选的 `BOOTH_COOKIE`）。`.env` 已在 `.gitignore` 中排除，不会入库；配置模板见 [skills/vrc-avatar-styling/.env.example](skills/vrc-avatar-styling/.env.example)。

## 测试

```powershell
python -m unittest discover -s tests/vrc-avatar-styling -t tests/vrc-avatar-styling -v
```
