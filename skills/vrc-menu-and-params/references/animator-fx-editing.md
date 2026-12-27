# AnimatorController / FX 状态机、参数三同步与 MA Parameters 反射编辑规范

本页覆盖通过 MCP-for-Unity（CodeDom C# 6）安全读写 VRChat `AnimatorController`、AnyState 过渡条件、`VRCExpressionParameters` 与 `ModularAvatarParameters` 的确定性规约与可复用配方。通用底座、备份与 CodeDom 基础约束见 [`../../vrc-unity-core/references/unity-vrc-fundamentals.md`](../../vrc-unity-core/references/unity-vrc-fundamentals.md)；轮盘排布与 256-bit 瘦身见 [`menu-layout-and-params.md`](menu-layout-and-params.md)。

---

## 1. 先查 `VRCAvatarDescriptor` 定位真实控制器（拒绝按文件名猜测）

同一工程或同一素体目录下常并存多个同名/近同构的 `.controller`（如基础版与换装版），且场景实例上的 `Animator.runtimeAnimatorController` 通常为 `null`（由 NDMF 在构建期合并）。动手前先通过 `VRCAvatarDescriptor` 与子物体上的 `ModularAvatarMergeAnimator` 实测真实路径：

```csharp
var sb = new System.Text.StringBuilder();
var desc = avatar.GetComponent<VRC.SDK3.Avatars.Components.VRCAvatarDescriptor>();
sb.AppendLine("menu   = " + UnityEditor.AssetDatabase.GetAssetPath(desc.expressionsMenu));
sb.AppendLine("params = " + UnityEditor.AssetDatabase.GetAssetPath(desc.expressionParameters));
foreach (var l in desc.baseAnimationLayers)
    sb.AppendLine(l.type + " isDefault=" + l.isDefault + " -> " + (l.animatorController == null ? "(null)" : UnityEditor.AssetDatabase.GetAssetPath(l.animatorController)));
foreach (var ma in avatar.GetComponentsInChildren<nadena.dev.modular_avatar.core.ModularAvatarMergeAnimator>(true))
{
    var c = ma.animator as UnityEditor.Animations.AnimatorController;
    sb.AppendLine("MA MergeAnimator: " + ma.gameObject.name + " -> " + (c == null ? "(null)" : UnityEditor.AssetDatabase.GetAssetPath(c)) + " layerType=" + ma.layerType + " prio=" + ma.layerPriority);
}
return sb.ToString();
```

- **VRChat 内置参数勿重复声明**：`GestureLeft/Right`、`GestureLeftWeight/RightWeight`、`Viseme`、`InStation`、`Seated`、`AFK` 等内置参数保留控制器既有声明即可。
- **尊重原作者既有结构**：商业模型中看似反常的安排（如手势层直接挂表情 BlendShape 剪辑）多为作者刻意设计，发现疑点先向用户汇报，不擅自“顺手改写”。

---

## 2. `AnimatorController` / AnyState 读写与撤销铁律

1. **命名空间与定点依赖查询**：`AnimatorController` vs `AnimatorControllerParameterType` 命名空间区分及 `AssetDatabase.GetDependencies(prefabPath, true)` 定点依赖查询（取代全工程 `FindAssets("")`）遵从 [`../../vrc-unity-core/references/unity-vrc-fundamentals.md`](../../vrc-unity-core/references/unity-vrc-fundamentals.md) §4。
2. **副本数组必须整体写回**：`sm.anyStateTransitions` 与 `trans[i].conditions` 返回的都是数组副本。修改过渡条件时先拼接新数组，再逐层回写 `trans[i].conditions = nx;` 与 `sm.anyStateTransitions = trans;`，随后 `EditorUtility.SetDirty(ac)` + `AssetDatabase.SaveAssets()`，并在同一轮**打印回读**确认全部目标过渡精确命中。
3. **`AnimatorConditionMode` 语义与优先级**：`If`（bool 为 true，`threshold` 无意义）、`IfNot`（bool 为 false）、`Equals` / `NotEqual` / `Greater` / `Less`（int/float 比较）。`anyStateTransitions` 的数组顺序即求值顺序，将无条件 AnyState 置于 `[0]` 可实现最高优先级直通抢占；新建层追加在 `ac.layers` 末尾同样拥有最高覆盖优先级。
4. **删层 / 删参数必须倒序**：执行 `ac.RemoveLayer(i)`、`ac.RemoveParameter(i)` 或从 `List` 中 `RemoveAt(i)` 一律从 `Length - 1` 倒序遍历至 `0`，防止索引前移导致错删。

