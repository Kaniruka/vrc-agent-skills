# Unity 复现核查、MochiFitter 适配与眼瞳定制

供 Stage 2（贴图与适配核查）、Stage 4（交付前 Unity 复现核查）及路径 C（已有链接体检）查阅。

## 1. MochiFitter 适配分级（仅适用于 3D 网格衣装）

MochiFitter（`https://booth.pm/ja/items/7657840`）可在均具配置文件的源素体与目标素体间转换 **3D 衣装**（**不适用于 2D 眼瞳/皮肤/妆容贴图**）。每件衣装按三级标注：

- **🟢 原生对应（`native`）**：目标素体明确列于 `variations[]` 或正文正向 `対応アバター`（排除 `追加対応予定` / `非対応`），风险最低，直接穿戴。
- **🟡 MochiFitter 可转（`mochifitter_hot`）**：衣装原生对应 39 款目录中具备 MochiFitter 配置的主流素体。标注时写明：
  1. 建议购买的源素体规格（优先选体型最接近目标素体的版本）；
  2. 额外调权重或微调穿模的工作量预期；
  3. 含复杂 Gimmick / 动画时转换后可能需重新绑定的风险。
- **🔴 高危避雷（`other` / `uv_mismatch`）**：仅对应冷门无配置素体，或强依赖自定义骨骼/复杂贴身机关；或 2D 皮肤/妆容贴图绑定了其他素体 UV。默认提供替代款。

## 2. Unity 复现 5 维核查清单（Stage 4）

1. **Shader 统一性**：核对全套资产是否统一使用 `lilToon`；若混入 `Poiyomi`、`UTS` 等，标明需统一材质球防止明暗与轮廓线割裂。
2. **高危穿模与网格隐藏**：核查紧身袖、厚底靴/高跟鞋（脚踝抬高形态键 `ヒール対応`）、外套叠穿、项圈与刘海饰品穿插；明确列出需在 Unity 中隐藏的原素体默认衣物/发型/兽耳 Mesh。
3. **MA 与 PhysBone 冲突**：确认是否支持 `Modular Avatar`（`MA対応`）、EXMenu 参数占用，以及双马尾/长发与衣领、蝴蝶结、翅膀、尾巴间的 PhysBone 碰撞。
4. **改色与异瞳落地**：核实是否附带 `PSD` / `CLIP` / `Mask` 或 `カラバリ` 预设；若涉及**异瞳**，明确写明“买多色眼瞳包在 Unity 拆分左右眼材质球 / 拼接双色 UV”或启用下方路径 B。
5. **贴图 UV 绑定**：确认眼瞳贴图支持目标素体（或为通用眼瞳 UV 仅需微调缩放偏移）；确认皮肤/妆容贴图严格对应目标素体原版 UV。

## 3. 眼瞳贴图路径 B：UV 底图锚定编辑提示词

仅当现成 BOOTH `アイテクスチャ`（路径 A）缺失用户指定异瞳/特殊图案时启用。严格以目标素体原版眼瞳 UV 图（或接近的 BOOTH 眼瞳贴图底图）为参考图执行锚定编辑（绝不从零直出）：

```text
2D VRChat anime eye texture sheet edit based on the attached UV reference image.
Preserve the exact iris UV circle position, outer diameter, sclera boundaries, and texture layout of the reference image without shifting alignment.
Style & Mood: [locked character vibe and palette].
Iris Palette: [left/right eye colors if heterochromia, top shadow fading into mid iris and bottom luminous glow].
Pupil & Inner Detail: [pupil shape, e.g., soft oval / cat-slit / heart / diamond, inner ring texture, fine radial iris fibers].
Highlights: [primary crisp top-left specular highlight, secondary rim dot, subtle motif accents].
Rendering: Clean crisp 2D cel-shaded anime game texture, flat front-facing UV map, no 3D perspective, no eyelids or eyelashes painted over the iris.
```
