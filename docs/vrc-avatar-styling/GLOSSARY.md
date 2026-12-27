# VRC Avatar Styling

Domain language for turning a user's subjective VRChat character concept into a visually agreed, real-world reproducible Unity VRChat avatar build backed by verified BOOTH assets.

## Core Concepts

**Vibe Brief**:
The user's subjective description of a desired VRChat persona — mood, aesthetic, palette, hairstyle, eye motifs, and clothing direction — that initiates styling.
_Avoid_: 采购需求, 原始 prompt, 需求单

**Avatar Base**:
A 3D VRChat female anime humanoid or kemonomimi base model onto which clothing, hair, accessories, and textures are assembled.
_Avoid_: 底模, 人物模型, 角色

**Avatar Anchor**:
Verified, clean 3D reference imagery (full-body and close-up face) of a specific **Avatar Base** that locks its face sculpt, proportions, and Unity `lilToon` rendering style during **Anchored Dressing**.
_Avoid_: 白名单图, 封面原图, 参考图

**Visual Consensus**:
The agreed checkpoint where the user confirms that the **Anchored Dressing** preview matches their **Vibe Brief**, unlocking finalization into a **Reproducible Blueprint**.
_Avoid_: Gate 通过, 终选确认

## Visual Alignment & Assembly

**Anchored Dressing**:
Reference-anchored image editing applied to an **Avatar Anchor** to preview styling changes on that exact **Avatar Base**; strictly excludes text-to-image generation from scratch.
_Avoid_: AI 直出, 纯文生图, 概念立绘

**Concept Dressing**:
A form of **Anchored Dressing** that edits a 3D **Avatar Anchor** to visualize an abstract **Vibe Brief** before locking specific BOOTH items, producing a 3D visual cue for reverse-searching real assets.
_Avoid_: 2D 概念图, 自由生图

**Grounded Try-On**:
A form of **Anchored Dressing** where every visible outfit, hairstyle, or eye texture is anchored to a verified real BOOTH asset, proving that the agreed look can be reproduced in Unity.
_Avoid_: 买家秀模拟, 买前预览

**Reproducible Blueprint**:
The final pre-Unity deliverable produced after **Visual Consensus** — containing the agreed preview, verified BOOTH asset list with exact purchase variations, color-matching recipes, and MochiFitter/Unity assembly guidance.
_Avoid_: 避坑报告, 购物清单, Unity 工程

**Contact Sheet**:
A script-generated grid image of candidate BOOTH thumbnails annotated with item numbers, prices, wishlist counts, and compatibility badges, used for low-cost visual vetting and optional slot-level browsing.
_Avoid_: 缩略图拼盘, 商品卡片图

**Assembly Manifest**:
The machine-readable JSON companion to a **Reproducible Blueprint** capturing exact BOOTH IDs, purchase variation names, MochiFitter source-to-target mappings, target hex colors, and mesh toggle notes for downstream Unity assembly.
_Avoid_: 配置文件, 蓝图 JSON
