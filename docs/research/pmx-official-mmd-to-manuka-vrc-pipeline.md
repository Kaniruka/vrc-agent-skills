# 官方开源 MMD/PMX 角色模型 → VRChat（Manuka 素体移植 vs 整模直改）全链路工程调研

> **调研日期**：2026-12-25  
> **目标对象**：《蓝色星原：旅谣》枫糖 MMD 模型（本地实测包 `蓝色星原：旅谣_枫糖_by_蓝色星原旅谣_5c066f04845e77540293b659bdb2fb3d.zip`）→ 目标素体 **Manuka（マヌカ `MANUKA_ver1.02`，[BOOTH 5058077](https://booth.pm/ja/items/5058077)）**  
> **本地实测环境**：Windows 11 + Steam **Blender 5.3.1**（`D:\Programs\Steam\steamapps\common\Blender\blender.exe`, hash `6dba84d904e6`, built `2026-12-08`）+ `mcp-for-blender` + Python `3.14.7`（Pillow `13.0.0` / NumPy `2.5.4`）+ Unity MCP（`unityMCP`）  
> **一手证据基线**：全部资产数据均由 Python 直接解析 `枫糖.pmx`（PMX 2.0 二进制流，`RemainingBytes = 0`）与 `MANUKA.blend`（Blender 5.3.1 后台实测）及 2K 贴图逐像素统计所得；全部工具兼容结论均直接核验 GitHub API / `blender_manifest.toml` / Release Notes 与官方文档（核查基准日 `2026-12-25`）。

---

## 执行摘要（Executive Summary）

1. **资产结构极度友好（重大利好）**：二进制解剖证实，`枫糖.pmx`（`40,964` 顶点、`59,003` 三角面、`37` 材质、`569` 骨骼、`361` 刚体、`571` 关节、`71` 顶点形态键）的服装与躯体**完全干净分离**。核心服饰件（抹胸 `Prop_Upper` 2,408 tris、胸飘带 `Cloth_Bow` 486 tris、胸毛球 `Prop_Ball` 180 tris、热裤 `Cloth` 858 tris、胯裙 `Prop_Dress` 498 tris、毛领/毛边 `Cloth_Fur` 4,474 tris、振袖 `Prop_Sleeve` 2,346 tris、狐耳 `Cloth_Ear+Cloth_EarFur` 1,416 tris、狐尾 `Tail` 1,519 tris）均可通过「**Material 名称 + 焊接拓扑连通岛 + 主导骨骼**」实现 100% 确定性自动抠件，无需手工刀切。
2. **两个致命隐藏技术雷区已实测排清**：
   - **法线贴图缺 Z 通道（必踩大坑）**：`extra/*_n.png` 三张法线贴图的 **B 通道在 83.9%–100% 像素上为 `0`**（实为双通道 XY 法线 + B/A 复用材质遮罩）。若直接连入 Unity `lilToon` 或 Blender 法线节点，将导致 $N_z = -1$ **全黑翻转着色**！必须经脚本重构 $B = \sqrt{\max(0, 1 - N_x^2 - N_y^2)}$；旋度可积性测试证明其为 **OpenGL (+Y)** 坐标系，无需翻转 G 通道。
   - **姿势与体型差实测**：枫糖为 **A-pose（手臂下垂 `35.47°`）**、身高 `1.540 m`（脸顶）/ `1.632 m`（耳尖）；Manuka 为 **严格 T-pose（手臂下垂 `0.00°`）**、身高 `1.257 m`（`Body` 头顶）/ `1.279 m`（`Manuka_atama`）。但惊人的是：将 `Prop_Upper` 抹胸做 `0.82×` 均匀缩放后，其前后进深 `0.1346 m` 与 Manuka `Basis` 胸廓实测进深 `0.1352 m` **仅差 `0.6 mm`**，胸部中心高度亦仅差 **`0.5 mm`**！
3. **Blender 5.3.1 生态核查（2026-12-25 实况）**：
   - **`MMD-Blender/blender_mmd_tools`**：`v4.5.14`（`main` 持续提交至 `2026-12-25`），`blender_version_min = 4.2.0`，官方支持 `4.2–5.2` 并用于 5.3 工作流；此外我们已验证纯 Python PMX 2.0 解析器可作为 0 依赖兜底。
   - **`SentFromSpaceVR/robust-weight-transfer`（重大突破）**：**`v1.2.0`（2026-12-15 发布）已用纯 C++ 重写，彻底移除 Python / `libigl` 依赖，官方明确标注「Tested with 5.3.1」**！彻底解决了旧版在 Blender 5.x/Python 3.13 上的装包痛点。
   - **`CATS Blender Plugin`**：原版已死亡；社区续命版 `teamneoneko/Cats-Blender-Plugin-Unofficial-` 已于 `2026-11-10` 发布最终版 `5.3.1.0` 并**正式归档（Archived）**，后续应避免依赖 CATS，统一采用 `Blender 脚本 + Robust Weight Transfer v1.2.0 + Modular Avatar + AAO + Meshia` 现代非破坏管线。

---

## 模块 1：本地 `枫糖.pmx`、贴图与 Manuka 的一手二进制解剖

### 1.1 `枫糖.pmx` 元数据与内置版权声明

直接从 `C:\Users\Stray\Downloads\蓝色星原：旅谣_枫糖_by_蓝色星原旅谣_5c066f04845e77540293b659bdb2fb3d.zip` 内 `枫糖/枫糖.pmx`（`3,707,427 bytes`）按 PMX 2.0 二进制规范完整解析（读至末尾 `RemainingBytes = 0`，零字节残留）：

| 字段 | 一手二进制实测值 |
|---|---|
| **PMX 版本 / 编码** | `PMX 2.0` / `UTF-16LE`（`encoding_flag = 0`） |
| **附加 UV 通道数** | `add_uv_count = 1`（见 §1.4 实测证实其存储**切线空间平滑法线**，用于反面挤出描边） |
| **索引字节宽** | Vertex `2B` (`uint16`) / Texture `1B` / Material `1B` / Bone `2B` / Morph `1B` / RigidBody `2B` |
| **`model_name_jp`** | `枫糖` |
| **`model_name_en`** | `枫糖` |
| **`comment_jp`（原文逐字保留）** | `Credits:\r\n蓝色星原：旅谣/白泽` |
| **`comment_en`（原文逐字保留）** | `Credits:\r\n蓝色星原：旅谣/白泽` |
| **顶点 / 三角面总数** | **40,964 顶点** / **59,003 三角面** |
| **蒙皮权重类型分布** | `BDEF1`: 12,721 / `BDEF2`: 12,606 / `BDEF4`: 15,637 / `SDEF`: 0 / `QDEF`: 0（**无 SDEF/QDEF，100% 标准线性蒙皮，Unity 无损兼容**） |
| **全模包围盒（MMD 单位）** | $X \in [-6.8661, +6.8661]$，$Y_{\text{up}} \in [0.0000, 20.4038]$，$Z_{\text{front-}} \in [-1.5430, +8.9249]$ |
| **全模包围盒（米，`1 unit = 0.08m`）** | $X \in [-0.5493, +0.5493]$，$Y_{\text{up}} \in [0.0000, 1.6323]$，$Z \in [-0.1234, +0.7140]$ |

> **关键发现**：`comment_jp/en` 仅标注 `Credits: 蓝色星原：旅谣/白泽`；压缩包内亦无 `ReadMe.txt`。

### 1.2 全量 37 个材质与拓扑连通岛（Connected Components）解剖

PMX 因 UV 接缝会在同坐标处分裂顶点索引，因此统计中同时给出 **Raw 顶点索引岛（UV 裂片数）** 与 **坐标焊接（`1e-4` 精度）真实拓扑连通岛数**：

| # | 材质名（JP） | 三角面数 | Alpha | 双面 | 绑定漫反射贴图 | Sphere / Toon | 拓扑岛（Raw / 焊接） | 部件归属与拆件可行性实测结论 |
|---:|---|---:|---:|:---:|---|---|---:|---|
| 00 | `Face_` | 1,302 | 1.0 | 是 | `textures\head_d.png` | `spa_skin`(Add) / `toon_skin` | 1 / 1 | 头部脸皮 |
| 01 | `Face_Mouthin` | 232 | 1.0 | 是 | `textures\head_d.png` | None / `toon_skin` | 3 / 1 | 口腔内壁 |
| 02 | `Face_Mouthtongue` | 450 | 1.0 | 是 | `textures\head_d.png` | None / `toon_skin` | 1 / 1 | 舌头 |
| 03 | `Face_Mouthtooth` | 608 | 1.0 | 是 | `textures\head_d.png` | None / `toon_skin` | 14 / 2 | 上/下牙齿（2 岛） |
| 04 | `Face_Eyelash` | 1,328 | 1.0 | 是 | `textures\head_d.png` | None / `toon_skin` | 86 / 36 | 睫毛与眼线片 |
| 05 | `Face_Eyewhite` | 238 | 1.0 | 是 | `textures\head_d.png` | None / `toon_no` | 2 / 2 | 左右眼白 |
| 06 | `Face_Noseline` | 4 | 1.0 | 是 | `textures\head_d.png` | None / `toon_skin` | 1 / 1 | 鼻线片 |
| 07 | `Face_Eyebrow` | 136 | 1.0 | 是 | `textures\eyebrow_d.png` | None / `toon_skin` | 2 / 2 | 左右眉毛 |
| 08 | `Eye_` | 104 | 1.0 | 是 | `textures\eye_011_d.png` | None / `toon_no` | 2 / 2 | 左右虹膜 |
| 09 | `Eye_Hi` | 104 | 1.0 | 是 | `textures\eye_011_Hi01.png` | None / `toon_no` | 2 / 2 | 眼神高光层 1 |
| 10 | `Eye_Hi2` | 104 | 1.0 | 是 | `textures\eye_011_Hi02.png` | None / `toon_no` | 2 / 2 | 眼神高光层 2 |
| 11 | `Hair_Bangs` | 8,618 | 1.0 | 是 | `textures\hair_036_d.png` | None / `toon_skin` | 231 / 24 | **前刘海 + 鬓角**（`M_FHair`/`FHair`/`SHair`） |
| 12 | `Hair_Back` | 2,493 | 1.0 | 是 | `textures\hair_036_d.png` | None / `toon_skin` | 43 / 3 | **后发基底**（绑 `頭`） |
| 13 | `Hair_Bianzi` | 5,400 | 1.0 | 是 | `textures\hair_036_d.png` | None / `toon_skin` | 108 / 26 | **双丸子/侧辫**（`左/右wanzi_01~02`） |
| 14 | `Hair+` | 981 | **0.8** | 是 | `textures\hair_036_Hi.png` | `spa_Mask`(Add) / `toon_skin` | 59 / 32 | **天使环头发高光透明片**（唯一 `alpha < 1` 材质） |
| 15 | `Tail` | 1,519 | 1.0 | 是 | `textures\clothtail_052_d.png` | None / `toon_skin` | 18 / **1** | **狐尾（单连通整件，极易独立剥离！）** |
| 16 | `Cloth` | 858 | 1.0 | 是 | `textures\cloth_052_d.png` | None / `toon_fog2` | 2 / **1** | **热裤（单连通整件，干净独立！）** |
| 17 | `Cloth_Fur` | 4,474 | 1.0 | 是 | `textures\cloth_052_d.png` | None / `toon_fog2` | 10 / **5** | **5 个互不相连的毛绒岛**：`isl#0` 毛领(1,338t, `首`)；`isl#1/2` 胯裙下摆毛边(818t×2, `Dress_*`)；`isl#3/4` 胯腰毛边(750t×2, `下半身`) |
| 18 | `Cloth_Belt` | 386 | 1.0 | 是 | `textures\cloth_052_d.png` | None / `toon_fog2` | 9 / 4 | 腰带与带环（`下半身`/`右足D`） |
| 19 | `Cloth_Bow` | 908 | 1.0 | 是 | `textures\cloth_052_d.png` | None / `toon_fog2` | 4 / **4** | **4 个干净岛**：`isl#0/1` **胸前双飘带**(243t×2, `左/右ChestBow`)；`isl#2/3` 后颈蝴蝶结(211t×2, `NeckBow`) |
| 20 | `Cloth_Ear` | 668 | 1.0 | 是 | `textures\cloth_052_d.png` | None / `toon_fog2` | 6 / **2** | **左右狐耳主体**（334t×2, `左/右Ear_01~02`） |
| 21 | `Cloth_EarFur` | 748 | 1.0 | 是 | `textures\cloth_052_d.png` | None / `toon_fog2` | 4 / **2** | **左右狐耳内绒毛**（374t×2, `左/右Ear_01`） |
| 22 | `Cloth_Glove` | 1,598 | 1.0 | 是 | `textures\cloth_052_d.png` | None / `toon_fog2` | 4 / **2** | **左右手套**（799t×2，与手部皮肤独立！） |
| 23 | `Cloth_Sock` | 2,156 | 1.0 | 是 | `textures\cloth_052_d.png` | None / `toon_fog2` | 4 / 4 | 左右过膝袜主体(1,009t×2) + 足背袜(69t×2) |
| 24 | `Cloth_Skin` | 7,564 | 1.0 | 是 | `textures\cloth_052_d.png` | `spa_skin`(Add) / `toon_skin` | 9 / 7 | **纯肉体皮肤**（躯干+双臂+双腿+手指，**与全部衣装零拓扑粘连！**） |
| 25 | `Cloth_Nail` | 404 | 1.0 | 是 | `textures\cloth_052_d.png` | None / `toon_skin` | 20 / 10 | 十指指甲 |
| 26 | **`Prop_Upper`** | **2,408** | 1.0 | 是 | `textures\clothtrans_052_d.png` | None / `toon_fog2` | 29 / **3** | **Slot 1 核心抹胸整件！** `isl#0` 心形抹胸主体(2,032t, `上半身2`/`InnerBreast`)；`isl#1` 水平桥接带(260t, `上半身3`)；`isl#2` 胸口星扣(116t, `ChestBow_ROOT`) |
| 27 | `Prop_Bell` | 564 | 1.0 | 是 | `textures\clothtrans_052_d.png` | None / `toon_fog2` | 4 / 2 | 颈部铃铛 + 吊环（`Bell_01`） |
| 28 | `Prop_Ball` | 1,260 | 1.0 | 是 | `textures\clothtrans_052_d.png` | None / `toon_fog2` | 14 / **7** | 7 颗相同 180t 毛球：`isl#0~3` 发饰毛球(`頭`)、`isl#4~5` 脚踝毛球(`足首`)、**`isl#6` 胸口白毛球(`Ball_01`, $y \in [1.118, 1.146]\text{ m}$)** |
| 29 | `Prop_Bow` | 1,940 | 1.0 | 是 | `textures\clothtrans_052_d.png` | None / `toon_fog2` | 23 / **5** | **后背大蝴蝶结**(`isl#0/1` 双翼 599t×2 + `isl#4` 结心 230t, `BackBow_*`) + 鞋跟蝴蝶结(`isl#2/3` 256t×2, `ShowBow_*`) |
| 30 | `Prop_Shoe` | 1,158 | 1.0 | 是 | `textures\clothtrans_052_d.png` | None / `toon_fog2` | 16 / **2** | 左右鞋（579t×2） |
| 31 | `Prop_Sock` | 1,912 | 1.0 | 是 | `textures\clothtrans_052_d.png` | None / `toon_fog2` | 14 / **2** | 左右踝部袜套/饰边（956t×2） |
| 32 | `Prop_Metal` | 1,648 | 1.0 | 是 | `textures\clothtrans_052_d.png` | None / `toon_fog2` | 37 / 16 | 16 枚金属饰件（腰扣/鞋扣/发饰金扣/颈结扣/大蝴蝶结尾坠，按主导骨秒分） |
| 33 | `Prop_Dress` | 498 | 1.0 | 是 | `textures\clothtrans_052_d.png` | None / `toon_fog2` | 6 / **2** | **左右胯裙布片**（249t×2, `Dress_*`） |
| 34 | `Prop_Belt` | 340 | 1.0 | 是 | `textures\clothtrans_052_d.png` | None / `toon_fog2` | 7 / 3 | 腰前绳结/装饰带（`下半身`） |
| 35 | `Prop_Sleeve` | 2,346 | 1.0 | 是 | `textures\clothtrans_052_d.png` | None / `toon_fog2` | 8 / **4** | **左右大振袖**（主袖 968t×2 + 上臂袖口 205t×2） |
| 36 | `Prop_Arm` | 1,544 | 1.0 | 是 | `textures\clothtrans_052_d.png` | None / `toon_fog2` | 10 / **4** | 左右上臂束带/袖环（400t×2 + 372t×2） |

> **关键发现**：
> 1. **全模 37 个材质均勾选了 `0x01 Double-Sided (No-Cull)`**，且实质仅引用 **5 张主力漫反射贴图**（`head_d`、`hair_036_d`/`Hi`、`clothtail_052_d`、`cloth_052_d`、`clothtrans_052_d`，加上眼眉贴图）。若不合并材质槽直接导入 VRChat，**37 个 Material Slots 会瞬间触发 PC `Very Poor`（红牌门槛为 `> 32`）**！
> 2. **剥离难度极低**：皮肤（`Cloth_Skin`）与所有衣物在材质和拓扑两层彻底分离；即便多个部件共用材质（如 `Cloth_Fur`、`Cloth_Bow`、`Prop_Ball`、`Prop_Bow`），不同部位的焊接拓扑岛互不相交，且各自绑定了语义清晰的独立骨名（如 `ChestBow` vs `NeckBow`、`Ball_01` vs `頭`、`首` vs `Dress_*`），**Python 30 行代码即可全自动精准拆件**！

### 1.3 骨骼、姿态、尺度与物理结构实测（`枫糖.pmx` vs `MANUKA.blend`）

在 Blender 5.3.1 后台实测 `F:\VR\01_VRC模型资源\01_角色资源\Manuka\Fengtang_Custom\base\MANUKA.blend`（共 22 个 Mesh、`117,236` 三角面、`5` 个材质、`239` 根骨骼，与 `Readme_JP.txt` 逐字一致），与 `枫糖.pmx` 做 1-to-1 数值对照：

| 对比维度 | 枫糖（`枫糖.pmx` 实测，1 MMD unit = 0.08m） | Manuka（`MANUKA.blend` 实测） | 比例 / 差值（对拟合的工程意义） |
|---|---|---|---|
| **总骨数 / 形态键** | **569 骨**（含 31 根脸骨、112 根裙骨、120 根袖骨）/ **71 形态键** | **239 骨** / **530+ 形态键**（`Body` 脸 474 + `Manuka_body` 体 36） | 枫糖骨骼数远超 VRChat 常规（裙/袖布料网格骨密度极高） |
| **站立身高（头顶/耳顶）** | 脸顶 **`1.540 m`** / 发顶 `1.588 m` / 狐耳尖 `1.632 m` | `Body` 顶 **`1.257 m`** / `Manuka_atama` `1.279 m` / 发顶 `1.307 m` | 身高比 **`0.816`**（Manuka 明显偏萌系短腿大头） |
| **关键骨高度（Y/Z up）** | `頭` `1.3787 m` / `首` `1.3039 m` / `上半身2` `1.0963 m` / `左胸` `1.1806 m` / `下半身` `0.9905 m` / `左足` `0.9257 m` / `左足首` `0.1125 m` | `Head` `1.0925 m` / `Neck` `1.0476 m` / `Chest` `0.8991 m` / `Breast_L` `0.9686 m` / `Hips` `0.7833 m` / `UpperLeg_L` `0.7128 m` / `Foot_L` `0.0941 m` | 躯干比 `(Neck-Hips)` = `0.2643 / 0.3134` = **`0.843`**；腿长比 `0.7128 / 0.9257` = **`0.770`**（**非等比体型**：腿短躯干相对长） |
| **肩宽（左右上臂根）** | `±0.0926 m`（全肩宽 `18.52 cm`） | `±0.0758 m`（全肩宽 `15.16 cm`） | 肩宽比 **`0.819`**（与身高比几乎一致） |
| **手臂自然姿态角** | **A-pose：下垂 `35.47°`**（`左腕→左ひじ` 与 `左腕→左手首` 均为 `35.47°`） | **严格 T-pose：下垂 `0.00°`**（`UpperArm_L→LowerArm_L` = `-0.00°`，`→Hand_L` = `0.02°`） | **关键差距 `35.47°`**：移植振袖/袖环/手套前必须先用枫糖原骨架把双臂抬平 `+35.47°` 烘焙成 T-pose！ |
| **胸部实测尺寸对比** | `Prop_Upper` 原尺：宽 `0.2025 m`、高 `0.1101 m`、进深 **`0.1642 m`**；`左/右胸` 骨距 `6.76 cm` | `Manuka_body` 胸部进深：`Basis` **`0.1352 m`** / `Breast_big` **`0.1616 m`** / `Breast_big+PLUS` **`0.1823 m`**；`Breast_L/R` 骨距 `6.70 cm` | **`Prop_Upper × 0.82` 后进深 = `0.1346 m`**，与 Manuka `Basis` 实测进深 `0.1352 m` **仅差 `0.6 mm`**！胸高 `1.1806 × 0.82 = 0.9681 m` vs `0.9686 m`（**差 `0.5 mm`**），仅需 X 向轻拉 `~1.06×` 适配稍宽胸距！ |
| **物理系统** | **361 刚体**（322 Dynamic / 37 BoneFollow / 2 Dynamic+BonePos；232 Box / 99 Capsule / 30 Sphere）+ **571 关节** | 标准 `VRCPhysBone`（毛发/双马尾/耳/尾/胸/衣摆） | 枫糖仅裙子（`Dress_*`: **112 刚体**）与双振袖（`左/右Sleeve_*`: **120 刚体**）就占 232 个刚体，**绝对不可 1:1 映射 PhysBone** |

**`枫糖.pmx` 刚体链组与表情 Morph 细目**：
- **刚体 361 个分布**：`左/右Sleeve`（120，group 11）、`Dress`（112，group 8）、头发 `Daimao/FHair/SHair`（43，group 4）、本体碰撞体 `腰~足首`（21，group 0/1）、`Tail`（10，group 9）、双胸 `左/右胸`（10，group 3）、鞋结 `ShowBow`（10，group 7）、背结 `BackBow`（9，group 14）、胸结+毛球 `ChestBow/Ball`（6，group 10）、颈结 `NeckBow`（5，group 12）、狐耳 `Ear`（4，group 5）、双丸子 `wanzi`（4，group 6）、铃铛 `Bell`（1，group 7）、其他辅助碰撞体（6）。
- **表情 Morph 71 个（全部为 Vertex Morph）**：
  - **日语五元音口型齐备**：`あ`、`い`、`う`、`え`、`お` 全部存在（另有 `ワ`、`えー`、`口`、`д`、`口角下げ`、`口角上げ`），但**缺少 VRChat Oculus 15 Viseme 中的辅音口型**（`sil/PP/FF/TH/DD/kk/CH/SS/nn/RR` 需组合合成或映射）；
  - **眼眉与胸围**：含 `まばたき`、`笑い`、`ウィンク`、`ウィンク２`、`じと目`、`びっくり`、`ハイライト消し`、24 个眉毛形态键及 `胸1`~`胸4` 四个胸围键；
  - **PMX 制作瑕疵实测**：全部 28 个眼部 Morph（`まばたき` 等）被错误归类到了 `Panel = 3 (Mouth)`（实测 Panel 分布：`Mouth: 39`, `Eyebrow: 24`, `Other: 8`, **`Eye: 0`**），若走路线 I 用脚本自动识别眼部表情时切勿按 PMX Panel 过滤，必须按名称匹配。

### 1.4 贴图通道实测与 NPR 布局解码（破除猜测，逐材质 UV 采样实证）

通过脚本读取全部 `extra/*` 与 `textures/*`（均为 `2048×2048`，除 `SDF.png` 为 `1024×1024`），按每个材质的真实 UV 坐标采样 `_ilm.png` 与 `_n.png` 通道均值/中位数，并执行**不依赖光照假设的数学旋度可积性测试（Curl Test）**：

#### A. `*_ilm.png`（`cloth_052_ilm`、`clothtrans_052_ilm`、`clothtail_052_ilm`，均为 `2048×2048 RGBA`）
该作**并非**米哈游/ArcSys 经典的 `R=Spec, G=AO, B=SpecMask, A=Ramp` 布局，而是**类 PBR 金属/粗糙 + 烘焙 AO 打包布局**：

| 通道 | 实测分布特征（逐材质 UV 采样实证） | 客观判定语义 | 接入 `lilToon` 的转换方式 |
|---|---|---|---|
| **R** | 98.9%–100% 像素恒等于 `76`（`76/255 ≈ 0.298`，值域 `58..76`），皮肤/金属/布料/尾巴几乎无差异 | **默认 NPR 高光基准 / 描边或着色常数基线**（非金属度、非 AO） | 转换至 `lilToon` 时可忽略，无需映射 |
| **G** | `Prop_Metal` 中位数 **`191`**、`Prop_Bell` **`190`**、`Prop_Upper`(含星扣) 最大 `191`；而 `Cloth_Skin`/`Sock`/`Glove`/`Tail`/`Shoe` 全为 **`0`** | **Metallic / 金属高光遮罩**（0 = 哑光布/皮/毛，127–191 = 金属/丝缎高光区） | 直接提取为 **`lilToon` Reflection / Metallic Map**（及 MatCap 金属光泽 Mask） |
| **B** | `Cloth_Nail`(亮指甲) 中位数 **`0`**、`Cloth_Belt`(皮带) `99`、`Prop_Metal` `136`、`Prop_Shoe` `150`、`Cloth_Skin` `172`、哑光布/毛绒/狐尾 **`191–255`** | **Roughness（粗糙度）**（低值 = 光滑反光，高值 = 哑光粗糙） | **取反** `Smoothness = 255 - ILM.B`，输出为 **`lilToon` Smoothness Map**（或压平供 MatCap 模糊度用） |
| **A** | 连续灰阶 `0..255`（主要分布 `193..255`），在衣褶凹槽变暗；且与法线坡度呈全通道最强几何相关性（`clothtrans_052`：$r(n_x, \partial A/\partial x) = -0.2492$，$r(n_y, \partial A/\partial y_{\text{down}}) = +0.2317$） | **Baked Ambient Occlusion（烘焙环境光遮蔽 / 褶皱暗部遮罩）** | 提取为 **`lilToon` Shadow AO Map**（接入 1st/2nd Shadow Mask 提升立体感，同时保持 Albedo 干净不发脏） |

> **附带发现**：`extra/hair_036_d.png`（`2048×2048 RGBA`）文件名虽带 `_d`，但像素统计（均值 `[156.1, 3.0, 186.4, 6.7]`，且 `G` 通道的 0 占比 `92.78%`、均值 `2.97`、标准差 `19.47` 与 `textures/hair_036_Hi.png` 的 Alpha 通道**完全逐位一致**）证明它实为**头发 ILM/高光遮罩图**，真正的头发漫反射贴图是 `textures/hair_036_d.png`（无高光）与 `textures/hair_036_all.png`（已叠加高光）。

#### B. `*_n.png`（`cloth_052_n`、`clothtrans_052_n`、`clothtail_052_n`，均为 `2048×2048 RGBA`）— **高危排雷！**
1. **双通道 XY 压缩法线（无 Z 通道！）**：
   - `clothtail_052_n.png`：**B = 0（100% 像素）**，A = 0（100% 像素）；
   - `cloth_052_n.png`：**B = 0（97.6% 像素**，仅 `Cloth_Bow` 处非零，中位数 18），**A 严格二值 `{0, 255}`**（仅 `Cloth_Skin`、`Cloth_Sock`、`Cloth_Nail` 为 `255`，实为**皮肤/袜子次表面或材质分区二值遮罩**）；
   - `clothtrans_052_n.png`：**B = 0（83.9% 像素**，仅 `Prop_Bow` 处非零，中位数 34），**A 严格二值 `{0, 255}`**（仅 `Prop_Bell`、`Prop_Metal` 及 `Prop_Upper` 金属星扣为 `255`，实为**金属/饰件二值遮罩**）；
   - 三张图的 `R/G` 均以 `127~128` 为中心，且 **100.00% 像素满足 $n_x^2 + n_y^2 \le 1.02$**，重构 $n_z = \sqrt{\max(0, 1 - n_x^2 - n_y^2)}$ 后均值达 `0.884–0.979`——**无可辩驳地证实其为游戏引擎双通道法线打包（Shader 端重构 Z，腾出 B/A 存额外遮罩）**。
   - **必做预处理**：进 Unity / Blender 前必须用 Python 重构标准三通道切线空间法线图（否则 $B=0 \Rightarrow n_z=-1$ 导致全黑反转！）：
     $$R_{\text{out}} = R_{\text{raw}}, \quad G_{\text{out}} = G_{\text{raw}}, \quad B_{\text{out}} = \mathrm{round}\!\left(\left(\frac{\sqrt{\max(0, 1 - n_x^2 - n_y^2)}}{2} + 0.5\right)\times 255\right)$$
2. **OpenGL (+Y) vs DirectX (-Y) 实证判定**：
   - 对高度场 $h(x, y_{\text{down}})$，OpenGL (+Y 朝上) 满足 $p_x = -n_x/n_z = \partial h/\partial x,\; p_y^{\text{GL}} = +n_y/n_z = \partial h/\partial y_{\text{down}}$，其无旋条件为 $|\partial p_x/\partial y_{\text{down}} - \partial p_y^{\text{GL}}/\partial x| \approx 0$；DirectX (-Y) 则需取 $-n_y/n_z$。三张贴图重构 Z 后的旋度误差实测全部压倒性指向 **OpenGL (+Y)**：
     - `cloth_052_n`：OpenGL 旋度 `0.04946` vs DirectX `0.10216`（相关系数 `+0.3125`）→ **OpenGL (+Y)**
     - `clothtail_052_n`：OpenGL 旋度 `0.01164` vs DirectX `0.01814`（相关系数 `+0.1660`）→ **OpenGL (+Y)**
     - `clothtrans_052_n`：OpenGL 旋度 `0.07615` vs DirectX `0.17269`（相关系数 `+0.5462`）→ **OpenGL (+Y)**
   - **结论**：Unity（`lilToon`）与 Blender 均原生使用 **OpenGL (+Y)**，因此**只需重构 B 通道、移除 A 通道，绝对不要翻转 G 通道**！

#### C. `SDF.png`（`1024×1024 RGB`）与 `add_uv1`
- **`SDF.png`**：`R` 通道为单侧方向扫描的脸部阴影阈值 SDF（在 `Face_` 网格 UV 上实测：左侧 `+X` 均值 `175.3`、右侧 `-X` 均值 `41.8`，水平翻转相关系数 `0.1981`）；`G` 通道 99.94% 为 0；`B` 通道含离散分区阶梯（`0/26/77/102/128`）。可直接转成 RGBA（`R=原R, B=按需设阴影混合度, A=255`）喂给 **[`lilToon v1.8.0+` Shadow SDF 模式](https://github.com/lilxyzw/lilToon/blob/master/Assets/lilToon/CHANGELOG.md)**（`v1.8.5+` 起 `B` 通道控制与常规阴影混合、`A` 通道控制阴影强度）。
- **`add_uv1`**：全模型 40,964 个顶点的 `uv1[0..1]` 均分布在 `[0.004, 0.981]` 且以 `(0.5, 0.5)` 为中心（`uv1[2..3] = 0`），其中球形 `Prop_Ball` 全部恒等于 `(0.50, 0.50)`——证实 `add_uv1` 存储的是**切线空间平滑法线偏移（用于反面描边防裂边）**。

### 1.5 Manuka 本体授权条款一手核查（`Readme_JP.txt`）

直接读取本地 [`F:\VR\01_VRC模型资源\01_角色资源\Manuka\Fengtang_Custom\base\Readme_JP.txt`](file:///F:/VR/01_VRC模型资源/01_角色资源/Manuka/Fengtang_Custom/base/Readme_JP.txt)（共 128 行）：
- **作者与规格**：`진권/ジンゴ`（STUDIO JINGO），Blender 2.83 制作，`△117,236`、5 材质、22 Mesh、406 表情形态键（含 49 个 MMD 兼容键）、35 素体键。
- **胸围形态键硬规约（L38–L48 原文实证）**：Manuka 胸部增大采用两段叠加设计——先拉满 `Breast_big`，再叠加 **`Breast_big_PLUS (only used with Breast_big shape key)`**（我们在 `MANUKA.blend` 实测其真实 Key 名称含括号后缀！），不可单独使用 `Breast_big_PLUS`。
- **授权框架（L67–L92）**：自 `2023-02-15` 起采用 **[VN3 License](https://www.vn3.org/)** 标准模板，并提供 4 份 Google Drive 条款全文链接（JP `1YI2J3eIl6HaaDhrw6MP5742rKh_L7e7j` / KO `1W8tL5Yywt1Xue2381wnbOUZEBl3QZR_R` / EN `1QxPH35idalnqYYCs9zS9DDuTvhNSfnOv` / ZH `1PtsUWs5DPczPGc23FU0HodeN9jXV3DS5`），**明确规定若日文版与韩文版有歧义，以韩文版优先**，且作者不对非原厂改造状态提供技术支持。
- **透明性声明**：本次调研尝试直接下载上述 Google Drive 条款 PDF 时因网络超时未能读取原文矩阵，**故基于 [VN3 License 官方规范](https://www.vn3.org/) 给出通用合规要点（个人改変 J 项通常允许、私有上传 VRChat 允许、禁止 Public 公开克隆与改変数据再配布 M/N 项），具体 `他数据パーツ流用 (K 项)` 与 `衣装制作転用 (S 项)` 的勾选结果请用户打开 `Readme_JP.txt` 内中文/韩文链接直接确认**。

---

## 模块 2：两条通用技术路线一手对比（路线 I 整模直改 vs 路线 II 剥离移植到 Manuka）

> **前提界定**：本模块基于 `枫糖.pmx` 的实测拓扑/骨骼/贴图复杂度作为**工程基准样本（Benchmark）**，客观评估两条通用技术管线（路线 I vs 路线 II）在通用 PMX/VRM 资产上的工程量、画质与性能表现。

### 2.1 路线 I vs 路线 II 量化全景对比

| 评估维度 | 路线 I：PMX 全身直改 VRChat | 路线 II：PMX 剥离服饰/发/耳/尾移植到 Manuka（通用管线首选） |
|---|---|---|
| **视觉还原度（对原作角色）** | **9.5–10/10**（原作脸、比例、衣装 100% 原汁原味） | **服饰/发/耳/尾 9.0–9.5/10**；脸型与身段保留 Manuka 萌系 VRC 风格（“Manuka 穿枫糖同款”而非“变身游戏 NPC”） |
| **VRChat PC 性能评级基线**（[官方门槛](https://creators.vrchat.com/avatars/avatar-performance-ranking-system/)） | 原模 `59,003 tris`（达标 `Good ≤ 70k`），但 **37 材质槽（Very Poor > 32）+ 361 刚体（Very Poor > 32 组件 / > 256 骨）**，必须合批到 `≤ 6 材质` 并重构 PhysBone 才能进 `Medium/Good` | Manuka 原素体 `Manuka_body`（30,106t）+ `Body` 脸（14,478t）+ 枫糖全套衣发尾（~35,000t）= ~80k tris；用 **AAO 删遮挡肉体** + **Meshia 轻度减面**可稳定压至 **`< 70k tris`、`≤ 6 材质`、`≤ 8 PhysBone`，稳拿 `Good/Medium`** |
| **表情 / 口型 / 眼动 / FBT** | **大痛点**：只有 5 个日语元音口型（缺 VRChat 15 Viseme 的 10 个辅音口型）、无现成 FX 手势表情控制器、无 Manuka 级眼动/AFK/FBT 调校、31 根脸骨与 71 形态键混用、眼 Morph 面板标错 | **零成本继承 Manuka 顶配生态**：直接白嫖 Manuka 474 脸部形态键、18 个 VRC 标准口型+眼动、28 个表情动画、4 个 AFK 动作、成熟 FBT 与 `Breast_big` 交互 |
| **物理系统工程量** | **重**：需清理 569 骨中的 MMD IK/扭转/辅助骨，将 361 刚体（含 112 块裙刚体 + 120 块袖刚体）重构为 `≤ 16` 个 `VRCPhysBone` 并重设全部身体 Collider | **轻**：身体胸/臀/全身碰撞体全套复用 Manuka，仅给保留的飘带/尾/耳/大蝴蝶结/抽稀后的胯裙与振袖挂 `VRCPhysBone`（可脚本全自动挂载） |
| **姿势与体型拟合工程量** | **低**：仅需用 `左/右腕` 将 A-pose `35.47°` 抬平为 T-pose 供 Unity Humanoid 映射 | **中（但可脚本化复用）**：躯干/头/尾仅需 `0.82×` 缩放 + `Lattice/Surface Deform`；仅振袖/手套需先抬臂 `+35.47°`；权重交给 **`Robust Weight Transfer v1.2.0`**（纯 C++ 一键完成） |
| **后续可扩展性（换装/混搭）** | **极低**：非标准 BOOTH 体型，无法穿任何 BOOTH 衣服、发型或配饰，每换一件就得手改 | **极高**：产物是标准 **Modular Avatar 衣装 Prefab**，随时与你库存里的所有 Manuka BOOTH 衣装/发型/狐尾自由混搭开关！ |
| **预计端到端工时** | 首次 **8–14 小时**（清骨 + 15 口型 + FX 表情 + 材质合批 + SDF + 重写全部 PhysBone） | **单件 MVP（Slot 1 抹胸）1–2 小时**；全套服装+发+尾分槽装配 **6–10 小时**，且产出的脚本可 100% 复用于其他官方 MMD 模型！ |

### 2.2 路线 I 核心痛点拆解（若你仍想顺带做一版整模）
1. **37 材质合批与双面裁剪**：必须按贴图源合并为 `≤ 6` 材质（`Face`、`Eye`、`Hair`、`Hair+`透明、`Cloth_052`、`ClothTrans_052`、`Tail`，其中 `Cloth` 与 `ClothTrans` 还可打成 1 张 4K Atlas），并对封闭体（躯干/头/鞋/毛球）关闭背面渲染，仅对单层薄片（飘带/振袖边缘/刘海片）保留 `Cull Off`。
2. **A-pose 35.47° → Unity Humanoid T-pose**：Unity Humanoid Avatar 映射虽允许 Enforce T-Pose，但在 Blender 中预先旋转 `左/右腕` `+35.47°` 并应用为 Rest Pose，可避免 VRChat 中腋下扭曲与手指旋转轴错乱。
3. **Viseme 补全与脸部光影**：仅靠 `あ/い/う/え/お` 无法让英文/汉语语音口型自然，需用 Blender 组合现有 5 元音与 `口角` 形态键烘焙出 `vrc.v_sil/PP/FF/TH/DD/kk/CH/SS/nn/RR/aa/E/ih/oh/ou` 15 键；同时把 `SDF.png` 转为 RGBA 接入 `lilToon v1.8.5+` Shadow SDF，否则游戏低面脸（`Face_` 仅 `1,302 tris`）在 VRChat 实时光下会出现难看的“三角形锯齿阴影”。

### 2.3 路线 II 核心技术栈一手核查（Blender 5.3.1 与 Unity 生态）

#### A. Blender 5.3.1 端核心工具兼容实况（核查基准日 `2026-12-25`）

| 工具 / 开源仓库 | 最新版本与维护状态（GitHub API 实测） | 对 **Blender 5.3.1** 真实兼容性 | 本管线中的精准定位与结论 |
|---|---|---|---|
| **[`MMD-Blender/blender_mmd_tools`](https://github.com/MMD-Blender/blender_mmd_tools)** | `v4.5.14`（`2026-09-02`）；`main` 持续活跃提交至 **`2026-12-25`**（`archived=False`, 3,351★） | `blender_manifest.toml` 声明 `blender_version_min = "4.2.0"`，官方 README 标明 `4.2–5.2` 并已合并 5.0+ 修复（`#301` 隐藏骨、`#340` Bone Collections、`#342` 物理性能），可通过 `Preferences → Get Extensions` 一键装入 5.3.1 | **首选 PMX 导入器**（同时保留我们的纯 Python PMX 2.0 解析器作为 0 依赖紧急兜底，防止任意 5.3 API 变更阻断） |
| **[`SentFromSpaceVR/robust-weight-transfer`](https://github.com/SentFromSpaceVR/robust-weight-transfer)** | **`v1.2.0`（`2026-12-15` 发布）**（`archived=False`, 547★） | **官方 Release 原文明确标注：“Tested with 5.3.1 and should support future versions.”** 关键架构巨变：**`v1.2.0` 已用纯 C++ 重写，彻底删除了 `Install Dependencies` 按钮和全部 Python/`libigl` 依赖！** | **核心杀手锏（必装）**：1 键解决抹胸胸沟、热裤裆部、振袖腋下的权重窜色，且已内置支持带厚度网格的翻转法线 |
| **[`absolute-quantum/cats-blender-plugin`](https://github.com/absolute-quantum/cats-blender-plugin)** | `0.19.0`（`2021-06-27`），最后推送 `2024-05-28` | **完全不兼容 Blender 4.2+/5.x** | **废弃，切勿安装** |
| **[`teamneoneko/Cats-Blender-Plugin-Unofficial-`](https://github.com/teamneoneko/Cats-Blender-Plugin-Unofficial-)** | 最终版 `5.3.1.0`（`2026-11-10`），仓库已 **`archived=True`**（维护者 Yusarina 正式退役） | `5.3.1.0` 放弃了 Blender 5.1，面向 5.2 LTS+，但已无后续维护 | **不建议绑死在旧 CATS 上**（本管线所需功能均可由 `mmd_tools` + 几十行 `bpy` 脚本 + Unity NDMF 替代） |
| **[`989onan/Avatar-Toolkit`](https://github.com/989onan/Avatar-Toolkit)**（接棒已归档的 `teamneoneko/Avatar-Toolkit`） | `0.5.2`（`archived=False`，活跃至 `2026-11-20`） | `blender_manifest.toml` 声明 `blender_version_min = "5.1.0"` | 可选辅助（做快速合骨/减面检查），但非本管线必需依赖 |
| **Blender 原生变形修改器**（`Armature` + `Lattice` + `Mesh Deform` + `Surface Deform` + `Shrinkwrap`） | Blender 5.3.1 内置 C++ 核心 | **100% 原生支持** | **体型拟合主力**：`Armature` 先把 A-pose 抬成 T-pose → `Lattice` 做宏观比例微调 → 贴身布用 `Shrinkwrap (ABOVE_SURFACE)` 贴合 → 用挂了 `Triangulate` 代理的 `Manuka_body` 经 `Surface Deform` 批转 `Breast_big` 与 `Breast_big_PLUS` 形态键 |

#### B. Unity 端自动化服装拟合与非破坏优化生态（一手核查）

| 工具（一手来源） | 原理与最新状态 | 能否处理「任意非标准 MMD 素体 → Manuka」？ | 在本管线中的选型 verdict |
|---|---|---|---|
| **[MochiFitter（もちふぃった～）](https://booth.pm/items/7657840)**（[官方指南](https://mochifitter-guide.mochimochiomochi310.workers.dev/)） | 通过「源素体 Reverse Profile → 中间标准模板 → 目标素体 Forward Profile」在 Unity 内自动变形网格与重映射权重；基础版**原生内置 Manuka Forward Profile** | **默认不支持**直接吃进 `枫糖.pmx`（无现成枫糖 Reverse Profile）！若想用于任意自定义素体，必须使用含自动生成功能的 **Hyper MochiFitter（ベリル同梱上位版）** 或按手册在 Blender 手工制作枫糖的 Reverse Profile | **不作为本单次管线必需项**：仅在未来计划把**数十套不同官方 MMD/非标素体服装**批量转给 Manuka 时，才值得购入 Hyper MochiFitter 制作 Reverse Profile；当前直接走 Blender 5.3.1 + `Lattice/RWT v1.2.0` 零成本且对细节可控度更高 |
| **[キセテネ (Kisetene)](https://booth.pm/ja/items/2332420)** / **[`KiseteNe-for-MA`](https://github.com/Sayamame-beans/KiseteNe-for-MA)**（`v1.2.0`） / **[New Kisetene Ex](https://booth.pm/ja/items/3952537)** | 通过 Unity 滑条调整衣装骨骼的位置/旋转/缩放实现快速粗略对齐 | **仅改骨骼变换，不重塑局部曲面也不转素体形态键** | 适合快速试戴**刚性/松散挂件**（狐耳、狐尾、大蝴蝶结、发饰），**绝不适用于贴身心形抹胸或紧身热裤**（无法拟合胸型曲率与 `Breast_big`） |
| **[`Modular Avatar`](https://github.com/bdunderscore/modular-avatar)**（`v1.20.1`, `2026-12-17`） vs 传统 `AvatarTools`（黒鳥ケモノ工房 / `PumkinsAvatarTools`） | 基于 NDMF 的非破坏装配套件：`Setup Outfit`（`MA Merge Armature` + `MA Mesh Settings`）+ `MA Blendshape Sync` | 专为任意按 Manuka 骨名导出的衣物 Prefab 设计 | **核心必选（全面取代破坏式 `AvatarTools` 合骨）**：构建时无损合骨、统一 Bounds/Anchor Override、实时同步 `Breast_big` 形态键 |
| **[`AAO: Avatar Optimizer`](https://github.com/anatawa12/AvatarOptimizer)**（`v1.9.26`, `2026-12-17`） | NDMF 构建期非破坏优化：`AAO Trace And Optimize` 自动合并 Skinned Mesh、冻结未动画形态键、合并重复 PhysBone Collider；另带 `Remove Mesh By Mask/Box` | 完美支持 Manuka + 导入的枫糖衣物 | **核心必选**：一键剔除抹胸/热裤/长袜下不可见的 `Manuka_body` 皮肤面（防穿模 + 降面数），自动合批 Skinned Mesh |
| **[`Meshia Mesh Simplification`](https://github.com/ramtype0/Meshia.MeshSimplification)**（`v3.3.1`, `2026-11-04`） | 基于 Unity Job System + Burst 的 NDMF 非破坏减面（`MeshiaMeshSimplifier`，EditMode 实时预览） | 任意网格无损减面（支持保 UV/保边界） | **强烈推荐**：Manuka 原模 117k tris + 枫糖全装若超 70k `Good` 线，挂在次要高密件（如 17.5k 的头发或 4.5k 毛领）上非破坏压面 |
| **[`lilToon`](https://github.com/lilxyzw/lilToon)**（`v2.4.1`, `2026-10-20`） | VRChat 日系标准卡通着色器；支持 3 阶阴影 + AO Map、Metallic/Smoothness、**`v1.8.0+` Shadow SDF**、2-pass **Fur** 毛绒、`VRC Light Volumes` | 完整承接经 Python 预处理后的 `*_d`、重构 Z 的 `*_n`、`ILM` 拆出的 `AO/Metallic/Smoothness` 与 `SDF` | **唯一推荐着色器**：确保枫糖衣物与 Manuka 皮肤在任意 VRChat 世界光照下色温、轮廓光、阴影阶调完全融为一体 |

#### C. 物理系统转换（MMD 刚体/关节 → `VRCPhysBone`）一手核查
- **一手事实**：开源与 BOOTH 生态中**不存在成熟的一键「PMX Bullet 刚体/关节 → 高质量 VRCPhysBone」无痛转换器**。即便专门的 Unity 直导工具 [MMDモデルをVRCでつかえる形式にかえるやつ](https://booth.pm/ja/items/5401297) 也明确标注**不支持 MMD 物理自动转 PhysBone**；少数间接路线需绕道 `PMX → VRM SpringBone → SpringBone2PhysBone`，但对 `枫糖.pmx` 的 **112 块裙网格刚体 + 120 块双袖网格刚体**而言，绕道转换只会产生严重超标且抖动穿模的垃圾组件（VRChat PC 端 `> 32` PhysBone 组件或 `> 256` 受影响 Transform 即直接红牌 **Very Poor**！）。
- **正确工程解法（确定性半自动脚本）**：
  1. 在 Blender 端直接**丢弃全部 361 个 MMD 刚体与 571 个关节**；
  2. 对单链物理件（胸飘带 `左/右ChestBow_01~03`、胸毛球 `Ball_01`、狐尾 `Tail_01~10`、狐耳 `左/右Ear_01~03`、背大结 `左/右BackBow_01~05`、铃铛 `Bell_01`、刘海 `M_FHair`/`FHair`/`SHair`）**直接原样保留原 PMX 骨链**并重挂至 Manuka 对应父骨（`Chest`/`Hips`/`Head`）；
  3. 对超密网状布料骨（`Dress` 14×8 阵列、`Sleeve` 12×5×2 阵列），用 Python 脚本按方位角抽稀合并权重为 **6–8 根裙链（每链 4 节）** 与 **每侧 4 根袖链（每链 4 节）**；
  4. 在 Unity 端通过 **Unity MCP 驱动 C# Editor 脚本**，按部件类型预设表（飘带/狐尾/狐耳/裙摆/振袖的 `Pull`/`Spring`/`Gravity`/`Immobility`/`Radius`）自动在各链根骨批量挂载 `VRCPhysBone`，并自动绑定 Manuka 既有的 `Chest`/`Hips`/`UpperLeg`/`UpperArm` `VRCPhysBoneCollider`。

---

## 模块 3：可复用的「PMX → Manuka VRChat」通用自动化管线架构

### 3.1 通用自动化架构（三层分工，基于 Python 3.14 + Blender 5.3.1 + `mcp-for-blender` + `RWT v1.2.0` + `unityMCP`）

```mermaid
flowchart TD
    IN["输入资产<br/>1. *.pmx / *.vrm 模型与服饰件<br/>2. Manuka 官方 MANUKA.blend"] --> S1

    subgraph L1["Layer 1: 100% 确定性 Python / bpy / C# 自动化"]
        S1["Stage 1: PMX 资产解剖与贴图预处理 (独立 Python)<br/>• 解析 PMX 元数据/骨坐标/姿态角/焊接连通岛 JSON<br/>• 检测双通道法线并重构 B=sqrt(1-x²-y²) 输出 OpenGL 法线<br/>• 按通道统计拆出 AO / Metallic / Smoothness<br/>• 若有 SDF 贴图转 RGBA 适配 lilToon"]
        S2["Stage 2: Blender 5.3.1 导入与语义抠件 (bpy)<br/>• mmd_tools v4.5.14 导入 (或内置纯 Python PMX 兜底)<br/>• 若源模为 A-pose 且含手臂件：自动旋转左/右腕 +Δθ 烘焙 T-pose<br/>• 按 Material + 焊接岛 + 主导骨 JSON 自动分离目标槽位<br/>• 剥离 MMD 刚体/关节，保留/抽稀目标物理骨链"]
        S3["Stage 3: 跨素体尺度对齐与自动蒙皮 (bpy + RWT v1.2.0)<br/>• 按源骨→Manuka 骨锚点自动缩放与平移<br/>• Lattice 宏观贴合 + Shrinkwrap(贴身层)<br/>• 调用 Robust Weight Transfer v1.2.0 (纯 C++) 迁移躯干权重<br/>• 刚性扣具单点锁定 + Surface Deform 批转 Breast_big / PLUS 形态键"]
    end

    S3 --> L2

    subgraph L2["Layer 2: Blender MCP 定量 + 视觉闭环"]
        V1["BVHTree 有符号距离穿透检测<br/>(Basis / Breast_big / Breast_big+PLUS 三态断言)"]
        V2["mcp-for-blender look(angles)<br/>solid / wireframe / material / xray 四视角核验"]
        V1 --> V2
    end

    V2 -->|"穿模超阈值 → 参数微调回环"| S3
    V2 -->|"几何 & 权重达标"| L3

    subgraph L3["Layer 3: 极少量人工收口 (10–20 分钟)"]
        H1["Blender Sculpt Grab 推平极限态 1–2mm 微穿模<br/>Weight Paint 顺滑胸沟/腋下边缘<br/>规范 FBX 导出 (FBX_SCALE_ALL / 无叶骨)"]
    end

    H1 --> U1

    subgraph U["Stage 4: Unity MCP 一键装配 (C# Editor Script)"]
        U1["自动设 FBX Read/Write Enabled<br/>自动建 lilToon 材质 (含 Fur 毛球) 绑定预处理贴图<br/>自动挂 Modular Avatar (Setup Outfit + Blendshape Sync)<br/>按骨链 JSON 自动批量挂 VRCPhysBone + 绑 Manuka 碰撞体<br/>挂 AAO Trace And Optimize (+ 可选 Meshia 减面)"]
    end
```

### 3.2 工程分工边界（精确到每一步）

| 阶段 | 执行层 | 自动化比例 | 说明 |
|---|---|---:|---|
| PMX 解析、部件清单生成、法线重构 Z、ILM 拆通道、SDF 转 RGBA | **Layer 1（独立 Python）** | **100%** | 毫秒级纯数值计算，零人工介入，可做成通用 CLI `pmx_preprocess.py` |
| PMX 导入、A→T 抬臂烘焙、按 JSON 抠出指定槽位、清刚体、骨锚对齐缩放 | **Layer 1（Blender `bpy`）** | **100%** | 全部坐标由源码实测读取（如 `左胸`→`Breast_L`），绝不写死盲猜数字 |
| 权重迁移（`Robust Weight Transfer v1.2.0`）与 `Breast_big` / `PLUS` 形态键批转 | **Layer 1（`bpy` + C++ 插件）** | **95%** | `v1.2.0` 纯 C++ 兼容 Blender 5.3.1，一键完成胸沟/腋下高质量平滑权重 |
| 三态防穿模体检与视觉复核 | **Layer 2（Blender MCP `BVHTree` + `look`）** | **100%** | 每次修改后强制另存快照（防 `mcp-for-blender` 无 `undo_push` 陷阱），数值+多视角交叉验证 |
| 胸沟/背扣/极限胸围微调与 Unity 手感微调 | **Layer 3（人工）** | **10–20 分钟** | 人工肉眼与 Sculpt Grab 解决最后 5% 毫米级美学瑕疵，在 Play Mode 微调 PhysBone 晃动弹性 |
| Unity 导入参数、lilToon 材质、MA 装配套件、PhysBone 挂链与 AAO 优化 | **Layer 1（Unity MCP + C# 脚本）** | **95%** | 避免在 Inspector 重复点几十个属性槽，一键可重复构建 |

---

### 3.3 通用管线 MVP 蓝图（以 PMX 上衣/抹胸资产为范例）

当你选定一件 **PMX/VRM 服饰资产**（例如 BOOTH / CC-BY 等平台的免费/付费服饰件）作为 MVP 验证对象时，按以下 4 步即可在 1–2 小时内打通端到端闭环：

#### Step 0：前置环境一次装好（约 3 分钟）
1. 在 Blender 5.3.1 中：`Edit → Preferences → Get Extensions` 搜索安装 **`MMD Tools`**（`v4.5.14+`）；
2. 从 [`SentFromSpaceVR/robust-weight-transfer/releases/tag/v1.2.0`](https://github.com/SentFromSpaceVR/robust-weight-transfer/releases/tag/v1.2.0) 下载 `robust-weight-transfer-v1.2.0.zip` 安装至 Blender 5.3.1（纯 C++ 零依赖，无需装 `libigl`）。

#### Step 1：资产剖析与贴图预处理（Python 确定性脚本，耗时 `< 5 秒`）
运行通用脚本 `pmx_preprocess.py <input.pmx>`：
- 输出 `manifest.json`：自动列出所有 Material、焊接拓扑岛、主导骨骼、源模站立身高与手臂下垂角 $\Delta\theta$（若 $\Delta\theta > 5^\circ$ 自动标记手臂槽位需先烘焙 T-pose）；
- 自动扫描法线图：若检测到 B 通道大部分为 0（双通道 XY 打包），自动按 $B = \mathrm{round}((\frac{1}{2}\sqrt{\max(0, 1 - n_x^2 - n_y^2)} + 0.5)\times 255)$ 重构 OpenGL (+Y) 三通道法线（并用旋度测试校验是否需翻 G 通道）；
- 自动拆解 ILM/Mask 贴图输出 `*_ao.png`、`*_metallic.png`、`*_smoothness.png` 直供 `lilToon`。

#### Step 2：Blender 5.3.1 语义抠件与毫米级对齐（`bpy` 脚本）
打开 `MANUKA.blend` 另存为工作工程，在独立集合 `PMX_Source` 导入 PMX（`scale = 0.08`）：
1. 按 `manifest.json` 中的 `Material + 焊接岛 + 主导骨` 规则分离出**紧身主体布**、**刚性扣具**（单独锁定防拉扁）、**软飘带**（保留独立物理骨链）与**毛绒/毛球**（独立分材质槽供 `lilToon Fur`）；如含袖/手套件先用源骨架旋转 `左/右腕` $+\Delta\theta$ 并 Apply Armature；
2. 删除无关网格、刚体与关节，强制存快照 `_v01_extracted.blend`；
3. **骨锚自动缩放**：按 `Manuka 实测骨高 / 源模骨高`（典型 anime 游戏比例约 `0.80–0.85×`，实测基准案例胸廓缩放 `0.82×` 后进深与高度误差可控制在 `< 1 mm`）做初始缩放，再按左右胸骨距比做轻度 X 向微调，并挂 `3×3×3` `Lattice` 做 2–4 mm 局部贴合（保持原装立体雕刻褶皱不扁平化）。

#### Step 3：自动蒙皮、`Breast_big` 形态键批转与 MCP 闭环
1. **自动权重**：紧身布料从 `Manuka_body` 执行 **`Robust Weight Transfer v1.2.0`**（纯 C++ 解决胸沟/腋下窜色），随后 `Limit Total = 4` + `Normalize All`；刚性扣具全顶点锁单点刚性跟随；保留的飘带骨链重挂至 Manuka `Chest`；
2. **形态键批转**：对挂 `Triangulate` 的 `Manuka_body` 临时代理绑定 `Surface Deform`，依次批转 **`Breast_big`** 与 **`Breast_big_PLUS (only used with Breast_big shape key)`**（后者须在 `Breast_big = 1.0` 基础上叠加校验）；
3. **定量 + 视觉闭环 + 10 分钟人工收口**：用 `BVHTree` 断言 `Basis`、`Breast_big=1.0`、`Breast_big+PLUS=1.0` 三态穿透点数为 `0` → 调用 `look(mode="angles", shading="material")` 复核 → 人工 Sculpt `Grab` 5–10 分钟修顺极限态边缘 → 按 `FBX_SCALE_ALL`、`add_leaf_bones=False`、`use_armature_deform_only=True` 仅导出衣物与骨架。

#### Step 4：Unity MCP 一键装配（约 5 分钟）
1. 自动设 FBX `Read/Write Enabled = true`；
2. 自动创建 `lilToon` 材质（绑定漫反射 + 重构法线 + AO/Metallic/Smoothness；毛绒件切 `lilToon Fur`）；
3. 拖入 Manuka 根节点执行 **`Modular Avatar → Setup Outfit`** + **`MA Blendshape Sync`**（同步 `Breast_big` 与 `Breast_big_PLUS (only used with Breast_big shape key)`）；
4. 按 `manifest.json` 物理骨链自动批量挂 **`VRCPhysBone`** 并绑定 Manuka 已有身体碰撞体；根节点挂 **`AAO Trace And Optimize`**（需要时加 `MeshiaMeshSimplifier` 压进 70k `Good` 档）。

> **通用管线预期还原度（针对 PMX/VRM 服饰资产）**：因直接继承原建模师的手工雕塑拓扑、2K 贴图与物理骨链，且经 `RWT v1.2.0` + `Surface Deform` + `lilToon` 完整融入 Manuka 体系，**最终成品度可达 `9.0–9.5/10`**（远超纯代码盲建的 `3/10`）。

---

### 3.4 针对「枫糖风格 × Manuka」在 VRChat 中的三条落地路径

若希望在 VRChat 中让 Manuka 呈现枫糖风格造型，可参考以下三条落地路径：

| 落地路径 | 具体实施方法 | 预计成品度 | 适用建议 |
|---|---|---|---:|
| **路径 A：BOOTH Manuka 适配衣装组合 + 贴图调色**（最快、零建模门槛） | 使用本仓库 `vrc-avatar-styling` 技能（VRCSeeker 视觉反搜 + BOOTH 真品核验），选购支持 Manuka 的正版心形抹胸、热裤、皮草围裙/毛领、振袖、狐耳狐尾，统一在 PSD/贴图层微调为白/天蓝/钴蓝/金黄配色 | **8.5–9.2/10**（神似且质感拉满） | **日常落地最省心首选** |
| **路径 B：原创重建（本地多视角参考 + 素体锚定原创工作流）** | 在本地 Blender/MMD 中打开 `枫糖.pmx` 渲染多视角参考图以看清 3D 结构比例（消除纯 2D 原画的背面/厚度幻觉），**随后在空白 Manuka 工程中用 Manuka 素体锚定新建原创拓扑、原创 UV 与原创手绘/程序化贴图**，并用 **`Robust Weight Transfer v1.2.0`**（纯 C++ 兼容 5.3.1）+ `lilToon Fur` 升级蒙皮与毛球质感 | **8.5–9.0/10**（MCP 搭白模 + 15–30 min 人工精修） | 适合对特定款式（如无肩带心形抹胸）找不到理想 BOOTH 现成件时，**作为 [前序调研](file:///f:/Workspace/Release/Skills/VRChat/docs/research/blender-mcp-vrc-garment-modeling.md) 路线 C 的升级版** |
| **路径 C：MMD / Blender 视频创作专用（发挥本调研贴图解码红利）** | **直接应用本次调研的 Python 法线 Z 重构 + ILM 拆通道 + SDF 阴影转换**，在 Blender 5.3.1 中用 `mmd_tools v4.5.14` 跑出影视级二次元 NPR 渲染 | **9.5–10/10**（视频成片） | 专为动画/舞蹈视频二创服务 |

---

## 参考文献与一手来源索引

1. **本地二进制与工程实测**：
   - `C:\Users\Stray\Downloads\蓝色星原：旅谣_枫糖_by_蓝色星原旅谣_5c066f04845e77540293b659bdb2fb3d.zip`（`枫糖/枫糖.pmx` 及 `extra/*`、`textures/*`、`spa/*`）
   - [`MANUKA.blend`](file:///F:/VR/01_VRC模型资源/01_角色资源/Manuka/Fengtang_Custom/base/MANUKA.blend) 与 [`Readme_JP.txt`](file:///F:/VR/01_VRC模型资源/01_角色资源/Manuka/Fengtang_Custom/base/Readme_JP.txt)（BOOTH [5058077](https://booth.pm/ja/items/5058077)）
   - 前序调研报告：[`blender-mcp-vrc-garment-modeling.md`](file:///f:/Workspace/Release/Skills/VRChat/docs/research/blender-mcp-vrc-garment-modeling.md)
2. **Blender 5.3.1 生态一手仓库**：
   - `MMD-Blender/blender_mmd_tools`（`v4.5.14`, `main`）：https://github.com/MMD-Blender/blender_mmd_tools （`mmd_tools/blender_manifest.toml`）
   - `SentFromSpaceVR/robust-weight-transfer`（`v1.2.0` 纯 C++ 兼容 Blender 5.3.1）：https://github.com/SentFromSpaceVR/robust-weight-transfer/releases/tag/v1.2.0
   - `teamneoneko/Cats-Blender-Plugin-Unofficial-`（最终归档版 `5.3.1.0`）：https://github.com/teamneoneko/Cats-Blender-Plugin-Unofficial-/releases/tag/5.3.1.0
   - `989onan/Avatar-Toolkit`（`blender_version_min = 5.1.0`）：https://github.com/989onan/Avatar-Toolkit
   - `absolute-quantum/cats-blender-plugin`（停更）：https://github.com/absolute-quantum/cats-blender-plugin
3. **Unity / VRChat 生态一手仓库与官方文档**：
   - `lilxyzw/lilToon`（`v2.4.1`, `CHANGELOG.md` 含 SDF & Fur 规范）：https://github.com/lilxyzw/lilToon / https://lilxyzw.github.io/lilToon/
   - `bdunderscore/modular-avatar`（`v1.20.1`）：https://github.com/bdunderscore/modular-avatar / https://modular-avatar.nadena.dev/
   - `anatawa12/AvatarOptimizer`（`v1.9.26`）：https://github.com/anatawa12/AvatarOptimizer / https://vpm.anatawa12.com/avatar-optimizer/en/
   - `ramtype0/Meshia.MeshSimplification`（`v3.3.1`）：https://github.com/ramtype0/Meshia.MeshSimplification
   - MochiFitter（もちふぃった～）：https://booth.pm/items/7657840 / https://mochifitter-guide.mochimochiomochi310.workers.dev/
   - キセテネ（Kisetene / `KiseteNe-for-MA`）：https://booth.pm/ja/items/2332420 / https://github.com/Sayamame-beans/KiseteNe-for-MA
   - VRChat Avatar Performance Ranking System：https://creators.vrchat.com/avatars/avatar-performance-ranking-system/
4. **平台与规约参考文档**：
   - VN3 License 官方规范：https://www.vn3.org/
   - VRChat Terms of Service & Community Guidelines：https://hello.vrchat.com/legal / https://hello.vrchat.com/community-guidelines
