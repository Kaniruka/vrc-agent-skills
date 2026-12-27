"""
Reusable Blender 5.3.1 Porting Library for PMX -> Manuka (VRChat).

Provides deterministic helpers for:
- Clean PMX import via mmd_tools (stripping MMD rigid bodies/joints)
- Material + welded-island + dominant-bone mesh extraction
- A-pose -> T-pose baking on source PMX armatures
- Grid-bone chain decimation (Dress/Sleeve) with smooth weight remapping
- Pure C++ Robust Weight Transfer v1.2.0 invocation
- Additive Breast_big / Breast_big_PLUS Surface Deform transfer (no double-counting)
- BVHTree signed-distance penetration checking & gentle normal push-out
- Standardized VRChat FBX export & multi-angle visual preview rendering
"""

from __future__ import annotations

import math
import os
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Callable

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree


# ---------------------------------------------------------------------------
# Scene / Object Utilities
# ---------------------------------------------------------------------------

def ensure_object_mode():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


def select_only(objs: list[bpy.types.Object], active: bpy.types.Object | None = None):
    ensure_object_mode()
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        if o and o.name in bpy.data.objects:
            o.hide_set(False)
            o.hide_viewport = False
            o.select_set(True)
    if active is not None:
        bpy.context.view_layer.objects.active = active
    elif objs:
        bpy.context.view_layer.objects.active = objs[0]


def get_manuka_objects() -> tuple[bpy.types.Object, bpy.types.Object, bpy.types.Object]:
    """Return (manuka_armature, manuka_body_mesh, manuka_face_mesh)."""
    arm = bpy.data.objects.get("Armature")
    if arm is None:
        arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
        if not arms:
            raise RuntimeError("Manuka Armature not found in scene")
        arm = arms[0]
    body = bpy.data.objects.get("Manuka_body")
    face = bpy.data.objects.get("Body")
    if body is None:
        raise RuntimeError("Manuka_body mesh not found in scene")
    return arm, body, face


def reset_manuka_body_shapekeys(body_obj: bpy.types.Object, overrides: dict[str, float] | None = None):
    """Zero all shape keys on Manuka_body, then apply optional overrides."""
    if not body_obj.data.shape_keys:
        return
    for kb in body_obj.data.shape_keys.key_blocks:
        if kb.name == "Basis":
            continue
        kb.value = 0.0
    if overrides:
        for k, v in overrides.items():
            if k in body_obj.data.shape_keys.key_blocks:
                body_obj.data.shape_keys.key_blocks[k].value = v
    bpy.context.view_layer.update()


def save_snapshot(path: str | Path):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(p))
    print(f"[Snapshot] Saved: {p}")


# ---------------------------------------------------------------------------
# Clean PMX Import via mmd_tools
# ---------------------------------------------------------------------------

def import_pmx_clean(pmx_path: str | Path, scale: float = 0.08) -> tuple[bpy.types.Object, bpy.types.Object, bpy.types.Object]:
    """
    Import PMX via mmd_tools (scale=0.08), strip all MMD rigid bodies/joints,
    and return (mmd_root, pmx_armature, pmx_mesh).
    """
    ensure_object_mode()
    before_objs = set(bpy.data.objects.keys())

    # Import only MESH and ARMATURE (skip PHYSICS/DISPLAY to avoid 361 rigid bodies + 571 joints!)
    bpy.ops.mmd_tools.import_model(
        filepath=str(pmx_path),
        types={"MESH", "ARMATURE"},
        scale=scale,
        clean_model=False,
        remove_doubles=False,
        fix_bone_order=False,
        rename_bones=False,
        log_level="ERROR",
    )

    new_objs = [bpy.data.objects[n] for n in bpy.data.objects.keys() if n not in before_objs]
    mmd_root = None
    pmx_arm = None
    pmx_mesh = None
    for o in new_objs:
        if o.type == "ARMATURE":
            pmx_arm = o
        elif o.type == "MESH" and pmx_mesh is None:
            pmx_mesh = o
        elif o.type == "EMPTY" and o.parent is None:
            mmd_root = o

    if pmx_arm is None or pmx_mesh is None:
        raise RuntimeError(f"PMX import failed to produce armature/mesh. New objects: {[o.name for o in new_objs]}")

    # Move newly imported objects into dedicated PMX_Source collection
    col = bpy.data.collections.get("PMX_Source")
    if col is None:
        col = bpy.data.collections.new("PMX_Source")
        bpy.context.scene.collection.children.link(col)
    for o in new_objs:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)

    # Remove mmd_tools non-bone utility vertex groups (e.g. mmd_edge_scale) so bone detection is 100% pure
    for vg in list(pmx_mesh.vertex_groups):
        if vg.name.startswith("mmd_"):
            pmx_mesh.vertex_groups.remove(vg)

    print(f"[PMX Import] root={mmd_root.name if mmd_root else None}, arm={pmx_arm.name} ({len(pmx_arm.data.bones)} bones), mesh={pmx_mesh.name} ({len(pmx_mesh.data.polygons)} faces, {len(pmx_mesh.data.materials)} mats)")
    return mmd_root, pmx_arm, pmx_mesh


# ---------------------------------------------------------------------------
# Deterministic Material + Welded Topology Island + Dominant Bone Extraction
# ---------------------------------------------------------------------------

def analyze_pmx_mesh_islands(pmx_mesh: bpy.types.Object) -> dict[str, list[dict[str, Any]]]:
    """
    Compute exact welded connected components per material on pmx_mesh in world space.
    Matches the deterministic ordering of pmx_preprocess.py (sorted by -tri_count, first_poly_idx).
    Returns {mat_name: [{island_id, poly_indices, vert_indices, dom_bone, z_range, x_range, center}, ...]}.
    """
    mesh = pmx_mesh.data
    mw = pmx_mesh.matrix_world
    v_world = [mw @ v.co for v in mesh.vertices]

    # Map vertex -> dominant bone vertex group name (ignoring mmd_* utility groups)
    vg_names = [vg.name for vg in pmx_mesh.vertex_groups]
    v_dom_bone = ["NONE"] * len(mesh.vertices)
    for v in mesh.vertices:
        best_w = -1.0
        best_name = "NONE"
        for g in v.groups:
            if g.group < len(vg_names):
                nm = vg_names[g.group]
                if nm.startswith("mmd_"):
                    continue
                if g.weight > best_w:
                    best_w = g.weight
                    best_name = nm
        v_dom_bone[v.index] = best_name

    # Group polygons by material
    mat_polys: dict[str, list[int]] = defaultdict(list)
    for p in mesh.polygons:
        m = mesh.materials[p.material_index] if p.material_index < len(mesh.materials) else None
        mname = m.name if m else f"MAT_{p.material_index}"
        # Strip Blender numeric suffixes like .001 if any
        base_name = mname.split(".")[0] if "." in mname and mname.split(".")[-1].isdigit() else mname
        mat_polys[base_name].append(p.index)

    result: dict[str, list[dict[str, Any]]] = {}
    for mname, p_indices in mat_polys.items():
        # Quantized spatial weld (0.01 mm = 1e-5 m tolerance, matches 1e-4 MMD units)
        weld_map: dict[tuple[int, int, int], int] = {}
        v_to_w: dict[int, int] = {}
        next_w = 0
        for pi in p_indices:
            for vi in mesh.polygons[pi].vertices:
                if vi not in v_to_w:
                    co = v_world[vi]
                    key = (int(round(co.x * 100000)), int(round(co.y * 100000)), int(round(co.z * 100000)))
                    wid = weld_map.get(key)
                    if wid is None:
                        wid = next_w
                        weld_map[key] = wid
                        next_w += 1
                    v_to_w[vi] = wid

        uf = list(range(next_w))

        def find(x: int) -> int:
            while uf[x] != x:
                uf[x] = uf[uf[x]]
                x = uf[x]
            return x

        def union(a: int, b: int):
            ra, rb = find(a), find(b)
            if ra != rb:
                uf[rb] = ra

        for pi in p_indices:
            verts = mesh.polygons[pi].vertices
            w0 = v_to_w[verts[0]]
            for vi in verts[1:]:
                union(w0, v_to_w[vi])

        comp_polys: dict[int, list[int]] = defaultdict(list)
        for pi in p_indices:
            root = find(v_to_w[mesh.polygons[pi].vertices[0]])
            comp_polys[root].append(pi)

        islands = []
        for isl_id, (_, plist) in enumerate(sorted(comp_polys.items(), key=lambda kv: (-len(kv[1]), kv[1][0]))):
            vset = set()
            for pi in plist:
                vset.update(mesh.polygons[pi].vertices)
            b_counts = Counter(v_dom_bone[vi] for vi in vset)
            dom_bone = b_counts.most_common(1)[0][0] if b_counts else "NONE"
            coords = [v_world[vi] for vi in vset]
            xs = [c.x for c in coords]
            ys = [c.y for c in coords]
            zs = [c.z for c in coords]
            center = Vector((sum(xs) / len(xs), sum(ys) / len(ys), sum(zs) / len(zs)))
            islands.append(
                {
                    "island_id": isl_id,
                    "poly_indices": plist,
                    "vert_indices": sorted(vset),
                    "poly_count": len(plist),
                    "dom_bone": dom_bone,
                    "top_bones": b_counts.most_common(4),
                    "x_range": (min(xs), max(xs)),
                    "y_range": (min(ys), max(ys)),
                    "z_range": (min(zs), max(zs)),
                    "center": center,
                }
            )
        result[mname] = islands
    return result


