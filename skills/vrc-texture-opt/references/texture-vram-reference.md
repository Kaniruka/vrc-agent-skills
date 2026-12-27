# 贴图显存原理、格式底层依据与 NDMF 真账测算

底层格式与压缩原理提炼自 Poiyomi Shaders Blog（Razgriz, 2022-10-17 / 2023-01-30，<https://www.poiyomi.com/blog/2022-10-17-texture-optimization>），并结合 VRChat NDMF / AAO / lilToon 实战校准。

---

## 1. 显存计算公式（解析式真账）

GPU 贴图显存与画面内容复杂度无关，只由尺寸、bpp、mipmap 与面数决定：

$$\text{VRAM (bytes)} = W \times H \times \frac{\text{bpp}}{8} \times \begin{cases} \frac{4}{3} & \text{开启 mipmap} \\ 1 & \text{关闭 mipmap} \end{cases} \times \text{CubeFaces (6 或 1)}$$

常见格式每像素位数（bpp）与典型 2048×2048（含 mipmap）显存对照：

| 格式 | bpp | 2048×2048（含 mip） | 4096×4096（含 mip） | 典型用途 |
| :--- | :---: | :---: | :---: | :--- |
| **DXT1 / BC1 / BC4** | 4 | **2.67 MB** | **10.67 MB** | 无 Alpha 颜色图、lilToon `.rgb` 灰度遮罩（DXT1）；仅采 `.r` 单通道图（BC4） |
| **DXT5 / BC3 / BC5 / BC7** | 8 | **5.33 MB** | **21.33 MB** | 含 Alpha 颜色与渐变遮罩（BC7）；法线（BC5 优于 DXT5nm） |
| **RGBA32（未压缩）** | 32 | 21.33 MB | 85.33 MB | 仅限 ≤128 极小精确查找表/色带 |
| **RGBAHalf（HDR 误导入）** | 64 | 42.67 MB | 170.67 MB | **显存炸弹**：1024×1024 即占 10.67 MB，见之必查 |

- **降分辨率是面积平方级收益**：边长减半 = 显存降至 1/4；非正方形 2 的幂次（如 `4096×2048`、`1024×512`）精确减半。
- **Engine 读数陷阱**：Unity Editor 中 `Profiler.GetRuntimeMemorySizeLong(tex)` 通常报 CPU + GPU 双份内存（约 VRChat 实际 VRAM 的 **2×**），绝不能直接把 Editor Profiler 读数与解析式混比。

---

## 2. 三条底层硬结论

1. **Crunch 不省显存**：Crunch 仅减小磁盘与下载包体，运行时 GPU 仍解压回完整 DXT1/DXT5，显存零下降且二次劣化毛衣/法线细节。优化显存只动分辨率、格式与 UV/合图。
2. **保留 mipmap**：关 mipmap 仅省 1/4 显存，却会导致远距闪烁锯齿与 GPU 纹理缓存命中率暴跌；除极少数全分辨率查找表外一律保留 `mipmapEnabled = true` 与 `streamingMipmaps = true`。
3. **DXT5 无效 Alpha 清理**：若磁盘源 PNG 全图 `Alpha == 255` 且对应不透明 Shader，保留 `alphaSource = FromInput` 会迫使 Unity 用 8 bpp DXT5；改为 `alphaSource = None` 后变为 4 bpp DXT1，**RGB 精度 100% 等同 DXT5、显存直接砍半**。
4. **外置妆容贴图默认导入规格**：如 `Mao Cool Makeup` / `Body Makeup` 统一 `2048` / `CompressedHQ (BC7)` / `sRGB = true` / `mipmapEnabled = true` / **`streamingMipmaps = true`** / `alphaIsTransparency = true`（UI 图标则关 mip 与 streaming）。

---

## 3. NDMF + AAO + LLC 真实上传显存测算

现代 VRChat 角色普遍挂载 `Avatar Optimizer (AAO TraceAndOptimize)`、`Modular Avatar` 与 `Light Limit Changer (LLC)`：

- **AAO 会自动剥离未启用的僵尸贴图**：若仅扫场景原材质，常把 AAO 本来就会删掉的大贴图算进“优化前基线”，导致虚报收益。
- **AAO / 优化器可能升格格式**：部分构建管线代码会将 `DXT1` / `DXT1Crunched` 升为 `DXT5` / `DXT5Crunched`，核查前后对比时以编译后真实格式为准。
- **LLC 在 `BuildPhase.Optimizing` 克隆主贴图与 HSVG 烘焙翻倍**：构建后进入上传包的可能是 `*_llc_*.asset` 副本；特别注意当材质设置了 `_MainTexHSVG != (0, 1, 1, 1)` 时，LLC 会为受影响贴图额外烘焙独立副本（实测单件服装可多占 **+8.00 MB**）。此外纯内存解析式合计（含未启用交换包或 LLC 缓存）可能与 `AvatarPerformance` 的 `textureMegabytes` 存在差异，报告中须分列静态 VRCSDK 与 `MaterialSwap` 交换包账本。

**标准纯内存测算流程（零磁盘、零场景副作用）**：
1. `var clone = UnityEngine.Object.Instantiate(avatar);`
2. 反射调用 `nadena.dev.ndmf.AvatarProcessor.ProcessAvatar(clone)`；
3. 反射调用 `VRC.SDKBase.Validation.Performance.AvatarPerformance.CalculatePerformanceStats(clone.name, clone, stats, false)` 读取 `textureMegabytes`、`materialCount`、`polyCount`；
4. 遍历 `clone` 上残留 Renderer 的活跃 Shader Texture 属性，按解析式核对唯一贴图 Top-20；
5. 在 `finally` 中 `UnityEngine.Object.DestroyImmediate(clone)` 彻底销毁临时克隆体。
