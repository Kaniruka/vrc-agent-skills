# lilToon 皮肤质感、头颈接缝、光照与定制眼妆兼容

本页覆盖 `lilToon` 着色心智模型、皮肤与头颈接缝调优、360° 光照与 `Light Limit Changer`、关闭靠近变黑、定制眼图合成及 `oishii_hada` 冲突排坑。

---

## 1. lilToon 渲染管线心智模型

```text
主贴图 (_MainTex × _Color)
  × 环境光/方向光（受 _LightMinLimit / _LightMaxLimit / _LightDirectionOverride 约束）
  → 卡通阴影层 (_UseShadow, _ShadowColor, _Shadow2ndColor, _ShadowBorderMask)
  → 边缘阴影 (_UseRimShade, _RimShadeColor)
  → 物理/光泽反射 (_UseReflection, _Smoothness, _Metallic, _ReflectionColorTex)
  → MatCap 1 & 2 (_UseMatCap / _UseMatCap2nd, 0=Normal, 1=Add, 2=Screen, 3=Multiply)
  → 边缘光 (_UseRim, _RimColor, _RimColorTex)
  → 距离渐隐/变暗 (_DistanceFade, _DistanceFadeColor)
```

色差与头颈接缝往往源于相邻网格在中间层（阴影、RimShade、反射、MatCap、次级法线）开关不一致，而非主贴图色差。

---

## 2. 症状 → 根因 → 精确解法速查表

| 症状 | 真正根因 | 正向解法 |
| :--- | :--- | :--- |
| 头与脖子交界处出现明显色差线/阶梯缝 | 身体开启了脸部未开的额外层（`_Bump2ndMap`、各向异性、反射、MatCap 1、Rim、强 AO） | 按 §3 基于 3D 顶点距离烘焙脖颈渐隐遮罩，使身体专属层在接缝处平滑归零 |
| 固定光源后背面/后脑勺发红发暗 | `_LightDirectionOverride` 设了水平正面方向（如 `(0, 0, 1, 1)`） | 改为 360° 纯顶光 `(0, 60, 0, 1)`（§4） |
| 皮肤不受 `Light Limit Changer` 亮度滑条控制 | 皮肤材质被加入 `LightLimitChangerComponent.Excludes` | 清空 `Excludes`，仅设 `General.LightingControl.LightDirection.Enable = false`（§4） |
| 摄像头拉近时脸/身体发黑 | 材质开启了 `DistanceFade` | 在脸和身体材质同步清空 `_DistanceFade*` 四个属性（§5） |
| 后颈/皮肤暗部出现细密马赛克纹（拉到 2K 仍存在） | 贴图使用 DXT1/DXT5 5:6:5 块压缩，或阴影遮罩偏小且误开 sRGB | 主贴图改 `2048` + `CompressedHQ (BC7)`；阴影/AO 遮罩改 `1024` + `BC7` + `sRGBTexture = false` |
| 皮肤油光感过重 | 身体 `_Smoothness` / `_Metallic` / `_MatCapBlend` / `_RimColor.a` 过高 | 下调身体 `_Smoothness`（`0.58~0.72`）、`_Metallic`（`0.04~0.06`）、`_MatCapBlend`（`0.42`）、`_RimColor.a`（`0.28`），脸部关反射/MatCap1/Rim |
| 装 `oishii_hada` 脸部预设后定制眼睛高光被毁 | `Lumiere Ciel Drops` 已占 `_MatCap2nd`（`92.png`, `1=Add`），直接应用预设会覆写为 `mat_03.png`（`3=Multiply`） | 将 `mat_03.png` 迁入空闲的 **`_MatCap`（第 1 层，`BlendMode = 3` Multiply，关闭 `_MatCapEnableLighting`）** |

---

## 3. 消除头颈接缝：3D 距离渐隐遮罩

1. **提取接缝边界环**：找出脸部网格（`Body`）下缘与身体网格（`Body_base`）颈部上缘重合的顶点集合 $S$。
2. **光栅化距离场到身体 UV**：对身体每顶点算到 $S$ 的最小 3D 距离 $d$，映射 `fade = smoothstep(d_near, d_far, d)`（接缝 `0` → 锁骨 `1`），按重心坐标插值输出 `*_neck_fade.png`（`sRGBTexture = false`, `CompressedHQ`）。
3. **挂载通道**：
   - 纯渐隐遮罩 → `_Bump2ndScaleMask`、`_AnisotropyScaleMask`、`_MetallicGlossMap`、`_RimColorTex`；
   - 既有遮罩 × 渐隐遮罩（`*_seamless.png`）→ `_ShadowBorderMask`、`_ReflectionColorTex`、`_MatCapBlendMask`。
4. **对齐脸/体共享层**：保持 `_Color`、`_LightMinLimit`、`_LightMaxLimit`、`_LightDirectionOverride`、`_Shadow*`、`_RimShade*`、`_MatCap2nd*` 完全一致。
5. **跨素体迁移边界**：颜色、光照、阴影与通用平铺/球面贴图（`skin_NM.png`、`noise_02.png`、`mat_02.png`、`mat_03.png`）可跨素体复用；按特定 UV 烘焙的遮罩（`*_neck_fade.png`、`*_seamless.png`、`*_face_*_mask.png`）仅限原素体，换素体时留空或重新烘焙。