def extract_polys_as_object(
    src_mesh_obj: bpy.types.Object,
    poly_indices: list[int],
    new_name: str,
    target_collection: bpy.types.Collection | None = None,
    keep_vertex_groups: bool = True,
) -> bpy.types.Object:
    """
    Create a clean standalone Mesh Object containing ONLY the specified polygon indices
    from src_mesh_obj, baked into world coordinates, preserving UVs, normals, materials,
    and optionally vertex groups.
    """
    ensure_object_mode()
    poly_set = set(poly_indices)

    # Duplicate source object and delete unselected faces via bmesh
    dup = src_mesh_obj.copy()
    dup.data = src_mesh_obj.data.copy()
    dup.name = new_name
    dup.data.name = f"{new_name}_Mesh"
    if target_collection is None:
        target_collection = bpy.context.scene.collection
    target_collection.objects.link(dup)

    # Remove modifiers & shape keys & parent while baking world transform
    mw = src_mesh_obj.matrix_world.copy()
    dup.parent = None
    dup.matrix_world = mw
    dup.modifiers.clear()
    if dup.data.shape_keys:
        dup.shape_key_clear()

    # Delete unwanted faces using bmesh
    bm = bmesh.new()
    bm.from_mesh(dup.data)
    bm.faces.ensure_lookup_table()
    del_faces = [f for f in bm.faces if f.index not in poly_set]
    bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    # Clean any stray orphan vertices/edges
    orphan_verts = [v for v in bm.verts if not v.link_faces]
    if orphan_verts:
        bmesh.ops.delete(bm, geom=orphan_verts, context="VERTS")
    bm.to_mesh(dup.data)
    bm.free()
    dup.data.update()

    # Bake world transform into mesh geometry so Object transform is Identity
    select_only([dup])
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Remove unused material slots (CRITICAL: save polygon material_index BEFORE materials.clear(),
    # because Blender's materials.clear() resets every polygon's material_index to 0!)
    old_poly_mats = [p.material_index for p in dup.data.polygons]
    used_mat_idx = set(old_poly_mats)
    old_to_new = {}
    new_mats = []
    for old_i, mat in enumerate(dup.data.materials):
        if old_i in used_mat_idx:
            old_to_new[old_i] = len(new_mats)
            new_mats.append(mat)
    dup.data.materials.clear()
    for mat in new_mats:
        dup.data.materials.append(mat)
    for p, old_mi in zip(dup.data.polygons, old_poly_mats):
        p.material_index = old_to_new[old_mi]

    if not keep_vertex_groups:
        dup.vertex_groups.clear()
    else:
        # Collect used vertex group NAMES before deleting (removing shifts vg.index!)
        idx_to_name = {vg.index: vg.name for vg in dup.vertex_groups}
        used_names = set()
        for v in dup.data.vertices:
            for g in v.groups:
                if g.weight > 1e-6 and g.group in idx_to_name:
                    nm = idx_to_name[g.group]
                    if not nm.startswith("mmd_"):
                        used_names.add(nm)
        for vg in list(dup.vertex_groups):
            if vg.name not in used_names:
                dup.vertex_groups.remove(vg)

    print(f"[Extract] {new_name}: {len(dup.data.vertices)} verts, {len(dup.data.polygons)} faces, {len(dup.data.materials)} mats, {len(dup.vertex_groups)} vgroups")
    return dup


# ---------------------------------------------------------------------------
# Material Standardization (Assign Decoded Textures)
# ---------------------------------------------------------------------------

def get_or_create_preview_material(name: str, tex_dir: Path, diffuse_file: str, normal_file: str | None = None, alpha_blend: bool = False) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (100, 0)
    bsdf.inputs["Roughness"].default_value = 0.75
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.2
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    d_path = tex_dir / diffuse_file
    if d_path.exists():
        img = bpy.data.images.load(str(d_path), check_existing=True)
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        tex_node.location = (-300, 120)
        tex_node.image = img
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha_blend:
            nt.links.new(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])

    if normal_file:
        n_path = tex_dir / normal_file
        if n_path.exists():
            n_img = bpy.data.images.load(str(n_path), check_existing=True)
            n_img.colorspace_settings.name = "Non-Color"
            n_tex = nt.nodes.new("ShaderNodeTexImage")
            n_tex.location = (-300, -180)
            n_tex.image = n_img
            n_map = nt.nodes.new("ShaderNodeNormalMap")
            n_map.location = (-40, -180)
            n_map.inputs["Strength"].default_value = 0.8
            nt.links.new(n_tex.outputs["Color"], n_map.inputs["Color"])
            nt.links.new(n_map.outputs["Normal"], bsdf.inputs["Normal"])

    mat.use_backface_culling = False
    return mat


def standardize_materials_by_texture(objs: list[bpy.types.Object], tex_dir: Path, pmx_mat_to_slot: dict[str, str]):
    """
    Replace PMX per-part materials with clean consolidated materials matching Unity lilToon slots.
    pmx_mat_to_slot maps PMX base material name -> unified material name.
    """
    mat_specs = {
        "Mat_FT_Cloth052": ("cloth_052_d.png", "cloth_052_n_gl.png", False),
        "Mat_FT_ClothTrans052": ("clothtrans_052_d.png", "clothtrans_052_n_gl.png", False),
        "Mat_FT_Tail": ("clothtail_052_d.png", "clothtail_052_n_gl.png", False),
        "Mat_FT_Hair": ("hair_036_d.png", None, False),
        "Mat_FT_HairHi": ("hair_036_Hi.png", None, True),
        "Mat_FT_Pompom_Fur": ("clothtrans_052_d.png", "clothtrans_052_n_gl.png", False),
    }
    created = {}
    for slot_name, (df, nf, ab) in mat_specs.items():
        created[slot_name] = get_or_create_preview_material(slot_name, tex_dir, df, nf, ab)

    for obj in objs:
        mesh = obj.data
        old_mats = list(mesh.materials)
        slot_index_map: dict[str, int] = {}
        new_mat_list: list[bpy.types.Material] = []
        poly_new_idx = []
        for p in mesh.polygons:
            old_m = old_mats[p.material_index] if p.material_index < len(old_mats) else None
            old_name = old_m.name if old_m else ""
            base_name = old_name.split(".")[0] if "." in old_name and old_name.split(".")[-1].isdigit() else old_name
            target_slot = pmx_mat_to_slot.get(base_name, base_name)
            mat_obj = created.get(target_slot, old_m)
            key = mat_obj.name if mat_obj else "DEFAULT"
            if key not in slot_index_map:
                slot_index_map[key] = len(new_mat_list)
                new_mat_list.append(mat_obj)
            poly_new_idx.append(slot_index_map[key])

        mesh.materials.clear()
        for m in new_mat_list:
            mesh.materials.append(m)
        for p, ni in zip(mesh.polygons, poly_new_idx):
            p.material_index = ni
        mesh.update()


# ---------------------------------------------------------------------------
# Transform & Lattice Fitting Helpers
# ---------------------------------------------------------------------------

def transform_mesh_vertices(obj: bpy.types.Object, fn: Callable[[Vector], Vector]):
    """Apply an in-place world-space coordinate mapping to all vertices of obj."""
    mesh = obj.data
    mw = obj.matrix_world
    mw_inv = mw.inverted()
    for v in mesh.vertices:
        w = mw @ v.co
        w2 = fn(w)
        v.co = mw_inv @ w2
    mesh.update()


def apply_affine_anchor(
    objs: list[bpy.types.Object],
    src_anchor: Vector,
    dst_anchor: Vector,
    scale_xyz: tuple[float, float, float],
):
    """Scale each object about src_anchor by scale_xyz and translate src_anchor -> dst_anchor."""
    sx, sy, sz = scale_xyz

    def _map(p: Vector) -> Vector:
        d = p - src_anchor
        return Vector((dst_anchor.x + d.x * sx, dst_anchor.y + d.y * sy, dst_anchor.z + d.z * sz))

    for o in objs:
        transform_mesh_vertices(o, _map)


def apply_lattice_warp(
    objs: list[bpy.types.Object],
    bbox_min: Vector,
    bbox_max: Vector,
    dims: tuple[int, int, int],
    point_offset_fn: Callable[[int, int, int, Vector], Vector],
    margin: float = 0.015,
):
    """
    Create a temporary Lattice covering [bbox_min - margin, bbox_max + margin],
    displace its control points via point_offset_fn(iu, iv, iw, world_pt) -> delta_vec,
    apply the Lattice modifier to every object in objs (ensuring synchronized deformation!),
    and remove the temporary Lattice.
    """
    ensure_object_mode()
    mn = bbox_min - Vector((margin, margin, margin))
    mx = bbox_max + Vector((margin, margin, margin))
    center = (mn + mx) * 0.5
    size = mx - mn
    size.x = max(size.x, 0.01)
    size.y = max(size.y, 0.01)
    size.z = max(size.z, 0.01)

    lat_data = bpy.data.lattices.new("__TempFitLattice__")
    lat_data.points_u, lat_data.points_v, lat_data.points_w = dims
    lat_data.interpolation_type_u = "KEY_BSPLINE"
    lat_data.interpolation_type_v = "KEY_BSPLINE"
    lat_data.interpolation_type_w = "KEY_BSPLINE"

    lat_obj = bpy.data.objects.new("__TempFitLattice__", lat_data)
    bpy.context.scene.collection.objects.link(lat_obj)
    lat_obj.location = center
    lat_obj.scale = size
    bpy.context.view_layer.update()

    # Displace control points
    nu, nv, nw = dims
    for iw in range(nw):
        for iv in range(nv):
            for iu in range(nu):
                idx = iu + iv * nu + iw * nu * nv
                pt = lat_data.points[idx]
                w_pt = lat_obj.matrix_world @ Vector(pt.co_deform)
                delta = point_offset_fn(iu, iv, iw, w_pt)
                if delta.length > 0:
                    pt.co_deform = (
                        pt.co_deform[0] + delta.x / size.x,
                        pt.co_deform[1] + delta.y / size.y,
                        pt.co_deform[2] + delta.z / size.z,
                    )

    for o in objs:
        select_only([o])
        mod = o.modifiers.new(name="__TempLat__", type="LATTICE")
        mod.object = lat_obj
        bpy.ops.object.modifier_apply(modifier=mod.name)

    bpy.data.objects.remove(lat_obj, do_unlink=True)
    bpy.data.lattices.remove(lat_data, do_unlink=True)


