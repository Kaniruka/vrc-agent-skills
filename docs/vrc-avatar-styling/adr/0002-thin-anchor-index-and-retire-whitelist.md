# Thin Anchor Index Repo with On-Demand Local Cache

The skill repository stores only lightweight metadata (`anchor_index.json` with BOOTH IDs, verified image indices, and face crop coordinates) instead of bundling raw BOOTH product images (~50 MB across 39 bases), and retires the manual `avatar-whitelist.md` hard-block. All 39 indexed **Avatar Bases** are unlocked out of the box, while anchor images are fetched and prepared into a local cache on first use.

## Considered Options

- **Bundled 50 MB raw image library + manual whitelist**: Rejected because it bloats portable skill distribution, carries third-party image redistribution risk, and created a zero-ready deadlock (`avatar-whitelist.md` drifted behind `anchor_index.json`).

## Consequences

- First-time use of a given **Avatar Base** incurs a short one-time download/crop step into local cache.
- Raw BOOTH covers with multi-figure layouts or foreground text still require a defined cleaning/cropping step before serving as high-fidelity **Avatar Anchors**.
