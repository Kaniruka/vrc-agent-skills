# 以 VRCSeeker 视觉近邻搜索取代静态 HTML 二跳抓店

退役静态 HTML 跨店二跳爬虫（`booth_fetch.py expand`），改用 VRCSeeker 视觉相似度搜索（`search_by_image` / `search_by_image_url`）配合定向单店扫描（`booth_fetch.py shop`）完成同风格挖宝。实测证实 BOOTH 跨店推荐为客户端 JS 动态渲染，静态 HTML 抓店耗时 ~37 秒产出 0 条有效跨店商品，反而把着色器/素体作者店（`lilxyzw`、`komado`）及广告图域（`s6.booth.pm`）误判为关联服装店。

## 备选方案

- **引入 Playwright 无头浏览器抓取 JS 推荐轮播**：未采用。捆绑数百 MB Chromium 依赖重、运行脆弱，且推荐图谱噪声远高于对 30,000+ 已索引 3D 商品直接做视觉向量检索。

## 影响

- 配置 `VRCSEEKER_API_KEY` 后，同风格延展查找更快、更贴视觉且零浏览器依赖。
- 无 Key 环境下优雅回退为并发 `booth_fetch.py discover` 加单店扫描。