---

## 3. 新增同步参数的三处同步与 `ModularAvatarParameters` 反射规范

新增一个游戏内可切换的同步参数时，按需同步三处（缺任一处都会导致过渡失效或构建不同步）：
1. **目标 `AnimatorController`**：`ac.AddParameter(paramName, UnityEngine.AnimatorControllerParameterType.Bool)`。
2. **`VRCExpressionParameters`**：`pr.parameters` 是**数组**，转为 `List` 添加 `Parameter`（设 `name`、`valueType`、`defaultValue`、`saved`、`networkSynced`）后整赋 `pr.parameters = lst.ToArray()`，并立刻复算总位宽（`≤ 256 bits`）。
3. **`ModularAvatarParameters`（若该子系统由 MA 管理参数）**：
   - **关键陷阱**：`ModularAvatarParameters.parameters` 是 **`List<ParameterConfig>`**（须用 `as System.Collections.IList`，绝不是 `System.Array`，强转数组会静默返回 `null` 并触发无行号 `NullReferenceException`）。
   - **稳健取组件与枚举装箱**：按 `unity-vrc-fundamentals.md` §4 用 `go.GetComponent("nadena.dev.modular_avatar.core.ModularAvatarParameters")` 取组件；`syncType` 是枚举 `ParameterSyncType`（`NotSynced = 0`、`Int = 1`、`Float = 2`、`Bool = 3`），反射写入必须用 `System.Enum.ToObject(fSync.FieldType, ...)` 转换，直接传裸 `int` 会抛 `ArgumentException`。`HasDefaultValue` 是只读计算属性（非字段），仅需显式强制 `0f` 默认值时再将 `hasExplicitDefaultValue` 设为 `true`。

```csharp
var map = targetGo.GetComponent("nadena.dev.modular_avatar.core.ModularAvatarParameters");
if (map == null) return "ERROR: ModularAvatarParameters missing";
var fld = map.GetType().GetField("parameters");
var list = fld != null ? (fld.GetValue(map) as System.Collections.IList) : null;
if (list == null) return "ERROR: parameters IList is null";
var et = list.GetType().GetGenericArguments()[0];
var inst = System.Activator.CreateInstance(et);
et.GetField("nameOrPrefix").SetValue(inst, "GestureSwitch");
et.GetField("remapTo").SetValue(inst, "");
et.GetField("internalParameter").SetValue(inst, false);
et.GetField("isPrefix").SetValue(inst, false);
var fSync = et.GetField("syncType");
if (fSync != null) fSync.SetValue(inst, System.Enum.ToObject(fSync.FieldType, 3)); // ParameterSyncType: NotSynced=0, Int=1, Float=2, Bool=3
et.GetField("localOnly").SetValue(inst, false);
et.GetField("defaultValue").SetValue(inst, 1f);
et.GetField("saved").SetValue(inst, true);
var fExp = et.GetField("hasExplicitDefaultValue"); if (fExp != null) fExp.SetValue(inst, false);
list.Add(inst);
UnityEditor.EditorUtility.SetDirty(map);
UnityEditor.AssetDatabase.SaveAssets();
```

*无行号 `NullReferenceException` 快速诊断*：单独打印目标物体 `GetComponents<UnityEngine.Component>()` 的 `FullName` 与目标类型 `GetFields(BindingFlags.Public | BindingFlags.Instance)` 字段表，先核对真实字段名再写入。

---

## 4. 给既有 AnyState 逻辑加 Bool 总开关（两种模式与四步配方）

