#!/usr/bin/env python3
"""Offline, conflict-free Unity .unitypackage builder (USTAR tar.gz).

Reads raw asset files and .meta files directly from disk without touching
the Unity Editor (safe when another session is actively editing Unity).
Validates internal YAML GUID references in .prefab/.mat/.asset files and
excludes VPM Packages/ to prevent overwriting target project plugins.
"""

import argparse
import io
import os
import re
import sys
import tarfile
import time

GUID_RE = re.compile(r"^guid:\s*([0-9a-fA-F]{32})", re.M)
YAML_GUID_REF_RE = re.compile(r"guid:\s*([0-9a-fA-F]{32})")


def read_meta_guid(meta_path: str) -> str:
    if not os.path.isfile(meta_path):
        raise FileNotFoundError(f"Missing .meta file: {meta_path}")
    text = open(meta_path, "r", encoding="utf-8", errors="replace").read()
    m = GUID_RE.search(text)
    if not m:
        raise ValueError(f"No valid 32-hex guid found in: {meta_path}")
    return m.group(1).lower()


def collect_assets(project_root: str, asset_paths: list[str], recurse_folders: bool) -> list[str]:
    result = []
    seen = set()
    for raw in asset_paths:
        norm = raw.replace("\\", "/").strip("/")
        if not norm.startswith("Assets/"):
            raise ValueError(f"Only Assets/ paths are allowed (excludes Packages/): {raw}")
        full = os.path.join(project_root, norm.replace("/", os.sep))
        if not os.path.exists(full):
            raise FileNotFoundError(f"Asset path not found: {full}")
        if norm not in seen:
            seen.add(norm)
            result.append(norm)
        if recurse_folders and os.path.isdir(full):
            for dp, dns, fns in os.walk(full):
                dns.sort()
                fns.sort()
                for name in dns + fns:
                    if name.endswith(".meta"):
                        continue
                    sub_full = os.path.join(dp, name)
                    sub_rel = os.path.relpath(sub_full, project_root).replace("\\", "/")
                    if sub_rel not in seen:
                        seen.add(sub_rel)
                        result.append(sub_rel)
    return result


def build_assets_guid_index(project_root: str, scan_dirs: list[str], target_guids: set[str]) -> dict[str, str]:
    """Scan specified Assets/ subdirectories for unresolved GUIDs to catch missing local assets."""
    found: dict[str, str] = {}
    if not target_guids or not scan_dirs:
        return found
    for rel_dir in scan_dirs:
        root_dir = os.path.join(project_root, rel_dir.replace("/", os.sep))
        if not os.path.isdir(root_dir):
            continue
        for dp, _, fns in os.walk(root_dir):
            for fn in fns:
                if not fn.endswith(".meta"):
                    continue
                mp = os.path.join(dp, fn)
                try:
                    head = open(mp, "r", encoding="utf-8", errors="ignore").read(256)
                except OSError:
                    continue
                m = GUID_RE.search(head)
                if m and m.group(1).lower() in target_guids:
                    rel = os.path.relpath(mp[:-5], project_root).replace("\\", "/")
                    found[m.group(1).lower()] = rel
                    if len(found) == len(target_guids):
                        return found
    return found


