# lilToon 皮肤质感、脖颈接缝、光照与马赛克排查

用于调整皮肤材质（含 `oishii_hada` 等质感预设）、消除头颈接缝、配置 360° 光照与 `Light Limit Changer` 协同、关闭靠近变黑、以及排查后颈/皮肤马赛克。

---

## 1. 症状 → 根因 → 精确解法速查表

| 用户反馈症状 | 真正根因 | 标准解法 |
| :--- | :--- | :--- |
| 头与脖子交界处有明显色差线/阶梯缝 | 身体材质开了脸部没开的额外层（`_Bump2ndMap`、各向异性、反射、MatCap 1、Rim 边缘光、强 AO），即便 `_Color` 相同也会在接缝处突变 | 按 §2 基于**3D 真实顶点距离**烘焙脖颈渐隐遮罩，让身体专属效果在接缝处平滑归零 |
| 固定光源后，从后脑勺/背面看发红发暗很怪 | `_LightDirectionOverride` 设了水平正面方向（如 `(0, 0, 1, 1)`），背面永远处于背光阴影面 | 改为纯顶光 `(0, 60, 0, 1)`（§3），前后左右 360° 受光完全对称 |
| 皮肤不受 `Light Limit Changer` 亮度滑条控制 | 之前为了保护自定义光照，把皮肤材质加进了 `LightLimitChangerComponent.Excludes` 排除列表 | 清空 `Excludes`，改为**仅关闭 `General.LightingControl.LightDirection.Enable = false`**（§3） |
| 摄像头拉近时角色脸/身体发黑 | 皮肤预设开启了 `DistanceFade`（距离淡化/近距压暗） | 在脸和身体两个材质上同时清空 `_DistanceFade*` 四个属性（§4） |
| 后颈/皮肤暗部有细密马赛克纹；从 1024 改 2048 后马赛克只是变细没消失 | 贴图压缩格式是 **DXT1/DXT5（RGB 5:6:5 块压缩）**，或阴影遮罩图分辨率太低且误开了 sRGB | 主贴图改 `2048` + **`CompressedHQ`（BC7）**；阴影/AO 遮罩改 `1024` + `BC7` + **`sRGBTexture = false`**（§5） |
| 皮肤太闪/油光感过重 | 身体 `_UseReflection` / `_Smoothness` / `_MatCapBlend` / `_RimColor` 过高 | 下调 `_Smoothness`（约 `0.58~0.72`）、`_Metallic`（约 `0.04~0.06`）、`_MatCapBlend`（约 `0.42`）、`_RimColor.a`（约 `0.28`），脸部关闭 `_UseReflection`、`_UseMatCap`、`_UseRim` |
| 装 `oishii_hada` 脸部预设后定制眼睛高光/材质毁了 | `Lumiere Ciel Drops` 已占用 `_MatCap2nd`（`92.png`, `1`=Add），`oishii_hada` 预设会覆写为 `mat_03.png`（`3`=Multiply） | 切勿直接点 `Skin-oishii hada face.asset`；将 `mat_03.png` 迁入空闲的 **`_MatCap`（第 1 层）**并设为 `BlendMode = 3`（Multiply，关闭 `EnableLighting`）（详见 `addon-install-and-li.md` §4.1） |

---

## 2. 消除头颈接缝：3D 距离渐隐遮罩原理与做法

**为什么不能直接把身体所有质感关掉？** 关掉后身体会失去锁骨/胸腹的透亮质感；正确做法是**只在脖颈交界带（约 3~6 cm 范围）平滑过渡到与脸部完全一致的着色层**：

1. **提取接缝边界环**：找出脸部网格（`Body`）下边界顶点与身体网格（`Body_base`）颈部上边界顶点重合的位置集合 $S$。
2. **算 3D 欧氏距离并光栅化到身体 UV**：对身体每个顶点计算到边界集 $S$ 的最小 3D 距离 $d$，映射到 `fade = smoothstep(d_near, d_far, d)`（接缝处为 `0`，向下过渡到锁骨处为 `1`），按身体 UV 三角形重心坐标插值光栅化为灰度遮罩图 `*_neck_fade.png`（导入设 `sRGBTexture = false`、`CompressedHQ`）。
3. **挂载到所有「身体独有、脸部没有」的通道**：
   - 纯渐隐遮罩（`*_neck_fade.png`）→ `_Bump2ndScaleMask`、`_AnisotropyScaleMask`、`_MetallicGlossMap`、`_RimColorTex`
   - 已有遮罩 × 渐隐遮罩（生成 `*_seamless.png`）→ `_ShadowBorderMask`（AO）、`_ReflectionColorTex`、`_MatCapBlendMask`
