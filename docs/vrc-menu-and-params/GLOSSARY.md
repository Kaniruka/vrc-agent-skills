# VRC Menu and Params

Domain vocabulary for VRChat Expressions Menu architecture, toggle framework selection, 256-bit parameter budgeting, localization, and zero-quota icon production.

## Menu & Toggle Architecture

**Frozen Node**:
A Hierarchy menu GameObject carrying functional components, descendant renderers, AnimationClip path bindings, or MA `referencePath` targets whose object name must stay unchanged while only its display `label` is localized.
_Avoid_: 不能改名的物体, 受保护节点

**External Menu Isolation**:
Copying a referenced external menu asset and its nested submenu chain into an avatar-owned submenu directory before editing so shared originals remain untouched.
_Avoid_: 子菜单备份, 独立菜单

**Master Layout Controller**:
A non-destructive root menu organizer using install-target placeholders to sort and group plugin menus into at most 8 items per page without moving original plugin objects.
_Avoid_: 菜单整理文件夹, 根菜单重排

**Safe Parameter Neutralization**:
Disabling an Animator layer's weight and resetting its default parameter value before removing a synced parameter so defaulting to `0` never triggers unintended body or outfit morphs.
_Avoid_: 直接删参数, 精简参数表

## Zero-Quota Icons

**Black-White Differential Cutout**:
Rendering a 3D item twice—against pure black and pure white—to solve exact per-pixel alpha and un-premultiplied foreground color with zero edge halo on dark radial menus.
_Avoid_: 透明渲染, 抠图去白边

**BlendShape Differential Isolation**:
Baking a multi-part mesh before and after enabling a single `<part>_off` BlendShape to isolate only the displaced triangles belonging to that item for icon framing.
_Avoid_: 拆零件截图, 单独拍部件