# ---------------------------------------------------------------------------
# Copy / Reparent Selected Physics Bone Chains from PMX -> Manuka Armature
# ---------------------------------------------------------------------------

def copy_bone_chains_to_manuka(
    pmx_arm: bpy.types.Object,
    manuka_arm: bpy.types.Object,
    bone_names: list[str],
    parent_map: dict[str, str],
    pos_transform_fn: Callable[[Vector], Vector],
    name_prefix: str = "FT_",
) -> dict[str, str]:
    """
    Copy specified physics bones from pmx_arm into manuka_arm, mapping their world
    head/tail positions via pos_transform_fn, preserving parent-child chains among
    copied bones and parenting roots according to parent_map[orig_bone_name] -> manuka_bone_name.
    Returns {orig_pmx_bone_name: new_manuka_bone_name}.
    """
    ensure_object_mode()
    # Read source bone world head/tail and parent relationships
    pmx_mw = pmx_arm.matrix_world
    src_info = {}
    bone_set = set(bone_names)
    for bname in bone_names:
        b = pmx_arm.data.bones.get(bname)
        if b is None:
            print(f"[Warn] Source bone not found: {bname}")
            continue
        h_w = pos_transform_fn(pmx_mw @ b.head_local)
        t_w = pos_transform_fn(pmx_mw @ b.tail_local)
        if (t_w - h_w).length < 0.005:
            t_w = h_w + Vector((0.0, 0.0, -0.02))
        orig_parent = b.parent.name if b.parent else None
        src_info[bname] = {
            "head": h_w,
            "tail": t_w,
            "orig_parent": orig_parent if orig_parent in bone_set else None,
            "new_name": f"{name_prefix}{bname}",
        }

    # Edit Manuka armature
    select_only([manuka_arm])
    bpy.ops.object.mode_set(mode="EDIT")
    ebones = manuka_arm.data.edit_bones
    m_inv = manuka_arm.matrix_world.inverted()

    created_map = {}
    for bname, info in src_info.items():
        new_name = info["new_name"]
        if new_name in ebones:
            ebones.remove(ebones[new_name])
        eb = ebones.new(new_name)
        eb.head = m_inv @ info["head"]
        eb.tail = m_inv @ info["tail"]
        eb.use_deform = True
        created_map[bname] = new_name

    # Wire parents
    for bname, info in src_info.items():
        eb = ebones[info["new_name"]]
        if info["orig_parent"] and info["orig_parent"] in src_info:
            eb.parent = ebones[src_info[info["orig_parent"]]["new_name"]]
            eb.use_connect = False
        else:
            target_parent = parent_map.get(bname, "Chest")
            if target_parent in ebones:
                eb.parent = ebones[target_parent]
                eb.use_connect = False

    bpy.ops.object.mode_set(mode="OBJECT")
    print(f"[Bones] Copied {len(created_map)} physics bones into {manuka_arm.name}")
    return created_map


def decimate_grid_bones_to_manuka(
    pmx_arm: bpy.types.Object,
    manuka_arm: bpy.types.Object,
    mesh_objs: list[bpy.types.Object],
    col_groups: list[tuple[str, list[int], str]],
    row_groups: list[list[int]],
    bone_name_fn: Callable[[int, int], str],
    pos_transform_fn: Callable[[Vector], Vector],
    fallback_bone: str = "Hips",
    extra_bone_map: dict[str, dict[str, float]] | None = None,
) -> list[str]:
    """
    Decimate a dense PMX cloth grid of bones (row, col) into clean multi-segment PhysBone chains
    on manuka_arm, remapping and summing vertex weights smoothly across grouped columns & rows!

    Args:
      col_groups: list of (chain_name, [orig_col_indices], manuka_parent_bone_name)
      row_groups: list of [orig_row_indices] for each output segment 0..S-1
      bone_name_fn(row, col) -> original PMX bone name
      pos_transform_fn(world_pt) -> mapped Manuka world pos
    Returns list of newly created root bone names (segment 0 of each chain).
    """
    ensure_object_mode()
    pmx_mw = pmx_arm.matrix_world

    # Build mapping: orig_pmx_bone -> new_manuka_chain_bone, and compute averaged head/tail per segment
    orig_to_new: dict[str, str] = {}
    new_bones_spec: list[dict[str, Any]] = []
    root_names: list[str] = []

    for chain_name, cols, parent_manuka in col_groups:
        seg_heads: list[Vector] = []
        seg_tails: list[Vector] = []
        for s_idx, rows in enumerate(row_groups):
            new_bname = f"{chain_name}_{s_idx:02d}"
            heads = []
            tails = []
            for r in rows:
                for c in cols:
                    obn = bone_name_fn(r, c)
                    orig_to_new[obn] = new_bname
                    b = pmx_arm.data.bones.get(obn)
                    if b is not None:
                        heads.append(pos_transform_fn(pmx_mw @ b.head_local))
                        tails.append(pos_transform_fn(pmx_mw @ b.tail_local))
            if not heads:
                continue
            avg_h = sum(heads, Vector()) / len(heads)
            avg_t = sum(tails, Vector()) / len(tails)
            seg_heads.append(avg_h)
            seg_tails.append(avg_t)
            new_bones_spec.append(
                {
                    "name": new_bname,
                    "chain": chain_name,
                    "seg": s_idx,
                    "parent": f"{chain_name}_{s_idx - 1:02d}" if s_idx > 0 else parent_manuka,
                    "head": avg_h,
                    "tail": avg_t,
                }
            )
            if s_idx == 0:
                root_names.append(new_bname)

        # Make each segment's tail connect cleanly to the next segment's head for silky PhysBone alignment
        chain_specs = [sp for sp in new_bones_spec if sp["chain"] == chain_name]
        for i in range(len(chain_specs) - 1):
            chain_specs[i]["tail"] = chain_specs[i + 1]["head"].copy()
        if len(chain_specs) >= 2:
            last_dir = chain_specs[-1]["head"] - chain_specs[-2]["head"]
            if last_dir.length > 0.005:
                chain_specs[-1]["tail"] = chain_specs[-1]["head"] + last_dir * 0.85

    # Create bones in Manuka Armature
    select_only([manuka_arm])
    bpy.ops.object.mode_set(mode="EDIT")
    ebones = manuka_arm.data.edit_bones
    m_inv = manuka_arm.matrix_world.inverted()

    for sp in new_bones_spec:
        if sp["name"] in ebones:
            ebones.remove(ebones[sp["name"]])
        eb = ebones.new(sp["name"])
        eb.head = m_inv @ sp["head"]
        eb.tail = m_inv @ sp["tail"]
        if (eb.tail - eb.head).length < 0.005:
            eb.tail = eb.head + Vector((0.0, 0.0, -0.025))
        eb.use_deform = True

    for sp in new_bones_spec:
        eb = ebones[sp["name"]]
        if sp["parent"] in ebones:
            eb.parent = ebones[sp["parent"]]
            eb.use_connect = sp["seg"] > 0

    bpy.ops.object.mode_set(mode="OBJECT")

    # Remap vertex weights on each target mesh object
    extra_bone_map = extra_bone_map or {}
    for obj in mesh_objs:
        old_idx_to_name = {vg.index: vg.name for vg in obj.vertex_groups}
        # Accumulate weights per vertex -> new_bone_name
        accum: list[dict[str, float]] = [defaultdict(float) for _ in range(len(obj.data.vertices))]
        for v in obj.data.vertices:
            for g in v.groups:
                if g.weight <= 1e-6 or g.group not in old_idx_to_name:
                    continue
                oname = old_idx_to_name[g.group]
                if oname in orig_to_new:
                    accum[v.index][orig_to_new[oname]] += g.weight
                elif oname in extra_bone_map:
                    for target_bn, ratio in extra_bone_map[oname].items():
                        accum[v.index][target_bn] += g.weight * ratio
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

        select_only([obj])
        bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
        bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.25, repeat=2, expand=0.0)
        bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
        bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        bind_to_manuka_armature(obj, manuka_arm)
        print(f"[DecimateGrid] {obj.name}: remapped to {len(obj.vertex_groups)} groups ({len(root_names)} chains)")

    return root_names


def rename_vertex_groups(obj: bpy.types.Object, rename_map: dict[str, str], drop_unmapped: bool = False):
    """Rename vertex groups on obj according to rename_map."""
    for vg in list(obj.vertex_groups):
        if vg.name in rename_map:
            vg.name = rename_map[vg.name]
        elif drop_unmapped:
            obj.vertex_groups.remove(vg)


