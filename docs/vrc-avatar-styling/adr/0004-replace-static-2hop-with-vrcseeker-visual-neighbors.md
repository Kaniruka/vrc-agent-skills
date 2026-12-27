# Replace Static HTML 2-Hop Graph Crawl with VRCSeeker Visual Neighbor Search

We retire the static HTML 2-hop cross-shop crawler (`booth_fetch.py expand`) and replace style-neighbor discovery with VRCSeeker visual similarity search (`search_by_image` / `search_by_image_url`) plus targeted single-shop scanning (`booth_fetch.py shop`). Live testing showed BOOTH's cross-shop recommendations are client-side rendered and absent from static HTML, causing `expand` to spend ~37s returning 0 cross-shop items while mistaking shader/avatar author links (`lilxyzw`, `komado`) and BOOTH's ad host (`s6.booth.pm`) for related clothing shops.

## Considered Options

- **Add Playwright headless browser to scrape JS-rendered recommendations**: Rejected because bundling Chromium/Playwright adds heavy runtime fragility and hundreds of megabytes of dependencies while still yielding noisy graph hops compared to visual-embedding search over 30,000+ indexed 3D items.

## Consequences

- Deep-dive discovery ("find more items with this vibe") is faster, visually grounded, and requires zero browser automation when `VRCSEEKER_API_KEY` is configured.
- Without a VRCSeeker key, discovery gracefully falls back to concurrent `booth_fetch.py discover` + single-shop scanning (`shop`).