4. **确保脸部与身体共享层参数完全一致**：`_Color`、`_LightMinLimit`、`_LightMaxLimit`、`_LightDirectionOverride`、`_ShadowColor`、`_Shadow2ndColor`、`_ShadowBorder`、`_ShadowBlur`、`_ShadowStrength`、`_RimShadeColor`、`_MatCap2ndTex/Blend/Mode`。

### 跨素体迁移红线（极其重要！）
- **✅ 全角色通用（可直接做成 Preset 迁移）**：`_Color`、`_LightDirectionOverride`、阴影色与模糊度、RimShade、以及通用平铺/球面贴图（如 `skin_NM.png`、`noise_02.png`、`mat_02.png`、`mat_03.png`）。
- **❌ 绝不能跨素体硬套（仅限原素体 UV）**：任何按特定模型 UV 烘焙的遮罩（`*_neck_fade.png`、`*_AO_seamless.png`、`*_refl_seamless.png`、`*_matcap_seamless.png`、`*_face_*_mask.png`）。换素体时这些槽位留空、保留目标素体原遮罩，或按目标素体网格重新烘焙。

---

## 3. 360° 顶光与 `Light Limit Changer` 协同

- **360° 对称顶光**：`_LightDirectionOverride = new Vector4(0f, 60f, 0f, 1f)`（`w = 1` 启用覆盖，`y = 60` 从正上方垂直打光，前/侧/后脑勺无死角暗面）。
- **`Light Limit Changer` 精确放权**：
  - `LightLimitChangerComponent.Excludes` 保持清空（皮肤完全接受最小/最大亮度、去色、Unlit、色温等游戏内调节）。
  - 仅将 `General.LightingControl.LightDirection.Enable` 设为 `false`，防止 LLC 编译生成的动画覆盖你的 `(0, 60, 0, 1)` 顶光向量。

---

## 4. 彻底关闭靠近变黑（`DistanceFade`）

在**脸部与身体两个材质球**上同时设置以下 4 项（缺一不可，仅改其中一项可能仍有残留边缘变暗）：

```csharp
m.SetVector("_DistanceFade", new UnityEngine.Vector4(0.1f, 0.01f, 0f, 0f));
m.SetColor("_DistanceFadeColor", new UnityEngine.Color(0f, 0f, 0f, 0f));
m.SetColor("_DistanceFadeRimColor", new UnityEngine.Color(0f, 0f, 0f, 0f));
m.SetFloat("_DistanceFadeMode", 0f);
```

---

## 5. lilToon 皮肤常用参考基线（柔和白皙微红润、低油光）

| 属性名 | 身体材质参考值 | 脸部材质参考值 | 说明 |
| :--- | :--- | :--- | :--- |
| `_Color` | `(1.0, 0.992, 0.995, 1.0)` | 同左 | 极轻粉白校正 |
| `_LightDirectionOverride` | `(0, 60, 0, 1)` | 同左 | 360° 顶光 |
| `_ShadowColor` / `_Shadow2ndColor` | `(0.975, 0.848, 0.878)` / `(0.948, 0.815, 0.850)` | 同左 | 柔和桃粉红润阴影 |
| `_ShadowBorder` / `_ShadowBlur` / `_ShadowStrength` | `0.30` / `0.45` / `0.57` | 同左 | 柔化明暗交界线 |
| `_RimShadeColor` / `Border` / `Blur` | `(0.945, 0.845, 0.870, 0.44)` / `0.5` / `1.0` | 同左 | 柔和轮廓血色 |
| `_UseReflection` / `_Smoothness` / `_Metallic` | `1` / `0.72` / `0.06` | `0`（关闭） | 身体微光泽，脸部哑光 |
| `_UseMatCap` / `Blend` / `BlendMode` | `1` / `0.38~0.42` / `2`（Screen，`mat_02.png`） | `0`（关闭） | 身体立体柔光（`0=Normal, 1=Add, 2=Screen, 3=Multiply`） |
| `_UseMatCap2nd` / `Blend` / `BlendMode` | `1` / `0.45~0.60` / `3`（Multiply，`mat_03.png`） | 同左（若冲突改迁第 1 层） | 粉嫩通透叠色（Multiply 模式建议关 `EnableLighting`） |
| `_UseRim` / `_RimColor` | `1` / `(1.40, 1.22, 1.25, 0.28)` | `0`（关闭） | 轻柔边缘光 |

> **更白皙哑光变体锚点（Shinano `oishii_hada` 实测）**：`_ShadowColor (0.978, 0.895, 0.922)`、`_Shadow2ndColor (0.955, 0.865, 0.898)`、`_ShadowStrength 0.52`、`_ShadowBorder 0.30`、`_BacklightColor (3.2, 2.7, 2.8)`、身体 `_AnisotropySpecularStrength 0.30`、`_Smoothness 0.58`、`_Metallic 0.04`（解包后注意修复乱码文件名 `body soft (ツヤ感弱め).asset` 并保原 GUID）。