def assign_rigid_bone_weight(obj: bpy.types.Object, bone_name: str):
    """Replace all vertex weights on obj with 1.0 weight to a single bone."""
    obj.vertex_groups.clear()
    vg = obj.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")


# ---------------------------------------------------------------------------
# Pure C++ Robust Weight Transfer v1.2.0
# ---------------------------------------------------------------------------

def transfer_weights_rwt(
    target_obj: bpy.types.Object,
    source_body_obj: bpy.types.Object,
    manuka_arm: bpy.types.Object,
    max_distance: float = 0.08,
    max_normal_deg: float = 60.0,
    smoothing_enable: bool = True,
    smoothing_factor: float = 0.2,
    smoothing_repeat: int = 3,
):
    """
    Run pure-C++ Robust Weight Transfer v1.2.0 from source_body_obj -> target_obj.
    Clears old PMX vertex groups on target_obj first and binds Armature modifier cleanly.
    """
    ensure_object_mode()
    target_obj.vertex_groups.clear()

    # Ensure source_body_obj is visible & in rest state
    source_body_obj.hide_set(False)
    source_body_obj.hide_viewport = False

    settings = bpy.context.scene.robust_weight_transfer_settings
    settings.source_object = source_body_obj
    settings.shape_key_mix = False
    settings.max_distance = max_distance
    settings.max_normal_angle_difference = math.radians(max_normal_deg)
    settings.flip_vertex_normal = True
    settings.apply_to_selected = False
    settings.use_modifier = True
    settings.use_deformed_source = True
    settings.use_deformed_target = True
    settings.enforce_four_bone_limit = True
    settings.num_limit_groups = 4
    settings.group_selection = "DEFORM_POSE_BONES"
    settings.inpaint_mode = "POINT"
    settings.smoothing_enable = smoothing_enable
    settings.smoothing_factor = smoothing_factor
    settings.smoothing_repeat = smoothing_repeat

    select_only([target_obj])
    res = bpy.ops.object.skin_weight_transfer()
    print(f"[RWT v1.2.0] {target_obj.name} <- {source_body_obj.name}: {res}, groups={len(target_obj.vertex_groups)}")

    # Guarantee 4-bone limit + normalization
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Verify zero unweighted vertices
    unweighted = sum(1 for v in target_obj.data.vertices if not v.groups or sum(g.weight for g in v.groups) < 1e-4)
    if unweighted > 0:
        print(f"[RWT Warn] {target_obj.name} had {unweighted} unweighted verts -> filling via Data Transfer fallback")
        dt = target_obj.modifiers.new(name="__FillDT__", type="DATA_TRANSFER")
        dt.object = source_body_obj
        dt.use_vert_data = True
        dt.data_types_verts = {"VGROUP_WEIGHTS"}
        dt.vert_mapping = "POLYINTERP_NEAREST"
        bpy.ops.object.datalayout_transfer(modifier=dt.name)
        bpy.ops.object.modifier_apply(modifier=dt.name)
        bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
        bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
        bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
        bpy.ops.object.mode_set(mode="OBJECT")

    bind_to_manuka_armature(target_obj, manuka_arm)


def bind_to_manuka_armature(obj: bpy.types.Object, manuka_arm: bpy.types.Object):
    """Attach a single clean Armature modifier pointing to manuka_arm."""
    for m in list(obj.modifiers):
        if m.type == "ARMATURE":
            obj.modifiers.remove(m)
    mod = obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = manuka_arm
    mod.use_vertex_groups = True


# ---------------------------------------------------------------------------
# Additive Breast Shape Key Transfer (Surface Deform + Triangulate Proxy)
# ---------------------------------------------------------------------------

BREAST_BIG_KEY = "Breast_big"
BREAST_PLUS_KEY = "Breast_big_PLUS (only used with Breast_big shape key)"


def transfer_breast_shapekeys_additive(
    target_objs: list[bpy.types.Object],
    manuka_body: bpy.types.Object,
    rigid_objs: list[bpy.types.Object] | None = None,
    rigid_anchor_world: Vector | None = None,
):
    """
    Transfer Manuka's `Breast_big` and PURE ADDITIVE `Breast_big_PLUS (only used with Breast_big shape key)`
    onto target_objs via a triangulated Surface Deform proxy.

    CRITICAL MATH:
    Because Manuka activates `Breast_big_PLUS` ON TOP OF `Breast_big = 1.0`,
    storing raw deformed coordinates for (Breast_big=1, PLUS=1) would double-count
    Breast_big when both are enabled in Unity!
    Instead we compute:
      P_big  = deformed(Breast_big=1.0, PLUS=0.0)
      P_both = deformed(Breast_big=1.0, PLUS=1.0)
      Key(Breast_big) = P_big
      Key(Breast_big_PLUS) = P_basis + (P_both - P_big)
    So P_basis + Key_delta(Breast_big) + Key_delta(PLUS) == P_both EXACTLY!

    For rigid_objs (e.g., star buckle / chest pom-pom), we translate them rigidly by the
    measured delta of rigid_anchor_world on the proxy surface so hard clasps NEVER squash!
    """
    ensure_object_mode()
    reset_manuka_body_shapekeys(manuka_body)

    # Create temporary triangulated proxy copy of Manuka_body (without Armature deformation)
    proxy = manuka_body.copy()
    proxy.data = manuka_body.data.copy()
    proxy.name = "__Manuka_Body_SD_Proxy__"
    bpy.context.scene.collection.objects.link(proxy)
    proxy.modifiers.clear()
    tri = proxy.modifiers.new(name="Triangulate", type="TRIANGULATE")
    tri.quad_method = "FIXED"
    tri.ngon_method = "BEAUTY"
    proxy.hide_set(False)
    proxy.hide_viewport = False
    bpy.context.view_layer.update()

    all_deform = list(target_objs)
    deps = bpy.context.evaluated_depsgraph_get()

    for obj in all_deform:
        if obj.data.shape_keys:
            obj.shape_key_clear()
        obj.shape_key_add(name="Basis", from_mix=False)
        p_basis = [v.co.copy() for v in obj.data.vertices]

        # Temporarily disable Armature modifier during Surface Deform evaluation
        arm_mods = [m for m in obj.modifiers if m.type == "ARMATURE"]
        for m in arm_mods:
            m.show_viewport = False

        select_only([obj])
        sd = obj.modifiers.new(name="__SD_Breast__", type="SURFACE_DEFORM")
        sd.target = proxy
        sd.falloff = 4.0
        bpy.ops.object.surfacedeform_bind(modifier=sd.name)
        if not sd.is_bound:
            raise RuntimeError(f"Surface Deform failed to bind on {obj.name}")

        # 1. Evaluate Breast_big = 1.0
        proxy.data.shape_keys.key_blocks[BREAST_BIG_KEY].value = 1.0
        proxy.data.shape_keys.key_blocks[BREAST_PLUS_KEY].value = 0.0
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        eval_obj = obj.evaluated_get(deps)
        eval_mesh = eval_obj.to_mesh()
        p_big = [v.co.copy() for v in eval_mesh.vertices]
        eval_obj.to_mesh_clear()

        # 2. Evaluate Breast_big = 1.0 AND Breast_big_PLUS = 1.0
        proxy.data.shape_keys.key_blocks[BREAST_BIG_KEY].value = 1.0
        proxy.data.shape_keys.key_blocks[BREAST_PLUS_KEY].value = 1.0
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        eval_obj = obj.evaluated_get(deps)
        eval_mesh = eval_obj.to_mesh()
        p_both = [v.co.copy() for v in eval_mesh.vertices]
        eval_obj.to_mesh_clear()

        # Reset proxy & remove modifier
        proxy.data.shape_keys.key_blocks[BREAST_BIG_KEY].value = 0.0
        proxy.data.shape_keys.key_blocks[BREAST_PLUS_KEY].value = 0.0
        obj.modifiers.remove(sd)
        for m in arm_mods:
            m.show_viewport = True

        # Write exact Basis, Breast_big, and pure additive Breast_big_PLUS
        kb_big = obj.shape_key_add(name=BREAST_BIG_KEY, from_mix=False)
        kb_plus = obj.shape_key_add(name=BREAST_PLUS_KEY, from_mix=False)
        for i in range(len(p_basis)):
            kb_big.data[i].co = p_big[i]
            kb_plus.data[i].co = p_basis[i] + (p_both[i] - p_big[i])

        kb_big.value = 0.0
        kb_plus.value = 0.0
        print(f"[ShapeKeys] {obj.name}: transferred {BREAST_BIG_KEY} & additive {BREAST_PLUS_KEY}")

    # Rigidly translate hard buckles / pom-poms by nearest-surface delta at rigid_anchor_world
    if rigid_objs and rigid_anchor_world is not None:
        # Find nearest vertex on proxy at Basis
        proxy.data.shape_keys.key_blocks[BREAST_BIG_KEY].value = 0.0
        proxy.data.shape_keys.key_blocks[BREAST_PLUS_KEY].value = 0.0
        bpy.context.view_layer.update()
        pmw = proxy.matrix_world
        nearest_vi = min(range(len(proxy.data.vertices)), key=lambda i: ((pmw @ proxy.data.vertices[i].co) - rigid_anchor_world).length)
        anchor_basis = pmw @ proxy.data.shape_keys.key_blocks["Basis"].data[nearest_vi].co
        anchor_big = pmw @ proxy.data.shape_keys.key_blocks[BREAST_BIG_KEY].data[nearest_vi].co
        anchor_plus_raw = pmw @ proxy.data.shape_keys.key_blocks[BREAST_PLUS_KEY].data[nearest_vi].co
        # Note: Manuka_body's own Breast_big_PLUS key is already additive!
        d_big = anchor_big - anchor_basis
        d_plus = anchor_plus_raw - anchor_basis
        print(f"[RigidShapeKeys] anchor_vi={nearest_vi}, d_big={[round(x,4) for x in d_big]}, d_plus={[round(x,4) for x in d_plus]}")
        for robj in rigid_objs:
            if robj.data.shape_keys:
                robj.shape_key_clear()
            robj.shape_key_add(name="Basis", from_mix=False)
            kb_big = robj.shape_key_add(name=BREAST_BIG_KEY, from_mix=False)
            kb_plus = robj.shape_key_add(name=BREAST_PLUS_KEY, from_mix=False)
            inv_rot = robj.matrix_world.inverted().to_3x3()
            db_loc = inv_rot @ d_big
            dp_loc = inv_rot @ d_plus
            for i, v in enumerate(robj.data.vertices):
                kb_big.data[i].co = v.co + db_loc
                kb_plus.data[i].co = v.co + dp_loc
            kb_big.value = 0.0
            kb_plus.value = 0.0

    # Cleanup proxy
    proxy_data = proxy.data
    bpy.data.objects.remove(proxy, do_unlink=True)
    bpy.data.meshes.remove(proxy_data, do_unlink=True)


