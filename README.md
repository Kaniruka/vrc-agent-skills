# VRC Agent Skills

面向 VRChat 角色造型共创、Blender/Unity 穿模与动骨碰撞适配、捏脸表情、lilToon 材质配色、轮盘菜单与贴图显存优化的 AI Agent 技能合集。

## 技能索引

| 技能 | 入口 | 触发方式 | 职责概要 |
| :--- | :--- | :---: | :--- |
| `vrc-unity-core` | [SKILL.md](skills/vrc-unity-core/SKILL.md) | 自动 | Unity + MCP 共享底座与安全护栏（资产隔离、单份备份、CodeDom、NDMF 真账、冷启动 Play Mode、离屏相机、插件搬家与 WD 规则）。 |
| `vrc-fitting-and-physics` | [SKILL.md](skills/vrc-fitting-and-physics/SKILL.md) | 自动 | 穿模修复、PhysBone 动骨与碰撞体调优、Blender/MMD 整模 Humanoid 移植与追视眼锁定、发型往返改模、道具 VFX 层级等比缩放、跨素体适配与解包骨骼漂移同步，以及跨角色拆件制独立 MA Prefab 与离线打包。 |
| `vrc-face-and-expressions` | [SKILL.md](skills/vrc-face-and-expressions/SKILL.md) | 自动 | FX 安全捏脸画廊（6–12 风格与四轴混搭）、表情时长与抚摸碰撞体排障、FermataFT / Triturbo FT / ABF / FaceEmo 防覆盖协同。 |
| `vrc-shading-and-color` | [SKILL.md](skills/vrc-shading-and-color/SKILL.md) | 自动 | lilToon 皮肤质感、3D 头颈接缝渐隐、360° 光照与 LLC、定制眼妆兼容、三档色调搭配、纯黑底 MatCap、SMR 骨骼坐标反推 UV、连通域分离与物理单调渐变轴换色。 |
| `vrc-avatar-styling` | [SKILL.md](skills/vrc-avatar-styling/SKILL.md) | 手动 (`/vrc-avatar-styling`) | Unity 开工前形象共创与 BOOTH 选品：3D 素体锚定试穿、VRCSeeker 视觉反搜与真品核验，交付可复现蓝图与装配清单。 |
| `vrc-menu-and-params` | [SKILL.md](skills/vrc-menu-and-params/SKILL.md) | 手动 (`/vrc-menu-and-params`) | 轮盘排布、LI/MA 开关选型、FX/AnyState/MA 参数反射编辑与三处同步、256-bit 参数瘦身与安全删参、菜单汉化、外部子菜单隔离、零额度 3D/矢量图标补全与归档。 |
| `vrc-texture-opt` | [SKILL.md](skills/vrc-texture-opt/SKILL.md) | 手动 (`/vrc-texture-opt`) | 贴图显存与材质球优化专项（档位降尺/提档、UV 重排、单品合图、受控 ST 裁剪与 Mipmap+Clamp H0 防护、无效 Alpha 清理、NDMF+AAO 真账与双轴验收）。 |
| `vrc-ai-image-generation` | [SKILL.md](skills/vrc-ai-image-generation/SKILL.md) | 手动 (`/vrc-ai-image-generation`) | AI 绘图与角色画风锁定（2×2 风格校准、锚点链式出图、429 止损与外缘洪泛抠透明底）。 |

## 目录结构

```text
.
├── AGENTS.md                     # 本仓库 Agent 导航指针
├── CODING_STANDARDS.md           # 主观代码与文档评审标准（供 /code-review 使用）
├── GLOSSARY-MAP.md               # 各技能领域术语表索引
├── README.md                     # 合集总览
├── skills/                       # 运行时内容（仅含 SKILL.md / references / scripts / assets）
│   ├── vrc-ai-image-generation/
│   ├── vrc-avatar-styling/
│   ├── vrc-face-and-expressions/
│   ├── vrc-fitting-and-physics/
│   ├── vrc-menu-and-params/
│   ├── vrc-shading-and-color/
│   ├── vrc-texture-opt/
│   └── vrc-unity-core/
├── docs/
│   ├── adr/                      # 合集级架构决策（ADR）
│   ├── research/                 # 专题一手调研报告
│   └── <skill>/                  # 单技能开发文档（GLOSSARY.md / adr/ / audits/）
├── tests/                        # 集合护栏测试与单技能契约测试
└── tools/
    ├── check_collection.py       # 全集合确定性校验器（CI & pre-commit）
    ├── install-skills.ps1        # Windows Junction 一键安装/同步脚本
    └── pmx-to-manuka/            # 非技能工具脚本（PMX → Manuka 实例管线）
```

## 安装与同步

将 `skills/vrc-*` 通过目录联接（Junction / Symlink）安装到目标 Unity 工作区的 `.agents/skills/` 或全局技能目录。Windows 推荐使用内置同步脚本：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\install-skills.ps1 -TargetDir "<目标工作区>\.agents\skills"
```

加 `-PruneLegacy` 可同时移除目标目录中已退役的旧版技能副本（完整退役清单见 [tools/install-skills.ps1](tools/install-skills.ps1)）。

## 凭证提示

`vrc-avatar-styling` 从环境变量或本地未入库的 `.env` 读取 `VRCSEEKER_API_KEY`（及可选 `BOOTH_COOKIE`），配置模板见 [skills/vrc-avatar-styling/.env.example](skills/vrc-avatar-styling/.env.example)。

## 校验与测试

```powershell
python tools/check_collection.py
python -m unittest discover -s tests -p "test_*.py" -v
python -m unittest discover -s tests/vrc-avatar-styling -t tests/vrc-avatar-styling -v
```
