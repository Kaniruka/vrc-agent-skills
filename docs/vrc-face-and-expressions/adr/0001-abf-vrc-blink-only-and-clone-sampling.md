# ABF `vrc.Blink`-Only Targeting and Ban on Live Edit-Mode `SampleAnimation`

Restrict `Avatar Blink Fix` `replaceShapeNames` to conflict-free native blink targets (such as `vrc.Blink`) instead of applying full character presets across expression clips, and forbid calling `AnimationClip.SampleAnimation` directly on a live scene avatar in Edit Mode. Full-preset ABF caused double-subtraction distortion on clips that already zeroed sculpted eyelids, while live `SampleAnimation` baked a Humanoid crouch into 76 transforms (`LeftShoulder.y = 0.1657m < 0.20m`) and broke VRChat upload.

## Consequences

- Expression clip inspection in Edit Mode must sample only on a temporary clone destroyed in `finally`, or run inside Play Mode via `PlayableGraph` / GestureManager.
- When adapting `FermataFT`, strip residual `blink2`/`smile` curves from `EyeClosed*` clips whenever build-time injected `EyeClosed` BlendShapes already close the eye cleanly.