def transfer_breast_shapekeys_from_ref(
    target_objs: list[bpy.types.Object],
    manuka_body: bpy.types.Object,
    ref_breast_big: float = 0.5,
):
    """
    Bind Surface Deform while manuka_body is at ref_breast_big (e.g. 0.5, matching
    Fengtang's natural sculpted bust), then evaluate exact:
      - Basis             = deformed(Breast_big=0.0, PLUS=0.0)
      - Breast_big        = deformed(Breast_big=1.0, PLUS=0.0)
      - Breast_big_PLUS   = Basis + (deformed(1.0, 1.0) - deformed(1.0, 0.0))
    Leaves each target mesh's raw Basis geometry at Breast_big=0.0 (matching Unity's
    bind pose!), while Breast_big=0.5 reproduces the sculpted reference silhouette!
    """
    ensure_object_mode()
    reset_manuka_body_shapekeys(manuka_body, {BREAST_BIG_KEY: ref_breast_big})

    proxy = manuka_body.copy()
    proxy.data = manuka_body.data.copy()
    proxy.name = "__Manuka_Body_SD_RefProxy__"
    bpy.context.scene.collection.objects.link(proxy)
    proxy.modifiers.clear()
    tri = proxy.modifiers.new(name="Triangulate", type="TRIANGULATE")
    tri.quad_method = "FIXED"
    tri.ngon_method = "BEAUTY"
    proxy.hide_set(False)
    proxy.hide_viewport = False
    proxy.data.shape_keys.key_blocks[BREAST_BIG_KEY].value = ref_breast_big
    proxy.data.shape_keys.key_blocks[BREAST_PLUS_KEY].value = 0.0
    bpy.context.view_layer.update()

    for obj in target_objs:
        if obj.data.shape_keys:
            obj.shape_key_clear()
        arm_mods = [m for m in obj.modifiers if m.type == "ARMATURE"]
        for m in arm_mods:
            m.show_viewport = False

        select_only([obj])
        sd = obj.modifiers.new(name="__SD_BreastRef__", type="SURFACE_DEFORM")
        sd.target = proxy
        sd.falloff = 4.0
        bpy.ops.object.surfacedeform_bind(modifier=sd.name)
        if not sd.is_bound:
            raise RuntimeError(f"Surface Deform failed to bind at ref={ref_breast_big} on {obj.name}")

        def eval_at(big_v: float, plus_v: float) -> list[Vector]:
            proxy.data.shape_keys.key_blocks[BREAST_BIG_KEY].value = big_v
            proxy.data.shape_keys.key_blocks[BREAST_PLUS_KEY].value = plus_v
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            eo = obj.evaluated_get(deps)
            em = eo.to_mesh()
            pts = [v.co.copy() for v in em.vertices]
            eo.to_mesh_clear()
            return pts

        p_0 = eval_at(0.0, 0.0)
        p_100 = eval_at(1.0, 0.0)
        p_200 = eval_at(1.0, 1.0)

        # Reset proxy & remove modifier
        proxy.data.shape_keys.key_blocks[BREAST_BIG_KEY].value = ref_breast_big
        proxy.data.shape_keys.key_blocks[BREAST_PLUS_KEY].value = 0.0
        obj.modifiers.remove(sd)
        for m in arm_mods:
            m.show_viewport = True

        # Bake P_0 into base mesh so Unity bind pose matches Manuka Basis (0%)
        for i, co in enumerate(p_0):
            obj.data.vertices[i].co = co
        obj.data.update()

        obj.shape_key_add(name="Basis", from_mix=False)
        kb_big = obj.shape_key_add(name=BREAST_BIG_KEY, from_mix=False)
        kb_plus = obj.shape_key_add(name=BREAST_PLUS_KEY, from_mix=False)
        for i in range(len(p_0)):
            kb_big.data[i].co = p_100[i]
            kb_plus.data[i].co = p_0[i] + (p_200[i] - p_100[i])
        kb_big.value = 0.0
        kb_plus.value = 0.0
        print(f"[ShapeKeysFromRef={ref_breast_big}] {obj.name}: built Basis(0%), Breast_big(100%), additive PLUS")

    proxy_data = proxy.data
    bpy.data.objects.remove(proxy, do_unlink=True)
    bpy.data.meshes.remove(proxy_data, do_unlink=True)
    reset_manuka_body_shapekeys(manuka_body)


def transfer_breast_shapekeys_kernel_from_ref(
    target_objs: list[bpy.types.Object],
    manuka_body: bpy.types.Object,
    ref_breast_big: float = 0.5,
    k_neighbors: int = 24,
    sigma_m: float = 0.022,
):
    """
    Tear-free, double-wall-safe breast Shape Key transfer using smooth Gaussian/IDW
    kernel interpolation of Manuka_body's EXACT (Breast_big - Basis) and
    (Breast_big_PLUS - Basis) vertex displacement fields!

    Each target object is assumed to be sculpted/fitted at manuka_body(Breast_big=ref_breast_big).
    Produces:
      - Basis (baked into base mesh) = P_ref - ref * D_big
      - Breast_big                   = P_ref + (1 - ref) * D_big
      - Breast_big_PLUS (additive)   = Basis + D_plus
    Mathematically guarantees ZERO vertex explosion, ZERO double-wall inversion,
    and exact reproduction of P_ref when Breast_big == ref_breast_big!
    """
    from mathutils.kdtree import KDTree

    ensure_object_mode()
    kb_m_basis = manuka_body.data.shape_keys.key_blocks["Basis"]
    kb_m_big = manuka_body.data.shape_keys.key_blocks[BREAST_BIG_KEY]
    kb_m_plus = manuka_body.data.shape_keys.key_blocks[BREAST_PLUS_KEY]
    mmw = manuka_body.matrix_world
    mrot = mmw.to_3x3()

    n_body = len(kb_m_basis.data)
    # Build KDTree on Manuka_body evaluated at ref_breast_big (exact matching spatial position!)
    kd = KDTree(n_body)
    d_big_world: list[Vector] = []
    d_plus_world: list[Vector] = []
    for i in range(n_body):
        p0 = kb_m_basis.data[i].co
        p1 = kb_m_big.data[i].co
        pp = kb_m_plus.data[i].co
        db = p1 - p0
        dp = pp - p0
        p_ref = mmw @ (p0 + db * ref_breast_big)
        kd.insert(p_ref, i)
        d_big_world.append(mrot @ db)
        d_plus_world.append(mrot @ dp)
    kd.balance()

    inv_2sig2 = 1.0 / (2.0 * sigma_m * sigma_m)

    for obj in target_objs:
        if obj.data.shape_keys:
            obj.shape_key_clear()
        omw = obj.matrix_world
        inv_rot = omw.inverted().to_3x3()

        p0_list: list[Vector] = []
        p100_list: list[Vector] = []
        pplus_list: list[Vector] = []

        for v in obj.data.vertices:
            w_ref = omw @ v.co
            found = kd.find_n(w_ref, k_neighbors)
            wsum = 0.0
            db_acc = Vector((0.0, 0.0, 0.0))
            dp_acc = Vector((0.0, 0.0, 0.0))
            for _, idx, dist in found:
                wt = math.exp(-(dist * dist) * inv_2sig2)
                wsum += wt
                db_acc += d_big_world[idx] * wt
                dp_acc += d_plus_world[idx] * wt
            if wsum > 1e-12:
                db_w = db_acc / wsum
                dp_w = dp_acc / wsum
            else:
                db_w = Vector((0.0, 0.0, 0.0))
                dp_w = Vector((0.0, 0.0, 0.0))

            db_loc = inv_rot @ db_w
            dp_loc = inv_rot @ dp_w
            co_ref = v.co.copy()
            co_0 = co_ref - db_loc * ref_breast_big
            co_100 = co_ref + db_loc * (1.0 - ref_breast_big)
            co_plus = co_0 + dp_loc
            p0_list.append(co_0)
            p100_list.append(co_100)
            pplus_list.append(co_plus)

        # Bake Basis (0%) into mesh vertices so bind pose matches Manuka Basis
        for i, co0 in enumerate(p0_list):
            obj.data.vertices[i].co = co0
        obj.data.update()

        obj.shape_key_add(name="Basis", from_mix=False)
        kb_big = obj.shape_key_add(name=BREAST_BIG_KEY, from_mix=False)
        kb_plus = obj.shape_key_add(name=BREAST_PLUS_KEY, from_mix=False)
        for i in range(len(p0_list)):
            kb_big.data[i].co = p100_list[i]
            kb_plus.data[i].co = pplus_list[i]
        kb_big.value = 0.0
        kb_plus.value = 0.0
        print(f"[KernelShapeKeys ref={ref_breast_big}] {obj.name}: smooth tear-free Basis(0%), Breast_big(100%), additive PLUS")