### 方案 A · 现有 AnyState 过渡原地插条件（默认首选，改动面最小）
适合在既有手势层（如 `Left Hand` / `Right Hand`）上增加统一启用/禁用总开关（如 `GestureSwitch`），执行标准 4 步：
1. **单份备份与隔离**：按 `vrc-unity-core` 将待改的 `.controller`、`VRCExpressionParameters` 与 `VRCExpressionsMenu` 备份至工程外 `_存档\<YYYYMMDD>_<阶段>\`（勿在 `Assets/` 内建备份目录以免污染 `FindAssets`），共享资产先 `CopyAsset` 隔离。
2. **控制器加参数 + 幂等插条件并回读**：
   ```csharp
   var ac = UnityEditor.AssetDatabase.LoadAssetAtPath<UnityEditor.Animations.AnimatorController>(ctrlPath);
   bool has = false;
   foreach (var p in ac.parameters) if (p.name == "GestureSwitch") has = true;
   if (!has) ac.AddParameter("GestureSwitch", UnityEngine.AnimatorControllerParameterType.Bool);
   for (int li = 0; li < ac.layers.Length; li++)
   {
       var L = ac.layers[li];
       if (L.name != "Left Hand" && L.name != "Right Hand") continue;
       var sm = L.stateMachine;
       var trans = sm.anyStateTransitions;
       for (int ti = 0; ti < trans.Length; ti++)
       {
           var old = trans[ti].conditions;
           bool exists = false;
           foreach (var c in old) if (c.parameter == "GestureSwitch") exists = true;
           if (exists) continue;
           var nx = new UnityEditor.Animations.AnimatorCondition[old.Length + 1];
           nx[0] = new UnityEditor.Animations.AnimatorCondition();
           nx[0].mode = UnityEditor.Animations.AnimatorConditionMode.If;
           nx[0].parameter = "GestureSwitch";
           nx[0].threshold = 0f;
           for (int k = 0; k < old.Length; k++) nx[k + 1] = old[k];
           trans[ti].conditions = nx;
       }
       sm.anyStateTransitions = trans;
   }
   UnityEditor.EditorUtility.SetDirty(ac);
   UnityEditor.AssetDatabase.SaveAssets();
   ```
3. **写入 `VRCExpressionParameters`（并视需同步 `ModularAvatarParameters`）**：新增 `Bool`（`defaultValue = 1f`、`saved = true`、`networkSynced = true`），复算总位宽 `≤ 256`。
4. **挂载轮盘 Toggle**：先核清用户期望装在 `VRCAvatarDescriptor.expressionsMenu` 根菜单还是某个 MA 子菜单；往 `menu.controls`（`List<Control>`，确认 ≤ 8 格）追加 `ControlType.Toggle` 并显式初始化 `nc.subParameters = new VRC.SDK3.Avatars.ScriptableObjects.VRCExpressionsMenu.Control.Parameter[0]`（勿留 `null`）。

### 方案 B · 末尾高优先级透明接管层（不改原层过渡）
当不便改动原有复杂层过渡时，在 `ac.layers` 末尾新建 `Override` 层（`defaultWeight = 1f`），放一个绑定 0 曲线 `Empty.anim`、`writeDefaultValues` 与主控制器保持一致（全 `WD ON` 控制器设 `true`，`WD OFF` 控制器设 `false`，遵循 [`../../vrc-unity-core/references/plugins-and-wd.md`](../../vrc-unity-core/references/plugins-and-wd.md) 避免混用 WD）的 `Idle` 作为 `defaultState`，挂一条无条件 AnyState 过渡并重排到 `anyStateTransitions[0]`，其余拦截状态按开关条件触发。

**完成判据**：控制器层/过渡回读精确命中、参数三处一致且 `SyncedBits ≤ 256`、菜单项与图标落位（≤ 8 格）、NDMF 内存编译零新增报错。

---

## 5. 常见 NDMF / MA 动画构建报错速查

| 构建日志 | 真正根因与处理 |
| :--- | :--- |
| `[MA-0006] 参数类型冲突：<Param> 指定了多种类型` | 同一参数在控制器、ExPara 或某个 `MA Parameters` 中声明了不同类型（如 Int vs Bool），或残留旧参数；核对并统一三处类型 |
| `VRCSDK build aborted: BuildFrameworkOptimizeHook reported a failure` | 上一条 NDMF/MA 报错的连锁中止提示，非独立根因；直接修复其上方第一条 Error |
| `VRCFury invoked on <Avatar>(Clone)` | VRCFury 正常参与构建的提示日志，不计入错误 |
