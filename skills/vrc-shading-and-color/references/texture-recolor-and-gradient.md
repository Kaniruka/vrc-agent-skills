# 贴图级换色：UV 坐标反推定位、多网格遮罩、单调渐变与 MatCap 生成

本页覆盖 Tier 3 贴图级改造：当需要①**先核查源图真分辨率并用骨骼坐标反推 UV/连通域分离目标元素**、②**多网格共用同一张贴图精准换色不串邻件**、③**沿物理单调轴做渐变、发尾挑染与四阶冷调重映射**、④**纯黑底丝绸金属 MatCap 与稀疏 `eye_mask` 瞳孔层**时阅读。
ST 裁剪变换公式、BC7/DXT1/BC5 格式与 `streamingMipmaps` 铁律见 [`../../vrc-texture-opt/references/uv-repack-and-merge.md`](../../vrc-texture-opt/references/uv-repack-and-merge.md)。

---

## 1. 动算法前的源图体检、SMR 坐标反推定位与连通域分离

### 1.1 先查 `maxTextureSize` 与磁盘真图，再动算法
- 遇到“贴图发糊/有色带”先对照 `TextureImporter.maxTextureSize` 与磁盘原始 PNG 真实尺寸（用 `System.IO.File.ReadAllBytes` + `UnityEngine.ImageConversion.LoadImage` 直读原图，避免透过 Unity `Graphics.Blit`/`ReadPixels` 读到已被压缩劣化的数据）——很多 4K 原图仅被 `maxTextureSize = 2048` 砍半，或被 `DXT5`（5:6:5）压出渐变色带，直接恢复尺寸并切换 `CompressedHQ (BC7)` 即可无损恢复清晰度。
- 写盘新贴图后立刻同步配置 `TextureImporter`（`sRGBTexture`、`mipmapEnabled`、`streamingMipmaps`、`maxTextureSize`、`CompressedHQ`/`DXT1`）并 `SaveAndReimport()`，防止新文件落回默认 `2048 DXT5`。

### 1.2 SMR 骨骼权重反推顶点世界坐标定位 UV（勿肉眼盲猜）
在拥挤的脸部或配件图集上找眉毛、耳根接缝或小饰品时，遍历目标 `SkinnedMeshRenderer` 网格顶点，按骨骼权重还原世界坐标并按目标空间区间筛选，直接输出该区间的 UV 包围盒并换算为像素坐标（`x = u * W`，`y = (1 - v) * H`）：

```csharp
UnityEngine.Vector3 acc = UnityEngine.Vector3.zero;
var b = bw[i];
UnityEngine.Vector3 vp = verts[i];
float[] ww = { b.weight0, b.weight1, b.weight2, b.weight3 };
int[] bi = { b.boneIndex0, b.boneIndex1, b.boneIndex2, b.boneIndex3 };
for (int k = 0; k < 4; k++)
{
    if (ww[k] <= 0f) continue;
    UnityEngine.Matrix4x4 mm = bt[bi[k]].localToWorldMatrix * bp[bi[k]];
    acc += mm.MultiplyPoint3x4(vp) * ww[k];
}
```

### 1.3 8 邻域连通域排除最大块分离脸部元素
同一图集上皮肤与眉眼、腮红、小饰品紧邻时，单纯颜色阈值易误伤皮肤或漏掉浅粉/淡色元素。改用连通域分离：
1. 用宽松前景条件建遮罩（如 `sat > 0.055 || L < 0.30`，避免设过严亮度上限如 `L < 0.75` 漏掉浅色条带）。
2. 在原始分辨率上用手工栈（`int[] lab` + `int[] stack`）跑 8 邻域洪水填充标记连通块。
3. **排除像素面积最大的连通域（即主皮肤区域）**，剩余小块即为待编辑目标元素；若邻近存在需保留的同色小件，额外加像素包围盒保护。

---

## 2. 多网格共用贴图的 UV 遮罩精准换色（零串色）

适用典型场景：**多个物体共用一张大贴图与材质球**（例如 `Shoes` 与 `Leg_Warmer` 白堆堆袜共用 `Shoes.png`），只改其中一件颜色绝不污染邻件。