def _build_seam_weld_groups(
    mesh_obj: bpy.types.Object,
    tol_m: float = 0.0003,
) -> tuple[list[int], dict[int, list[int]], dict[int, set[int]]]:
    """
    Group coincident vertices (UV seams / hard-edge splits within tol_m in world space)
    using Union-Find + KDTree so displacement/smoothing NEVER rips unwelded PMX seams apart!
    Returns (v_to_grp, grp_members, grp_adj).
    """
    from mathutils.kdtree import KDTree

    mesh = mesh_obj.data
    n = len(mesh.vertices)
    mw = mesh_obj.matrix_world
    pts = [mw @ v.co for v in mesh.vertices]

    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int):
        ra, rb = find(a), find(b)
        if ra != rb:
            if ra < rb:
                parent[rb] = ra
            else:
                parent[ra] = rb

    kd = KDTree(n)
    for i, p in enumerate(pts):
        kd.insert(p, i)
    kd.balance()

    for i, p in enumerate(pts):
        for _, j, _ in kd.find_range(p, tol_m):
            if j > i:
                union(i, j)

    v_to_grp = [find(i) for i in range(n)]
    grp_members: dict[int, list[int]] = defaultdict(list)
    for i, g in enumerate(v_to_grp):
        grp_members[g].append(i)

    grp_adj: dict[int, set[int]] = defaultdict(set)
    for e in mesh.edges:
        ga, gb = v_to_grp[e.vertices[0]], v_to_grp[e.vertices[1]]
        if ga != gb:
            grp_adj[ga].add(gb)
            grp_adj[gb].add(ga)

    return v_to_grp, grp_members, grp_adj


def attach_rigid_hardware_to_deformed_mesh(
    hardware_obj: bpy.types.Object,
    host_obj: bpy.types.Object,
    host_pre_world_pts: list[Vector],
    cluster_dist_m: float = 0.008,
    k_anchors: int = 24,
) -> list[dict[str, Any]]:
    """
    Rigidly move each connected hardware assembly (clustering islands within cluster_dist_m,
    e.g., front+back halves of a clasp/buckle/rivet) from its pre-fit pose on host_pre_world_pts
    onto the deformed host_obj via optimal Kabsch rigid alignment (rotation + translation).
    Preserves exact original PMX flush seating with ZERO warping and ZERO floating!
    Returns cluster anchor metadata for rigid skin-weight transfer.
    """
    import numpy as np

    ensure_object_mode()
    hmw = hardware_obj.matrix_world
    hmw_inv = hmw.inverted()
    host_mw = host_obj.matrix_world
    host_post_pts = [host_mw @ v.co for v in host_obj.data.vertices]
    if len(host_post_pts) != len(host_pre_world_pts):
        raise RuntimeError(f"Host vert count changed: {len(host_pre_world_pts)} -> {len(host_post_pts)}")

    # 1. Connected components of hardware_obj
    n_hw = len(hardware_obj.data.vertices)
    hw_pts = [hmw @ v.co for v in hardware_obj.data.vertices]
    adj: dict[int, list[int]] = defaultdict(list)
    for e in hardware_obj.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)

    visited = [False] * n_hw
    raw_islands: list[list[int]] = []
    for i in range(n_hw):
        if visited[i]:
            continue
        stack = [i]
        visited[i] = True
        comp = []
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for nb in adj[cur]:
                if not visited[nb]:
                    visited[nb] = True
                    stack.append(nb)
        raw_islands.append(comp)

    # 2. Merge islands within cluster_dist_m into rigid assemblies (front+back halves stay locked)
    n_isl = len(raw_islands)
    isl_parent = list(range(n_isl))

    def ifind(x: int) -> int:
        while isl_parent[x] != x:
            isl_parent[x] = isl_parent[isl_parent[x]]
            x = isl_parent[x]
        return x

    for a in range(n_isl):
        pts_a = [hw_pts[vi] for vi in raw_islands[a]]
        for b in range(a + 1, n_isl):
            pts_b = [hw_pts[vi] for vi in raw_islands[b]]
            min_d = min((pa - pb).length for pa in pts_a for pb in pts_b)
            if min_d <= cluster_dist_m:
                ra, rb = ifind(a), ifind(b)
                if ra != rb:
                    isl_parent[rb] = ra

    cluster_map: dict[int, list[int]] = defaultdict(list)
    for idx, comp in enumerate(raw_islands):
        cluster_map[ifind(idx)].extend(comp)
    clusters = sorted(cluster_map.values(), key=lambda c: -len(c))

    # 3. For each rigid assembly, find k_anchors nearest host_pre vertices and compute Kabsch (R, t)
    clusters_meta: list[dict[str, Any]] = []
    for ci, v_indices in enumerate(clusters):
        c_pts = [hw_pts[vi] for vi in v_indices]
        c_center = sum(c_pts, Vector()) / len(c_pts)

        # Rank every host_pre vertex by min distance to this hardware cluster
        scored = []
        for hi, hp in enumerate(host_pre_world_pts):
            # Fast bounding rejection before exact min
            if (hp - c_center).length > 0.08:
                continue
            d_min = min((hp - cp).length for cp in c_pts)
            scored.append((d_min, hi))
        scored.sort(key=lambda x: x[0])
        chosen = scored[: max(6, min(k_anchors, len(scored)))]
        if len(chosen) < 3:
            # Fallback to globally closest vertices
            scored_all = sorted((((hp - c_center).length, hi) for hi, hp in enumerate(host_pre_world_pts)), key=lambda x: x[0])
            chosen = scored_all[: max(6, min(k_anchors, len(scored_all)))]

        anchor_ids = [hi for _, hi in chosen]
        anchor_wts = [1.0 / ((d + 0.004) ** 2) for d, _ in chosen]
        w_sum = sum(anchor_wts)
        anchor_wts = [w / w_sum for w in anchor_wts]

        P = np.array([[host_pre_world_pts[hi].x, host_pre_world_pts[hi].y, host_pre_world_pts[hi].z] for hi in anchor_ids], dtype=np.float64)
        Q = np.array([[host_post_pts[hi].x, host_post_pts[hi].y, host_post_pts[hi].z] for hi in anchor_ids], dtype=np.float64)
        W = np.array(anchor_wts, dtype=np.float64)

        p_mean = (P * W[:, None]).sum(axis=0)
        q_mean = (Q * W[:, None]).sum(axis=0)
        Pc = P - p_mean
        Qc = Q - q_mean

        # Weighted covariance H = Pc^T diag(W) Qc
        H = (Pc * W[:, None]).T @ Qc
        U, S, Vt = np.linalg.svd(H)
        R = Vt.T @ U.T
        if np.linalg.det(R) < 0:
            Vt[-1, :] *= -1.0
            R = Vt.T @ U.T

        # Guard against degenerate collinear anchor patch
        rot_trace = max(-1.0, min(1.0, (np.trace(R) - 1.0) * 0.5))
        rot_deg = math.degrees(math.acos(rot_trace))
        if S[1] < 1e-6 or rot_deg > 35.0:
            R = np.eye(3)
            rot_deg = 0.0

        # Apply rigid transform to all vertices in cluster
        for vi in v_indices:
            p_arr = np.array([hw_pts[vi].x, hw_pts[vi].y, hw_pts[vi].z], dtype=np.float64)
            p_new = R @ (p_arr - p_mean) + q_mean
            hardware_obj.data.vertices[vi].co = hmw_inv @ Vector((float(p_new[0]), float(p_new[1]), float(p_new[2])))

        shift_mm = float(np.linalg.norm(q_mean - p_mean) * 1000.0)
        print(f"[RigidAttach {hardware_obj.name} C{ci}] verts={len(v_indices)}, anchors={len(anchor_ids)}, shift={shift_mm:.2f}mm, rot={rot_deg:.1f}deg")
        clusters_meta.append({"verts": v_indices, "anchors": anchor_ids, "weights": anchor_wts})

    hardware_obj.data.update()
    return clusters_meta


