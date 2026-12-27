# `Avatar Blink Fix` 仅限定无冲突眨眼目标与禁活体 `SampleAnimation`

将 `Avatar Blink Fix` 的 `replaceShapeNames` 收缩至与表情动画零曲线冲突的原生目标（如 `vrc.Blink`），而非盲目套用整角色全量预设；同时明确不在 Edit Mode 下直接对场景活体调用 `AnimationClip.SampleAnimation`。套用全量预设会在已自带归零眼皮曲线的表情剪辑上触发双重扣减畸变，而在 Edit Mode 对活体 `SampleAnimation` 曾将 76 个 Transform 压成蹲姿（肩高 `0.1657m < 0.20m`）直接阻断 VRChat 上传。

## 影响

- 检验表情剪辑闭合度时，仅在 Play Mode 下通过 `PlayableGraph`/GestureManager 运行，或对 `try/finally` 内销毁的临时克隆体采样。
- 适配 `FermataFT` 时，若构建期注入的 `EyeClosed*` 形态键单独已可完整闭眼，应归零适配剪辑里残留的 `blink2`/`smile` 曲线防止睫毛埋肉。
