# 提示词编写、画风锁定与先验劫持排坑

## 1. 症状 → 根因 → 解法速查表

| 症状 | 根因 | 解法 |
| :--- | :--- | :--- |
| 角色长出 2 条尾巴，或背面丝带/发饰/帽子乱画 | 只给了正面参考图，模型靠脑补补全背面与尾巴数量 | 补拍干净的 **正面 + 背面 + 头部特写三视图**；提示词写死精确数量（如 `EXACTLY ONE tail`） |
| 角色身上多出奇怪配饰（如叠穿双鞋） | 3D 截图前未关闭隐藏/叠穿的备选配件 | 截三视图前先隐藏多余部件，并亲眼检查三视图无穿模再交给生图模型 |
| 耳朵旁边莫名长出小翅膀 | 提示词里用 `feather / wing` 描述发夹/耳饰，触发了模型画翅膀的强先验（先验劫持） | 删净 `wing / feather` 等误触发词根，正向描述真实配饰结构，必要时配硬护栏 `clean pointed elf ears with round beige earrings only, zero wings` |
| 想要粗犷手绘涂鸦，结果画得圆润光滑像棉花糖 | 提示词混入 `chubby / round / soft / puffy / 圆鼓鼓 / 软乎乎` 等圆润触发词 | 删掉所有软萌词，改用粗犷物理笔触词：`gritty, unpolished, bold rough-brush ink, choppy angular shapes, jagged hair tips` |
| 画风总是滑向“普通精致日系 Q 版”，不像原参考图 | 把 10+ 张参考图缩成小拼图导致线宽、笔触粗细丢失，且提示词只泛泛说“参考风格” | 精选最具代表性的 **4 张放大拼成高清 `2×2` 模板**；首张做 **1:1 构图/画风换角校准**，写死五维几何结构参数 |
| 哑光无高光画风里，个别眼睛仍出现白色高光点 | 生图模型对动漫眼睛加高光有极强预训练惯性 | 提示词硬锁 `flat matte two-tone gradient eyes, ZERO white specular highlights`；若 4 枚中仅 1 枚漏网，走**零额度脚本修补**（见 `postprocess-and-cutout.md`），不重画 |
| 换第二套服装时衣服细节严重走样 | 只靠文字描述服装，未给视觉参照 | 顺手抓拍 1 张该服装的半身参考图随主锚点一起传入 |
| 生成出的图带网格线、黑框或杂字，难以切图抠底 | 未明确背景和排版约束 | 提示词锁定 `pure solid #FFFFFF white background, NO grid lines, NO borders, NO text, generous white margin between each sticker` |

---

## 2. 画风五维拆解清单（写提示词前先填空）

拿到用户参考图时，不要只写“模仿参考图风格”，先逐项提炼这 5 个可观察特征写入提示词：

1. **线宽与笔触性格**：是均匀粗黑马克笔（如 `~8–10px` 粗外轮廓 + 粗眼框）、还是毛糙飞白笔刷、还是细铅笔线？
2. **头身比与裁切框**：大圆饼脸占比多少（如占画面 70%）、有没有尖下巴、裁切到锁骨/胸口还是全身、手是圆润手套手（mitten hands）还是精细五指？
3. **五官与眼睛结构**：眼睛占脸比例、是否无瞳孔/无睫毛/无高光、渐变色方向（上色→下色）、**眉毛是否直接压在刘海上方**、嘴型与腮红符号（如 `ω` / `:p` / `//`）。
4. **上色与纹理简化度**：是否刻意**去掉针织纹理、蕾丝细纹、复杂渐变阴影**，改用极简平涂色块（小尺寸 UI 图标必须做减法才能缩小时清晰）。
5. **标志性角色锚点**：发色与刘海高光形状（如横排椭圆点）、头饰/角/耳饰/发结位置、服装主色块、精确数量限制（如 1 条尾巴）。

---

## 3. 两套可直接复用的提示词骨架

### 骨架 A：首张 1:1 画风校准（仅花 1 次额度）

传入两张图：`[图1] 高清 2×2 风格模板` + `[图2] 角色正/背/头三视图`。

```text
Generate ONE single square (1:1) 2×2 sticker sheet image (4 chibi emotes) on a pure solid #FFFFFF white background, using BOTH reference images:
1. EXACT STYLE & LAYOUT TEMPLATE: <style_ref_2x2>
2. TARGET CHARACTER 3-VIEW (Front, Back, Head Close-Up): <character_3view>

TASK: Direct 1-to-1 character swap in the EXACT art style of the style template.
Keep the exact same brush thickness, squished head-to-body proportions, eye framing, and tight crop—replace ONLY the character with the character from the 3-view reference.

MANDATORY STYLE LOCK:
- Linework: <具体线宽与笔触，如 massive uniform thick black marker outlines>
- Proportions & Crop: <头身比、脸型、裁切位置、手部画法>
- Eyes & Face: <眼型、颜色渐变、眉毛压刘海、无高光/特定高光、嘴型与腮红>
- Shading: <平涂极简色块、去除衣料细碎纹理>
- Character Accuracy: <精确特征清单，写明精确数量如 EXACTLY ONE tail，无多余配饰>

4 PANELS (arranged 2×2, NO grid lines, NO borders, NO text, generous white margin):
- Top-Left: <按真实需求设计的第 1 枚动作/表情>
- Top-Right: <第 2 枚>
- Bottom-Left: <第 3 枚>
- Bottom-Right: <第 4 枚>
```

### 骨架 B：后续锚点链式批量出图（锁死统一画风）

传入两张（或三张）图：`[图1] 上一张已验收通过的 2D 2×2 成品图`（主锁）+ `[图2] 原 2×2 风格模板`（副锁）+ `[可选图3] 特定服装半身参考图`。

```text
Generate ONE single square (1:1) 2×2 sticker sheet image (4 icons) on a pure solid #FFFFFF white background, using these reference images:
1. PRIMARY CHARACTER & STYLE LOCK (match 100% identically): <approved_2x2_anchor>
2. ORIGINAL STYLE ANCHOR: <style_ref_2x2>
[3. OUTFIT REFERENCE (for Panel X only): <outfit_ref>]

CRITICAL CONSISTENCY LOCK:
Every sticker must look drawn in the exact same pack as the Primary Anchor: identical thick black outlines, identical character hair/horns/accessories, identical proportions, identical flat shading, and <硬锁定最易漂移项，如 ABSOLUTELY ZERO white specular highlights inside eyes>.

4 PANELS (2×2 layout, pure #FFFFFF background, NO grid lines, NO borders, NO text, wide white spacing):
- Top-Left: <紧扣该菜单/用途主题的直观动作与道具>
- Top-Right: ...
- Bottom-Left: ...
- Bottom-Right: ...
```

---

## 4. 主题表达检查（防止画出来看不懂用途）

画 UI 图标/功能表情包时，**动作与道具必须一眼传达功能含义**，不能只换个普通表情凑数：
- `灯光调节` → 双手举起发光小灯泡 + 惊喜表情
- `表情手势` → 眨眼比耶 + 表情气泡（而不是单调吐舌）
- `换装/套装` → 展示衣摆或穿上该套装标志性道具（如侦探帽 + 放大镜）
- `配件开关（如龙角/尾巴）` → 手指指向该配件或回头揪住该配件