def copy_rigid_cluster_weights_from_host(
    hardware_obj: bpy.types.Object,
    host_obj: bpy.types.Object,
    clusters_meta: list[dict[str, Any]],
    manuka_arm: bpy.types.Object,
):
    """
    Assign each rigid hardware assembly a SINGLE uniform bone-weight distribution
    averaged from its host belt anchor patch, so rigid clasps/buckles NEVER warp
    and NEVER detach from the belt during animation!
    """
    ensure_object_mode()
    hardware_obj.vertex_groups.clear()
    host_vg_names = {vg.index: vg.name for vg in host_obj.vertex_groups}

    for ci, meta in enumerate(clusters_meta):
        bone_acc: dict[str, float] = defaultdict(float)
        for hi, aw in zip(meta["anchors"], meta["weights"]):
            v = host_obj.data.vertices[hi]
            for g in v.groups:
                if g.weight > 1e-4:
                    bone_acc[host_vg_names[g.group]] += g.weight * aw
        if not bone_acc:
            bone_acc["Hips"] = 1.0
        top4 = sorted(bone_acc.items(), key=lambda kv: -kv[1])[:4]
        tot = sum(w for _, w in top4)
        top4 = [(bn, w / tot) for bn, w in top4 if w > 1e-4]
        for bn, w in top4:
            vg = hardware_obj.vertex_groups.get(bn) or hardware_obj.vertex_groups.new(name=bn)
            vg.add(meta["verts"], w, "REPLACE")
        print(f"[RigidWeights {hardware_obj.name} C{ci}] verts={len(meta['verts'])} -> {[(b, round(w, 3)) for b, w in top4]}")

    bind_to_manuka_armature(hardware_obj, manuka_arm)


def fit_shell_to_body_surface(
    cloth_obj: bpy.types.Object,
    body_obj: bpy.types.Object,
    body_keys: dict[str, float] | None = None,
    target_min_m: float = 0.0020,
    target_max_m: float = 0.0045,
    pull_strength: float = 0.85,
    max_pull_m: float = 0.040,
    max_push_m: float = 0.025,
    smooth_iters: int = 8,
    passes: int = 2,
    region_weight_fn: Callable[[Vector], float] | None = None,
    pull_weight_fn: Callable[[Vector], float] | None = None,
    target_max_fn: Callable[[Vector], float] | None = None,
    skip_inner_wall_pull: bool = True,
    seam_lock: bool = True,
):
    """
    Bidirectional surface-contour shell fitter with SEAM-LOCKED Laplacian-smoothed
    displacement field. Pulls loose/floating garment regions inward to hug body_obj
    within [target_min_m, target_max_m] AND pushes penetrating vertices outward,
    while locking coincident UV-seam/hard-edge vertices together so seams NEVER rip!
    """
    ensure_object_mode()
    reset_manuka_body_shapekeys(body_obj, body_keys or {})
    bpy.context.view_layer.update()

    deps = bpy.context.evaluated_depsgraph_get()
    body_eval = body_obj.evaluated_get(deps)
    body_mesh = body_eval.to_mesh()
    bm_b = bmesh.new()
    bm_b.from_mesh(body_mesh)
    bmesh.ops.transform(bm_b, matrix=body_eval.matrix_world, verts=bm_b.verts)
    bvh = BVHTree.FromBMesh(bm_b)
    bm_b.free()
    body_eval.to_mesh_clear()

    if seam_lock:
        v_to_grp, grp_members, grp_adj = _build_seam_weld_groups(cloth_obj, tol_m=0.0003)
    else:
        n_v = len(cloth_obj.data.vertices)
        v_to_grp = list(range(n_v))
        grp_members = {i: [i] for i in range(n_v)}
        grp_adj = defaultdict(set)
        for e in cloth_obj.data.edges:
            a, b = e.vertices[0], e.vertices[1]
            grp_adj[a].add(b)
            grp_adj[b].add(a)

    cmw = cloth_obj.matrix_world
    inv_rot = cmw.inverted().to_3x3()
    rot_m = cmw.to_3x3()

    for p_idx in range(passes):
        raw_deltas: dict[int, Vector] = {}
        n_pull = 0
        n_push = 0
        cloth_obj.data.update()
        for g, members in grp_members.items():
            # All members of a weld group share the exact same world position
            w = cmw @ cloth_obj.data.vertices[members[0]].co
            wt = region_weight_fn(w) if region_weight_fn is not None else 1.0
            if wt <= 1e-4:
                continue
            loc, norm, idx, dist = bvh.find_nearest(w)
            if loc is None or dist > 0.08:
                continue
            vec = w - loc
            sd = vec.dot(norm)

            # Averaged normal across coincident seam vertices prevents one half of a seam flipping is_inner!
            avg_n = Vector((0.0, 0.0, 0.0))
            for vi in members:
                avg_n += (rot_m @ cloth_obj.data.vertices[vi].normal).normalized()
            is_inner = (avg_n.length > 0.25) and (avg_n.normalized().dot(norm) < -0.25)

            tmax = target_max_fn(w) if target_max_fn is not None else target_max_m
            if sd < target_min_m:
                req = (target_min_m * (0.5 if is_inner else 1.0)) - sd
                if req > 0:
                    need = min(req, max_push_m) * wt
                    raw_deltas[g] = norm.normalized() * need
                    n_push += len(members)
            elif sd > tmax:
                if skip_inner_wall_pull and is_inner:
                    continue
                pwt = pull_weight_fn(w) if pull_weight_fn is not None else 1.0
                if pwt <= 1e-4:
                    continue
                excess = sd - tmax
                pull = min(excess * pull_strength, max_pull_m) * wt * pwt
                raw_deltas[g] = -norm.normalized() * pull
                n_pull += len(members)

        # Smooth displacement vector field over seam-welded group adjacency!
        field = {g: d.copy() for g, d in raw_deltas.items()}
        for _ in range(smooth_iters):
            nxt: dict[int, Vector] = {}
            all_g = set(field.keys())
            for g in list(all_g):
                all_g.update(grp_adj[g])
            for g in all_g:
                nbs = grp_adj[g]
                if not nbs:
                    if g in field:
                        nxt[g] = field[g]
                    continue
                avg = Vector((0.0, 0.0, 0.0))
                cnt = 0
                for nb in nbs:
                    if nb in field:
                        avg += field[nb]
                        cnt += 1
                cur = field.get(g, Vector((0.0, 0.0, 0.0)))
                if cnt > 0:
                    avg /= cnt
                    nxt[g] = cur * 0.45 + avg * 0.55
                else:
                    nxt[g] = cur * 0.5
            field = nxt

        # Apply IDENTICAL smoothed delta to every vertex in each weld group!
        affected_v = 0
        for g, d in field.items():
            if d.length > 1e-6:
                d_loc = inv_rot @ d
                for vi in grp_members[g]:
                    cloth_obj.data.vertices[vi].co += d_loc
                affected_v += len(grp_members[g])
        cloth_obj.data.update()
        print(f"[FitShell {cloth_obj.name} pass {p_idx}] pulled={n_pull}, pushed={n_push}, affected={affected_v} (groups={len(grp_members)})")

    reset_manuka_body_shapekeys(body_obj)


# ---------------------------------------------------------------------------
# Quantitative BVHTree Penetration Check & Gentle Auto Push-Out
# ---------------------------------------------------------------------------

