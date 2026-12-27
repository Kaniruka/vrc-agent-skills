# VRC AI Image Generation

Domain vocabulary for style-locked AI image synthesis, quota conservation, and transparent-background post-processing for stickers, character art, and custom UI icons.

## Style Locking & Quota

**One-Shot Style Gate**:
Generating a single `2×2` calibration grid before any batch production so the user approves line weight, proportions, and character fidelity while spending only one quota unit.
_Avoid_: 试画, 首张测试

**Anchor Chaining**:
Passing the latest user-approved 2D output image as the primary character and style lock for every subsequent batch grid to prevent style drift across turns.
_Avoid_: 垫图连出, 参考链

**Prior Hijacking**:
An image model substituting unwanted pretrained tropes (such as wings or rounded chibi lines) triggered by loaded keywords instead of literal geometric descriptions.
_Avoid_: 提示词跑偏, 画风漂移

**Zero-Quota Surgical Patch**:
Fixing a localized defect on one cell of an otherwise approved grid via deterministic pixel scripting instead of spending another generation call to redraw the entire sheet.
_Avoid_: 局部脚本修图, 省额度补救

## Cutout & Inspection

**Border-Seeded Flood Cutout**:
Removing white backgrounds by 4-neighbor BFS seeded strictly from the outer image border plus 2px outer-edge de-premultiplication, preserving internal white hair and accessories without dark-background white halos.
_Avoid_: 阈值抠图, 魔棒去白底