---

## 4. 360° 顶光与 `Light Limit Changer` 协同

- 设 `_LightDirectionOverride = new Vector4(0f, 60f, 0f, 1f)` 实现 360° 对称受光。
- 保持 `LightLimitChangerComponent.Excludes` 为空（让皮肤响应亮度/色温/Unlit 调节），仅关闭 `General.LightingControl.LightDirection.Enable = false` 保护顶光向量。
- *显存提醒*：若材质改了 `_MainTexHSVG != (0, 1, 1, 1)`，LLC 构建时会额外烘焙重复贴图，详见 [`../../vrc-texture-opt/references/texture-vram-reference.md`](../../vrc-texture-opt/references/texture-vram-reference.md)。

---

## 5. 彻底关闭靠近变黑（`DistanceFade`）

脸部与身体两个材质球同步写入 4 项：

```csharp
m.SetVector("_DistanceFade", new UnityEngine.Vector4(0.1f, 0.01f, 0f, 0f));
m.SetColor("_DistanceFadeColor", new UnityEngine.Color(0f, 0f, 0f, 0f));
m.SetColor("_DistanceFadeRimColor", new UnityEngine.Color(0f, 0f, 0f, 0f));
m.SetFloat("_DistanceFadeMode", 0f);
```

---

## 6. lilToon 皮肤参考基线（柔和白皙微红润、低油光）

| 属性名 | 身体材质参考值 | 脸部材质参考值 | 说明 |
| :--- | :--- | :--- | :--- |
| `_Color` | `(1.0, 0.992, 0.995, 1.0)` | 同左 | 轻粉白校正 |
| `_LightDirectionOverride` | `(0, 60, 0, 1)` | 同左 | 360° 顶光 |
| `_ShadowColor` / `_Shadow2ndColor` | `(0.975, 0.848, 0.878)` / `(0.948, 0.815, 0.850)` | 同左 | 柔和桃粉红润阴影 |
| `_ShadowBorder` / `_ShadowBlur` / `_ShadowStrength` | `0.30` / `0.45` / `0.57` | 同左 | 柔化明暗交界线 |
| `_RimShadeColor` / `Border` / `Blur` | `(0.945, 0.845, 0.870, 0.44)` / `0.5` / `1.0` | 同左 | 柔和轮廓血色 |
| `_UseReflection` / `_Smoothness` / `_Metallic` | `1` / `0.72` / `0.06` | `0` | 身体微光泽，脸部哑光 |
| `_UseMatCap` / `Blend` / `BlendMode` | `1` / `0.38~0.42` / `2`（Screen，`mat_02.png`） | `0` | 立体柔光 |
| `_UseMatCap2nd` / `Blend` / `BlendMode` | `1` / `0.45~0.60` / `3`（Multiply，`mat_03.png`） | 同左（若与眼包冲突迁第 1 层） | 粉嫩通透叠色（Multiply 关 `EnableLighting`） |
| `_UseRim` / `_RimColor` | `1` / `(1.40, 1.22, 1.25, 0.28)` | `0` | 轻柔边缘光 |

> **更白皙哑光变体锚点（`oishii_hada` 实测）**：`_ShadowColor (0.978, 0.895, 0.922)`、`_Shadow2ndColor (0.955, 0.865, 0.898)`、`_ShadowStrength 0.52`、`_BacklightColor (3.2, 2.7, 2.8)`、身体 `_AnisotropySpecularStrength 0.30`、`_Smoothness 0.58`、`_Metallic 0.04`（解包后修复乱码文件名 `body soft (ツヤ感弱め).asset` 并保原 GUID）。

---

## 7. 定制眼图合并、渲染队列锁与外置妆容隔离

1. **线性空间合并与原 `.meta` 校验**：独立眼贴图合入脸部 `_MainTex` 时在 **Linear 色彩空间**合成，导出无 Alpha `2048 BC7` 供 `face` 与 `face_alpha` 共用，同步更新 `_MainTex`/`_BaseMap`/`_BaseColorMap` 并置空 `_Main2ndTex`。修改作者原包遮罩前先查原 `.meta` 的 `sRGBTexture`（如 `Berrixy` 的 `Alpha`/`Emission`/`Emission3` 保持 `true`）。
2. **浮动 3D 瞳孔与高光锁定**：眼贴图自带瞳孔/高光时锁定 `pupil_x = 100`（`Lumiere Ciel Drops` 另锁 `highlight_ALL_x = 100`；Manuka 合成星空眼亦锁 `eye_pupil_x = 100`、`eye_highlight_all_x = 100` 防止出现双重瞳心）。
3. **Render Queue Lock**：保存后直接检查磁盘 `.mat` YAML 的 `m_CustomRenderQueue`（`SaveAssets()` 可能重置为 `-1` 退回 `2460` 撞到半透明刘海；如 Shinano 透明脸需显式保持 **`2450`**）。
4. **外置妆容隔离与增量回滚**：外置妆容包（如 `Cool Makeup`）建独立材质并断言另一体型角色 0 引用；换特典瞳孔（`omake/`）同步更新 `_MainTex` 与 `_EmissionMap`。撤销失败眼包只还原材质引用、相关 BlendShape 并删隔离目录，避免用旧场景整景覆盖中途进度。