| 症状 | 根因 | 正向解法 |
| :--- | :--- | :--- |
| 改完鞋色，白堆堆袜/袜口跟着发黄发棕 | 用全局调色或矩形框选误伤相邻 UV 岛 | 从目标 `sharedMesh` 精确光栅化三角形遮罩，并对同源其他 SMR 建显式排除遮罩 |
| 纯黑皮鞋乘棕色变泥巴 | 原图亮度极低（`lum ≈ 8..53 / 255`） | 用亮度分位数 `p03/p96` 归一化映射到三段式皮革色带，保留缝线折痕高光 |
| 鞋底和鞋面同棕像塑料 | 未区分鞋面皮革与厚底橡胶 UV 岛 | 按 UV 岛坐标分标 `mask = 1`（皮革）与 `mask = 2`（鞋底走深咖黑橡胶） |
| 3D 接缝边缘漏黑边或白边 | UV 岛光栅化未外扩覆盖原有 bleed | 在不侵入排除遮罩和纯白背景（`R,G,B > 235`）下把 `mask` 外扩 **6~8 px** |

**算法要点**：
1. 列出所有引用该 `.mat` 的 SMR，打印各自 submesh 连通 UV 岛包围盒（记住 Unity `imgY = 1 - v`）确认无重叠。
2. 从磁盘读原始 PNG（勿读已压缩 Unity `Texture2D`），按重心坐标（`a, b, c >= -0.02f`）光栅化目标标签；把同贴图无关网格（外扩 4 px）标 `excludeMask = true`。
3. 对目标 `mask` 做 6~8 轮 4 邻域膨胀（跳过 `excludeMask` 与 `R,G,B > 235`），写图时 `mask == 0` 像素逐字节原样拷贝原图。
4. **暗黑贴图改棕色皮革色调映射公式**：
   ```csharp
   float t = Mathf.Clamp01((lum - lumMin) / lumSpan);        // lumMin = p03 - 2, lumSpan = (p96 + 12) - lumMin
   float tCurve = (float)Math.Pow(t, 0.78);                  // 微提中调，缝线暗沟保深色
   Color col = (tCurve < 0.55f)
       ? Color.Lerp(colDark, colMid, tCurve / 0.55f)
       : Color.Lerp(colMid, colHigh, (tCurve - 0.55f) / 0.45f);
   ```
   **5 套实测棕色皮革 sRGB 色带（`colDark / colMid / colHigh`）**：

   | 配色版本 | `colDark` | `colMid` | `colHigh` | 搭配气质 |
   | :--- | :--- | :--- | :--- | :--- |
   | **1. 经典焦糖棕 Caramel** | `(0.22, 0.10, 0.05)` | `(0.56, 0.30, 0.15)` | `(0.84, 0.57, 0.35)` | 日系 JK 元气，呼应米色开衫 |
   | **2. 复古栗子红棕 Chestnut** | `(0.18, 0.06, 0.05)` | `(0.45, 0.19, 0.13)` | `(0.72, 0.42, 0.31)` | 英伦红棕，百搭黑裙与红瞳 |
   | **3. 醇厚巧克力深棕 Chocolate** | `(0.10, 0.055, 0.04)` | `(0.28, 0.16, 0.11)` | `(0.52, 0.34, 0.25)` | 沉稳高级，全身重心协调 |
   | **4. 温柔奶茶咖棕 Mocha** | `(0.24, 0.17, 0.13)` | `(0.52, 0.39, 0.31)` | `(0.76, 0.64, 0.55)` | 低饱和森女柔雾 |
   | **5. 极深意式黑咖 DarkEspresso** | `(0.055, 0.032, 0.025)` | `(0.165, 0.095, 0.068)` | `(0.35, 0.22, 0.165)` | 远看近黑、近看暖咖光泽 |

   厚底/鞋底（`mask == 2`）配更深橡胶色（`0.06~0.11` → `0.20~0.28`）。

---

## 3. 物理单调渐变轴、发尾挑染、四阶色带与 MatCap 生成

### 3.1 物理单调渐变轴与防噪点/防折痕调色规范
1. **渐变轴必须物理单调**：对斜向生长或弯曲的部件（如倾斜兽耳、弯角、飘带），切勿直接用世界 `Y` 轴做渐变——部件倾斜处 `Y` 会折返导致亮度反弹折痕。改用沿部件严格单调的物理标量（如顶点到头部中轴的**水平径向距离**或骨链归一化进度），按三角形重心坐标光栅化到 UV 空间标量图（如 `512×512`）复用。
2. **分位数归一化与暗底反相**：按 `p02/p98` 分位数归一化替代 `min/max` 避免极值压扁曲线；若暗底源图需重映射为浅色主调，对归一化参数取反 `t' = 1 - t`。
3. **暗部地板保护防噪点**：禁用朴素亮度比值 `k = targetL / L`（暗部 `L ≈ 0.02` 会被放大数十倍产生噪点与黑块）；改为带地板与软化的缩放：`k = clamp(targetL / max(L, 0.18), 0.55, 1.75)`，再以 `lerp(1, k, 0.8)` 平滑应用。
4. **接缝局部缓动优先于全局改图**：仅需微调接缝明暗过渡时，只在 `t < threshold` 区间施加二次缓动权重 `w = (1 - t / threshold)^2`，保持主体区域像素不变。

