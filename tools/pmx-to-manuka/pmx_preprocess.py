#!/usr/bin/env python3
"""
Reusable PMX 2.0 Asset Inspector & NPR Texture Preprocessor for VRChat (lilToon / Manuka).

Responsibilities:
1. Parse PMX 2.0 binary file (vertices, faces, textures, materials, bones, morphs, rigid bodies)
   and compute welded-topology connected components (islands) + dominant bone per island.
2. Measure source armature landmarks (height, torso/leg ratios, shoulder width, A-pose arm drop angle).
3. Detect 2-channel XY-packed normal maps (B channel mostly 0), reconstruct OpenGL (+Y) Z channel,
   verify handedness via curl integrability test, and strip packed alpha masks.
4. Unpack PBR-style ILM maps (G=Metallic, B=Roughness -> 255-B=Smoothness, A=Baked AO) into
   standalone linear grayscale PNGs for Unity lilToon.
5. Convert RGB face SDF map (if present) into lilToon-compatible RGBA SDF.
6. Emit machine-readable `pmx_manifest.json` and a visual verification contact sheet.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import struct
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw


# ---------------------------------------------------------------------------
# PMX 2.0 Binary Parser
# ---------------------------------------------------------------------------

class PMXReader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0
        self.encoding = "utf-16-le"
        self.add_uv_count = 0
        self.v_idx_size = 2
        self.t_idx_size = 1
        self.m_idx_size = 1
        self.b_idx_size = 2
        self.mo_idx_size = 1
        self.rb_idx_size = 2

    def read(self, n: int) -> bytes:
        chunk = self.data[self.pos : self.pos + n]
        if len(chunk) != n:
            raise EOFError(f"Unexpected EOF at {self.pos}, wanted {n}, got {len(chunk)}")
        self.pos += n
        return chunk

    def unpack(self, fmt: str):
        size = struct.calcsize(fmt)
        return struct.unpack(fmt, self.read(size))

    def read_text(self) -> str:
        (length,) = self.unpack("<i")
        if length <= 0:
            return ""
        return self.read(length).decode(self.encoding, errors="replace")

    def read_idx(self, size: int, unsigned: bool = False) -> int:
        if size == 1:
            fmt = "<B" if unsigned else "<b"
        elif size == 2:
            fmt = "<H" if unsigned else "<h"
        elif size == 4:
            fmt = "<I" if unsigned else "<i"
        else:
            raise ValueError(f"Invalid index size: {size}")
        return self.unpack(fmt)[0]


def parse_pmx(pmx_path: Path) -> dict[str, Any]:
    raw = pmx_path.read_bytes()
    r = PMXReader(raw)
    magic = r.read(4)
    if magic != b"PMX ":
        raise ValueError(f"Not a PMX file: {magic!r}")
    (version,) = r.unpack("<f")
    (globals_count,) = r.unpack("<B")
    globals_bytes = r.read(globals_count)
    r.encoding = "utf-16-le" if globals_bytes[0] == 0 else "utf-8"
    r.add_uv_count = globals_bytes[1]
    r.v_idx_size = globals_bytes[2]
    r.t_idx_size = globals_bytes[3]
    r.m_idx_size = globals_bytes[4]
    r.b_idx_size = globals_bytes[5]
    r.mo_idx_size = globals_bytes[6]
    r.rb_idx_size = globals_bytes[7]

    model_name_jp = r.read_text()
    model_name_en = r.read_text()
    comment_jp = r.read_text()
    comment_en = r.read_text()

    # Vertices
    (v_count,) = r.unpack("<i")
    positions = np.empty((v_count, 3), dtype=np.float32)
    normals = np.empty((v_count, 3), dtype=np.float32)
    uvs = np.empty((v_count, 2), dtype=np.float32)
    dom_bones = np.full(v_count, -1, dtype=np.int32)
    weight_type_counts = Counter()

    for i in range(v_count):
        px, py, pz, nx, ny, nz, u, v = r.unpack("<8f")
        positions[i] = (px, py, pz)
        normals[i] = (nx, ny, nz)
        uvs[i] = (u, v)
        if r.add_uv_count:
            r.read(16 * r.add_uv_count)
        (wtype,) = r.unpack("<B")
        weight_type_counts[wtype] += 1
        if wtype == 0:  # BDEF1
            b0 = r.read_idx(r.b_idx_size)
            dom_bones[i] = b0
        elif wtype == 1:  # BDEF2
            b0 = r.read_idx(r.b_idx_size)
            b1 = r.read_idx(r.b_idx_size)
            (w0,) = r.unpack("<f")
            dom_bones[i] = b0 if w0 >= 0.5 else b1
        elif wtype == 2:  # BDEF4
            bs = [r.read_idx(r.b_idx_size) for _ in range(4)]
            ws = r.unpack("<4f")
            best_idx = int(np.argmax(ws))
            dom_bones[i] = bs[best_idx]
        elif wtype == 3:  # SDEF
            b0 = r.read_idx(r.b_idx_size)
            b1 = r.read_idx(r.b_idx_size)
            (w0,) = r.unpack("<f")
            r.read(36)  # C, R0, R1
            dom_bones[i] = b0 if w0 >= 0.5 else b1
        elif wtype == 4:  # QDEF
            bs = [r.read_idx(r.b_idx_size) for _ in range(4)]
            ws = r.unpack("<4f")
            dom_bones[i] = bs[int(np.argmax(ws))]
        else:
            raise ValueError(f"Unknown weight type {wtype} at vertex {i}")
        r.read(4)  # edge scale

    # Faces
    (idx_count,) = r.unpack("<i")
    tri_count = idx_count // 3
    faces = np.empty((tri_count, 3), dtype=np.int32)
    for i in range(tri_count):
        faces[i] = (
            r.read_idx(r.v_idx_size, unsigned=True),
            r.read_idx(r.v_idx_size, unsigned=True),
            r.read_idx(r.v_idx_size, unsigned=True),
        )

    # Textures
    (tex_count,) = r.unpack("<i")
    textures = [r.read_text() for _ in range(tex_count)]

    # Materials
    (mat_count,) = r.unpack("<i")
    materials = []
    face_offset = 0
    for mi in range(mat_count):
        name_jp = r.read_text()
        name_en = r.read_text()
        diffuse = r.unpack("<4f")
        specular = r.unpack("<3f")
        (spec_power,) = r.unpack("<f")
        ambient = r.unpack("<3f")
        (draw_flags,) = r.unpack("<B")
        edge_color = r.unpack("<4f")
        (edge_size,) = r.unpack("<f")
        tex_idx = r.read_idx(r.t_idx_size)
        sphere_idx = r.read_idx(r.t_idx_size)
        (sphere_mode,) = r.unpack("<B")
        (toon_flag,) = r.unpack("<B")
        toon_idx = r.unpack("<B")[0] if toon_flag == 1 else r.read_idx(r.t_idx_size)
        memo = r.read_text()
        (mat_idx_count,) = r.unpack("<i")
        mat_tri_count = mat_idx_count // 3
        materials.append(
            {
                "index": mi,
                "name_jp": name_jp,
                "name_en": name_en,
                "alpha": round(float(diffuse[3]), 4),
                "double_sided": bool(draw_flags & 0x01),
                "texture": textures[tex_idx] if 0 <= tex_idx < len(textures) else None,
                "sphere_texture": textures[sphere_idx] if 0 <= sphere_idx < len(textures) else None,
                "face_start": face_offset,
                "tri_count": mat_tri_count,
            }
        )
        face_offset += mat_tri_count

    # Bones
    (bone_count,) = r.unpack("<i")
    bones = []
    for bi in range(bone_count):
        b_jp = r.read_text()
        b_en = r.read_text()
        bpos = r.unpack("<3f")
        parent = r.read_idx(r.b_idx_size)
        (layer,) = r.unpack("<i")
        (flags,) = r.unpack("<H")
        if flags & 0x0001:
            r.read_idx(r.b_idx_size)
        else:
            r.read(12)
        if (flags & 0x0100) or (flags & 0x0200):
            r.read_idx(r.b_idx_size)
            r.read(4)
        if flags & 0x0400:
            r.read(12)
        if flags & 0x0800:
            r.read(24)
        if flags & 0x2000:
            r.read(4)
        if flags & 0x0020:  # IK
            r.read_idx(r.b_idx_size)
            r.read(8)
            (link_count,) = r.unpack("<i")
            for _ in range(link_count):
                r.read_idx(r.b_idx_size)
                (has_limit,) = r.unpack("<B")
                if has_limit:
                    r.read(24)
        bones.append(
            {
                "index": bi,
                "name_jp": b_jp,
                "name_en": b_en,
                "pos_mmd": [round(float(x), 5) for x in bpos],
                "pos_m": [round(float(x) * 0.08, 5) for x in bpos],
                "parent": parent,
            }
        )

    bone_names = [b["name_jp"] for b in bones]

    # Compute welded connected islands per material
    for mat in materials:
        fs = mat["face_start"]
        fe = fs + mat["tri_count"]
        m_faces = faces[fs:fe]
        if len(m_faces) == 0:
            mat["islands"] = []
            continue

        # Map each unique vertex index to a quantized spatial weld key (1e-4 MMD units)
        uniq_v = np.unique(m_faces)
        weld_map: dict[tuple[int, int, int], int] = {}
        v_to_w: dict[int, int] = {}
        next_w = 0
        for vi in uniq_v:
            p = positions[vi]
            key = (int(round(p[0] * 10000)), int(round(p[1] * 10000)), int(round(p[2] * 10000)))
            wid = weld_map.get(key)
            if wid is None:
                wid = next_w
                weld_map[key] = wid
                next_w += 1
            v_to_w[int(vi)] = wid

        # Union-Find over welded vertices
        parent_uf = list(range(next_w))

        def find(x: int) -> int:
            while parent_uf[x] != x:
                parent_uf[x] = parent_uf[parent_uf[x]]
                x = parent_uf[x]
            return x

        def union(a: int, b: int):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent_uf[rb] = ra

        for f in m_faces:
            w0, w1, w2 = v_to_w[int(f[0])], v_to_w[int(f[1])], v_to_w[int(f[2])]
            union(w0, w1)
            union(w1, w2)

        comp_tris: dict[int, list[int]] = defaultdict(list)
        for ti, f in enumerate(m_faces):
            root = find(v_to_w[int(f[0])])
            comp_tris[root].append(ti)

        # Sort islands largest first for determinism
        islands_info = []
        for isl_id, (_, t_indices) in enumerate(
            sorted(comp_tris.items(), key=lambda kv: (-len(kv[1]), kv[1][0]))
        ):
            sub_faces = m_faces[t_indices]
            sub_verts = np.unique(sub_faces)
            sub_pos_m = positions[sub_verts] * 0.08
            b_counts = Counter(
                bone_names[int(b)] if 0 <= int(b) < len(bone_names) else "NONE"
                for b in dom_bones[sub_verts]
            )
            top_bones = b_counts.most_common(4)
            # PMX coords: X right(-)/left(+), Y up, Z front(-)/back(+)
            # Blender coords after mmd_tools import (scale 0.08): X_bl = X_mmd*0.08, Y_bl = Z_mmd*0.08, Z_bl = Y_mmd*0.08
            bbox_min = sub_pos_m.min(axis=0).tolist()
            bbox_max = sub_pos_m.max(axis=0).tolist()
            center = sub_pos_m.mean(axis=0).tolist()
            islands_info.append(
                {
                    "island_id": isl_id,
                    "tri_count": len(t_indices),
                    "vert_count": int(len(sub_verts)),
                    "dominant_bones": [[bn, cnt] for bn, cnt in top_bones],
                    "y_m_range": [round(bbox_min[1], 4), round(bbox_max[1], 4)],
                    "x_m_range": [round(bbox_min[0], 4), round(bbox_max[0], 4)],
                    "z_m_range": [round(bbox_min[2], 4), round(bbox_max[2], 4)],
                    "center_m_xyz_mmd": [round(c, 4) for c in center],
                }
            )
        mat["island_count"] = len(islands_info)
        mat["islands"] = islands_info

    # Armature landmarks
    bone_by_name = {b["name_jp"]: b for b in bones}
    landmark_names = [
        "センター", "下半身", "上半身", "上半身2", "首", "頭",
        "左胸", "右胸", "左肩", "右肩", "左腕", "右腕",
        "左ひじ", "右ひじ", "左手首", "右手首",
        "左足", "右足", "左ひざ", "右ひざ", "左足首", "右足首",
    ]
    landmarks = {
        k: bone_by_name[k]["pos_m"] for k in landmark_names if k in bone_by_name
    }

    apose_deg = 0.0
    if "左腕" in bone_by_name and "左ひじ" in bone_by_name:
        ua = np.array(bone_by_name["左腕"]["pos_m"])
        la = np.array(bone_by_name["左ひじ"]["pos_m"])
        d = la - ua
        horiz = math.hypot(d[0], d[2])
        apose_deg = round(math.degrees(math.atan2(-d[1], horiz)), 3)

    return {
        "pmx_file": str(pmx_path),
        "version": round(float(version), 2),
        "encoding": r.encoding,
        "add_uv_count": r.add_uv_count,
        "model_name_jp": model_name_jp,
        "model_name_en": model_name_en,
        "comment_jp": comment_jp,
        "vertex_count": v_count,
        "tri_count": tri_count,
        "bone_count": bone_count,
        "weight_types": dict(weight_type_counts),
        "apose_arm_drop_deg": apose_deg,
        "landmarks_m_mmd_axes": landmarks,
        "textures": textures,
        "materials": materials,
    }


# ---------------------------------------------------------------------------
# Texture Decoding & Verification
# ---------------------------------------------------------------------------

def reconstruct_normal_map(src_path: Path, dst_path: Path) -> dict[str, Any]:
    img = Image.open(src_path).convert("RGBA")
    arr = np.asarray(img, dtype=np.float32)
    r_ch = arr[:, :, 0]
    g_ch = arr[:, :, 1]
    b_ch = arr[:, :, 2]

    b_zero_ratio = float(np.mean(b_ch == 0))
    nx = (r_ch / 255.0) * 2.0 - 1.0
    ny = (g_ch / 255.0) * 2.0 - 1.0
    nz_sq = np.maximum(0.0, 1.0 - nx * nx - ny * ny)
    nz = np.sqrt(nz_sq)

    # Curl integrability check: OpenGL (+Y up) vs DirectX (-Y up)
    nz_safe = np.maximum(nz, 0.2)
    px = -nx / nz_safe
    py_gl = +ny / nz_safe
    py_dx = -ny / nz_safe
    dpx_dy = np.diff(px, axis=0)[:, :-1]
    dpy_gl_dx = np.diff(py_gl, axis=1)[:-1, :]
    dpy_dx_dx = np.diff(py_dx, axis=1)[:-1, :]
    curl_gl = float(np.mean(np.abs(dpx_dy - dpy_gl_dx)))
    curl_dx = float(np.mean(np.abs(dpx_dy - dpy_dx_dx)))
    is_opengl = curl_gl <= curl_dx

    b_out = np.clip(np.round((nz * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    g_out = arr[:, :, 1].astype(np.uint8) if is_opengl else (255 - arr[:, :, 1].astype(np.uint8))
    r_out = arr[:, :, 0].astype(np.uint8)

    out_rgb = np.stack([r_out, g_out, b_out], axis=-1)
    Image.fromarray(out_rgb, mode="RGB").save(dst_path)

    return {
        "src": str(src_path),
        "dst": str(dst_path),
        "size": list(img.size),
        "raw_b_zero_ratio": round(b_zero_ratio, 4),
        "reconstructed_nz_mean": round(float(np.mean(nz)), 4),
        "curl_gl": round(curl_gl, 5),
        "curl_dx": round(curl_dx, 5),
        "detected_space": "OpenGL (+Y)" if is_opengl else "DirectX (-Y, flipped G)",
    }


def unpack_ilm_map(src_path: Path, out_dir: Path) -> dict[str, Any]:
    stem = src_path.stem.replace("_ilm", "")
    img = Image.open(src_path).convert("RGBA")
    arr = np.asarray(img, dtype=np.uint8)
    g_metal = arr[:, :, 1]
    b_rough = arr[:, :, 2]
    smooth = (255 - b_rough).astype(np.uint8)
    a_ao = arr[:, :, 3]

    metal_path = out_dir / f"{stem}_metallic.png"
    smooth_path = out_dir / f"{stem}_smoothness.png"
    ao_path = out_dir / f"{stem}_ao.png"

    Image.fromarray(g_metal, mode="L").save(metal_path)
    Image.fromarray(smooth, mode="L").save(smooth_path)
    Image.fromarray(a_ao, mode="L").save(ao_path)

    return {
        "src": str(src_path),
        "metallic": str(metal_path),
        "smoothness": str(smooth_path),
        "ao": str(ao_path),
        "stats": {
            "metallic_max": int(g_metal.max()),
            "metallic_gt10_ratio": round(float(np.mean(g_metal > 10)), 4),
            "smoothness_mean": round(float(smooth.mean()), 2),
            "ao_mean": round(float(a_ao.mean()), 2),
            "ao_min": int(a_ao.min()),
        },
    }


def convert_sdf_for_liltoon(src_path: Path, dst_path: Path) -> dict[str, Any]:
    img = Image.open(src_path).convert("RGB")
    arr = np.asarray(img, dtype=np.uint8)
    rgba = np.empty((arr.shape[0], arr.shape[1], 4), dtype=np.uint8)
    rgba[:, :, 0] = arr[:, :, 0]  # R: SDF threshold
    rgba[:, :, 1] = 0
    rgba[:, :, 2] = arr[:, :, 2]  # B: normal shadow blend zone
    rgba[:, :, 3] = 255           # A: shadow strength
    Image.fromarray(rgba, mode="RGBA").save(dst_path)
    return {"src": str(src_path), "dst": str(dst_path), "size": list(img.size)}


def build_preview_sheet(image_items: list[tuple[str, Path]], out_path: Path):
    if not image_items:
        return
    tile = 320
    pad = 12
    label_h = 26
    cols = 4
    rows = math.ceil(len(image_items) / cols)
    canvas = Image.new("RGB", (cols * (tile + pad) + pad, rows * (tile + label_h + pad) + pad), (32, 34, 40))
    draw = ImageDraw.Draw(canvas)
    for idx, (label, path) in enumerate(image_items):
        r, c = divmod(idx, cols)
        x = pad + c * (tile + pad)
        y = pad + r * (tile + label_h + pad)
        im = Image.open(path).convert("RGB").resize((tile, tile), Image.Resampling.BILINEAR)
        canvas.paste(im, (x, y))
        draw.rectangle([x, y + tile, x + tile, y + tile + label_h], fill=(20, 22, 26))
        draw.text((x + 6, y + tile + 6), label[:38], fill=(235, 240, 245))
    canvas.save(out_path)


def main():
    parser = argparse.ArgumentParser(description="Preprocess PMX 2.0 model and NPR textures for Manuka/VRChat.")
    parser.add_argument("--pmx", required=True, help="Path to source .pmx file")
    parser.add_argument("--out-dir", required=True, help="Output directory for manifest and decoded textures")
    args = parser.parse_args()

    pmx_path = Path(args.pmx).resolve()
    pmx_dir = pmx_path.parent
    out_dir = Path(args.out_dir).resolve()
    tex_out = out_dir / "textures"
    tex_out.mkdir(parents=True, exist_ok=True)

    print(f"[1/4] Parsing PMX: {pmx_path}")
    manifest = parse_pmx(pmx_path)

    print("[2/4] Copying clean diffuse textures...")
    copied_diffuse = []
    src_tex_dir = pmx_dir / "textures"
    if src_tex_dir.exists():
        for p in sorted(src_tex_dir.glob("*.png")):
            dst = tex_out / p.name
            shutil.copy2(p, dst)
            copied_diffuse.append(str(dst))

    print("[3/4] Decoding extra/* normal, ILM, and SDF maps...")
    extra_dir = pmx_dir / "extra"
    normals_report = []
    ilm_report = []
    sdf_report = None
    preview_items: list[tuple[str, Path]] = []

    for name in ("cloth_052_d.png", "clothtrans_052_d.png", "clothtail_052_d.png", "hair_036_d.png"):
        p = tex_out / name
        if p.exists():
            preview_items.append((f"Albedo: {name}", p))

    if extra_dir.exists():
        for p in sorted(extra_dir.glob("*_n.png")):
            dst = tex_out / f"{p.stem}_gl.png"
            rep = reconstruct_normal_map(p, dst)
            normals_report.append(rep)
            preview_items.append((f"NormalGL: {dst.name}", dst))
        for p in sorted(extra_dir.glob("*_ilm.png")):
            rep = unpack_ilm_map(p, tex_out)
            ilm_report.append(rep)
            preview_items.append((f"Metal: {Path(rep['metallic']).name}", Path(rep["metallic"])))
            preview_items.append((f"Smooth: {Path(rep['smoothness']).name}", Path(rep["smoothness"])))
            preview_items.append((f"AO: {Path(rep['ao']).name}", Path(rep["ao"])))
        # Copy extra hair mask explicitly renamed to prevent confusion with diffuse
        extra_hair_mask = extra_dir / "hair_036_d.png"
        if extra_hair_mask.exists():
            dst_hm = tex_out / "hair_036_mask.png"
            shutil.copy2(extra_hair_mask, dst_hm)
        sdf_src = extra_dir / "SDF.png"
        if sdf_src.exists():
            sdf_report = convert_sdf_for_liltoon(sdf_src, tex_out / "SDF_liltoon.png")

    manifest["processed_textures"] = {
        "output_dir": str(tex_out),
        "diffuse": copied_diffuse,
        "normals": normals_report,
        "ilm": ilm_report,
        "sdf": sdf_report,
    }

    manifest_path = out_dir / "pmx_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    preview_path = out_dir / "textures_preview.png"
    build_preview_sheet(preview_items, preview_path)

    print(f"[4/4] Done! Manifest: {manifest_path}")
    print(f"      Preview sheet: {preview_path}")
    print(f"      Vertices={manifest['vertex_count']}, Tris={manifest['tri_count']}, Bones={manifest['bone_count']}, A-pose={manifest['apose_arm_drop_deg']} deg")
    for nr in normals_report:
        print(f"      Normal {Path(nr['dst']).name}: raw_B0={nr['raw_b_zero_ratio']}, nz_mean={nr['reconstructed_nz_mean']}, {nr['detected_space']}")


if __name__ == "__main__":
    main()