def check_and_fix_penetration(
    cloth_obj: bpy.types.Object,
    body_obj: bpy.types.Object,
    state_name: str,
    body_keys: dict[str, float],
    cloth_keys: dict[str, float],
    min_clearance_m: float = 0.0018,
    auto_fix_shapekey: str | None = None,
    max_push_m: float = 0.012,
    seam_lock: bool = True,
    inner_wall_scale: float = 0.45,
) -> dict[str, Any]:
    """
    Evaluate body_obj and cloth_obj at the specified shape key states, build BVHTree
    from body_obj, measure penetrating vertices (signed distance < min_clearance_m),
    and optionally push them gently outward along body normal into Basis or auto_fix_shapekey.
    Locks coincident UV-seam vertices together so push-out NEVER rips seams apart!
    """
    ensure_object_mode()
    reset_manuka_body_shapekeys(body_obj, body_keys)
    if cloth_obj.data.shape_keys:
        for kb in cloth_obj.data.shape_keys.key_blocks:
            if kb.name != "Basis":
                kb.value = cloth_keys.get(kb.name, 0.0)
    bpy.context.view_layer.update()

    deps = bpy.context.evaluated_depsgraph_get()
    body_eval = body_obj.evaluated_get(deps)
    body_mesh = body_eval.to_mesh()
    bm_b = bmesh.new()
    bm_b.from_mesh(body_mesh)
    bmesh.ops.transform(bm_b, matrix=body_eval.matrix_world, verts=bm_b.verts)
    bvh = BVHTree.FromBMesh(bm_b)
    bm_b.free()
    body_eval.to_mesh_clear()

    if seam_lock:
        v_to_grp, grp_members, grp_adj = _build_seam_weld_groups(cloth_obj, tol_m=0.0003)
    else:
        n_v = len(cloth_obj.data.vertices)
        v_to_grp = list(range(n_v))
        grp_members = {i: [i] for i in range(n_v)}
        grp_adj = defaultdict(set)
        for e in cloth_obj.data.edges:
            a, b = e.vertices[0], e.vertices[1]
            grp_adj[a].add(b)
            grp_adj[b].add(a)

    cloth_eval = cloth_obj.evaluated_get(deps)
    cloth_mesh = cloth_eval.to_mesh()
    cmw = cloth_eval.matrix_world
    rot_m = cmw.to_3x3()

    pen_count = 0
    max_depth = 0.0
    push_deltas_grp: dict[int, Vector] = {}
    pushed_vert_count = 0

    for g, members in grp_members.items():
        w = cmw @ cloth_mesh.vertices[members[0]].co
        loc, norm, idx, dist = bvh.find_nearest(w)
        if loc is None:
            continue
        vec = w - loc
        signed = vec.dot(norm)
        avg_n = Vector((0.0, 0.0, 0.0))
        for vi in members:
            avg_n += (rot_m @ cloth_mesh.vertices[vi].normal).normalized()
        is_inner_wall = (avg_n.length > 0.25) and (avg_n.normalized().dot(norm) < -0.25)
        req_clear = (min_clearance_m * inner_wall_scale) if is_inner_wall else min_clearance_m
        if dist < 0.025 and signed < req_clear:
            need = req_clear - signed
            if signed < 0.0:
                pen_count += len(members)
                max_depth = max(max_depth, -signed)
            if auto_fix_shapekey is not None and need <= max_push_m:
                push_deltas_grp[g] = norm.normalized() * need
                pushed_vert_count += len(members)

    cloth_eval.to_mesh_clear()

    if auto_fix_shapekey is not None and push_deltas_grp:
        smooth_field = {g: d.copy() for g, d in push_deltas_grp.items()}
        for _ in range(4):
            nxt: dict[int, Vector] = {}
            cand = set(smooth_field.keys())
            for g in list(cand):
                cand.update(grp_adj[g])
            for g in cand:
                nbs = grp_adj[g]
                avg = Vector((0.0, 0.0, 0.0))
                for nb in nbs:
                    if nb in smooth_field:
                        avg += smooth_field[nb]
                if nbs:
                    avg /= len(nbs)
                cur = smooth_field.get(g, Vector((0.0, 0.0, 0.0)))
                blended = cur * 0.55 + avg * 0.45
                if g in push_deltas_grp and blended.length < push_deltas_grp[g].length:
                    blended = push_deltas_grp[g].copy()
                if blended.length > 1e-6:
                    nxt[g] = blended
            smooth_field = nxt

        inv_rot = cloth_obj.matrix_world.inverted().to_3x3()
        if auto_fix_shapekey == "Basis":
            if cloth_obj.data.shape_keys:
                kb = cloth_obj.data.shape_keys.key_blocks["Basis"]
                for g, d in smooth_field.items():
                    d_loc = inv_rot @ d
                    for vi in grp_members[g]:
                        kb.data[vi].co += d_loc
            else:
                for g, d in smooth_field.items():
                    d_loc = inv_rot @ d
                    for vi in grp_members[g]:
                        cloth_obj.data.vertices[vi].co += d_loc
            cloth_obj.data.update()
        elif cloth_obj.data.shape_keys and auto_fix_shapekey in cloth_obj.data.shape_keys.key_blocks:
            kb = cloth_obj.data.shape_keys.key_blocks[auto_fix_shapekey]
            for g, d in smooth_field.items():
                d_loc = inv_rot @ d
                for vi in grp_members[g]:
                    kb.data[vi].co += d_loc
            cloth_obj.data.update()

    # Reset keys
    reset_manuka_body_shapekeys(body_obj)
    if cloth_obj.data.shape_keys:
        for kb in cloth_obj.data.shape_keys.key_blocks:
            if kb.name != "Basis":
                kb.value = 0.0
    bpy.context.view_layer.update()

    report = {
        "state": state_name,
        "pen_verts": pen_count,
        "max_depth_mm": round(max_depth * 1000.0, 2),
        "pushed_verts": pushed_vert_count if auto_fix_shapekey else 0,
    }
    print(f"[BVH {cloth_obj.name} @ {state_name}] pen_verts={pen_count}, max_depth={report['max_depth_mm']}mm, pushed={report['pushed_verts']}")
    return report


# ---------------------------------------------------------------------------
# VRChat Standard FBX Export
# ---------------------------------------------------------------------------

def export_manuka_fbx(mesh_objs: list[bpy.types.Object], manuka_arm: bpy.types.Object, filepath: str | Path):
    """Export ONLY the specified garment/hair mesh objects + Manuka Armature to VRChat-ready FBX."""
    ensure_object_mode()
    p = Path(filepath)
    p.parent.mkdir(parents=True, exist_ok=True)

    # Ensure Manuka_body is NOT selected and all exported objects have clean identity transform
    for o in mesh_objs:
        o.hide_set(False)
        o.hide_viewport = False
        bind_to_manuka_armature(o, manuka_arm)

    manuka_arm.hide_set(False)
    manuka_arm.hide_viewport = False
    select_only(mesh_objs + [manuka_arm], active=manuka_arm)

    bpy.ops.export_scene.fbx(
        filepath=str(p),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        apply_scale_options="FBX_SCALE_ALL",
        add_leaf_bones=False,
        use_armature_deform_only=True,
        bake_anim=False,
        mesh_smooth_type="FACE",
        path_mode="AUTO",
        axis_forward="-Z",
        axis_up="Y",
    )
    print(f"[FBX Export] {p} ({p.stat().st_size:,} bytes) — meshes={[o.name for o in mesh_objs]}")


# ---------------------------------------------------------------------------
# Multi-Angle Offscreen Preview Renderer (Workbench Material)
# ---------------------------------------------------------------------------

def render_multiview_preview(
    visible_objs: list[bpy.types.Object],
    focus_objs: list[bpy.types.Object],
    out_png: str | Path,
    views: list[tuple[str, tuple[float, float, float]]] | None = None,
    tile_size: int = 512,
    pad_scale: float = 1.35,
):
    """
    Render a clean multi-angle tiled PNG preview (Workbench TEXTURE mode, studio lighting)
    of visible_objs framed around focus_objs. Pure Blender + numpy (no PIL required).
    """
    import numpy as np

    if os.environ.get("SKIP_BLENDER_PREVIEW") == "1":
        print(f"[Preview] Skipped (SKIP_BLENDER_PREVIEW=1): {out_png}")
        return

    ensure_object_mode()
    if views is None:
        views = [
            ("Front", (0.0, -1.0, 0.05)),
            ("3/4 L", (-0.75, -0.75, 0.10)),
            ("Right", (1.0, 0.0, 0.05)),
            ("Back", (0.0, 1.0, 0.08)),
        ]

    # Save visibility state
    vis_set = {o.name for o in visible_objs}
    saved_hide = {}
    for o in bpy.data.objects:
        if o.type == "MESH":
            saved_hide[o.name] = (o.hide_viewport, o.hide_render)
            show = o.name in vis_set
            o.hide_viewport = not show
            o.hide_render = not show

    # Compute focus bounding box
    pts = []
    deps = bpy.context.evaluated_depsgraph_get()
    for o in focus_objs:
        ev = o.evaluated_get(deps)
        for corner in ev.bound_box:
            pts.append(ev.matrix_world @ Vector(corner))
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    center = (mn + mx) * 0.5
    radius = max((mx - mn).length * 0.5, 0.08)

    # Setup Workbench engine
    scene = bpy.context.scene
    old_engine = scene.render.engine
    old_res = (scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage)
    old_cam = scene.camera

    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.display.shading.show_specular_highlight = True
    scene.display.shading.show_cavity = True
    scene.render.resolution_x = tile_size
    scene.render.resolution_y = tile_size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    if scene.world:
        scene.world.color = (0.86, 0.89, 0.93)

    cam_data = bpy.data.cameras.new("__PreviewCam__")
    cam_data.lens = 55.0
    cam_obj = bpy.data.objects.new("__PreviewCam__", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    fov = 2.0 * math.atan(cam_data.sensor_width / (2.0 * cam_data.lens))
    dist = (radius * pad_scale) / math.sin(fov * 0.5)

    out_path = Path(out_png)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_path.parent / "_tmp_tiles"
    tmp_dir.mkdir(exist_ok=True)

    tile_arrays = []
    for i, (label, vdir) in enumerate(views):
        d = Vector(vdir).normalized()
        cam_obj.location = center + d * dist
        rot_quat = (center - cam_obj.location).to_track_quat("-Z", "Y")
        cam_obj.rotation_euler = rot_quat.to_euler()
        tile_file = tmp_dir / f"tile_{i}.png"
        scene.render.filepath = str(tile_file)
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(str(tile_file), check_existing=False)
        arr = np.array(im.pixels[:], dtype=np.float32).reshape((im.size[1], im.size[0], 4))
        tile_arrays.append(arr)
        bpy.data.images.remove(im)

    # Compose grid in numpy (bottom-up Blender image convention)
    cols = min(len(tile_arrays), 4)
    rows = math.ceil(len(tile_arrays) / cols)
    out_w = cols * tile_size
    out_h = rows * tile_size
    canvas = np.full((out_h, out_w, 4), [0.12, 0.13, 0.15, 1.0], dtype=np.float32)
    for idx, arr in enumerate(tile_arrays):
        r, c = divmod(idx, cols)
        # Top row has highest y in Blender bottom-up array
        y0 = (rows - 1 - r) * tile_size
        x0 = c * tile_size
        canvas[y0 : y0 + tile_size, x0 : x0 + tile_size, :] = arr

    out_img = bpy.data.images.new("__PreviewOut__", width=out_w, height=out_h, alpha=False)
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = str(out_path)
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)

    # Restore scene
    scene.camera = old_cam
    bpy.data.objects.remove(cam_obj, do_unlink=True)
    bpy.data.cameras.remove(cam_data, do_unlink=True)
    scene.render.engine = old_engine
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = old_res
    for name, (hv, hr) in saved_hide.items():
        o = bpy.data.objects.get(name)
        if o:
            o.hide_viewport = hv
            o.hide_render = hr

    print(f"[Preview] Rendered: {out_path}")