def export_unitypackage(project_root: str, out_path: str, assets: list[str], scan_missing_dirs: list[str]) -> int:
    bundled: dict[str, str] = {}
    entries: list[tuple[str, str, str, bytes]] = []

    for rel in assets:
        full = os.path.join(project_root, rel.replace("/", os.sep))
        meta_path = full + ".meta"
        meta_bytes = open(meta_path, "rb").read()
        guid = read_meta_guid(meta_path)
        bundled[guid] = rel
        entries.append((guid, rel, full, meta_bytes))

    # Inspect YAML GUID references in bundled text assets (.prefab, .mat, .controller, .anim, .asset)
    external_refs: set[str] = set()
    yaml_exts = {".prefab", ".mat", ".controller", ".anim", ".asset", ".overridecontroller"}
    for guid, rel, full, _ in entries:
        if not os.path.isfile(full):
            continue
        if os.path.splitext(full)[1].lower() not in yaml_exts:
            continue
        raw = open(full, "rb").read()
        if not raw.startswith(b"%YAML"):
            continue
        text = raw.decode("utf-8", errors="ignore")
        refs = sorted(set(g.lower() for g in YAML_GUID_REF_RE.findall(text)))
        print(f"=== GUID refs in {rel} ({len(refs)}) ===")
        for g in refs:
            if g in bundled:
                print(f"  [BUNDLED]  {g} -> {bundled[g]}")
            else:
                external_refs.add(g)
                print(f"  [EXTERNAL] {g}")

    if scan_missing_dirs and external_refs:
        leaked_assets = build_assets_guid_index(project_root, scan_missing_dirs, external_refs)
        if leaked_assets:
            print("\nWARNING: The following referenced GUIDs live in scanned Assets/ dirs but are NOT bundled:")
            for g, rel in leaked_assets.items():
                print(f"  MISSING ASSET: {g} -> {rel}")
            return 2
        print(f"\nOK: None of the {len(external_refs)} external GUIDs exist under {scan_missing_dirs} (expected VPM Packages / built-in).")

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    now = int(time.time())
    with tarfile.open(out_path, "w:gz", format=tarfile.USTAR_FORMAT) as tf:
        for guid, rel, full, meta_bytes in entries:
            di = tarfile.TarInfo(name=guid)
            di.type = tarfile.DIRTYPE
            di.mode = 0o755
            di.mtime = now
            tf.addfile(di)

            pn_bytes = rel.encode("utf-8")
            ti_pn = tarfile.TarInfo(name=f"{guid}/pathname")
            ti_pn.size = len(pn_bytes)
            ti_pn.mode = 0o644
            ti_pn.mtime = now
            tf.addfile(ti_pn, io.BytesIO(pn_bytes))

            ti_meta = tarfile.TarInfo(name=f"{guid}/asset.meta")
            ti_meta.size = len(meta_bytes)
            ti_meta.mode = 0o644
            ti_meta.mtime = now
            tf.addfile(ti_meta, io.BytesIO(meta_bytes))

            if os.path.isfile(full):
                asset_bytes = open(full, "rb").read()
                ti_asset = tarfile.TarInfo(name=f"{guid}/asset")
                ti_asset.size = len(asset_bytes)
                ti_asset.mode = 0o644
                ti_asset.mtime = now
                tf.addfile(ti_asset, io.BytesIO(asset_bytes))

    # Read-back verification
    pkg_size = os.path.getsize(out_path)
    print(f"\n=== Exported {out_path} ({pkg_size / 1024:.1f} KB / {pkg_size / 1024 / 1024:.2f} MB) ===")
    with tarfile.open(out_path, "r:gz") as tf:
        for mem in tf.getmembers():
            extra = ""
            if mem.name.endswith("/pathname"):
                extra = " => " + tf.extractfile(mem).read().decode("utf-8")
            print(f"  {mem.name:<46} {mem.size:>9} B{extra}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a Unity .unitypackage offline without touching Unity Editor.")
    parser.add_argument("--project", required=True, help="Unity project root containing Assets/")
    parser.add_argument("--out", required=True, help="Output .unitypackage path (keep outside Assets/)")
    parser.add_argument("--assets", nargs="+", required=True, help="Unity Assets/... paths (files or folders)")
    parser.add_argument("--recurse", action="store_true", help="Recursively include files inside folder paths")
    parser.add_argument("--scan-missing-dir", nargs="*", default=[], help="Assets/... subdirs (e.g. source avatar folder) to scan for unbundled local GUIDs")
    args = parser.parse_args()

    assets = collect_assets(args.project, args.assets, args.recurse)
    return export_unitypackage(args.project, args.out, assets, scan_missing_dirs=args.scan_missing_dir)


if __name__ == "__main__":
    sys.exit(main())
