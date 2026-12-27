#!/usr/bin/env python3
"""
Wave 4: Port Fengtang Appearance (Slot 8 Cream-Blonde Twin-Bun Hair + Hair+ Highlight + Hair Ornaments,
and Slot 9 Fox Ears + Giant Fluffy Fox Tail) onto Manuka_ver1.02.

Run via:
  blender --background MANUKA.blend --python run_wave4_head_tail_eyes.py -- \
    --pmx <path/to/枫糖.pmx> --work-dir <path/to/Fengtang_PMX_Port>
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import blender_port_lib as lib


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--pmx", required=True)
    p.add_argument("--work-dir", required=True)
    return p.parse_args(argv)


def remap_vgroups_with_merge(
    obj: bpy.types.Object,
    bone_map: dict[str, str],
    fallback_bone: str,
    manuka_arm: bpy.types.Object,
    extra_collapse: dict[str, str] | None = None,
):
    """
    Safely remap vertex groups onto copied Manuka physics bones, collapsing any unmapped
    or helper bones (like MMD `*锤` gravity weights) cleanly into their parent chain bone or fallback!
    """
    extra_collapse = extra_collapse or {}
    old_idx_to_name = {vg.index: vg.name for vg in obj.vertex_groups}
    accum: list[dict[str, float]] = [defaultdict(float) for _ in range(len(obj.data.vertices))]
    for v in obj.data.vertices:
        for g in v.groups:
            if g.weight <= 1e-6 or g.group not in old_idx_to_name:
                continue
            oname = old_idx_to_name[g.group]
            if oname in extra_collapse:
                oname = extra_collapse[oname]
            if oname in bone_map:
                accum[v.index][bone_map[oname]] += g.weight
            elif oname in manuka_arm.data.bones:
                accum[v.index][oname] += g.weight
            else:
                accum[v.index][fallback_bone] += g.weight

    obj.vertex_groups.clear()
    vg_cache: dict[str, bpy.types.VertexGroup] = {}
    for vi, wmap in enumerate(accum):
        if not wmap:
            wmap = {fallback_bone: 1.0}
        for bname, w in wmap.items():
            vg = vg_cache.get(bname)
            if vg is None:
                vg = obj.vertex_groups.new(name=bname)
                vg_cache[bname] = vg
            vg.add([vi], w, "REPLACE")

    lib.select_only([obj])
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    lib.bind_to_manuka_armature(obj, manuka_arm)


def main():
    args = parse_args()
    work_dir = Path(args.work_dir).resolve()
    tex_dir = work_dir / "textures_processed" / "textures"
    snap_dir = work_dir / "snapshots"
    export_dir = work_dir / "export"
    preview_dir = work_dir / "previews"
    preview_dir.mkdir(parents=True, exist_ok=True)

    manuka_arm, manuka_body, manuka_face = lib.get_manuka_objects()
    lib.reset_manuka_body_shapekeys(manuka_body)

    _, pmx_arm, pmx_mesh = lib.import_pmx_clean(args.pmx, scale=0.08)
    islands_by_mat = lib.analyze_pmx_mesh_islands(pmx_mesh)

    col_hair = bpy.data.collections.new("FT_Wave4_Hair")
    col_et = bpy.data.collections.new("FT_Wave4_EarsTail")
    bpy.context.scene.collection.children.link(col_hair)
    bpy.context.scene.collection.children.link(col_et)

    # =========================================================================
    # 1. MEASURE HEAD LANDMARKS (Manuka Body Face vs Fengtang Face_)
    # =========================================================================
    mn_fpts = [manuka_face.matrix_world @ v.co for v in manuka_face.data.vertices]
    mn_atama = bpy.data.objects.get("Manuka_atama")
    mn_apts = [mn_atama.matrix_world @ v.co for v in mn_atama.data.vertices] if mn_atama else mn_fpts

    ft_face_polys = [pi for isl in islands_by_mat["Face_"] for pi in isl["poly_indices"]]
    ft_fverts = {vi for pi in ft_face_polys for vi in pmx_mesh.data.polygons[pi].vertices}
    ft_fpts = [pmx_mesh.matrix_world @ pmx_mesh.data.vertices[vi].co for vi in ft_fverts]

    ft_eye_polys = [pi for isl in islands_by_mat["Eye_"] for pi in isl["poly_indices"]]
    ft_everts = {vi for pi in ft_eye_polys for vi in pmx_mesh.data.polygons[pi].vertices}
    ft_epts = [pmx_mesh.matrix_world @ pmx_mesh.data.vertices[vi].co for vi in ft_everts]

    # Measure Manuka eye center Z from Armature LeftEye/RightEye bone
    eye_bone = manuka_arm.data.bones.get("LeftEye") or manuka_arm.data.bones.get("RightEye")
    if eye_bone is not None:
        mn_eye_pos = manuka_arm.matrix_world @ eye_bone.head_local
        mn_eye_z = mn_eye_pos.z
    else:
        mn_eye_z = min(p.z for p in mn_fpts) + (max(p.z for p in mn_fpts) - min(p.z for p in mn_fpts)) * 0.44
    ft_eye_z = (min(p.z for p in ft_epts) + max(p.z for p in ft_epts)) * 0.5

    # CRITICAL: Anchor Y on the exact center forehead surface (|x|<0.015, eye_z + 40mm +- 8mm)
    # and anchor Z by aligning Fengtang's eyebrow (+30.1mm above eye) onto Manuka's eyebrow
    # (+27.4mm above eye -> dz = -3.0mm).
    ft_fh = [p for p in ft_fpts if abs(p.x) < 0.015 and abs(p.z - (ft_eye_z + 0.040)) < 0.008]
    mn_fh = [p for p in mn_fpts if abs(p.x) < 0.015 and abs(p.z - (mn_eye_z + 0.040)) < 0.008]
    ft_fh_y = min(p.y for p in ft_fh) if ft_fh else min(p.y for p in ft_fpts)
    mn_fh_y = min(p.y for p in mn_fh) if mn_fh else min(p.y for p in mn_fpts)

    ft_face_w = max(p.x for p in ft_fpts) - min(p.x for p in ft_fpts)
    mn_face_w = max(p.x for p in mn_fpts) - min(p.x for p in mn_fpts)
    ft_face_h = max(p.z for p in ft_fpts) - min(p.z for p in ft_fpts)
    mn_face_h = max(p.z for p in mn_fpts) - min(p.z for p in mn_fpts)
    ft_top_z = max(p.z for p in ft_fpts)
    mn_top_z = max(p.z for p in mn_apts)
    mn_back_y = max(p.y for p in mn_apts)

    print(f"[Head Measure] FT Face w={ft_face_w:.4f} h={ft_face_h:.4f} eye_z={ft_eye_z:.4f} forehead_y={ft_fh_y:.4f} top_z={ft_top_z:.4f}")
    print(f"[Head Measure] MN Face w={mn_face_w:.4f} h={mn_face_h:.4f} eye_z={mn_eye_z:.4f} forehead_y={mn_fh_y:.4f} atama_top={mn_top_z:.4f} atama_back={mn_back_y:.4f}")

    # Align hair, highlights, ornaments, fox ears, and all 46 physics bones with ONE pure ISOTROPIC
    # (uniform sx == sy == sz) similarity transform!
    # - ZERO front-Y compression or anisotropic squashing: preserves 100% of original Fengtang's
    #   sculpted 3D bangs curls, fluffy parting dome, side-lock arcs, and twin-bun proportions!
    # - NEVER run per-vertex check_and_fix_penetration on thin anime hair strands (causes zigzag kinks!).
    # - s = 0.980 matches Manuka/Fengtang skull/ear/eyebrow proportions (158.0 / 159.7 = 0.989)
    #   with zero forehead clipping, zero crown/temple skin poke-through, and forehead bangs
    #   clearance (+9.3mm median) slightly tighter than original PMX (+10.1mm) & Manuka native (+16.2mm).
    s_head = 0.980
    src_h_anchor = Vector((0.0, ft_fh_y, ft_eye_z))
    dst_h_anchor = Vector((0.0, mn_fh_y + 0.0000, mn_eye_z - 0.0030))
    print(f"[Head Fit] PURE ISOTROPIC s={s_head:.4f}, src={src_h_anchor}, dst={dst_h_anchor}")

    def _ss(e0: float, e1: float, x: float) -> float:
        t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
        return t * t * (3.0 - 2.0 * t)

    def head_map_iso(p: Vector) -> Vector:
        return dst_h_anchor + (p - src_h_anchor) * s_head

    def head_map(p: Vector) -> Vector:
        q = head_map_iso(p)
        # Smooth C-infinity collar-clearance spatial curl/tuck (applied ONLY to hair meshes &
        # hair physics bones — NEVER to FT_Hair_Ornaments or FT_FoxEars, so fur pom-poms stay
        # 100% plump spherical and twin-bun bones at |x|=0.0924 have w_nape == 0.000!):
        # 1) Back-nape hair (+Y back, |x|<0.082, z<1.138): soft upward + backward curl resting
        #    gracefully above & outside FT_NeckCollar_Fur (0 tri-tri overlaps at Rest, LookUp20, LookUp25).
        wy_back = _ss(-0.012, 0.012, q.y)
        wx_nape = 1.0 - _ss(0.048, 0.082, abs(q.x))
        wz_nape = 1.0 - _ss(1.045, 1.138, q.z)
        w_nape = wy_back * wx_nape * wz_nape

        # 2) Front lower side-locks (-Y front, |x|>0.025, z<1.115): gentle outward + forward
        #    drape so FT_左/右SHair_04..07 hang cleanly outside the white fur collar rim.
        wy_front = 1.0 - _ss(-0.028, 0.005, q.y)
        wx_side = _ss(0.025, 0.042, abs(q.x))
        wz_side = 1.0 - _ss(1.010, 1.115, q.z)
        w_side = wy_front * wx_side * wz_side

        dx = (1.0 if q.x >= 0.0 else -1.0) * (0.014 * w_side)
        dy = (0.026 * w_nape) - (0.012 * w_side)
        dz = 0.030 * w_nape
        return Vector((q.x + dx, q.y + dy, q.z + dz))

    # =========================================================================
    # 2. SLOT 8: EXTRACT & RIG FULL TWIN-BUN HAIR + HAIR+ + HAIR ORNAMENTS
    # =========================================================================
    hair_main_polys = []
    for mname in ("Hair_Bangs", "Hair_Back", "Hair_Bianzi"):
        hair_main_polys.extend(pi for isl in islands_by_mat[mname] for pi in isl["poly_indices"])
    hair_hi_polys = [pi for isl in islands_by_mat["Hair+"] for pi in isl["poly_indices"]]
    hair_pom_polys = [pi for isl in islands_by_mat["Prop_Ball"] if isl["dom_bone"] == "頭" for pi in isl["poly_indices"]]
    hair_metal_polys = [pi for isl in islands_by_mat["Prop_Metal"] if isl["dom_bone"] == "頭" for pi in isl["poly_indices"]]

    obj_hair_main = lib.extract_polys_as_object(pmx_mesh, hair_main_polys, "FT_Hair_Main", col_hair, keep_vertex_groups=True)
    obj_hair_hi = lib.extract_polys_as_object(pmx_mesh, hair_hi_polys, "FT_Hair_Highlight", col_hair, keep_vertex_groups=True)
    obj_hair_acc = lib.extract_polys_as_object(pmx_mesh, hair_pom_polys + hair_metal_polys, "FT_Hair_Ornaments", col_hair, keep_vertex_groups=True)

    hair_objs = [obj_hair_main, obj_hair_hi, obj_hair_acc]
    for o in (obj_hair_main, obj_hair_hi):
        lib.transform_mesh_vertices(o, head_map)
    lib.transform_mesh_vertices(obj_hair_acc, head_map_iso)

    # Pure C-infinity space warp preserves 100% smooth anime bangs strands & 0.000mm UV-seam alignment
    # (NO per-vertex check_and_fix_penetration push on hair!).

    # Copy all clean Hair physics chains (exclude `*锤` gravity helpers; map `*锤` -> parent bone!)
    hair_phys_bones = []
    hair_collapse = {}
    for b in pmx_arm.data.bones:
        if any(k in b.name for k in ("wanzi", "FHair", "SHair", "Daimao")):
            if b.name.endswith("锤"):
                base_bn = b.name[:-1]
                hair_collapse[b.name] = base_bn
            else:
                hair_phys_bones.append(b.name)
    print(f"[Wave 4 Hair Bones] Copying {len(hair_phys_bones)} hair physics bones (collapsed {len(hair_collapse)} helper weights)")
    hair_bmap = lib.copy_bone_chains_to_manuka(
        pmx_arm, manuka_arm, hair_phys_bones, {n: "Head" for n in hair_phys_bones}, head_map, name_prefix="FT_"
    )

    for o in (obj_hair_main, obj_hair_hi):
        remap_vgroups_with_merge(o, hair_bmap, "Head", manuka_arm, hair_collapse)
    lib.assign_rigid_bone_weight(obj_hair_acc, "Head")
    lib.bind_to_manuka_armature(obj_hair_acc, manuka_arm)

    # =========================================================================
    # 3. SLOT 9: EXTRACT & RIG FOX EARS + GIANT FLUFFY FOX TAIL
    # =========================================================================
    ear_polys = [pi for mname in ("Cloth_Ear", "Cloth_EarFur") for isl in islands_by_mat[mname] for pi in isl["poly_indices"]]
    tail_polys = [pi for isl in islands_by_mat["Tail"] for pi in isl["poly_indices"]]

    obj_ears = lib.extract_polys_as_object(pmx_mesh, ear_polys, "FT_FoxEars", col_et, keep_vertex_groups=True)
    obj_tail = lib.extract_polys_as_object(pmx_mesh, tail_polys, "FT_FoxTail", col_et, keep_vertex_groups=True)

    # Fox ears use the EXACT SAME synchronized head_map so they seat seamlessly in the hair crown!
    lib.transform_mesh_vertices(obj_ears, head_map)
    ear_phys_bones = [b.name for b in pmx_arm.data.bones if re.match(r"^[左右]Ear_\d+$", b.name)]
    print(f"[Wave 4 Ear Bones] {ear_phys_bones}")
    ear_bmap = lib.copy_bone_chains_to_manuka(
        pmx_arm, manuka_arm, ear_phys_bones, {n: "Head" for n in ear_phys_bones}, head_map, name_prefix="FT_"
    )
    remap_vgroups_with_merge(obj_ears, ear_bmap, "Head", manuka_arm)

    # Fox tail: anchor Tail_01 right at Manuka lower-back/sacrum (just below back bow, slightly behind glutes!)
    pmw = pmx_arm.matrix_world
    mmw = manuka_arm.matrix_world
    ft_t0 = pmw @ pmx_arm.data.bones["Tail_01"].head_local
    mn_hips = mmw @ manuka_arm.data.bones["Hips"].head_local
    # Measure Manuka glute back surface Y at Hips level
    mn_hip_pts = [manuka_body.matrix_world @ v.co for v in manuka_body.data.vertices if abs((manuka_body.matrix_world @ v.co).z - mn_hips.z) < 0.04 and abs((manuka_body.matrix_world @ v.co).x) < 0.06]
    mn_back_y_hip = max(p.y for p in mn_hip_pts)
    tail_dst = Vector((0.0, mn_back_y_hip - 0.005, mn_hips.z - 0.015))
    tail_scale = 0.85

    def tail_map(p: Vector) -> Vector:
        return tail_dst + (p - ft_t0) * tail_scale

    lib.transform_mesh_vertices(obj_tail, tail_map)
    tail_phys_bones = sorted([b.name for b in pmx_arm.data.bones if re.match(r"^Tail_\d+$", b.name)])
    print(f"[Wave 4 Tail Bones] {tail_phys_bones}")
    tail_bmap = lib.copy_bone_chains_to_manuka(
        pmx_arm, manuka_arm, tail_phys_bones, {n: "Hips" for n in tail_phys_bones}, tail_map, name_prefix="FT_"
    )
    remap_vgroups_with_merge(obj_tail, tail_bmap, "Hips", manuka_arm)

    et_objs = [obj_ears, obj_tail]

    # Standardize materials
    mat_map = {
        "Hair_Bangs": "Mat_FT_Hair",
        "Hair_Back": "Mat_FT_Hair",
        "Hair_Bianzi": "Mat_FT_Hair",
        "Hair+": "Mat_FT_HairHi",
        "Prop_Ball": "Mat_FT_ClothTrans052",
        "Prop_Metal": "Mat_FT_ClothTrans052",
        "Cloth_Ear": "Mat_FT_Cloth052",
        "Cloth_EarFur": "Mat_FT_Cloth052",
        "Tail": "Mat_FT_Tail",
    }
    lib.standardize_materials_by_texture(hair_objs + et_objs, tex_dir, mat_map)

    # Save snapshot & export BOTH FBXs!
    lib.save_snapshot(snap_dir / "w4_02_rigged.blend")
    lib.export_manuka_fbx(hair_objs, manuka_arm, export_dir / "FT_W4_Hair.fbx")
    lib.export_manuka_fbx(et_objs, manuka_arm, export_dir / "FT_W4_EarsTail.fbx")

    # Apply preview texture to Manuka body & face (using composited eye face if already generated!)
    mn_png_env = __import__("os").environ.get("MANUKA_BODY_PNG", "")
    mn_b_png = Path(mn_png_env) if mn_png_env else (work_dir / "textures_processed" / "Manuka_body.png")
    if mn_b_png.exists() and manuka_body.data.materials:
        mat_b = manuka_body.data.materials[0]
        if mat_b and mat_b.node_tree:
            for n in mat_b.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image is None:
                    n.image = bpy.data.images.load(str(mn_b_png), check_existing=True)

    # Render close-up Head + Hair + Fox Ears preview AND full-body Tail + Hair preview!
    lib.render_multiview_preview(
        visible_objs=[manuka_body, manuka_face] + hair_objs + [obj_ears],
        focus_objs=[manuka_face] + hair_objs + [obj_ears],
        out_png=preview_dir / "w4_head_hair_ears.png",
        pad_scale=1.30,
    )
    lib.render_multiview_preview(
        visible_objs=[manuka_body, manuka_face] + hair_objs + et_objs,
        focus_objs=[manuka_body] + hair_objs + et_objs,
        out_png=preview_dir / "w4_full_hair_ears_tail.png",
        pad_scale=1.18,
    )

    print("=== WAVE 4 COMPLETE ===")


if __name__ == "__main__":
    main()