### 3.2 发尾渐变、挑染、四阶色带与耳尾处理（Python PIL/NumPy 实坑）

批量出 4–6 款发色变体贴图时，复杂多行 Python 逻辑落盘为 `.py` 脚本执行（避开 PowerShell 内联引号转义）：

1. **`smoothstep` 边缘方向校验**：写渐变/发卡保护遮罩时先断言 `edge0 < edge1` 并可视化单张 mask 检查——反向阈值会把主体头发误判成发卡而漏染色。
2. **无平铺底色耳尾图的等值线伪影**：部分 `eartail` 贴图在背景空白区渐变或无均匀底色，直接按亮度重映射会产生一圈等值线色带；先依据有效 UV/Alpha 遮罩限制调色范围并平滑过渡。
3. **四阶冷调色带与银色去蓝校准（Oklab/OKLCH 原理）**：传统 sRGB/HSL 的 `L` 不反映人眼感知亮度（黄与蓝同 `L=50%` 观感迥异）且插值易漂移为紫灰（Björn Ottosson, *Oklab*, 2020）。银色/钛灰/水银等金属发色避免朴素 HSL 降饱和，改为在感知亮度（或 Oklab/OKLCH）下按发丝明度分位重映射到 4 阶色带（深钛影 → 主银 → 亮铂 → 冰白尾光），逐通道核查 B−R 差值确保纯银无蓝偏。
4. **稀疏 `eye_mask` 半画幅瞳孔层（保妆容 + 省一半显存）**：
   - 仅依据 `eye_mask` 覆写瞳孔区导出透明底半画幅叠层（如 `2048×1024 Clamp` + 4 px 护边，精确对齐原眼部 UV 条带 ST），挂至 `_Main2ndTex` + `_EmissionMap`；
   - 完整保留 `body.png` 与 `Mao Cool Makeup.png` 各自的眼线、睫毛、腮红与唇妆，同时把异瞳/小瞳孔中间分割线做抗锯齿平滑。
5. **纯黑底丝绸/镜面金属 MatCap 生成**（`256×256`、`Clamp`、`streamingMipmaps = true`）：
   - 用于 lilToon `Screen` / `Add` 混合的金属 MatCap **背景必须为纯 `#000000`**，只在球面中上部绘制单道软缎或双道锐利水银高光丝带并做球体边缘抗锯齿；若底色带灰或蓝，会在 `Screen` 模式下把暗部头发全部抬亮发灰。
   - **纯银与微暖白金区分**：冷铬/水银（`matcap_liquid_silver`/`chrome`）用纯中性冷白丝带；香槟白金（`matcap_champagne_plat`）在高光中心叠加克制暖香槟微偏（衬肤色与腮红）。

---

## 4. 色彩空间比值陷阱、共享光照排查与显存收尾要点

- **Linear 空间 `_Color` 校准用 sRGB 比值**：Unity Linear 工程中，lilToon 的 `_Color` 在 Inspector 中按 gamma/sRGB 输入、着色器内部再转线性乘主贴图；反推乘色系数时应使用 **sRGB 比值**而非线性比值（实测线性比值会导致成色整体偏亮 7–9 阶）。
- **色差先查材质层再动贴图**：`Hidden/lilToon*` 变体共享同一套属性集，换变体时属性可直接保留；排查跨件色差依次核对 `_TransparentMode`/混合模式 → `_UseShadow`/`_ShadowColor` → 跨材质共享光照参数（`_RimColor`、`_RimShadeColor`、`_ReflectionColor`、`_BacklightColor`）→ `_Smoothness`/`_MatCapColor`，最后才改贴图。修改共享光照参数一次只动一项（多参数连动易破坏接缝），优先以贴图调整保接缝稳定。
- **0% Alpha 的 2K 新发色/耳尾贴图**：落盘前磁盘实测若全图 `Alpha == 255`，设 `alphaSource = None`、`DXT1`（关 Crunch）而非 `BC7`——实测 6 张 S3/SV5 贴图直省 **16 MB** 且肉眼零退化（`pct>8 ≤ 0.14%`）。
- **发色预览阶段与落盘阶段分开**：候选阶段全部 PNG 写入 `<Project>\_预览输出\<任务>\textures\`，拍板后再拷入正式目录并统一配置 `TextureImporter`。
