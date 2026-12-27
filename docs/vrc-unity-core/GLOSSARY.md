# VRC Unity Core

Shared domain vocabulary for Unity VRChat avatar engineering via MCP, covering non-destructive build truth, asset isolation, and runtime safety gates.

## Core Concepts

**Active Avatar**:
The enabled `VRCAvatarDescriptor` root GameObject in the open Unity scene that is the sole target of an editing session.
_Avoid_: 当前模型, 场景主角

**Asset Isolation**:
Duplicating any shared material, texture, mesh, menu, or parameter asset into an avatar-owned copy before modification so sibling avatars in the same scene remain byte-identical.
_Avoid_: 备份一份, 防误改

**Compiled Truth**:
The actual avatar hierarchy, meshes, menus, parameters, and shaders produced after NDMF, Modular Avatar, and AAO execute during build or Play Mode, as opposed to raw Edit Mode scene state.
_Avoid_: 运行效果, 最终场景

**Single Backup**:
The lone byte-level pre-edit snapshot stored outside `Assets/` under the project's `_存档/` folder for rollback without triggering Unity re-imports.
_Avoid_: 多重备份, `.ops` 备份

**Cold-Start Play Mode**:
Entering Unity Play Mode fresh from saved scene and prefab assets so NDMF compiles and initializes PhysBones, Animators, and GestureManager from their true rest state.
_Avoid_: 热重载测试, 运行态调参

**Closing Gate**:
The mandatory end-of-task verification sequence confirming visual inspection, zero new Console errors after exiting Play Mode, intact SHA256 hashes on untouched shared assets, and a clean saved scene.
_Avoid_: 收尾检查, 保存退出
