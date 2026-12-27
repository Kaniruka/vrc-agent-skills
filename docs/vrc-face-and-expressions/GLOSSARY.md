# VRC Face and Expressions

Domain vocabulary for non-destructive facial sculpting, expression animation timing, headpat contact interaction, and face-tracking safety across ABF, FaceEmo, and FT frameworks.

## Sculpting & Safety

**Sculpt-Safe BlendShape**:
A facial BlendShape on the head mesh confirmed to have zero runtime overrides from `VRCAvatarDescriptor` EyeLook/LipSync/FT bindings or active Animator clips.
_Avoid_: 可捏形态键, 闲置滑条

**Four-Axis Mix**:
Composing custom facial variants across four orthogonal aesthetic axes—bone contour, eye expression, lash density, and lip/brow mood—from a multi-style comparison gallery.
_Avoid_: 自由微调, 混搭模板

**Double-Subtraction Distortion**:
Eye-closing collapse caused when `Avatar Blink Fix` applies inverse-shape compensation to expression clips that already zero out the sculpted base eyelid shapes.
_Avoid_: ABF 崩眼, 闭眼过头

**Double-Close Burying**:
Eyelashes sinking into the lower eyelid when a face-tracking framework injects its own full-closure `EyeClosed` BlendShape on top of residual `blink`/`smile` curves in adapted clips.
_Avoid_: 面捕闭眼穿模, 睫毛消失

## Expressions & Contacts

**Symmetric Exit Invariant**:
The state-machine rule requiring every entry condition that pauses face tracking to have its exact logical negation on the zero-delay return transition, eliminating high-frequency oscillation.
_Avoid_: 退出条件补齐, 防闪烁补丁

**Instant Pose Clip**:
A zero-duration (`0.000s`) facial expression clip whose BlendShape values snap uniformly at transition speed rather than dragging over a multi-second timeline.
_Avoid_: 快速表情, 无时长动画

**Contact Clearance**:
Physical non-overlap between a trigger contact receiver (such as headpat proximity) and its cancel receiver in compiled world space, ensuring intended touches trigger reliably.
_Avoid_: 碰撞体调大, 摸头范围
