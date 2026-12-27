# VRC Unity Core 术语表

面向 Unity + MCP VRChat 改模共享底座的核心领域语言，界定非破坏编译态、资产隔离与运行时安全门禁。

## 核心概念

**激活角色（Active Avatar）**：
当前打开的 Unity 场景中处于启用状态、挂载 `VRCAvatarDescriptor` 且作为本次修改唯一目标的角色根节点。
_避免用词_：当前模型、场景主角

**资产隔离（Asset Isolation）**：
修改任何被同场景其他角色共用的材质、贴图、网格、菜单或参数资产前，先复制为目标角色专属副本，保证未动角色字节级不变。
_避免用词_：备份一份、防误改

**编译态真账（Compiled Truth）**：
经 NDMF、Modular Avatar 与 AAO 在构建或 Play Mode 实际编译后产出的真实层级、网格、菜单、参数与着色器状态，而非原始 Edit Mode 静态场景。
_避免用词_：运行效果、最终场景

**单份备份（Single Backup）**：
改动前留存在 Unity 资源目录之外的唯一一份字节级回退快照，既支持无损回滚又不触发编辑器重复导入。
_避免用词_：多重备份、冗余备份

**冷启动 Play Mode（Cold-Start Play Mode）**：
从已保存的场景与预制件全新进入 Play Mode，使 NDMF 从真实静息姿态初始化 PhysBone、Animator 与 GestureManager。
_避免用词_：热重载测试、运行态直接调参

**收尾门禁（Closing Gate）**：
任务结束前的必经核验序列：视觉目检通过、退出 Play Mode 后 Console 零新增报错、受保护共享原文件 SHA256 一致，且场景已干净保存。
_避免用词_：收尾检查、保存退出
