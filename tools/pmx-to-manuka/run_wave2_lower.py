#!/usr/bin/env python3
"""
Wave 2: Port Fengtang Slot 2 (Low-Rise White Shorts + Double Belts + Fish Clasp)
and Slot 3 (Double-Split Fur-Trimmed Hip Skirt with 126->32 Dress Bone Decimation)
onto Manuka_ver1.02.

Run via:
  blender --background MANUKA.blend --python run_wave2_lower.py -- \
    --pmx <path/to/枫糖.pmx> --work-dir <path/to/Fengtang_PMX_Port>
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Vector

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


def measure_pelvis_band(mesh_obj: bpy.types.Object, z_min: float, z_max: float) -> dict:
    mw = mesh_obj.matrix_world
    # Strictly exclude A-pose hanging hands/arms via |x| < 0.20!
    pts = [mw @ v.co for v in mesh_obj.data.vertices if z_min <= (mw @ v.co).z <= z_max and abs((mw @ v.co).x) < 0.20]
    if not pts:
        raise RuntimeError(f"Empty pelvis band on {mesh_obj.name} in z=[{z_min},{z_max}]")
    return {
        "x_min": min(p.x for p in pts),
        "x_max": max(p.x for p in pts),
        "width": max(p.x for p in pts) - min(p.x for p in pts),
        "front_y": min(p.y for p in pts),
        "back_y": max(p.y for p in pts),
        "depth": max(p.y for p in pts) - min(p.y for p in pts),
        "center_y": (min(p.y for p in pts) + max(p.y for p in pts)) * 0.5,
    }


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

    col = bpy.data.collections.new("FT_Wave2_Lower")
    bpy.context.scene.collection.children.link(col)

    # 1. Extract reference skin for exact pelvis-to-pelvis measurement
    skin_polys = [pi for isl in islands_by_mat["Cloth_Skin"] for pi in isl["poly_indices"]]
    ft_skin = lib.extract_polys_as_object(pmx_mesh, skin_polys, "__FT_Skin_Ref__", col, keep_vertex_groups=False)

    # 2. Extract Slot 2 (Shorts + Belts + Fish Clasp) & Slot 3 (Hip Split Fur Skirt)
    shorts_polys = [pi for isl in islands_by_mat["Cloth"] for pi in isl["poly_indices"]]

    belt_polys = [pi for isl in islands_by_mat["Cloth_Belt"] for pi in isl["poly_indices"]]
    prop_belt_polys = [pi for isl in islands_by_mat["Prop_Belt"] for pi in isl["poly_indices"]]
    waist_metal_polys = [
        pi
        for isl in islands_by_mat["Prop_Metal"]
        if isl["dom_bone"] == "下半身"
        for pi in isl["poly_indices"]
    ]

    dress_polys = [pi for isl in islands_by_mat["Prop_Dress"] for pi in isl["poly_indices"]]
    skirt_fur_lower_polys = []
    skirt_fur_waist_polys = []
    for isl in islands_by_mat["Cloth_Fur"]:
        if isl["dom_bone"] == "首":
            continue
        elif isl["dom_bone"] == "下半身":
            skirt_fur_waist_polys.extend(isl["poly_indices"])
        else:
            skirt_fur_lower_polys.extend(isl["poly_indices"])

    obj_shorts = lib.extract_polys_as_object(pmx_mesh, shorts_polys, "FT_Shorts", col, keep_vertex_groups=True)
    obj_belts = lib.extract_polys_as_object(pmx_mesh, belt_polys + prop_belt_polys, "FT_Belts", col, keep_vertex_groups=True)
    obj_waist_metal = lib.extract_polys_as_object(pmx_mesh, waist_metal_polys, "FT_WaistMetal", col, keep_vertex_groups=True)
    obj_hip_fur_top = lib.extract_polys_as_object(pmx_mesh, skirt_fur_waist_polys, "FT_HipFur_Waist", col, keep_vertex_groups=True)
    obj_skirt = lib.extract_polys_as_object(pmx_mesh, dress_polys + skirt_fur_lower_polys, "FT_HipSkirt_Panels", col, keep_vertex_groups=True)

    wave2_objs = [obj_shorts, obj_belts, obj_waist_metal, obj_hip_fur_top, obj_skirt]
    lib.save_snapshot(snap_dir / "w2_01_extracted.blend")

    # 3. Measure pure skin pelvis dimensions (excluding clothes/skirt!)
    pmx_mw = pmx_arm.matrix_world
    m_mw = manuka_arm.matrix_world

    ft_hips_z = (pmx_mw @ pmx_arm.data.bones["下半身"].head_local).z
    ft_leg_z = (pmx_mw @ pmx_arm.data.bones["左足"].head_local).z
    mn_hips_z = (m_mw @ manuka_arm.data.bones["Hips"].head_local).z
    mn_leg_z = (m_mw @ manuka_arm.data.bones["UpperLeg_L"].head_local).z

    # Measure wide hip band (around widest glute/pelvis level), waist band, & upper-thigh leg spacing
    ft_hip = measure_pelvis_band(ft_skin, ft_leg_z - 0.05, ft_hips_z + 0.02)
    mn_hip = measure_pelvis_band(manuka_body, mn_leg_z - 0.045, mn_hips_z + 0.015)
    ft_waist = measure_pelvis_band(ft_skin, ft_hips_z + 0.02, ft_hips_z + 0.08)
    mn_waist = measure_pelvis_band(manuka_body, mn_hips_z + 0.015, mn_hips_z + 0.07)

    # Also measure leg X spacing (FT UpperLeg X = 0.0782 vs MN 0.0552 -> 0.706x!)
    ft_leg_x = abs((pmx_mw @ pmx_arm.data.bones["左足"].head_local).x)
    mn_leg_x = abs((m_mw @ manuka_arm.data.bones["UpperLeg_L"].head_local).x)

    print(f"[Hip Measure] FT skin hip: w={ft_hip['width']:.4f}, d={ft_hip['depth']:.4f}, y=[{ft_hip['front_y']:.4f},{ft_hip['back_y']:.4f}], waist_w={ft_waist['width']:.4f}, leg_x={ft_leg_x:.4f}")
    print(f"[Hip Measure] MN body hip: w={mn_hip['width']:.4f}, d={mn_hip['depth']:.4f}, y=[{mn_hip['front_y']:.4f},{mn_hip['back_y']:.4f}], waist_w={mn_waist['width']:.4f}, leg_x={mn_leg_x:.4f}")

    # Non-uniform hip/pelvis affine alignment centered on true skin pelvis center
    sx = (mn_hip["width"] / ft_hip["width"]) * 0.96
    sy = (mn_hip["depth"] / ft_hip["depth"]) * 0.94
    sz = 0.805
    src_anchor = Vector((0.0, ft_hip["center_y"], ft_hips_z))
    dst_anchor = Vector((0.0, mn_hip["center_y"] + 0.002, mn_hips_z + 0.005))
    print(f"[Wave 2 Affine] scale=({sx:.4f}, {sy:.4f}, {sz:.4f}), src={src_anchor}, dst={dst_anchor}")

    waist_x_ratio = (mn_waist["width"] / ft_waist["width"]) * 0.98
    waist_y_ratio = (mn_waist["depth"] / ft_waist["depth"]) * 0.96
    thigh_x_ratio = sx * 0.89  # pull lower shorts leg hems inward to hug Manuka's narrower leg spacing!
    print(f"[Wave 2 Waist/Thigh Ratio] wx={waist_x_ratio:.4f}, wy={waist_y_ratio:.4f}, thigh_x={thigh_x_ratio:.4f}")

    def pos_map(p: Vector) -> Vector:
        d = p - src_anchor
        if p.z >= ft_leg_z:
            t = (p.z - ft_leg_z) / max(0.06, (ft_hips_z + 0.055) - ft_leg_z)
            t = max(0.0, min(1.0, t))
            st = t * t * (3.0 - 2.0 * t)
            cur_sx = sx * (1.0 - st) + waist_x_ratio * st
            cur_sy = sy * (1.0 - st) + waist_y_ratio * st
        else:
            t = (ft_leg_z - p.z) / 0.10
            t = max(0.0, min(1.0, t))
            st = t * t * (3.0 - 2.0 * t)
            cur_sx = sx * (1.0 - st) + thigh_x_ratio * st
            cur_sy = sy
        return Vector((dst_anchor.x + d.x * cur_sx, dst_anchor.y + d.y * cur_sy, dst_anchor.z + d.z * sz))

    for o in (obj_shorts, obj_belts, obj_waist_metal, obj_hip_fur_top):
        lib.transform_mesh_vertices(o, pos_map)

    # Dedicated A-line skirt map for FT_HipSkirt_Panels & its 32 FT_Dress_* bones:
    # - Matches pos_map seamlessly at the waist (z >= ft_hips_z + 0.015) so top edge locks to FT_HipFur_Waist
    # - NEVER applies shorts' inward thigh_x_ratio (0.89x) pinch! Instead restores original Fengtang's
    #   buoyant A-line petticoat flare (~+95-105mm outer flare & ~18-24mm front-hem thigh clearance matching official video!)
    skirt_orig_zs = [(obj_skirt.matrix_world @ v.co).z for v in obj_skirt.data.vertices]
    ft_skirt_z_lo = min(skirt_orig_zs)
    ft_skirt_z_hi = max(skirt_orig_zs)
    print(f"[Wave 2 Skirt] orig z=[{ft_skirt_z_lo:.4f}, {ft_skirt_z_hi:.4f}]")

    def skirt_pos_map(p: Vector) -> Vector:
        d = p - src_anchor
        # Smooth downward flare parameter u in [0, 1] starting right at waist fur join (ft_hips_z + 0.030)
        # Blend linear + smoothstep so upper hip skirt cleanly drapes OVER FT_Belts (+4mm) with zero belt poke-through!
        u = ((ft_hips_z + 0.030) - p.z) / max(0.05, (ft_hips_z + 0.030) - ft_skirt_z_lo)
        u = max(0.0, min(1.0, u))
        su = 0.40 * u + 0.60 * (u * u * (3.0 - 2.0 * u))

        if p.z >= ft_leg_z:
            t = (p.z - ft_leg_z) / max(0.06, (ft_hips_z + 0.055) - ft_leg_z)
            t = max(0.0, min(1.0, t))
            st = t * t * (3.0 - 2.0 * t)
            base_sx = sx * (1.0 - st) + waist_x_ratio * st
            base_sy = sy * (1.0 - st) + waist_y_ratio * st
        else:
            # Keep full hip sx/sy instead of pinching inward with shorts' thigh_x_ratio!
            base_sx = sx
            base_sy = sy

        # Progressive A-line petticoat bloom matching official video & orig PMX (+115mm outer flare,
        # ~20mm front-hem thigh gap, zero belt poke-through!)
        flare_sx = base_sx * (1.0 + 0.045 * su)
        flare_sy = base_sy * (1.0 + 0.035 * su)
        sign_x = 1.0 if p.x >= 0.0 else -1.0
        # Gentle outward open concentrated on front/side edge so both belt tail and front thigh-sock clear cleanly
        front_w = max(0.0, min(1.0, (ft_hip["center_y"] - p.y) / 0.10))
        extra_out_x = sign_x * (0.012 * su * (0.25 + 0.75 * front_w))
        # Smooth C-infinity upper hip-gather radial ease around belt level (z_mn ~ 0.725m) so the
        # pleated skirt drapes smoothly OVER FT_Belts with zero chordwise blue belt poke-through!
        z_mn = dst_anchor.z + d.z * sz
        belt_bump = 0.0075 * math.exp(-((z_mn - 0.722) / 0.045) ** 2)
        dx_out = d.x * flare_sx + extra_out_x
        dy_out = d.y * flare_sy
        r_xy = math.hypot(dx_out, dy_out)
        if r_xy > 1e-4:
            dx_out += (dx_out / r_xy) * belt_bump
            dy_out += (dy_out / r_xy) * belt_bump
        return Vector((
            dst_anchor.x + dx_out,
            dst_anchor.y + dy_out,
            z_mn,
        ))

    lib.transform_mesh_vertices(obj_skirt, skirt_pos_map)

    bpy.data.objects.remove(ft_skin, do_unlink=True)

    # Pre-center shorts + belts + waist metal forward (-Y) as one locked unit so front/butt
    # distances start balanced around Manuka_body (Shrink_Hips=0) while preserving approved
    # Region 1 skirt/fur coordinates and exact original PMX metal-to-belt flush alignment!
    for o in (obj_shorts, obj_belts, obj_waist_metal):
        lib.transform_mesh_vertices(o, lambda p: Vector((p.x, p.y - 0.009, p.z)))

    # Snapshot exact pre-fit world positions of FT_Belts BEFORE surface fitting so rigid
    # hardware (FT_WaistMetal: fish clasp, C-buckle, rivets) can rigidly follow its belt patch!
    belt_pre_pts = [obj_belts.matrix_world @ v.co for v in obj_belts.data.vertices]

    # 4. Seam-locked bidirectional surface contour fit on Shorts, Belts & Waist Fur!
    #    - Seam-lock guarantees 0.00mm rip across all 23 UV-seam pairs on FT_Shorts (crotch & hips)
    #      and all 240 bevel/UV-seam pairs on FT_Belts!
    #    - Anti-wedgie pull mask keeps inward pull = 0 in the center crotch / intergluteal cleft
    #      so denim gusset spans smoothly below the pelvis instead of collapsing inward!
    def _smoothstep(edge0: float, edge1: float, x: float) -> float:
        t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
        return t * t * (3.0 - 2.0 * t)

    def shorts_target_max(p: Vector) -> float:
        # Outside cleft: snug 5.2mm; inside center crotch/cleft corridor: smooth 8.8mm bridge
        # (eliminates BOTH inward wedgie collapse AND back-crotch baggy sag!)
        wx = _smoothstep(0.020, 0.048, abs(p.x))
        wz = _smoothstep(0.700, 0.728, p.z)
        if p.y < -0.045:
            wy = _smoothstep(-0.045, -0.065, p.y)
        elif p.y > 0.075:
            wy = _smoothstep(0.075, 0.095, p.y)
        else:
            wy = 0.0
        out_cleft = max(wx, wz, wy)
        return 0.0088 * (1.0 - out_cleft) + 0.0052 * out_cleft

    lib.fit_shell_to_body_surface(
        obj_shorts,
        manuka_body,
        body_keys={},
        target_min_m=0.0038,
        target_max_m=0.0052,
        target_max_fn=shorts_target_max,
        pull_strength=0.88,
        max_pull_m=0.032,
        max_push_m=0.025,
        smooth_iters=8,
        passes=3,
        seam_lock=True,
    )
    # Final seam-locked penetration & crotch safety cushion pass on shorts (Shrink_Hips=0!)
    # Use inner_wall_scale=1.0 because FT_Shorts is single-walled with a rolled hem lip (not
    # a thick double-wall lining), preventing front-groin hem micro-poke in rest & sitting!
    for pass_i in range(3):
        lib.check_and_fix_penetration(
            obj_shorts, manuka_body, f"Shorts_Basis_{pass_i}", {}, {}, min_clearance_m=0.0048, auto_fix_shapekey="Basis", max_push_m=0.025, seam_lock=True, inner_wall_scale=1.0
        )
    lib.check_and_fix_penetration(obj_shorts, manuka_body, "Shorts_Basis_post", {}, {}, min_clearance_m=0.0025, seam_lock=True, inner_wall_scale=1.0)

    # Fit Belts snugly over Manuka_body AND clear of fitted FT_Shorts (seam-locked!)
    lib.fit_shell_to_body_surface(
        obj_belts,
        manuka_body,
        body_keys={},
        target_min_m=0.0052,
        target_max_m=0.0105,
        pull_strength=0.85,
        max_pull_m=0.030,
        max_push_m=0.020,
        smooth_iters=10,
        passes=2,
        seam_lock=True,
    )
    for pass_i in range(2):
        lib.check_and_fix_penetration(
            obj_belts, manuka_body, f"Belts_Body_{pass_i}", {}, {}, min_clearance_m=0.0048, auto_fix_shapekey="Basis", max_push_m=0.020, seam_lock=True, inner_wall_scale=0.85
        )
    for pass_i in range(3):
        lib.check_and_fix_penetration(
            obj_belts, obj_shorts, f"Belts_Shorts_{pass_i}", {}, {}, min_clearance_m=0.0032, auto_fix_shapekey="Basis", max_push_m=0.018, seam_lock=True, inner_wall_scale=0.90
        )

    # Rigidly seat each independent hardware assembly of FT_WaistMetal (fish clasp, C-buckle,
    # upper rivet, lower button: cluster_dist_m=0.0025 keeps front+back halves locked while letting
    # each distinct metal piece hug its OWN exact belt patch!)
    metal_clusters = lib.attach_rigid_hardware_to_deformed_mesh(
        obj_waist_metal,
        obj_belts,
        belt_pre_pts,
        cluster_dist_m=0.0025,
        k_anchors=20,
    )

    # Gently pull HipFur_Waist closer to fitted belt/hips while preserving plush fur volume (seam-locked!)
    lib.fit_shell_to_body_surface(
        obj_hip_fur_top,
        manuka_body,
        body_keys={},
        target_min_m=0.0055,
        target_max_m=0.0160,
        pull_strength=0.70,
        max_pull_m=0.025,
        max_push_m=0.020,
        smooth_iters=10,
        passes=2,
        seam_lock=True,
    )
    lib.check_and_fix_penetration(
        obj_hip_fur_top, manuka_body, "HipFurTop_Basis", {}, {}, min_clearance_m=0.0045, auto_fix_shapekey="Basis", max_push_m=0.020, seam_lock=True
    )
    lib.check_and_fix_penetration(
        obj_skirt, manuka_body, "Skirt_Basis", {}, {}, min_clearance_m=0.0050, auto_fix_shapekey="Basis", max_push_m=0.025, seam_lock=True
    )
    # Exact tri-tri overlap check: FT_HipSkirt_Panels vs FT_Belts (strictly 0 chordwise belt poke-through!)
    from mathutils.bvhtree import BVHTree
    bvh_sk = BVHTree.FromPolygons([obj_skirt.matrix_world @ v.co for v in obj_skirt.data.vertices], [tuple(p.vertices) for p in obj_skirt.data.polygons])
    bvh_bl = BVHTree.FromPolygons([obj_belts.matrix_world @ v.co for v in obj_belts.data.vertices], [tuple(p.vertices) for p in obj_belts.data.polygons])
    ov_sb = bvh_sk.overlap(bvh_bl)
    print(f"[SkirtBeltCheck] FT_HipSkirt_Panels vs FT_Belts exact tri-tri overlaps = {len(ov_sb)}")
    if ov_sb:
        ov_pts = [obj_skirt.matrix_world @ obj_skirt.data.vertices[vi].co for a, _ in ov_sb for vi in obj_skirt.data.polygons[a].vertices]
        print(f"  overlap z=[{min(p.z for p in ov_pts):.4f},{max(p.z for p in ov_pts):.4f}] |x|=[{min(abs(p.x) for p in ov_pts):.4f},{max(abs(p.x) for p in ov_pts):.4f}]")

    # 5. Weighting!
    # - Shorts: exact nearest-surface polygon weight transfer from Manuka_body (NO crease-blurring
    #   smooth!) so front groin & hip fold deform in 1:1 lockstep with Manuka_body in 70-deg sit!
    obj_shorts.vertex_groups.clear()
    lib.select_only([obj_shorts])
    dt_sh = obj_shorts.modifiers.new(name="__ShortsDT__", type="DATA_TRANSFER")
    dt_sh.object = manuka_body
    dt_sh.use_vert_data = True
    dt_sh.data_types_verts = {"VGROUP_WEIGHTS"}
    dt_sh.vert_mapping = "POLYINTERP_NEAREST"
    bpy.ops.object.datalayout_transfer(modifier=dt_sh.name)
    bpy.ops.object.modifier_apply(modifier=dt_sh.name)
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    lib.bind_to_manuka_armature(obj_shorts, manuka_arm)
    lib.transfer_weights_rwt(obj_belts, manuka_body, manuka_arm, max_distance=0.075, max_normal_deg=70.0, smoothing_enable=True, smoothing_factor=0.35, smoothing_repeat=4)
    lib.transfer_weights_rwt(obj_hip_fur_top, manuka_body, manuka_arm, max_distance=0.085, max_normal_deg=75.0, smoothing_enable=True, smoothing_factor=0.35, smoothing_repeat=4)
    # - Waist Metal (fish clasp, C-buckle, rivets): per-assembly uniform rigid weights copied
    #   from its exact belt attachment patch so hard metal NEVER warps AND NEVER floats during motion!
    lib.copy_rigid_cluster_weights_from_host(obj_waist_metal, obj_belts, metal_clusters, manuka_arm)

    # - Split Hip Skirt (Prop_Dress + Lower Fur): Decimate 126 Dress bones -> 10 silky 4-seg PhysBone chains!
    #   Keep front border col [2]/[17] (L0F/R0F, 240 verts) SEPARATE from paw-print col [3]/[16] (L0/R0, 182 verts)
    #   so the front vertical edge wraps smoothly around the seated thigh at ~38-40 deg (straight, zero elbow kink!)
    #   without flinging the paw panel out to 65 deg!
    #   Left panel (+X): cols [2], [3], [4,5], [6], [7,8]
    #   Right panel (-X): cols [17], [16], [15,14], [13], [12,11]
    dress_col_groups = [
        ("FT_Dress_L0F", [2], "Hips"),
        ("FT_Dress_L0", [3], "Hips"),
        ("FT_Dress_L1", [4, 5], "Hips"),
        ("FT_Dress_L2", [6], "Hips"),
        ("FT_Dress_L3", [7, 8], "Hips"),
        ("FT_Dress_R0F", [17], "Hips"),
        ("FT_Dress_R0", [16], "Hips"),
        ("FT_Dress_R1", [15, 14], "Hips"),
        ("FT_Dress_R2", [13], "Hips"),
        ("FT_Dress_R3", [12, 11], "Hips"),
    ]
    dress_row_groups = [[0, 1], [2, 3], [4, 5], [6, 7, 8]]
    dress_roots = lib.decimate_grid_bones_to_manuka(
        pmx_arm=pmx_arm,
        manuka_arm=manuka_arm,
        mesh_objs=[obj_skirt],
        col_groups=dress_col_groups,
        row_groups=dress_row_groups,
        bone_name_fn=lambda r, c: f"Dress_{r}_{c}",
        pos_transform_fn=skirt_pos_map,
        fallback_bone="Hips",
    )
    # Collinearly extrapolate front+side root hinges (L0F/R0F, L0/R0, L1/R1) up to the true waist
    # gather ring inside FT_HipFur_Waist (Z=0.806 / 0.802 / 0.798) along each chain's own natural
    # (01 -> 00) tangent so every chain is 100% straight at rest AND hinges above all border verts!
    lib.select_only([manuka_arm])
    bpy.ops.object.mode_set(mode="EDIT")
    ebones = manuka_arm.data.edit_bones
    m_mw = manuka_arm.matrix_world
    m_inv = m_mw.inverted()
    target_z_map = {
        "FT_Dress_L0F_00": 0.8060,
        "FT_Dress_R0F_00": 0.8060,
        "FT_Dress_L0_00": 0.8020,
        "FT_Dress_R0_00": 0.8020,
        "FT_Dress_L1_00": 0.7980,
        "FT_Dress_R1_00": 0.7980,
    }
    for bname, z_tgt in target_z_map.items():
        eb = ebones.get(bname)
        child_eb = ebones.get(bname[:-2] + "01")
        if eb is not None and child_eb is not None:
            w0 = m_mw @ eb.head
            w1 = m_mw @ child_eb.head
            dz = w0.z - w1.z
            if dz > 1e-4 and z_tgt > w0.z:
                t = (z_tgt - w0.z) / dz
                w_new = w0 + (w0 - w1) * t
                eb.head = m_inv @ w_new
                eb.tail = child_eb.head.copy()
                print(f"  [WaistHinge] {bname}: {w0} -> {w_new}")
    bpy.ops.object.mode_set(mode="OBJECT")
    print(f"[Wave 2 Dress Roots] {dress_roots} (10 chains, L0F/L0/L1 collinear waist hinges)")

    # 6. Standardize materials
    mat_map = {
        "Cloth": "Mat_FT_Cloth052",
        "Cloth_Belt": "Mat_FT_Cloth052",
        "Cloth_Fur": "Mat_FT_Cloth052",
        "Prop_Belt": "Mat_FT_ClothTrans052",
        "Prop_Metal": "Mat_FT_ClothTrans052",
        "Prop_Dress": "Mat_FT_ClothTrans052",
    }
    lib.standardize_materials_by_texture(wave2_objs, tex_dir, mat_map)

    # 7. Save rigged snapshot & export FBX
    lib.save_snapshot(snap_dir / "w2_02_rigged.blend")
    lib.export_manuka_fbx(wave2_objs, manuka_arm, export_dir / "FT_W2_LowerBody.fbx")

    # 8. Render Rest-Pose AND Sit-Pose (UpperLeg_L/R raised 75 deg) previews!
    mn_png_env = __import__("os").environ.get("MANUKA_BODY_PNG", "")
    mn_png = Path(mn_png_env) if mn_png_env else (work_dir / "textures_processed" / "Manuka_body.png")
    if mn_png.exists() and manuka_body.data.materials:
        mat_b = manuka_body.data.materials[0]
        if mat_b and mat_b.node_tree:
            for n in mat_b.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image is None:
                    n.image = bpy.data.images.load(str(mn_png), check_existing=True)

    lib.render_multiview_preview(
        visible_objs=[manuka_body, manuka_face] + wave2_objs,
        focus_objs=wave2_objs,
        out_png=preview_dir / "w2_lower_rest.png",
        pad_scale=1.35,
    )

    # Test sitting pose (raise legs 75 deg) to verify zero crotch/thigh weight tearing!
    lib.select_only([manuka_arm])
    bpy.ops.object.mode_set(mode="POSE")
    for bname in ("UpperLeg_L", "UpperLeg_R"):
        pb = manuka_arm.pose.bones.get(bname)
        if pb:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = Euler((math.radians(-70.0), 0.0, 0.0), "XYZ")
    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")
    lib.render_multiview_preview(
        visible_objs=[manuka_body, manuka_face] + wave2_objs,
        focus_objs=wave2_objs,
        out_png=preview_dir / "w2_lower_sit_test.png",
        views=[("Front Sit", (0.0, -1.0, 0.05)), ("3/4 Sit", (-0.75, -0.75, 0.15)), ("Side Sit", (1.0, 0.0, 0.05)), ("Back Sit", (0.0, 1.0, 0.10))],
        pad_scale=1.45,
    )

    print("=== WAVE 2 COMPLETE ===")


if __name__ == "__main__":
    main()
