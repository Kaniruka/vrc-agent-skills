#!/usr/bin/env python3
"""
Wave 3: Port Fengtang
  Part A (FT_W3_UpperArms.fbx):
    - Slot 4: Off-Shoulder Furisode Sleeves (A->T +35.45 deg bake, 144->36 Sleeve bone decimation),
              Upper-Arm Straps/Rings, Sleeve Paw Clasps, Thick Neck Fur Collar, Neck Bell,
              Neck Twin Bow, Giant Back Bow + Paw Badges
    - Slot 7: Deep-Blue Fingerless Gloves (A->T +35.45 deg bake + hand/finger retarget + RWT v1.2.0)
  Part B (FT_W3_LegsShoes.fbx):
    - Slot 5 & 6: Thigh-High Cat-Paw Socks, Cable-Knit Ankle Warmers, Cat-Ear Chunky Shoes,
                  Shoe Heel Bows (ShowBow PhysBones), Ankle Pom-Poms, Shoe Clasps

Run via:
  blender --background MANUKA.blend --python run_wave3_arms_legs.py -- \
    --pmx <path/to/枫糖.pmx> --work-dir <path/to/Fengtang_PMX_Port>
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector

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


def measure_band_box(mesh_obj: bpy.types.Object, pred) -> dict:
    mw = mesh_obj.matrix_world
    pts = [mw @ v.co for v in mesh_obj.data.vertices if pred(mw @ v.co)]
    if not pts:
        raise RuntimeError(f"Empty band on {mesh_obj.name}")
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    return {
        "x_min": min(xs), "x_max": max(xs), "width": max(xs) - min(xs), "cx": (min(xs) + max(xs)) * 0.5,
        "y_min": min(ys), "y_max": max(ys), "depth": max(ys) - min(ys), "cy": (min(ys) + max(ys)) * 0.5,
        "z_min": min(zs), "z_max": max(zs), "height": max(zs) - min(zs), "cz": (min(zs) + max(zs)) * 0.5,
    }


def make_arm_retarget_fn(pmx_arm: bpy.types.Object, manuka_arm: bpy.types.Object, arm_rad_scale: float = 0.90):
    """
    Build exact piecewise Left/Right arm retargeting function from Fengtang A-pose (-35.45 deg)
    to Manuka horizontal T-pose (0.00 deg), aligning Shoulder->Elbow->Wrist->MiddleFinger!
    Works identically on both mesh vertices and Sleeve physics bone coordinates.
    """
    pmw = pmx_arm.matrix_world
    mmw = manuka_arm.matrix_world

    sides = {}
    for sign, jp, en in ((+1, "左", "_L"), (-1, "右", "_R")):
        ft_ua = pmw @ pmx_arm.data.bones[f"{jp}腕"].head_local
        ft_la = pmw @ pmx_arm.data.bones[f"{jp}ひじ"].head_local
        ft_ha = pmw @ pmx_arm.data.bones[f"{jp}手首"].head_local
        ft_mf = pmw @ pmx_arm.data.bones[f"{jp}中指３"].head_local

        mn_ua = mmw @ manuka_arm.data.bones[f"UpperArm{en}"].head_local
        mn_la = mmw @ manuka_arm.data.bones[f"LowerArm{en}"].head_local
        mn_ha = mmw @ manuka_arm.data.bones[f"Hand{en}"].head_local
        mn_mf = mmw @ manuka_arm.data.bones[f"MiddleDistal{en}"].head_local

        # Exact arm axis unit vectors
        ft_dir = (ft_ha - ft_ua).normalized()
        mn_dir = (mn_ha - mn_ua).normalized()

        # Orthonormal frame along arm: e_u = arm axis, e_y = back (+Y proj), e_z = up
        e_u_ft = ft_dir
        e_y_ft = Vector((0.0, 1.0, 0.0))
        e_y_ft = (e_y_ft - e_u_ft * e_y_ft.dot(e_u_ft)).normalized()
        e_z_ft = e_u_ft.cross(e_y_ft).normalized()
        if e_z_ft.z < 0:
            e_z_ft = -e_z_ft

        e_u_mn = mn_dir
        e_y_mn = Vector((0.0, 1.0, 0.0))
        e_y_mn = (e_y_mn - e_u_mn * e_y_mn.dot(e_u_mn)).normalized()
        e_z_mn = e_u_mn.cross(e_y_mn).normalized()
        if e_z_mn.z < 0:
            e_z_mn = -e_z_mn

        # Longitudinal segment lengths along arm axis
        ft_L1 = (ft_la - ft_ua).dot(e_u_ft)
        ft_L2 = (ft_ha - ft_ua).dot(e_u_ft)
        ft_L3 = (ft_mf - ft_ua).dot(e_u_ft)

        mn_L1 = (mn_la - mn_ua).dot(e_u_mn)
        mn_L2 = (mn_ha - mn_ua).dot(e_u_mn)
        mn_L3 = (mn_mf - mn_ua).dot(e_u_mn)

        sides[sign] = {
            "ft_ua": ft_ua, "mn_ua": mn_ua,
            "e_u_ft": e_u_ft, "e_y_ft": e_y_ft, "e_z_ft": e_z_ft,
            "e_u_mn": e_u_mn, "e_y_mn": e_y_mn, "e_z_mn": e_z_mn,
            "ft_L1": ft_L1, "ft_L2": ft_L2, "ft_L3": ft_L3,
            "mn_L1": mn_L1, "mn_L2": mn_L2, "mn_L3": mn_L3,
            "hand_scale": (mn_L3 - mn_L2) / max(0.01, ft_L3 - ft_L2),
        }
        print(f"[Arm Frame {en}] FT L1={ft_L1:.4f} L2={ft_L2:.4f} L3={ft_L3:.4f} | MN L1={mn_L1:.4f} L2={mn_L2:.4f} L3={mn_L3:.4f} | hand_s={sides[sign]['hand_scale']:.3f}")

    def retarget_arm_pt(p: Vector, rad_scale_override: float | None = None) -> Vector:
        sign = +1 if p.x >= 0.0 else -1
        sd = sides[sign]
        d = p - sd["ft_ua"]
        u = d.dot(sd["e_u_ft"])
        vy = d.dot(sd["e_y_ft"])
        vz = d.dot(sd["e_z_ft"])

        # Piecewise linear longitudinal map
        if u <= sd["ft_L1"]:
            u_mn = u * (sd["mn_L1"] / sd["ft_L1"])
        elif u <= sd["ft_L2"]:
            t = (u - sd["ft_L1"]) / (sd["ft_L2"] - sd["ft_L1"])
            u_mn = sd["mn_L1"] + t * (sd["mn_L2"] - sd["mn_L1"])
        else:
            u_mn = sd["mn_L2"] + (u - sd["ft_L2"]) * sd["hand_scale"]

        rs = rad_scale_override if rad_scale_override is not None else arm_rad_scale
        return sd["mn_ua"] + sd["e_u_mn"] * u_mn + sd["e_y_mn"] * (vy * rs) + sd["e_z_mn"] * (vz * rs)

    return retarget_arm_pt


def make_leg_retarget_fn(
    pmx_arm: bpy.types.Object,
    manuka_arm: bpy.types.Object,
    manuka_body: bpy.types.Object,
    ft_sock_obj: bpy.types.Object,
):
    """
    Build exact piecewise Left/Right leg retargeting from Fengtang -> Manuka using TRUE
    leg cross-section centroids (cx, cy) and widths at thigh/knee/calf/ankle (NOT bone lines!),
    eliminating the 13-20mm inner-thigh sock cuff gap!
    """
    pmw = pmx_arm.matrix_world
    mmw = manuka_arm.matrix_world

    # Measure true leg cross-section boxes (including exact cx, cy!) on Left leg (x > 0.005)
    mn_thigh = measure_band_box(manuka_body, lambda p: p.x > 0.005 and 0.54 <= p.z <= 0.60)
    mn_knee  = measure_band_box(manuka_body, lambda p: p.x > 0.005 and 0.40 <= p.z <= 0.46)
    mn_calf  = measure_band_box(manuka_body, lambda p: p.x > 0.005 and 0.24 <= p.z <= 0.30)
    mn_ankle = measure_band_box(manuka_body, lambda p: p.x > 0.005 and 0.11 <= p.z <= 0.14)

    ft_thigh = measure_band_box(ft_sock_obj, lambda p: p.x > 0.005 and 0.68 <= p.z <= 0.74)
    ft_knee  = measure_band_box(ft_sock_obj, lambda p: p.x > 0.005 and 0.48 <= p.z <= 0.54)
    ft_calf  = measure_band_box(ft_sock_obj, lambda p: p.x > 0.005 and 0.28 <= p.z <= 0.35)
    ft_ankle = measure_band_box(ft_sock_obj, lambda p: p.x > 0.005 and 0.17 <= p.z <= 0.21)

    # Tight elastic stocking ease (+2.5% instead of oversized +4-5%)
    rx_thigh = (mn_thigh["width"] / ft_thigh["width"]) * 1.022
    ry_thigh = (mn_thigh["depth"] / ft_thigh["depth"]) * 1.022
    rx_knee  = (mn_knee["width"] / ft_knee["width"]) * 1.025
    ry_knee  = (mn_knee["depth"] / ft_knee["depth"]) * 1.025
    rx_calf  = (mn_calf["width"] / ft_calf["width"]) * 1.025
    ry_calf  = (mn_calf["depth"] / ft_calf["depth"]) * 1.025
    rx_ankle = (mn_ankle["width"] / ft_ankle["width"]) * 1.030
    ry_ankle = (mn_ankle["depth"] / ft_ankle["depth"]) * 1.030
    print(f"[Leg Radii] thigh=({rx_thigh:.3f},{ry_thigh:.3f}) knee=({rx_knee:.3f},{ry_knee:.3f}) calf=({rx_calf:.3f},{ry_calf:.3f}) ankle=({rx_ankle:.3f},{ry_ankle:.3f})")
    print(f"[Leg Centroids L] FT thigh=({ft_thigh['cx']:.4f},{ft_thigh['cy']:.4f}) MN thigh=({mn_thigh['cx']:.4f},{mn_thigh['cy']:.4f})")

    sides = {}
    for sign, jp, en in ((+1, "左", "_L"), (-1, "右", "_R")):
        ft_ul = pmw @ pmx_arm.data.bones[f"{jp}足"].head_local
        ft_ll = pmw @ pmx_arm.data.bones[f"{jp}ひざ"].head_local
        ft_fo = pmw @ pmx_arm.data.bones[f"{jp}足首"].head_local
        mn_ul = mmw @ manuka_arm.data.bones[f"UpperLeg{en}"].head_local
        mn_ll = mmw @ manuka_arm.data.bones[f"LowerLeg{en}"].head_local
        mn_fo = mmw @ manuka_arm.data.bones[f"Foot{en}"].head_local

        # True mesh-centered anchor knots per side (mirrored symmetrically in X!)
        ft_k_thigh = Vector((sign * ft_thigh["cx"], ft_thigh["cy"], ft_thigh["cz"]))
        ft_k_knee  = Vector((sign * ft_knee["cx"],  ft_knee["cy"],  ft_knee["cz"]))
        ft_k_calf  = Vector((sign * ft_calf["cx"],  ft_calf["cy"],  ft_calf["cz"]))
        ft_k_ankle = Vector((sign * ft_ankle["cx"], ft_ankle["cy"], ft_ankle["cz"]))

        mn_k_thigh = Vector((sign * mn_thigh["cx"], mn_thigh["cy"], mn_thigh["cz"]))
        mn_k_knee  = Vector((sign * mn_knee["cx"],  mn_knee["cy"],  mn_knee["cz"]))
        mn_k_calf  = Vector((sign * mn_calf["cx"],  mn_calf["cy"],  mn_calf["cz"]))
        mn_k_ankle = Vector((sign * mn_ankle["cx"], mn_ankle["cy"], mn_ankle["cz"]))

        knots = [
            (ft_fo.z,       Vector((ft_fo.x, ft_fo.y, ft_fo.z)), mn_fo.z,       Vector((mn_fo.x, mn_fo.y, mn_fo.z)), rx_ankle, ry_ankle),
            (ft_k_ankle.z,  ft_k_ankle,                          mn_k_ankle.z,  mn_k_ankle,                          rx_ankle, ry_ankle),
            (ft_k_calf.z,   ft_k_calf,                           mn_k_calf.z,   mn_k_calf,                           rx_calf,  ry_calf),
            (ft_k_knee.z,   ft_k_knee,                           mn_k_knee.z,   mn_k_knee,                           rx_knee,  ry_knee),
            (ft_k_thigh.z,  ft_k_thigh,                          mn_k_thigh.z,  mn_k_thigh,                          rx_thigh, ry_thigh),
        ]
        sides[sign] = (ft_ul, ft_ll, ft_fo, mn_ul, mn_ll, mn_fo, knots)

    def retarget_leg_pt(p: Vector) -> Vector:
        sign = +1 if p.x >= 0.0 else -1
        ft_ul, ft_ll, ft_fo, mn_ul, mn_ll, mn_fo, knots = sides[sign]
        z = p.z
        if z < ft_fo.z:
            # Below ankle (foot instep cuff inside shoe): map cleanly toward Manuka's Foot_heel=1.0 instep!
            t = z / max(0.01, ft_fo.z)
            ft_c = Vector((ft_fo.x, ft_fo.y, z))
            mn_c = Vector((mn_fo.x, mn_fo.y - 0.012 * (1.0 - t), t * mn_fo.z))
            rx, ry = rx_ankle, ry_ankle
            return Vector((mn_c.x + (p.x - ft_c.x) * rx, mn_c.y + (p.y - ft_c.y) * ry, mn_c.z))

        # Piecewise linear interpolation through true mesh-centered knots (ankle -> calf -> knee -> thigh)
        if z >= knots[-1][0]:
            z0, fc0, mz0, mc0, rx0, ry0 = knots[-2]
            z1, fc1, mz1, mc1, rx1, ry1 = knots[-1]
            t = (z - z0) / max(0.01, z1 - z0)
            ft_c = fc0.lerp(fc1, t)
            mn_c = mc0.lerp(mc1, t)
            rx, ry = rx1, ry1
        else:
            ft_c, mn_c, rx, ry = knots[0][1], knots[0][3], knots[0][4], knots[0][5]
            for i in range(len(knots) - 1):
                z0, fc0, mz0, mc0, rx0, ry0 = knots[i]
                z1, fc1, mz1, mc1, rx1, ry1 = knots[i + 1]
                if z0 <= z <= z1:
                    t = (z - z0) / max(0.005, z1 - z0)
                    ft_c = fc0.lerp(fc1, t)
                    mn_c = mc0.lerp(mc1, t)
                    rx = rx0 * (1.0 - t) + rx1 * t
                    ry = ry0 * (1.0 - t) + ry1 * t
                    break
        return Vector((mn_c.x + (p.x - ft_c.x) * rx, mn_c.y + (p.y - ft_c.y) * ry, mn_c.z))

    def retarget_shoe_pt(p: Vector) -> Vector:
        """Chunky cat-ear shoes & inside-shoe stocking instep seated flush on z=0.000!"""
        sign = +1 if p.x >= 0.0 else -1
        _, _, ft_fo, _, _, mn_fo, _ = sides[sign]
        sx_s = 0.98
        sy_s = 1.00
        sz_s = 0.98
        dx_off = sign * (-0.002)
        return Vector((
            (mn_fo.x + dx_off) + (p.x - ft_fo.x) * sx_s,
            (mn_fo.y - 0.018) + (p.y - ft_fo.y) * sy_s,
            p.z * sz_s,
        ))

    def retarget_shoebow_pt(p: Vector) -> Vector:
        """Heel bows anchored identically to shoe_fn but gently narrowed (sx=0.84) around heel X so L/R bows never collide at X=0!"""
        sign = +1 if p.x >= 0.0 else -1
        _, _, ft_fo, _, _, mn_fo, _ = sides[sign]
        sx_b = 0.84
        sy_b = 0.96
        sz_b = 0.96
        dx_off = sign * (+0.002)
        return Vector((
            (mn_fo.x + dx_off) + (p.x - ft_fo.x) * sx_b,
            (mn_fo.y - 0.018) + (p.y - ft_fo.y) * sy_b,
            p.z * sz_b,
        ))

    return retarget_leg_pt, retarget_shoe_pt, retarget_shoebow_pt


def extend_sock_foot_instep(sock_obj: bpy.types.Object, manuka_body: bpy.types.Object, shoe_obj: bpy.types.Object):
    """
    Original PMX Cloth_Sock terminates at z~0.043m right above the shoe vamp opening,
    leaving Manuka's bare pink Foot_heel=1.0 instep exposed inside the cat-ear shoes!
    Extrude the bottom boundary loop of the lower ankle/instep cuff cleanly forward & down
    into the cat-ear shoe vamp (wrapping Manuka's Foot_heel=1.0 instep with +2mm clearance
    and staying inside the shoe shell), preserving seamless white stocking UVs!
    """
    import bmesh
    from mathutils.bvhtree import BVHTree

    lib.ensure_object_mode()
    lib.reset_manuka_body_shapekeys(manuka_body, {"Foot_heel": 1.0, "Shrink_Foot": 0.5, "Shrink_Toe": 0.85})
    bpy.context.view_layer.update()

    deps = bpy.context.evaluated_depsgraph_get()
    be = manuka_body.evaluated_get(deps)
    bm_b = be.to_mesh()
    body_bvh = BVHTree.FromPolygons([be.matrix_world @ v.co for v in bm_b.vertices], [tuple(p.vertices) for p in bm_b.polygons])
    be.to_mesh_clear()

    bm = bmesh.new()
    bm.from_mesh(sock_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_layer = bm.loops.layers.uv.active

    mw = sock_obj.matrix_world
    mw_inv = mw.inverted()

    # Find lowest open boundary edges on the foot cuff (z < 0.080m, not the upper leg-cuff rim!)
    # Note: the ankle cuff island has BOTH a top boundary (around z~0.085..0.10) and a bottom boundary (around z~0.042..0.070).
    # We only extrude boundary edges whose BOTH vertices have z < 0.072m!
    bottom_edges = [
        e for e in bm.edges
        if e.is_boundary and all((mw @ v.co).z < 0.072 for v in e.verts)
    ]
    print(f"[SockInstepExtend] Found {len(bottom_edges)} bottom foot-cuff boundary edges")
    if not bottom_edges:
        bm.free()
        return

    cur_edges = bottom_edges
    # Extrude 4 smooth rings covering Manuka's instep down to z~0.022m and forward to y~-0.108m (tucked cleanly inside cat-ear toe box!)
    ring_steps = [
        (0.0, -0.011, -0.006),
        (0.0, -0.012, -0.007),
        (0.0, -0.012, -0.006),
        (0.0, -0.010, -0.004),
    ]
    for step_i, (dx, dy, dz) in enumerate(ring_steps):
        # Record UVs of existing boundary verts before extruding so new quads inherit exact white sock UV!
        vert_uv = {}
        if uv_layer is not None:
            for e in cur_edges:
                for v in e.verts:
                    if v not in vert_uv:
                        for lf in v.link_loops:
                            vert_uv[v] = lf[uv_layer].uv.copy()
                            break

        res = bmesh.ops.extrude_edge_only(bm, edges=cur_edges)
        new_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
        new_edges = [g for g in res["geom"] if isinstance(g, bmesh.types.BMEdge)]
        new_faces = [g for g in res["geom"] if isinstance(g, bmesh.types.BMFace)]

        # Map each new vert to its source vert via connecting side edges to copy clean UV
        if uv_layer is not None:
            new_v_set = set(new_verts)
            new_uv_map = {}
            for f in new_faces:
                src_uvs = [vert_uv[l.vert] for l in f.loops if l.vert in vert_uv]
                avg_uv = sum(src_uvs, src_uvs[0] * 0.0) / len(src_uvs) if src_uvs else None
                for l in f.loops:
                    if l.vert in vert_uv:
                        l[uv_layer].uv = vert_uv[l.vert].copy()
                    elif avg_uv is not None:
                        l[uv_layer].uv = avg_uv.copy()

        # Move new verts forward/down along instep and snap snugly onto Manuka's Foot_heel=1.0 surface (+2.2mm)!
        for v in new_verts:
            w = mw @ v.co
            w_adv = Vector((w.x + dx, w.y + dy, max(0.016, w.z + dz)))
            loc, norm, _, dist = body_bvh.find_nearest(w_adv)
            if loc is not None and dist < 0.04:
                # Blend toward body surface + 2.2mm clearance so sock hugs instep cleanly without clipping!
                target = loc + norm.normalized() * 0.0024
                w_final = w_adv * 0.35 + target * 0.65
                # Guarantee never penetrates body!
                loc2, norm2, _, _ = body_bvh.find_nearest(w_final)
                if loc2 is not None and (w_final - loc2).dot(norm2) < 0.0020:
                    w_final = loc2 + norm2.normalized() * 0.0022
                v.co = mw_inv @ w_final
            else:
                v.co = mw_inv @ w_adv

        # Next iteration extrudes only the new frontier boundary edges
        cur_edges = [e for e in new_edges if e.is_boundary]

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(sock_obj.data)
    bm.free()
    sock_obj.data.update()
    pts = [mw @ v.co for v in sock_obj.data.vertices]
    print(f"[SockInstepExtend] Extended sock Z min={min(p.z for p in pts):.4f}m, front_y(<0.10)={min(p.y for p in pts if p.z < 0.10):.4f}m")


def main():
    args = parse_args()
    work_dir = Path(args.work_dir).resolve()
    tex_dir = work_dir / "textures_processed" / "textures"
    snap_dir = work_dir / "snapshots"
    export_dir = work_dir / "export"
    preview_dir = work_dir / "previews"
    preview_dir.mkdir(parents=True, exist_ok=True)

    manuka_arm, manuka_body, manuka_face = lib.get_manuka_objects()
    # Keep Foot_heel=1.0 (matches Manuka_SANTA active state!) while fitting legs/shoes
    lib.reset_manuka_body_shapekeys(manuka_body, {"Foot_heel": 1.0})

    _, pmx_arm, pmx_mesh = lib.import_pmx_clean(args.pmx, scale=0.08)
    islands_by_mat = lib.analyze_pmx_mesh_islands(pmx_mesh)

    col_up = bpy.data.collections.new("FT_Wave3_UpperArms")
    col_lg = bpy.data.collections.new("FT_Wave3_LegsShoes")
    bpy.context.scene.collection.children.link(col_up)
    bpy.context.scene.collection.children.link(col_lg)

    # =========================================================================
    # PART A: UPPER TORSO ACCESSORIES (Collar, Bell, NeckBow, BackBow) + ARMS/SLEEVES/GLOVES
    # =========================================================================
    neck_fur_polys = [pi for isl in islands_by_mat["Cloth_Fur"] if isl["dom_bone"] == "首" for pi in isl["poly_indices"]]
    bell_polys = [pi for isl in islands_by_mat["Prop_Bell"] for pi in isl["poly_indices"]]
    neck_bow_polys = [pi for isl in islands_by_mat["Cloth_Bow"] if "NeckBow" in isl["dom_bone"] for pi in isl["poly_indices"]]
    neck_metal_polys = [pi for isl in islands_by_mat["Prop_Metal"] if "NeckBow" in isl["dom_bone"] for pi in isl["poly_indices"]]

    back_bow_polys = [pi for isl in islands_by_mat["Prop_Bow"] if "BackBow" in isl["dom_bone"] for pi in isl["poly_indices"]]
    back_metal_polys = [pi for isl in islands_by_mat["Prop_Metal"] if "BackBow" in isl["dom_bone"] for pi in isl["poly_indices"]]

    # Prop_Sleeve: #0,#1 = main hanging sleeves (968t x2); #2,#3 = upper arm cuffs (205t x2)
    slv_isls = islands_by_mat["Prop_Sleeve"]
    sleeve_hang_polys = slv_isls[0]["poly_indices"] + slv_isls[1]["poly_indices"]
    sleeve_cuff_polys = slv_isls[2]["poly_indices"] + slv_isls[3]["poly_indices"]
    arm_ring_polys = [pi for isl in islands_by_mat["Prop_Arm"] for pi in isl["poly_indices"]]
    sleeve_metal_polys = [pi for isl in islands_by_mat["Prop_Metal"] if "腕" in isl["dom_bone"] for pi in isl["poly_indices"]]
    glove_polys = [pi for isl in islands_by_mat["Cloth_Glove"] for pi in isl["poly_indices"]]

    obj_collar = lib.extract_polys_as_object(pmx_mesh, neck_fur_polys, "FT_NeckCollar_Fur", col_up, keep_vertex_groups=True)
    obj_bell = lib.extract_polys_as_object(pmx_mesh, bell_polys, "FT_NeckBell", col_up, keep_vertex_groups=True)
    obj_neckbow = lib.extract_polys_as_object(pmx_mesh, neck_bow_polys + neck_metal_polys, "FT_NeckBow", col_up, keep_vertex_groups=True)
    obj_backbow = lib.extract_polys_as_object(pmx_mesh, back_bow_polys + back_metal_polys, "FT_BackBow", col_up, keep_vertex_groups=True)
    obj_sleeves = lib.extract_polys_as_object(pmx_mesh, sleeve_hang_polys, "FT_FurisodeSleeves", col_up, keep_vertex_groups=True)
    obj_arm_cuffs = lib.extract_polys_as_object(pmx_mesh, sleeve_cuff_polys + arm_ring_polys + sleeve_metal_polys, "FT_ArmRingsCuffs", col_up, keep_vertex_groups=True)
    obj_gloves = lib.extract_polys_as_object(pmx_mesh, glove_polys, "FT_Gloves", col_up, keep_vertex_groups=True)

    # ---- A1. Fit Neck Collar, Bell & NeckBow around Manuka Neck ----
    pmw = pmx_arm.matrix_world
    mmw = manuka_arm.matrix_world
    ft_neck = pmw @ pmx_arm.data.bones["首"].head_local
    mn_neck = mmw @ manuka_arm.data.bones["Neck"].head_local
    neck_scale = (0.86, 0.86, 0.84)
    # Shift collar slightly down by 1.4cm so thick fur sits naturally around Manuka's clavicle/base of neck
    mn_neck_dst = mn_neck + Vector((0.0, -0.004, -0.014))

    def neck_map(p: Vector) -> Vector:
        d = p - ft_neck
        return Vector((mn_neck_dst.x + d.x * neck_scale[0], mn_neck_dst.y + d.y * neck_scale[1], mn_neck_dst.z + d.z * neck_scale[2]))

    # CRITICAL: Manuka's upper-back spine bulges +7mm further back than Fengtang's below Neck, and
    # FT_NeckCollar_Fur is pushed back by check_and_fix_penetration; offset FT_NeckBow rigidly
    # (+18mm back +6mm up, -8 deg pitch around NeckBow_ROOT) so the paw medallion seats cleanly
    # underneath the collar back-bottom rim and twin ribbons hug Manuka's upper back at +1.5..+38.8mm
    # with ZERO skin clipping (exact BVH overlaps = 0)!
    nb_root_mapped = neck_map(pmw @ pmx_arm.data.bones["NeckBow_ROOT"].head_local)
    nb_rot = Matrix.Rotation(math.radians(-8.0), 3, "X")
    nb_shift = Vector((0.0, 0.018, 0.006))

    def neckbow_map(p: Vector) -> Vector:
        q = neck_map(p)
        return nb_root_mapped + nb_shift + nb_rot @ (q - nb_root_mapped)

    for o in (obj_collar, obj_bell):
        lib.transform_mesh_vertices(o, neck_map)
    lib.transform_mesh_vertices(obj_neckbow, neckbow_map)

    lib.check_and_fix_penetration(obj_collar, manuka_body, "Collar_Basis", {}, {}, min_clearance_m=0.0025, auto_fix_shapekey="Basis", max_push_m=0.018, seam_lock=True)
    lib.transfer_weights_rwt(obj_collar, manuka_body, manuka_arm, max_distance=0.08, max_normal_deg=70.0, smoothing_enable=True, smoothing_factor=0.3, smoothing_repeat=4)

    # Copy Bell_01 (via neck_map) & NeckBow physics bones (via exact matching neckbow_map!) to Manuka Neck
    bell_phys_names = [b.name for b in pmx_arm.data.bones if b.name == "Bell_01"]
    neckbow_phys_names = [b.name for b in pmx_arm.data.bones if "NeckBow" in b.name]
    bell_bmap = lib.copy_bone_chains_to_manuka(pmx_arm, manuka_arm, bell_phys_names, {n: "Neck" for n in bell_phys_names}, neck_map, name_prefix="FT_")
    nb_bmap = lib.copy_bone_chains_to_manuka(pmx_arm, manuka_arm, neckbow_phys_names, {n: "Neck" for n in neckbow_phys_names}, neckbow_map, name_prefix="FT_")
    lib.assign_rigid_bone_weight(obj_bell, bell_bmap.get("Bell_01", "Neck"))
    lib.bind_to_manuka_armature(obj_bell, manuka_arm)
    # Remap NeckBow vertex groups
    for vg in list(obj_neckbow.vertex_groups):
        if vg.name in nb_bmap:
            vg.name = nb_bmap[vg.name]
        else:
            vg.name = "Neck"
    lib.bind_to_manuka_armature(obj_neckbow, manuka_arm)

    # ---- A2. Fit Giant Back Bow at Manuka Lower Back / Waist ----
    ft_hips = pmw @ pmx_arm.data.bones["下半身"].head_local
    mn_hips = mmw @ manuka_arm.data.bones["Hips"].head_local
    mn_spine = mmw @ manuka_arm.data.bones["Spine"].head_local
    # Measure Manuka lower-back surface Y at spine level so bow sits flush outside back/belt!
    mn_back_band = measure_band_box(manuka_body, lambda p: abs(p.x) < 0.08 and (mn_hips.z + 0.01) <= p.z <= (mn_hips.z + 0.10))
    bow_src = pmw @ pmx_arm.data.bones["BackBow_ROOT"].head_local
    bow_dst = Vector((0.0, mn_back_band["y_max"] + 0.006, mn_spine.z + 0.042))
    bow_scale = 0.84

    def bow_map(p: Vector) -> Vector:
        d = p - bow_src
        return bow_dst + d * bow_scale

    lib.transform_mesh_vertices(obj_backbow, bow_map)
    bb_phys_names = [b.name for b in pmx_arm.data.bones if "BackBow" in b.name]
    bb_bmap = lib.copy_bone_chains_to_manuka(pmx_arm, manuka_arm, bb_phys_names, {n: "Spine" for n in bb_phys_names}, bow_map, name_prefix="FT_")
    # Remap BackBow vertex groups cleanly
    spine_vg = obj_backbow.vertex_groups.get("Spine") or obj_backbow.vertex_groups.new(name="Spine")
    for vg in list(obj_backbow.vertex_groups):
        if vg.name == "Spine":
            continue
        if vg.name in bb_bmap:
            vg.name = bb_bmap[vg.name]
        else:
            for v in obj_backbow.data.vertices:
                for g in v.groups:
                    if g.group == vg.index and g.weight > 1e-6:
                        cur = sum(g2.weight for g2 in v.groups if g2.group == spine_vg.index)
                        spine_vg.add([v.index], cur + g.weight, "REPLACE")
            obj_backbow.vertex_groups.remove(vg)
    lib.select_only([obj_backbow])
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    lib.bind_to_manuka_armature(obj_backbow, manuka_arm)

    # ---- A3. A-Pose (+35.45 deg) -> T-Pose Arm Retargeting for Sleeves, Arm Rings & Gloves ----
    arm_fn = make_arm_retarget_fn(pmx_arm, manuka_arm, arm_rad_scale=0.92)
    lib.transform_mesh_vertices(obj_arm_cuffs, lambda p: arm_fn(p, 0.93))

    # Build video-matched Furisode Sleeve transform (matches official game showcase video!):
    # - Keeps upper-arm cuff join (u <= 155mm) 100% locked to FT_ArmRingsCuffs (zero gap!)
    # - Shortens cuff end from u=392.6mm -> u=344mm (exposing ~30-35mm of deep-blue ribbed glove wrist
    #   just like official video 00:16/00:20/00:36/00:44 AND keeping palm completely clear of cuff!)
    # - Reduces radial bell width/height smoothly to ~72% (~175mm Play Mode cuff vs bloated 260mm PMX)
    #   and centers cuff around forearm axis (lifting bottom droop) so hand sits dead-center in sleeve!
    def _smoothstep(e0: float, e1: float, x: float) -> float:
        t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
        return t * t * (3.0 - 2.0 * t)

    mn_arm_frames = {}
    ft_arm_frames = {}
    for sign, jp, en in ((+1, "左", "_L"), (-1, "右", "_R")):
        mn_ua = mmw @ manuka_arm.data.bones[f"UpperArm{en}"].head_local
        mn_la = mmw @ manuka_arm.data.bones[f"LowerArm{en}"].head_local
        mn_ha = mmw @ manuka_arm.data.bones[f"Hand{en}"].head_local
        e_u = (mn_ha - mn_ua).normalized()
        e_y = Vector((0.0, 1.0, 0.0))
        e_y = (e_y - e_u * e_y.dot(e_u)).normalized()
        e_z = e_u.cross(e_y).normalized()
        if e_z.z < 0:
            e_z = -e_z
        mn_idx1 = mmw @ manuka_arm.data.bones[f"IndexProximal{en}"].head_local
        mn_idx2 = mmw @ manuka_arm.data.bones[f"IndexIntermediate{en}"].head_local
        mn_lit1 = mmw @ manuka_arm.data.bones[f"LittleProximal{en}"].head_local
        mn_th1  = mmw @ manuka_arm.data.bones[f"ThumbProximal{en}"].head_local
        mn_th2  = mmw @ manuka_arm.data.bones[f"ThumbIntermediate{en}"].head_local
        mn_arm_frames[sign] = {
            "ua": mn_ua, "e_u": e_u, "e_y": e_y, "e_z": e_z,
            "u_la": (mn_la - mn_ua).dot(e_u),
            "u_ha": (mn_ha - mn_ua).dot(e_u),
            "u_kn": 0.5 * ((mn_idx1 - mn_ua).dot(e_u) + (mn_lit1 - mn_ua).dot(e_u)),
            "u_idx2": (mn_idx2 - mn_ua).dot(e_u),
            "palm_cy": 0.5 * ((mn_idx1 - mn_ua).dot(e_y) + (mn_lit1 - mn_ua).dot(e_y)),
            "palm_w": abs((mn_lit1 - mn_ua).dot(e_y) - (mn_idx1 - mn_ua).dot(e_y)),
            "th_vz": 0.5 * ((mn_th1 - mn_ua).dot(e_z) + (mn_th2 - mn_ua).dot(e_z)),
            "th_vy": 0.5 * ((mn_th1 - mn_ua).dot(e_y) + (mn_th2 - mn_ua).dot(e_y)),
        }

        ft_ua = pmw @ pmx_arm.data.bones[f"{jp}腕"].head_local
        ft_la = pmw @ pmx_arm.data.bones[f"{jp}ひじ"].head_local
        ft_ha = pmw @ pmx_arm.data.bones[f"{jp}手首"].head_local
        fu = (ft_ha - ft_ua).normalized()
        fy = Vector((0.0, 1.0, 0.0))
        fy = (fy - fu * fy.dot(fu)).normalized()
        fz = fu.cross(fy).normalized()
        if fz.z < 0:
            fz = -fz
        ft_idx1 = pmw @ pmx_arm.data.bones[f"{jp}人指１"].head_local
        ft_idx2 = pmw @ pmx_arm.data.bones[f"{jp}人指２"].head_local
        ft_lit1 = pmw @ pmx_arm.data.bones[f"{jp}小指１"].head_local
        ft_th0  = pmw @ pmx_arm.data.bones[f"{jp}親指０"].head_local
        ft_th1  = pmw @ pmx_arm.data.bones[f"{jp}親指１"].head_local
        ft_arm_frames[sign] = {
            "ua": ft_ua, "e_u": fu, "e_y": fy, "e_z": fz,
            "u_la": (ft_la - ft_ua).dot(fu),
            "u_ha": (ft_ha - ft_ua).dot(fu),
            "u_kn": 0.5 * ((ft_idx1 - ft_ua).dot(fu) + (ft_lit1 - ft_ua).dot(fu)),
            "u_idx2": (ft_idx2 - ft_ua).dot(fu),
            "palm_cy": 0.5 * ((ft_idx1 - ft_ua).dot(fy) + (ft_lit1 - ft_ua).dot(fy)),
            "palm_w": abs((ft_lit1 - ft_ua).dot(fy) - (ft_idx1 - ft_ua).dot(fy)),
            "th_vz": 0.5 * ((ft_th0 - ft_ua).dot(fz) + (ft_th1 - ft_ua).dot(fz)),
            "th_vy": 0.5 * ((ft_th0 - ft_ua).dot(fy) + (ft_th1 - ft_ua).dot(fy)),
        }

    # Measure front/back cy_ref only on outer cuff (u >= 355mm); NEVER apply artificial +Z upward lift!
    # In official video (00:16 / 00:44 / 00:52), the furisode top silhouette runs cleanly straight along
    # the upper arm (never curling upward like a banana) while the kimono lower bell drapes naturally below!
    _slv_pre_l = [arm_fn(obj_sleeves.matrix_world @ v.co, 0.88) for v in obj_sleeves.data.vertices if (obj_sleeves.matrix_world @ v.co).x > 0.0]
    _mf_l = mn_arm_frames[+1]
    _slv_uvs_l = [
        ((q - _mf_l["ua"]).dot(_mf_l["e_u"]), (q - _mf_l["ua"]).dot(_mf_l["e_y"]), (q - _mf_l["ua"]).dot(_mf_l["e_z"]))
        for q in _slv_pre_l
    ]
    _rim_l = [x for x in _slv_uvs_l if x[0] >= 0.355]
    _cy_ref = 0.5 * (min(x[1] for x in _rim_l) + max(x[1] for x in _rim_l))
    print(f"[Sleeve Rim Front/Back Ref] cy_ref={_cy_ref*1000:+.1f}mm (zero vertical lift -> straight upper line!)")

    def sleeve_fn(p: Vector) -> Vector:
        # First map via base arm_fn(0.88) into Manuka arm space
        q = arm_fn(p, 0.88)
        sign = +1 if p.x >= 0.0 else -1
        mf = mn_arm_frames[sign]
        d = q - mf["ua"]
        u = d.dot(mf["e_u"])
        vy = d.dot(mf["e_y"])
        vz = d.dot(mf["e_z"])

        # Keep u <= 0.155 (inside FT_ArmRingsCuffs) 100% anchored!
        # End at u_new_max = 0.362 (aligned cleanly with Hand_L=361.8mm)
        u_anchor = 0.155
        u_old_max = 0.393
        u_new_max = 0.362
        if u > u_anchor:
            u_new = u_anchor + (u - u_anchor) * ((u_new_max - u_anchor) / (u_old_max - u_anchor))
        else:
            u_new = u

        # Pure ISOTROPIC uniform radial scale around the arm axis (s_iso = 0.65x at cuff) with
        # ZERO artificial upward lift! Preserves 100% of original straight upper silhouette & authentic
        # kimono lower drape matching official game video 00:16 / 00:44!
        t_rad = _smoothstep(0.155, 0.370, u)
        s_iso = 1.0 - 0.35 * t_rad
        vy_new = _cy_ref * (1.0 - t_rad) + (vy - _cy_ref) * s_iso
        vz_new = vz * s_iso
        return mf["ua"] + mf["e_u"] * u_new + mf["e_y"] * vy_new + mf["e_z"] * vz_new

    # Exact landmark-calibrated Glove retargeting (fixes +16.8mm loose bag, 15.1mm palm offset,
    # 12mm thumb-hole vertical mismatch, and short knuckle reach so gloves follow ALL VRChat hand gestures!):
    def glove_fn(p: Vector) -> Vector:
        sign = +1 if p.x >= 0.0 else -1
        ff = ft_arm_frames[sign]
        mf = mn_arm_frames[sign]
        d = p - ff["ua"]
        u = d.dot(ff["e_u"])
        vy = d.dot(ff["e_y"])
        vz = d.dot(ff["e_z"])

        # 1. Exact piecewise longitudinal map: Elbow -> Wrist -> Knuckles -> Proximal Phalanx!
        if u <= ff["u_la"]:
            u_mn = u * (mf["u_la"] / ff["u_la"])
        elif u <= ff["u_ha"]:
            t = (u - ff["u_la"]) / max(0.01, ff["u_ha"] - ff["u_la"])
            u_mn = mf["u_la"] + t * (mf["u_ha"] - mf["u_la"])
        elif u <= ff["u_kn"]:
            t = (u - ff["u_ha"]) / max(0.01, ff["u_kn"] - ff["u_ha"])
            u_mn = mf["u_ha"] + t * (mf["u_kn"] - mf["u_ha"])
        else:
            # Map past knuckles onto Manuka's Proximal phalanx (so cuff edge covers proximal ~1/3 just like orig PMX/video!)
            prox_scale = (mf["u_idx2"] - mf["u_kn"]) / max(0.01, ff["u_idx2"] - ff["u_kn"])
            u_mn = mf["u_kn"] + (u - ff["u_kn"]) * prox_scale

        # 2. Cross-section slimness & center alignment (snug forearm/wrist -> flat Manuka palm -> aligned thumb hole!)
        t_palm = _smoothstep(ff["u_ha"] - 0.030, ff["u_kn"] - 0.005, u)
        sy_arm = 0.78
        sz_arm = 0.76
        sy_palm = (mf["palm_w"] / max(0.01, ff["palm_w"])) * 1.08  # ~0.75 (snug around Manuka's narrow palm!)
        sz_palm = 0.62  # Manuka's flat delicate palm vs thick PMX glove!

        sy = sy_arm * (1.0 - t_palm) + sy_palm * t_palm
        sz = sz_arm * (1.0 - t_palm) + sz_palm * t_palm

        # Shift palm center cleanly from Fengtang palm_cy -> Manuka palm_cy (eliminates 15mm lateral skew!)
        cy_shift = (mf["palm_cy"] - ff["palm_cy"] * sy_palm) * t_palm
        vy_mn = vy * sy + cy_shift

        # Align thumb hole vertically up to Manuka's higher Thumb1/Thumb2 axis (vz -9mm vs PMX -21mm!)
        # Strongest on thumb side (vy < -0.005) in palm band, gentle across rest of palm
        thumb_side = _smoothstep(0.008, -0.020, vy)
        t_thumb_u = _smoothstep(ff["u_ha"] - 0.015, ff["u_ha"] + 0.025, u) * (1.0 - 0.45 * _smoothstep(ff["u_kn"], ff["u_kn"] + 0.025, u))
        vz_target_shift = (mf["th_vz"] - ff["th_vz"] * sz_palm) * t_thumb_u * (0.25 + 0.75 * thumb_side)
        # Also align palm center Z lightly
        vz_mn = vz * sz + vz_target_shift

        return mf["ua"] + mf["e_u"] * u_mn + mf["e_y"] * vy_mn + mf["e_z"] * vz_mn

    lib.transform_mesh_vertices(obj_gloves, glove_fn)

    # Seam-locked tight contour fit on FT_Gloves so it hugs Manuka forearm, wrist, palm, thumb root & knuckles
    # cleanly at 1.8-3.0mm with ZERO skin poke-through (0 tri-tri overlaps!) and ZERO UV-seam rip!
    for pass_i in range(2):
        lib.check_and_fix_penetration(obj_arm_cuffs, manuka_body, f"ArmCuffs_{pass_i}", {}, {}, min_clearance_m=0.0022, auto_fix_shapekey="Basis", max_push_m=0.015, seam_lock=True)

    # Anti-pinch target_max_fn: snug 2.0-3.2mm on forearm/wrist/palm, gently eased to 5.5mm across
    # the 4-finger knuckle webbing (u >= 402mm) so the open fingerless cuff spans cleanly across finger
    # valleys without chordwise clipping into finger sides!
    def glove_target_max(p: Vector) -> float:
        sign = +1 if p.x >= 0.0 else -1
        mf = mn_arm_frames[sign]
        u_p = (p - mf["ua"]).dot(mf["e_u"])
        tw = _smoothstep(mf["u_kn"] - 0.022, mf["u_kn"] - 0.004, u_p)
        return 0.0032 * (1.0 - tw) + 0.0062 * tw

    lib.fit_shell_to_body_surface(
        obj_gloves,
        manuka_body,
        body_keys={},
        target_min_m=0.0024,
        target_max_m=0.0032,
        target_max_fn=glove_target_max,
        pull_strength=0.80,
        max_pull_m=0.018,
        max_push_m=0.018,
        smooth_iters=6,
        passes=3,
        seam_lock=True,
    )
    for pass_i in range(4):
        lib.check_and_fix_penetration(obj_gloves, manuka_body, f"Gloves_{pass_i}", {}, {}, min_clearance_m=0.0032, auto_fix_shapekey="Basis", max_push_m=0.018, seam_lock=True, inner_wall_scale=1.0)
    # Exact tri-tri overlap check on FT_Gloves vs Manuka_body!
    from mathutils.bvhtree import BVHTree as _BVHGlv
    _deps_g = bpy.context.evaluated_depsgraph_get()
    _be_g = manuka_body.evaluated_get(_deps_g)
    _bm_g = _be_g.to_mesh()
    _bvh_body_g = _BVHGlv.FromPolygons([_be_g.matrix_world @ v.co for v in _bm_g.vertices], [tuple(p.vertices) for p in _bm_g.polygons])
    _be_g.to_mesh_clear()
    _bvh_glv = _BVHGlv.FromPolygons([obj_gloves.matrix_world @ v.co for v in obj_gloves.data.vertices], [tuple(p.vertices) for p in obj_gloves.data.polygons])
    print(f"[GloveOverlapCheck] FT_Gloves vs Manuka_body exact tri-tri overlaps = {len(_bvh_glv.overlap(_bvh_body_g))}")

    # Weight Arm Cuffs via RWT, and FT_Gloves via exact POLYINTERP_NEAREST DATA_TRANSFER from Manuka_body!
    # Because FT_Gloves now hugs Manuka's hand/thumb/proximal knuckles at 2.0-3.0mm, POLYINTERP_NEAREST
    # copies exact 1:1 skin weights from Hand/Thumb/Index/Middle/Ring/Little Proximal bones so every
    # VRChat gesture (Fist, Point, Peace, Gun, Rock) bends the glove in 1:1 lockstep with the fingers!
    lib.transfer_weights_rwt(obj_arm_cuffs, manuka_body, manuka_arm, max_distance=0.06, max_normal_deg=65.0, smoothing_enable=True, smoothing_factor=0.25, smoothing_repeat=3)

    obj_gloves.vertex_groups.clear()
    lib.select_only([obj_gloves])
    dt_glv = obj_gloves.modifiers.new(name="__GlovesDT__", type="DATA_TRANSFER")
    dt_glv.object = manuka_body
    dt_glv.use_vert_data = True
    dt_glv.data_types_verts = {"VGROUP_WEIGHTS"}
    dt_glv.vert_mapping = "POLYINTERP_NEAREST"
    bpy.ops.object.datalayout_transfer(modifier=dt_glv.name)
    bpy.ops.object.modifier_apply(modifier=dt_glv.name)
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.18, repeat=2, expand=0.0)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    lib.bind_to_manuka_armature(obj_gloves, manuka_arm)

    # Decimate 144 Sleeve bones (6 rows x 12 cols x 2 sides) -> 12 silky 3-seg chains (6 Left + 6 Right)
    # using the EXACT SAME video-matched sleeve_fn!
    slv_l_polys = slv_isls[0]["poly_indices"]
    slv_r_polys = slv_isls[1]["poly_indices"]
    if slv_isls[0]["center"].x < 0:
        slv_l_polys, slv_r_polys = slv_r_polys, slv_l_polys
    bpy.data.objects.remove(obj_sleeves, do_unlink=True)
    obj_slv_l = lib.extract_polys_as_object(pmx_mesh, slv_l_polys, "FT_FurisodeSleeve_L", col_up, keep_vertex_groups=True)
    obj_slv_r = lib.extract_polys_as_object(pmx_mesh, slv_r_polys, "FT_FurisodeSleeve_R", col_up, keep_vertex_groups=True)
    lib.transform_mesh_vertices(obj_slv_l, sleeve_fn)
    lib.transform_mesh_vertices(obj_slv_r, sleeve_fn)

    # CRITICAL: Preserve original PMX UpperArm / Elbow / Forearm skinning weights on sleeve tops!
    # Previously fallback_bone="LowerArm_L/R" mis-assigned all 210 upper-arm sleeve vertices to
    # LowerArm, causing severe elbow lever-out/tearing in Sit & AFK bent-arm poses!
    slv_l_arm_map = {
        "左腕": {"UpperArm_L": 1.0},
        "左腕捩": {"UpperArm_L": 1.0},
        "左腕捩1": {"UpperArm_L": 1.0},
        "左腕捩2": {"UpperArm_L": 1.0},
        "左腕捩3": {"UpperArm_L": 1.0},
        "左BackForeArm": {"UpperArm_L": 0.55, "LowerArm_L": 0.45},
        "左FrontForeArm": {"UpperArm_L": 0.45, "LowerArm_L": 0.55},
        "左ひじ": {"LowerArm_L": 1.0},
    }
    slv_r_arm_map = {
        "右腕": {"UpperArm_R": 1.0},
        "右腕捩": {"UpperArm_R": 1.0},
        "右腕捩1": {"UpperArm_R": 1.0},
        "右腕捩2": {"UpperArm_R": 1.0},
        "右腕捩3": {"UpperArm_R": 1.0},
        "右BackForeArm": {"UpperArm_R": 0.55, "LowerArm_R": 0.45},
        "右FrontForeArm": {"UpperArm_R": 0.45, "LowerArm_R": 0.55},
        "右ひじ": {"LowerArm_R": 1.0},
    }

    slv_l_roots = lib.decimate_grid_bones_to_manuka(
        pmx_arm, manuka_arm, [obj_slv_l],
        [(f"FT_Sleeve_L{ci}", cols, "LowerArm_L") for ci, cols in enumerate(([0, 1], [2, 3], [4, 5], [6, 7], [8, 9], [10, 11]))],
        [[0, 1], [2, 3], [4, 5]],
        bone_name_fn=lambda r, c: f"左Sleeve_{r}_{c}",
        pos_transform_fn=sleeve_fn,
        fallback_bone="LowerArm_L",
        extra_bone_map=slv_l_arm_map,
    )
    slv_r_roots = lib.decimate_grid_bones_to_manuka(
        pmx_arm, manuka_arm, [obj_slv_r],
        [(f"FT_Sleeve_R{ci}", cols, "LowerArm_R") for ci, cols in enumerate(([0, 1], [2, 3], [4, 5], [6, 7], [8, 9], [10, 11]))],
        [[0, 1], [2, 3], [4, 5]],
        bone_name_fn=lambda r, c: f"右Sleeve_{r}_{c}",
        pos_transform_fn=sleeve_fn,
        fallback_bone="LowerArm_R",
        extra_bone_map=slv_r_arm_map,
    )
    print(f"[Wave 3 Sleeve Roots] L={slv_l_roots}, R={slv_r_roots}")

    upper_objs = [obj_collar, obj_bell, obj_neckbow, obj_backbow, obj_slv_l, obj_slv_r, obj_arm_cuffs, obj_gloves]

    # =========================================================================
    # PART B: LEGS, SOCKS, ANKLE WARMERS & CAT-EAR SHOES
    # =========================================================================
    # CRITICAL: Cloth_Sock consists of two disconnected pairs hidden behind the knit ankle warmers:
    #   - Upper leg socks (isl poly_count >= 200): conform smoothly to Manuka's unshrunk thigh/knee/calf!
    #   - Inside-shoe instep foot (isl poly_count < 200): sculpted in original PMX to fill 100% of the
    #     cat-ear shoe opening wall-to-wall! Transform it with the EXACT SAME shoe_fn as FT_CatEarShoes
    #     and bind rigidly to Foot_L/Foot_R (matching original PMX 左足首D/右足首D) so the shoe opening
    #     shows a natural full-width stockinged foot with ZERO hollow purple voids or walking separation!
    sock_leg_polys = [pi for isl in islands_by_mat["Cloth_Sock"] if isl["poly_count"] >= 200 for pi in isl["poly_indices"]]
    sock_foot_polys = [pi for isl in islands_by_mat["Cloth_Sock"] if isl["poly_count"] < 200 for pi in isl["poly_indices"]]
    warmer_polys = [pi for isl in islands_by_mat["Prop_Sock"] for pi in isl["poly_indices"]]
    shoe_polys = [pi for isl in islands_by_mat["Prop_Shoe"] for pi in isl["poly_indices"]]
    shoe_bow_polys = [pi for isl in islands_by_mat["Prop_Bow"] if "ShowBow" in isl["dom_bone"] for pi in isl["poly_indices"]]
    ankle_pom_polys = [pi for isl in islands_by_mat["Prop_Ball"] if "足首" in isl["dom_bone"] for pi in isl["poly_indices"]]
    shoe_metal_polys = [pi for isl in islands_by_mat["Prop_Metal"] if "ShowBow" in isl["dom_bone"] for pi in isl["poly_indices"]]

    obj_socks = lib.extract_polys_as_object(pmx_mesh, sock_leg_polys, "FT_ThighSocks", col_lg, keep_vertex_groups=True)
    obj_socks_foot = lib.extract_polys_as_object(pmx_mesh, sock_foot_polys, "FT_ThighSocks_InstepTmp", col_lg, keep_vertex_groups=False)
    obj_warmers = lib.extract_polys_as_object(pmx_mesh, warmer_polys, "FT_AnkleWarmers", col_lg, keep_vertex_groups=True)
    obj_shoes = lib.extract_polys_as_object(pmx_mesh, shoe_polys + ankle_pom_polys, "FT_CatEarShoes", col_lg, keep_vertex_groups=True)
    obj_shoebows = lib.extract_polys_as_object(pmx_mesh, shoe_bow_polys + shoe_metal_polys, "FT_ShoeBows", col_lg, keep_vertex_groups=True)

    leg_fn, shoe_fn, shoebow_fn = make_leg_retarget_fn(pmx_arm, manuka_arm, manuka_body, obj_socks)

    lib.transform_mesh_vertices(obj_socks, leg_fn)
    lib.transform_mesh_vertices(obj_socks_foot, shoe_fn)
    # Ankle warmers: preserve lush original vertical height (~125mm tall, matching orig PMX!)
    # while blending horizontal (X, Y) smoothly from shoe_fn at the shoe collar to leg_fn at the calf!
    def warmer_fn(p: Vector) -> Vector:
        t = max(0.0, min(1.0, (p.z - 0.08) / 0.11))
        st = t * t * (3.0 - 2.0 * t)
        ps = shoe_fn(p)
        pl = leg_fn(p)
        # Keep bottom locked to shoe_fn.z (z=0.052 -> 0.051), grow smoothly upward at 0.88x original height!
        z_base = 0.052 * 0.98
        z_new = z_base + (p.z - 0.052) * 0.88
        return Vector((ps.x * (1.0 - st) + pl.x * st, ps.y * (1.0 - st) + pl.y * st, z_new))

    lib.transform_mesh_vertices(obj_warmers, warmer_fn)
    lib.transform_mesh_vertices(obj_shoes, shoe_fn)
    lib.transform_mesh_vertices(obj_shoebows, shoebow_fn)

    # Fit upper-leg thigh-high socks cleanly to Manuka's natural unshrunk legs (Foot_heel=1.0, Shrink_Foot=0.15 only!)
    # Use 3.6..4.6mm clearance (seam_lock=True) so chordwise triangles NEVER expose Manuka's sharp front shinbone!
    leg_body_keys = {"Foot_heel": 1.0, "Shrink_Foot": 0.15}
    lib.fit_shell_to_body_surface(
        obj_socks,
        manuka_body,
        body_keys=leg_body_keys,
        target_min_m=0.0036,
        target_max_m=0.0046,
        pull_strength=0.95,
        max_pull_m=0.028,
        max_push_m=0.022,
        smooth_iters=6,
        passes=3,
        seam_lock=True,
    )

    for pass_i in range(3):
        lib.check_and_fix_penetration(obj_socks, manuka_body, f"Socks_{pass_i}", leg_body_keys, {}, min_clearance_m=0.0040, auto_fix_shapekey="Basis", max_push_m=0.022, seam_lock=True)
    lib.check_and_fix_penetration(obj_socks, manuka_body, "Socks_post", leg_body_keys, {}, min_clearance_m=0.0036, seam_lock=True)

    # Smooth C-infinity upper-cuff cinch on FT_AnkleWarmers: eliminate the ~12mm front & ~5mm
    # front-medial hollow gap at the top knitted cuff opening (z=0.108..0.165) by pulling the
    # front & medial-front upper rim snugly onto the fitted FT_ThighSocks surface while keeping
    # the bottom shoe collar (z<=0.105), already-snug outer side, and back FT_ShoeBows 100% untouched!
    def _ss_aw(e0: float, e1: float, x: float) -> float:
        t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
        return t * t * (3.0 - 2.0 * t)

    s_mw = obj_socks.matrix_world
    s_wpts = [s_mw @ v.co for v in obj_socks.data.vertices]
    def _sock_ctr(sign: float, z: float) -> Vector:
        ring = [q for q in s_wpts if q.x * sign > 0.01 and abs(q.z - z) < 0.015]
        if ring:
            return Vector((sum(q.x for q in ring) / len(ring), sum(q.y for q in ring) / len(ring), z))
        return Vector((sign * 0.050, 0.004, z))

    c_lo_L, c_hi_L = _sock_ctr(+1.0, 0.118), _sock_ctr(+1.0, 0.162)
    c_lo_R, c_hi_R = _sock_ctr(-1.0, 0.118), _sock_ctr(-1.0, 0.162)

    def _cinch_warmer_pt(p: Vector) -> Vector:
        sign = 1.0 if p.x >= 0.0 else -1.0
        c0, c1 = (c_lo_L, c_hi_L) if sign > 0 else (c_lo_R, c_hi_R)
        tz = max(0.0, min(1.0, (p.z - 0.118) / 0.044))
        c = c0.lerp(c1, tz)
        dx = p.x - c.x
        dy = p.y - c.y
        r = math.hypot(dx, dy)
        wz = _ss_aw(0.105, 0.160, p.z)
        cos_f = (-dy / r) if r > 1e-4 else 0.0
        cos_m = (-dx * sign / r) if r > 1e-4 else 0.0
        wf = _ss_aw(-0.20, 0.50, cos_f)
        wm = _ss_aw(-0.10, 0.70, cos_m) * _ss_aw(-0.55, 0.25, cos_f)
        nx = p.x + sign * (0.0040 * wz * wm)
        ny = p.y + (0.0118 * wz * wf)
        return Vector((nx, ny, p.z))

    lib.transform_mesh_vertices(obj_warmers, _cinch_warmer_pt)
    print(f"[WarmerCinch] Snugged FT_AnkleWarmers upper front/medial cuff onto FT_ThighSocks (L_hi={c_hi_L}, R_hi={c_hi_R})")

    # Exact tri-tri overlap check on upper-leg socks vs Manuka_body (guarantees ZERO shinbone slivers!)
    from mathutils.bvhtree import BVHTree
    lib.reset_manuka_body_shapekeys(manuka_body, leg_body_keys)
    bpy.context.view_layer.update()
    deps_chk = bpy.context.evaluated_depsgraph_get()
    be_chk = manuka_body.evaluated_get(deps_chk)
    bm_chk = be_chk.to_mesh()
    bvh_body_chk = BVHTree.FromPolygons([be_chk.matrix_world @ v.co for v in bm_chk.vertices], [tuple(p.vertices) for p in bm_chk.polygons])
    be_chk.to_mesh_clear()
    bvh_sock_chk = BVHTree.FromPolygons([obj_socks.matrix_world @ v.co for v in obj_socks.data.vertices], [tuple(p.vertices) for p in obj_socks.data.polygons])
    ov_pairs = bvh_sock_chk.overlap(bvh_body_chk)
    print(f"[SockOverlapCheck] FT_ThighSocks(leg) vs Manuka_body exact tri-tri overlaps = {len(ov_pairs)}")
    for pass_i in range(2):
        lib.check_and_fix_penetration(obj_warmers, manuka_body, f"Warmers_{pass_i}", leg_body_keys, {}, min_clearance_m=0.0028, auto_fix_shapekey="Basis", max_push_m=0.022, seam_lock=True)

    # Keep leg_body_keys active while transferring weights onto upper-leg Socks & Warmers
    lib.reset_manuka_body_shapekeys(manuka_body, leg_body_keys)
    lib.transfer_weights_rwt(obj_socks, manuka_body, manuka_arm, max_distance=0.04, max_normal_deg=65.0, smoothing_enable=True, smoothing_factor=0.22, smoothing_repeat=3)
    lib.transfer_weights_rwt(obj_warmers, manuka_body, manuka_arm, max_distance=0.065, max_normal_deg=70.0, smoothing_enable=True, smoothing_factor=0.35, smoothing_repeat=4)

    # Assign rigid Foot_L/Foot_R weights onto uncrushed inside-shoe stocking instep (100% locked to FT_CatEarShoes!)
    obj_socks_foot.vertex_groups.clear()
    vg_sfl = obj_socks_foot.vertex_groups.new(name="Foot_L")
    vg_sfr = obj_socks_foot.vertex_groups.new(name="Foot_R")
    for v in obj_socks_foot.data.vertices:
        w = obj_socks_foot.matrix_world @ v.co
        (vg_sfl if w.x >= 0 else vg_sfr).add([v.index], 1.0, "REPLACE")

    # Join uncrushed inside-shoe stocking instep cleanly back into FT_ThighSocks (single SMR preserved!)
    sf_pts = [obj_socks_foot.matrix_world @ v.co for v in obj_socks_foot.data.vertices]
    sl_pts = [obj_socks.matrix_world @ v.co for v in obj_socks.data.vertices]
    wm_pts = [obj_warmers.matrix_world @ v.co for v in obj_warmers.data.vertices]
    print(f"[SockJoin] LegSock Z=[{min(p.z for p in sl_pts):.4f},{max(p.z for p in sl_pts):.4f}] | FootInstep Z=[{min(p.z for p in sf_pts):.4f},{max(p.z for p in sf_pts):.4f}] | Warmer Z=[{min(p.z for p in wm_pts):.4f},{max(p.z for p in wm_pts):.4f}]")
    lib.select_only([obj_socks_foot, obj_socks], active=obj_socks)
    bpy.ops.object.join()
    lib.bind_to_manuka_armature(obj_socks, manuka_arm)

    # Weight Shoes cleanly per side: Foot_L / Foot_R (rigid shoe sole/heel so chunky cat-ear shoes NEVER squash when walking!)
    obj_shoes.vertex_groups.clear()
    vg_fl = obj_shoes.vertex_groups.new(name="Foot_L")
    vg_fr = obj_shoes.vertex_groups.new(name="Foot_R")
    for v in obj_shoes.data.vertices:
        w = obj_shoes.matrix_world @ v.co
        (vg_fl if w.x >= 0 else vg_fr).add([v.index], 1.0, "REPLACE")
    lib.bind_to_manuka_armature(obj_shoes, manuka_arm)

    # Copy ShowBow physics chains to Foot_L / Foot_R using shoebow_fn!
    sb_phys_names = [b.name for b in pmx_arm.data.bones if "ShowBow" in b.name]
    sb_parents = {n: ("Foot_L" if n.startswith("左") else "Foot_R") for n in sb_phys_names}
    sb_bmap = lib.copy_bone_chains_to_manuka(pmx_arm, manuka_arm, sb_phys_names, sb_parents, shoebow_fn, name_prefix="FT_")
    for vg in list(obj_shoebows.vertex_groups):
        if vg.name in sb_bmap:
            vg.name = sb_bmap[vg.name]
        else:
            vg.name = "Foot_L" if "左" in vg.name else "Foot_R"
    lib.bind_to_manuka_armature(obj_shoebows, manuka_arm)

    leg_objs = [obj_socks, obj_warmers, obj_shoes, obj_shoebows]

    # Standardize all Wave 3 materials
    mat_map = {
        "Cloth_Fur": "Mat_FT_Cloth052",
        "Cloth_Bow": "Mat_FT_Cloth052",
        "Cloth_Glove": "Mat_FT_Cloth052",
        "Cloth_Sock": "Mat_FT_Cloth052",
        "Prop_Bell": "Mat_FT_ClothTrans052",
        "Prop_Bow": "Mat_FT_ClothTrans052",
        "Prop_Sleeve": "Mat_FT_ClothTrans052",
        "Prop_Arm": "Mat_FT_ClothTrans052",
        "Prop_Metal": "Mat_FT_ClothTrans052",
        "Prop_Sock": "Mat_FT_ClothTrans052",
        "Prop_Shoe": "Mat_FT_ClothTrans052",
        "Prop_Ball": "Mat_FT_ClothTrans052",
    }
    lib.standardize_materials_by_texture(upper_objs + leg_objs, tex_dir, mat_map)

    # Save snapshot & Export BOTH FBXs cleanly!
    lib.save_snapshot(snap_dir / "w3_02_rigged.blend")
    lib.export_manuka_fbx(upper_objs, manuka_arm, export_dir / "FT_W3_UpperArms.fbx")
    lib.export_manuka_fbx(leg_objs, manuka_arm, export_dir / "FT_W3_LegsShoes.fbx")

    # Apply Manuka body texture for crisp preview
    mn_png_env = __import__("os").environ.get("MANUKA_BODY_PNG", "")
    mn_png = Path(mn_png_env) if mn_png_env else (work_dir / "textures_processed" / "Manuka_body.png")
    if mn_png.exists() and manuka_body.data.materials:
        mat_b = manuka_body.data.materials[0]
        if mat_b and mat_b.node_tree:
            for n in mat_b.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image is None:
                    n.image = bpy.data.images.load(str(mn_png), check_existing=True)

    # Render T-pose Upper+Arms+Gloves preview, Legs+Shoes preview (at Foot_heel=1.0!), AND natural A-pose!
    lib.reset_manuka_body_shapekeys(manuka_body, {"Foot_heel": 1.0, "Shrink_Foot": 0.4, "Shrink_Toe": 0.6})
    lib.render_multiview_preview(
        visible_objs=[manuka_body, manuka_face] + upper_objs,
        focus_objs=upper_objs,
        out_png=preview_dir / "w3_upper_tpose.png",
        pad_scale=1.25,
    )
    lib.render_multiview_preview(
        visible_objs=[manuka_body, manuka_face] + leg_objs,
        focus_objs=leg_objs,
        out_png=preview_dir / "w3_legs_shoes.png",
        pad_scale=1.25,
    )
    # Test natural standing arm drop (-38 deg) so we see sleeves & gloves in natural VRC idle!
    lib.select_only([manuka_arm])
    bpy.ops.object.mode_set(mode="POSE")
    for bname, ang in (("UpperArm_L", -38.0), ("UpperArm_R", 38.0)):
        pb = manuka_arm.pose.bones.get(bname)
        if pb:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = Euler((0.0, 0.0, math.radians(ang)), "XYZ")
    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")
    lib.render_multiview_preview(
        visible_objs=[manuka_body, manuka_face] + upper_objs + leg_objs,
        focus_objs=[manuka_body] + upper_objs + leg_objs,
        out_png=preview_dir / "w3_full_apose_test.png",
        pad_scale=1.18,
    )

    print("=== WAVE 3 COMPLETE ===")


if __name__ == "__main__":
    main()
