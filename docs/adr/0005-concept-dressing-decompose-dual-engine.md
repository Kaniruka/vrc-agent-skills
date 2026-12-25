# Dual-Engine Visual Alignment Loop (Concept Dressing + VRCSeeker Decompose & Text)

When both a VRCSeeker API key and an image-editing capability are available, the primary styling loop runs **Concept Dressing** on a clean single-figure 3D **Avatar Anchor**, then calls VRCSeeker's `decompose_by_image` (with elevated `top_k` and automated `3Dキャラクター` avatar-base filtering) in parallel with `search_by_text` before concurrent BOOTH JSON verification and **Grounded Try-On** confirmation. Live benchmarking on Manuka (`manuka_concept_dressing`) showed `decompose_by_image` runs in ~4.5s and nails hair silhouettes, leg-ribbon accessories, and jacket/skirt geometry, while `search_by_text` (~0.5s) captures palette aesthetics with zero avatar-base pollution; combining both covers each mode's blind spots.

## Considered Options

- **Pure keyword search first (`booth_fetch.py discover`)**: Rejected as the sole primary path because live simulation took ~41s/slot and returned off-topic high-score items (e.g. swimwear and qipao for `水色界隈`).
- **`decompose_by_image` alone without filtering**: Rejected because VRCSeeker's `clothing` pool mixes in full `オリジナル3Dモデル` avatar bases that dominate raw Top-8 results unless filtered by BOOTH category/title.

## Consequences

- `vrcseeker_client.py` must send a non-default `User-Agent` header (default Python `urllib` UA triggers Cloudflare `HTTP 403`) and strip avatar-base items from `clothing` pool responses.
- When `VRCSEEKER_API_KEY` or image editing is unavailable—or when the user already specifies concrete BOOTH styles/links—the workflow seamlessly falls back to Grounded-First concurrent search and **Contact Sheet** browsing.
