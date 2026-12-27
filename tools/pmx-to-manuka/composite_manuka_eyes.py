#!/usr/bin/env python3
"""
Composite Fengtang starry iris + double highlight layers cleanly onto Manuka_face.png
at exact detected iris UV bounding boxes (preserving Manuka skin, blush, lashes, mouth,
and all 473 facial blendshapes). Outputs an isolated copy Manuka_face_fengtang.png.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageEnhance, ImageFilter


def find_iris_bbox(non_bg: np.ndarray, x0: int, y0: int, x1: int, y1: int) -> tuple[int, int, int, int]:
    sub = non_bg[y0:y1, x0:x1]
    ys, xs = np.where(sub)
    if len(xs) == 0:
        raise RuntimeError(f"Iris region empty in [{x0}:{x1}, {y0}:{y1}]")
    return (int(x0 + xs.min()), int(y0 + ys.min()), int(x0 + xs.max() + 1), int(y0 + ys.max() + 1))


def build_fengtang_iris_composite(tex_dir: Path, size: tuple[int, int], mirror_hi: bool = False) -> Image.Image:
    """
    Combine eye_011_d.png + eye_011_Hi01.png + eye_011_Hi02.png into a crisp RGBA iris
    tightly cropped to its oval silhouette and resized cleanly to target size.
    """
    d_im = Image.open(tex_dir / "eye_011_d.png").convert("RGBA")
    hi1_im = Image.open(tex_dir / "eye_011_Hi01.png").convert("RGBA")
    hi2_im = Image.open(tex_dir / "eye_011_Hi02.png").convert("RGBA")

    # Crop eye_011_d tightly to non-black iris oval (keep 2px dark rim)
    d_arr = np.asarray(d_im)
    lum = d_arr[:, :, :3].max(axis=-1)
    ys, xs = np.where(lum > 8)
    bx0, by0, bx1, by1 = int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)

    # Composite Hi01 and Hi02 over eye_011_d BEFORE cropping so highlight UV alignment is 100% original!
    comp = d_im.copy()
    # Slightly brighten iris midtones/glow to shine vibrantly under Unity lilToon like Manuka's eyes
    rgb = ImageEnhance.Brightness(comp.convert("RGB")).enhance(1.16)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.06)
    rgb = ImageEnhance.Color(rgb).enhance(1.12)
    comp = Image.merge("RGBA", (*rgb.split(), comp.split()[3]))

    # Soft blend Hi02 (upper specular sheen) at 55% opacity
    hi2_use = hi2_im.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if mirror_hi else hi2_im
    hi2_a = hi2_use.split()[3].point(lambda a: int(a * 0.55))
    hi2_use.putalpha(hi2_a)
    comp = Image.alpha_composite(comp, hi2_use)

    # Crisp blend Hi01 (pink/cyan/yellow sparkle highlights) at 95% opacity
    hi1_use = hi1_im.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if mirror_hi else hi1_im
    hi1_a = hi1_use.split()[3].point(lambda a: int(a * 0.95))
    hi1_use.putalpha(hi1_a)
    comp = Image.alpha_composite(comp, hi1_use)

    # Crop to iris oval & build clean feathered oval mask matching the original iris boundary
    crop = comp.crop((bx0, by0, bx1, by1)).resize(size, Image.Resampling.LANCZOS)

    # Make crisp elliptical mask matching Manuka's iris circle with 3px anti-aliased edge
    tw, th = size
    yy, xx = np.mgrid[0:th, 0:tw]
    nx = (xx - (tw - 1) * 0.5) / (tw * 0.5)
    ny = (yy - (th - 1) * 0.5) / (th * 0.5)
    r = np.sqrt(nx * nx + ny * ny)
    # Full opacity inside r <= 0.96, smooth falloff to 0 at r = 1.00
    alpha = np.clip((1.00 - r) / 0.04, 0.0, 1.0)
    mask = Image.fromarray((alpha * 255).astype(np.uint8), mode="L")
    crop.putalpha(mask)
    return crop


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manuka-face", required=True, help="Source Manuka_face.png")
    parser.add_argument("--ft-tex-dir", required=True, help="Decoded Fengtang textures dir")
    parser.add_argument("--out", required=True, help="Output Manuka_face_fengtang.png")
    args = parser.parse_args()

    face_im = Image.open(args.manuka_face).convert("RGBA")
    w, h = face_im.size
    arr = np.asarray(face_im)
    non_bg = (arr[:, :, 3] > 20) & ~((arr[:, :, 0] > 250) & (arr[:, :, 1] > 250) & (arr[:, :, 2] > 250))

    tex_dir = Path(args.ft_tex_dir)
    out_im = face_im.copy()

    # Detect exact pixel boxes of both main irises (Big_L / Big_R) and Manuka's 3D pupil meshes (Small_L / Small_R)
    b_l = find_iris_bbox(non_bg, int(w * 0.01), int(h * 0.01), int(w * 0.245), int(h * 0.265))
    b_r = find_iris_bbox(non_bg, int(w * 0.748), int(h * 0.01), int(w * 0.99), int(h * 0.265))
    s_l = find_iris_bbox(non_bg, int(w * 0.248), int(h * 0.185), int(w * 0.312), int(h * 0.300))
    s_r = find_iris_bbox(non_bg, int(w * 0.686), int(h * 0.185), int(w * 0.752), int(h * 0.300))
    print(f"[EyeUV] Big_L={b_l}, Big_R={b_r}, Small_L(3D pupil)={s_l}, Small_R(3D pupil)={s_r}")

    # Paste composited Fengtang starry irises ONLY over the two main irises (Big_L / Big_R)!
    # DO NOT paste a full iris onto Small_L/Small_R — those UVs belong to Manuka's separate 3D pupil
    # overlay mesh (hidden via eye_pupil_x=100; pasting an iris there causes double-pupil artifacts!).
    for box, mirror in ((b_l, False), (b_r, False)):
        bw, bh = box[2] - box[0], box[3] - box[1]
        pad = 2
        iris = build_fengtang_iris_composite(tex_dir, (bw + pad * 2, bh + pad * 2), mirror_hi=mirror)
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        layer.paste(iris, (box[0] - pad, box[1] - pad))
        out_im = Image.alpha_composite(out_im, layer)

    # For Small_L/Small_R (Manuka's 3D pupil mesh): fill with flat matching Fengtang diamond-cyan tint
    # as a clean fallback even if eye_pupil_x is ever temporarily 0 (no mini double-eye!).
    for box in (s_l, s_r):
        bw, bh = box[2] - box[0], box[3] - box[1]
        yy, xx = np.mgrid[0:bh, 0:bw]
        nx = (xx - (bw - 1) * 0.5) / (bw * 0.5)
        ny = (yy - (bh - 1) * 0.5) / (bh * 0.5)
        r = np.sqrt(nx * nx + ny * ny)
        a = np.clip((1.0 - r) / 0.08, 0.0, 1.0)
        # Soft dark navy-cyan matching the center of Fengtang's diamond pupil
        patch = np.zeros((bh, bw, 4), dtype=np.uint8)
        patch[:, :, 0] = 35
        patch[:, :, 1] = 170
        patch[:, :, 2] = 195
        patch[:, :, 3] = (a * 255).astype(np.uint8)
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        layer.paste(Image.fromarray(patch, "RGBA"), (box[0], box[1]))
        out_im = Image.alpha_composite(out_im, layer)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_im.save(out_path)
    print(f"[EyeComposite] Saved: {out_path}")

    # Save cropped top strip preview for quick visual verification
    preview_path = out_path.parent / (out_path.stem + "_preview.png")
    out_im.crop((0, 0, w, int(h * 0.32))).save(preview_path)
    print(f"[EyeComposite] Preview: {preview_path}")


if __name__ == "__main__":
    main()
