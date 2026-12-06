import os
import sys
import math
import argparse
import tempfile
from collections import deque
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Quaternion, Matrix, kdtree
from mathutils.bvhtree import BVHTree
import numpy as np

MORPH_NAMES = ['Fat', 'Thin', 'ShoulderWidth', 'ChestSize', 'WaistWidth', 'HipWidth']

if not bpy.context.preferences.addons.get("bl_ext.blender_org.mpfb"):
    try:
        bpy.ops.preferences.addon_enable(module="bl_ext.blender_org.mpfb")
    except Exception as ex:
        print(f"[WARN] Could not explicitly enable bl_ext.blender_org.mpfb: {ex}")

from bl_ext.blender_org.mpfb.services.humanservice import HumanService
from bl_ext.blender_org.mpfb.services.targetservice import TargetService
from bl_ext.blender_org.mpfb.services.locationservice import LocationService


def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for col in (bpy.data.armatures, bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.cameras, bpy.data.lights):
        for block in list(col):
            if block.users == 0:
                col.remove(block)


def resolve_user_asset(rel_path: str) -> str:
    user_data = Path(LocationService.get_user_data())
    p = user_data / rel_path
    if not p.exists():
        raise FileNotFoundError(f"MPFB2 asset not found: {p}")
    return str(p)


def smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def extract_mhmat_textures(mhmat_path: Path | None):
    diffuse = None
    normal = None
    if not mhmat_path or not mhmat_path.exists():
        return None, None
    folder = mhmat_path.parent
    for line in mhmat_path.read_text("utf-8", "ignore").splitlines():
        s = line.strip()
        if s.startswith("diffuseTexture "):
            cand = folder / s.split(None, 1)[1].strip()
            if cand.exists():
                diffuse = str(cand)
        elif s.startswith("normalmapTexture "):
            cand = folder / s.split(None, 1)[1].strip()
            if cand.exists():
                normal = str(cand)
    return diffuse, normal


def find_mhmat_for_mhclo(mhclo_path: str) -> Path | None:
    p = Path(mhclo_path)
    folder = p.parent
    for line in p.read_text("utf-8", "ignore").splitlines():
        if line.strip().startswith("material "):
            cand = folder / line.strip().split(None, 1)[1].strip()
            if cand.exists():
                return cand
    mhmats = list(folder.glob("*.mhmat"))
    return mhmats[0] if mhmats else None


def process_and_save_rgb_jpg(
    src_path: str,
    temp_dir: Path,
    tag_name: str,
    max_dim: int = 512,
    mode: str = "raw",
    colorspace: str = "sRGB",
) -> bpy.types.Image:
    """Load texture, apply AAA look enhancement (warm_skin | neutral_cloth | raw), save clean JPEG."""
    img = bpy.data.images.load(src_path, check_existing=False)
    w, h = img.size
    if w > 0 and h > 0 and max(w, h) > max_dim:
        scale = max_dim / float(max(w, h))
        img.scale(max(64, int(round(w * scale))), max(64, int(round(h * scale))))
    w, h = img.size

    if mode != "raw":
        arr = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(arr)
        arr = arr.reshape((h, w, 4))
        rgb = arr[:, :, :3]
        alpha = arr[:, :, 3]

        if mode == "neutral_cloth":
            lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
            mask = alpha > 0.05
            mean_l = float(np.mean(lum[mask])) if np.any(mask) else 0.5
            # Balanced bright neutral map [0.64 .. 0.98] keeping folds, seams, buttons sharp
            neutral = np.clip(0.89 + (lum - mean_l) * 0.72, 0.60, 0.98)
            arr[:, :, 0] = neutral
            arr[:, :, 1] = neutral
            arr[:, :, 2] = neutral
            arr[:, :, 3] = 1.0
        elif mode == "warm_skin":
            # Gently warm pale/grey areas & preserve natural cheek/lip/knuckle flush
            lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
            warm = np.zeros_like(rgb)
            warm[:, :, 0] = np.clip(rgb[:, :, 0] * 1.05 + 0.015, 0.0, 1.0)
            warm[:, :, 1] = np.clip(rgb[:, :, 1] * 0.985 + 0.005, 0.0, 1.0)
            warm[:, :, 2] = np.clip(rgb[:, :, 2] * 0.935, 0.0, 1.0)
            # Lift very dark shadows slightly so finger creases don't turn muddy black
            arr[:, :, :3] = np.where(lum[:, :, None] > 0.15, warm, np.clip(warm * 1.06, 0.0, 1.0))
            arr[:, :, 3] = 1.0

        img.pixels.foreach_set(arr.ravel())
        img.update()

    out_path = str(temp_dir / f"{tag_name}.jpg")
    img.filepath_raw = out_path
    img.file_format = "JPEG"
    try:
        bpy.context.scene.render.image_settings.file_format = "JPEG"
        bpy.context.scene.render.image_settings.color_mode = "RGB"
        bpy.context.scene.render.image_settings.quality = 88
    except Exception:
        pass
    img.save()
    bpy.data.images.remove(img)

    clean = bpy.data.images.load(out_path, check_existing=False)
    try:
        clean.colorspace_settings.name = colorspace
    except Exception:
        pass
    clean.pack()
    return clean


def process_and_save_rgba_png(
    src_path: str,
    temp_dir: Path,
    tag_name: str,
    max_dim: int = 512,
    lift_espresso_hair: bool = False,
) -> bpy.types.Image:
    """Preserve RGBA PNG alpha cleanly; optionally lift crushed black hair into warm espresso (#2A1B12 -> #4A3222)."""
    img = bpy.data.images.load(src_path, check_existing=False)
    w, h = img.size
    if w > 0 and h > 0 and max(w, h) > max_dim:
        scale = max_dim / float(max(w, h))
        img.scale(max(64, int(round(w * scale))), max(64, int(round(h * scale))))
    w, h = img.size

    if lift_espresso_hair:
        arr = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(arr)
        arr = arr.reshape((h, w, 4))
        rgb = arr[:, :, :3]
        lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
        # Remap dark strand values [0..1] smoothly into rich espresso highlight range (#2A1B12 -> #543927)
        t = np.clip(np.power(np.clip(lum * 1.45, 0.0, 1.0), 0.72), 0.0, 1.0)
        low_c = np.array([0.165, 0.106, 0.071], dtype=np.float32)   # ~#2A1B12
        high_c = np.array([0.340, 0.225, 0.155], dtype=np.float32)  # ~#573927
        arr[:, :, :3] = low_c + t[:, :, None] * (high_c - low_c)
        img.pixels.foreach_set(arr.ravel())
        img.update()

    out_path = str(temp_dir / f"{tag_name}.png")
    img.filepath_raw = out_path
    img.file_format = "PNG"
    try:
        bpy.context.scene.render.image_settings.file_format = "PNG"
        bpy.context.scene.render.image_settings.color_mode = "RGBA"
    except Exception:
        pass
    img.save()
    bpy.data.images.remove(img)

    clean = bpy.data.images.load(out_path, check_existing=False)
    try:
        clean.colorspace_settings.name = "sRGB"
    except Exception:
        pass
    clean.pack()
    return clean


def setup_clean_pbr_material(
    obj: bpy.types.Object,
    mat_name: str,
    temp_dir: Path,
    diffuse_path: str | None = None,
    normal_path: str | None = None,
    base_color=(1.0, 1.0, 1.0, 1.0),
    roughness: float = 0.72,
    use_alpha: bool = False,
    rgb_mode: str = "raw",
    lift_espresso_hair: bool = False,
    max_tex_dim: int = 512,
):
    while len(obj.data.materials) > 0:
        obj.data.materials.pop()
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    mat.use_backface_culling = (not use_alpha)
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (80, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = base_color
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.28

    if diffuse_path and os.path.exists(diffuse_path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.location = (-520, 140)
        if use_alpha:
            img = process_and_save_rgba_png(diffuse_path, temp_dir, f"{mat_name}_diff", max_dim=max_tex_dim, lift_espresso_hair=lift_espresso_hair)
        else:
            img = process_and_save_rgb_jpg(diffuse_path, temp_dir, f"{mat_name}_diff", max_dim=max_tex_dim, mode=rgb_mode, colorspace="sRGB")
        tex.image = img
        if rgb_mode == "neutral_cloth":
            # Multiply Texture Color * Baked Vertex Color AO ('Col') so glTF exports COLOR_0 cleanly!
            vcol = nt.nodes.new("ShaderNodeVertexColor")
            vcol.layer_name = "Col"
            vcol.location = (-520, 360)
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = 'RGBA'
            mix.blend_type = 'MULTIPLY'
            mix.inputs["Factor"].default_value = 1.0
            mix.location = (-200, 220)
            nt.links.new(tex.outputs["Color"], mix.inputs[6])
            nt.links.new(vcol.outputs["Color"], mix.inputs[7])
            nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        else:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if use_alpha:
            nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])

    if normal_path and os.path.exists(normal_path):
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.location = (-560, -180)
        nimg = process_and_save_rgb_jpg(normal_path, temp_dir, f"{mat_name}_norm", max_dim=min(max_tex_dim, 512), mode="raw", colorspace="Non-Color")
        ntex.image = nimg
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.location = (-220, -180)
        nmap.inputs["Strength"].default_value = 0.60
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    obj.data.materials.append(mat)
    return mat


def split_islands_filter(obj: bpy.types.Object, mode: str):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    visited = set()
    islands = []
    for v in bm.verts:
        if v.index in visited:
            continue
        q = deque([v])
        visited.add(v.index)
        comp = []
        while q:
            cur = q.popleft()
            comp.append(cur)
            for e in cur.link_edges:
                other = e.other_vert(cur)
                if other.index not in visited:
                    visited.add(other.index)
                    q.append(other)
        islands.append(comp)

    stats = [(c, min(v.co.z for v in c), max(v.co.z for v in c)) for c in islands]
    g_max = max(s[2] for s in stats) if stats else 0.0
    g_min = min(s[1] for s in stats) if stats else 0.0

    to_del = []
    for comp, mn, mx in stats:
        if mode == "top_only" and mx < g_max - 0.18:
            to_del.extend(comp)
        elif mode == "bottom_only" and mn > g_min + 0.30:
            to_del.extend(comp)
        elif mode == "sneakers_only" and len(comp) < 300:
            to_del.extend(comp)

    if to_del:
        bmesh.ops.delete(bm, geom=list(set(to_del)), context='VERTS')
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def trim_sleeves_before_wrists(garment_obj: bpy.types.Object, rig_obj: bpy.types.Object, margin: float = 0.020):
    """Ensure long sleeves stop cleanly 2cm BEFORE wrist joints so cuffs never clip into hands."""
    bm = bmesh.new()
    bm.from_mesh(garment_obj.data)
    bm.verts.ensure_lookup_table()

    for side in ("L", "R"):
        lw2 = rig_obj.pose.bones.get(f"lowerarm02.{side}")
        wrist = rig_obj.pose.bones.get(f"wrist.{side}")
        if not lw2 or not wrist:
            continue
        p_elbow = rig_obj.matrix_world @ lw2.head
        p_wrist = rig_obj.matrix_world @ wrist.head
        arm_vec = p_wrist - p_elbow
        arm_len = arm_vec.length
        if arm_len < 1e-4:
            continue
        arm_dir = arm_vec / arm_len
        max_proj = arm_len - margin

        for v in bm.verts:
            rel = v.co - p_elbow
            proj = rel.dot(arm_dir)
            perp = (rel - arm_dir * proj).length
            # Only vertices belonging to the arm sleeve tube near wrist
            if perp < 0.095 and proj > max_proj:
                v.co = p_elbow + arm_dir * max_proj + (rel - arm_dir * proj)

    bm.normal_update()
    bm.to_mesh(garment_obj.data)
    bm.free()
    garment_obj.data.update()


def subdivide_if_sparse(obj: bpy.types.Object, min_verts: int = 2600):
    for _ in range(2):
        if len(obj.data.vertices) >= min_verts:
            break
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        sub = obj.modifiers.new(name="AutoSubsurf", type='SUBSURF')
        sub.levels = 1
        sub.render_levels = 1
        sub.uv_smooth = 'PRESERVE_CORNERS'
        bpy.ops.object.modifier_apply(modifier=sub.name)


def push_garment_clearance(garment: bpy.types.Object, body: bpy.types.Object, min_clearance: float = 0.0065, max_z: float | None = None, max_dist: float = 0.055):
    bm_body = bmesh.new()
    bm_body.from_mesh(body.data)
    bm_body.faces.ensure_lookup_table()
    bm_body.normal_update()
    bvh = BVHTree.FromBMesh(bm_body)

    bm = bmesh.new()
    bm.from_mesh(garment.data)
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    for v in bm.verts:
        if max_z is not None and v.co.z >= max_z:
            continue
        loc, fnorm, _, dist = bvh.find_nearest(v.co)
        if loc is not None and dist < max_dist:
            signed = (v.co - loc).dot(fnorm)
            if signed < min_clearance:
                v.co = loc + fnorm * min_clearance
    bm.normal_update()
    bm.to_mesh(garment.data)
    bm.free()
    bm_body.free()
    garment.data.update()


def bake_pseudo_ao_vertex_color(garment: bpy.types.Object, body: bpy.types.Object):
    """Bake natural subtle Ambient Occlusion & fold cavity shading [0.74 .. 1.0] into COLOR_0
    so light/white clothing reveals 3D folds, collar undercuts, underarms, and crotch creases."""
    bm_body = bmesh.new()
    bm_body.from_mesh(body.data)
    bm_body.faces.ensure_lookup_table()
    bm_body.normal_update()
    bvh_body = BVHTree.FromBMesh(bm_body)

    bm = bmesh.new()
    bm.from_mesh(garment.data)
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    # Ray directions for ambient occlusion hemisphere sampling (8 rays around normal)
    mesh = garment.data
    if "Col" in mesh.color_attributes:
        mesh.color_attributes.remove(mesh.color_attributes["Col"])
    col_attr = mesh.color_attributes.new(name="Col", type='BYTE_COLOR', domain='CORNER')

    vert_ao = []
    for v in bm.verts:
        # 1. Cavity check from neighboring edge angles
        concavity = 0.0
        n_edges = len(v.link_edges)
        if n_edges > 0:
            avg_nbr = Vector((0, 0, 0))
            for e in v.link_edges:
                avg_nbr += e.other_vert(v).co
            avg_nbr /= n_edges
            inward = (avg_nbr - v.co).dot(v.normal)
            concavity = max(0.0, min(1.0, inward * 18.0))

        # 2. Proximity shadow under chin/collar, underarms, underbust, crotch
        loc, _, _, dist = bvh_body.find_nearest(v.co)
        prox = 1.0
        if loc is not None and dist < 0.012:
            prox = 0.88 + 0.12 * (dist / 0.012)

        # Underarm / armpit cavity shading
        ax = abs(v.co.x)
        az = v.co.z
        armpit = 1.0
        if 0.12 < ax < 0.23 and 1.18 < az < 1.34:
            armpit = 0.83

        ao = max(0.74, min(1.0, (1.0 - 0.18 * concavity) * prox * armpit))
        vert_ao.append(ao)

    bm_body.free()

    # Write per-corner AO linearly into color_attributes
    loop_idx = 0
    for f in bm.faces:
        for loop in f.loops:
            ao = vert_ao[loop.vert.index]
            col_attr.data[loop_idx].color = (ao, ao, ao, 1.0)
            loop_idx += 1
    bm.free()


def clean_human_helpers_keeping_weights(basemesh: bpy.types.Object):
    """Strip MakeHuman helper-*/joint-* vertices AFTER .mhclo fitting while preserving all rig bone vertex groups."""
    for mod in list(basemesh.modifiers):
        if mod.type != 'ARMATURE':
            basemesh.modifiers.remove(mod)

    del_indices = set()
    body_indices = set()
    body_grp = basemesh.vertex_groups.get("body")
    for vg in basemesh.vertex_groups:
        gname = vg.name
        is_helper = (
            gname.startswith("helper-")
            or gname.startswith("joint-")
            or gname in {"HelperGeometry", "JointCubes"}
        )
        if not is_helper and vg != body_grp:
            continue
        for v in basemesh.data.vertices:
            for g in v.groups:
                if g.group == vg.index and g.weight > 0.01:
                    if is_helper:
                        del_indices.add(v.index)
                    elif vg == body_grp:
                        body_indices.add(v.index)

    to_remove = del_indices - body_indices
    if to_remove:
        bm = bmesh.new()
        bm.from_mesh(basemesh.data)
        bm.verts.ensure_lookup_table()
        verts_del = [bm.verts[i] for i in to_remove if i < len(bm.verts)]
        bmesh.ops.delete(bm, geom=verts_del, context='VERTS')
        bm.normal_update()
        bm.to_mesh(basemesh.data)
        bm.free()
        basemesh.data.update()


def recess_inner_mouth_cavity(basemesh: bpy.types.Object):
    """Push hidden interior mouth/pharynx UV island vertices safely deeper inside the head (+Y)
    so closed-mouth avatars never show inner pink mouth lining poking through nostrils or lips."""
    mesh = basemesh.data
    uv_layer = mesh.uv_layers.active
    if not uv_layer:
        return
    uv_data = uv_layer.data
    lips_vg = basemesh.vertex_groups.get("lips")
    lips_set = set()
    if lips_vg:
        for v in mesh.vertices:
            for g in v.groups:
                if g.group == lips_vg.index and g.weight > 0.01:
                    lips_set.add(v.index)

    vert_in_pink = {}
    vert_in_outer = {}
    for poly in mesh.polygons:
        uvs = [uv_data[li].uv for li in poly.loop_indices]
        au = sum(u.x for u in uvs) / len(uvs)
        av = sum(u.y for u in uvs) / len(uvs)
        is_pink_mouth = (au > 0.72 and av < 0.16)
        for vi in poly.vertices:
            if is_pink_mouth:
                vert_in_pink[vi] = True
            else:
                vert_in_outer[vi] = True

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    moved = 0
    for vi in vert_in_pink:
        v = bm.verts[vi]
        if v.co.z < 1.25:
            continue
        if not vert_in_outer.get(vi):
            v.co.y += 0.020 if vi not in lips_set else 0.012
            moved += 1
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    print(f"[MOUTH_FIX] Recessed {moved} interior mouth/nasal cavity vertices cleanly")


def transfer_bone_weights_kdtree(src_obj: bpy.types.Object, dst_obj: bpy.types.Object, rig_obj: bpy.types.Object):
    """Smoothly transfer Armature bone weights from clean Human_Body to garment/hair meshes using 6-nearest KDTree."""
    bone_names = {b.name for b in rig_obj.data.bones}
    src_vg_map = {}
    for vg in src_obj.vertex_groups:
        if vg.name in bone_names:
            src_vg_map[vg.index] = vg.name

    kd = kdtree.KDTree(len(src_obj.data.vertices))
    for i, v in enumerate(src_obj.data.vertices):
        kd.insert(v.co, i)
    kd.balance()

    # Clear existing bone vertex groups on dst
    for vg in list(dst_obj.vertex_groups):
        if vg.name in bone_names:
            dst_obj.vertex_groups.remove(vg)

    vg_acc = {}  # bone_name -> list[(vert_idx, weight)]
    for vi, v in enumerate(dst_obj.data.vertices):
        matches = kd.find_n(v.co, 6)
        inv_dists = [1.0 / max(d, 1e-4) for _, _, d in matches]
        wsum = sum(inv_dists)
        b_weights = {}
        for (_, sidx, _), iw in zip(matches, inv_dists):
            nw = iw / wsum
            for g in src_obj.data.vertices[sidx].groups:
                bname = src_vg_map.get(g.group)
                if bname and g.weight > 0.001:
                    b_weights[bname] = b_weights.get(bname, 0.0) + g.weight * nw
        for bname, val in b_weights.items():
            if val > 0.005:
                vg_acc.setdefault(bname, []).append((vi, min(1.0, val)))

    for bname, items in vg_acc.items():
        vg = dst_obj.vertex_groups.new(name=bname)
        for vi, val in items:
            vg.add([vi], val, 'REPLACE')

    # Ensure Armature modifier points cleanly to rig_obj
    for mod in list(dst_obj.modifiers):
        if mod.type == 'ARMATURE':
            dst_obj.modifiers.remove(mod)
    arm_mod = dst_obj.modifiers.new("Armature", 'ARMATURE')
    arm_mod.object = rig_obj


def compute_hand_and_region_masks(body_obj: bpy.types.Object, rig_obj: bpy.types.Object):
    """Build exact bone-weight protection masks on clean Human_Body:
      - hand_protect[vi] = 1.0 across wrists, palms, metacarpals, and all 10 fingers (ZERO morph delta EVER!)
      - torso_leg_w[vi] = weight of spine/pelvis/legs (so WaistWidth/HipWidth/Fat NEVER touch arms or hands!)
      - head_mask[vi] = 1.0 above neck/head (z > 1.44 or head bone weights) -> ZERO morph delta
    """
    hand_keys = ("hand", "wrist", "palm", "finger", "thumb", "index", "middle", "ring", "pinky", "metacarpal", "carpal", "fingernail")
    trunk_leg_keys = ("spine", "pelvis", "root", "upperleg", "lowerleg", "leg", "thigh", "calf", "foot", "toe", "breast", "chest", "stomach", "belly", "hip")
    arm_keys = ("clavicle", "upperarm", "lowerarm", "forearm")

    vg_is_hand = {}
    vg_is_lowerarm2 = {}
    vg_is_trunk_leg = {}
    vg_is_head = {}

    for vg in body_obj.vertex_groups:
        ln = vg.name.lower()
        if ln.startswith("helper-") or ln.startswith("joint-"):
            continue
        if any(k in ln for k in hand_keys):
            vg_is_hand[vg.index] = True
        elif "lowerarm02" in ln:
            vg_is_lowerarm2[vg.index] = True
        elif any(k in ln for k in trunk_leg_keys):
            vg_is_trunk_leg[vg.index] = True
        elif any(k in ln for k in ("head", "neck", "jaw", "tongue", "eye", "orbicularis")):
            vg_is_head[vg.index] = True

    # Also prepare wrist bone coordinates for smooth distal forearm blend
    wrists = []
    for side in ("L", "R"):
        lw2 = rig_obj.pose.bones.get(f"lowerarm02.{side}")
        wr = rig_obj.pose.bones.get(f"wrist.{side}")
        if lw2 and wr:
            p_e = rig_obj.matrix_world @ lw2.head
            p_w = rig_obj.matrix_world @ wr.head
            d = (p_w - p_e)
            if d.length > 1e-4:
                wrists.append((p_e, d.normalized(), d.length))

    n_verts = len(body_obj.data.vertices)
    hand_protect = [0.0] * n_verts
    trunk_leg_w = [0.0] * n_verts
    head_mask = [0.0] * n_verts

    for i, v in enumerate(body_obj.data.vertices):
        hw = 0.0
        lw = 0.0
        tlw = 0.0
        hdw = 0.0
        for g in v.groups:
            if vg_is_hand.get(g.group):
                hw += g.weight
            elif vg_is_lowerarm2.get(g.group):
                lw += g.weight
            elif vg_is_trunk_leg.get(g.group):
                tlw += g.weight
            elif vg_is_head.get(g.group):
                hdw += g.weight

        # Geometric distance along distal forearm -> lock wrist & fingers 100%
        geo_p = 0.0
        for p_e, dir_u, arm_len in wrists:
            rel = v.co - p_e
            proj = rel.dot(dir_u)
            perp = (rel - dir_u * proj).length
            if perp < 0.095 and proj > arm_len - 0.045:
                t = (proj - (arm_len - 0.045)) / 0.045
                geo_p = max(geo_p, smoothstep(t))

        hp = max(smoothstep(hw / 0.30), geo_p, min(0.35, lw * 0.35))
        if hw >= 0.45 or geo_p >= 0.99:
            hp = 1.0
        hand_protect[i] = max(0.0, min(1.0, hp))
        trunk_leg_w[i] = max(0.0, min(1.0, tlw))
        head_mask[i] = max(0.0, min(1.0, hdw))

    return hand_protect, trunk_leg_w, head_mask


def build_six_shape_keys_on_body(body_obj: bpy.types.Object, rig_obj: bpy.types.Object):
    """Create Basis and 6 anatomical Shape Keys on Human_Body in Rest Pose with strict bone-weight hand protection."""
    hand_protect, trunk_leg_w, head_mask = compute_hand_and_region_masks(body_obj, rig_obj)

    bpy.context.view_layer.objects.active = body_obj
    if body_obj.data.shape_keys:
        body_obj.shape_key_clear()
        for kb in list(body_obj.data.shape_keys.key_blocks):
            body_obj.shape_key_remove(kb)

    basis = body_obj.shape_key_add(name="Basis", from_mix=False)
    basis.value = 1.0
    basis_coords = [v.co.copy() for v in body_obj.data.vertices]
    normals = [v.normal.copy() for v in body_obj.data.vertices]

    def band(z: float, z0: float, z1: float, falloff: float = 0.08) -> float:
        return smoothstep((z - (z0 - falloff)) / falloff) * (1.0 - smoothstep((z - z1) / falloff))

    for key_name in MORPH_NAMES:
        kb = body_obj.shape_key_add(name=key_name, from_mix=False)
        kb.value = 0.0
        for i, co in enumerate(basis_coords):
            n = normals[i]
            x, y, z = co.x, co.y, co.z

            # Strict lock on hands/wrists, lower ankles/feet, and head/neck
            hp = hand_protect[i]
            foot_lock = smoothstep((z - 0.14) / 0.10)
            head_lock = (1.0 - smoothstep((z - 1.38) / 0.06)) * (1.0 - smoothstep(head_mask[i] * 1.4))
            mask = (1.0 - hp) * foot_lock * head_lock
            if mask <= 0.0001:
                kb.data[i].co = co
                continue

            tlw = trunk_leg_w[i]
            dx, dy, dz = 0.0, 0.0, 0.0

            if key_name == "Fat":
                w_torso = band(z, 0.78, 1.36, 0.10) * tlw
                w_thigh = band(z, 0.30, 0.86, 0.12) * tlw
                w_arm = band(z, 1.04, 1.38, 0.08) * (1.0 - tlw)
                front_belly = smoothstep((-y - 0.01) / 0.10)
                push = 0.028 * w_torso + 0.026 * w_thigh + 0.016 * w_arm
                dx = n.x * push + (0.008 * (1 if x >= 0 else -1) * w_torso if abs(x) > 0.03 else 0.0)
                dy = n.y * push - 0.018 * w_torso * band(z, 0.88, 1.15, 0.10) * front_belly
            elif key_name == "Thin":
                w_body = band(z, 0.35, 1.38, 0.12) * (0.4 + 0.6 * tlw)
                pull = -0.022 * w_body
                dx = n.x * pull * (0.6 if abs(x) < 0.05 else 1.0)
                dy = n.y * pull
            elif key_name == "ShoulderWidth":
                w_sh = band(z, 1.18, 1.43, 0.07) * smoothstep((abs(x) - 0.08) / 0.07)
                dx = (0.038 if x >= 0 else -0.038) * w_sh
                dy = n.y * 0.008 * w_sh
            elif key_name == "ChestSize":
                w_ch = band(z, 1.10, 1.36, 0.07) * tlw
                front_w = smoothstep((-y) / 0.08)
                push = 0.026 * w_ch
                dx = n.x * push * 0.75
                dy = n.y * push - 0.026 * w_ch * front_w
            elif key_name == "WaistWidth":
                # Strict trunk bone weight: NEVER affects adjacent hands/arms!
                w_wa = band(z, 0.94, 1.14, 0.07) * tlw
                push = 0.032 * w_wa
                dx = n.x * push + (0.014 * (1 if x >= 0 else -1) * w_wa if abs(x) > 0.03 else 0.0)
                dy = n.y * push - 0.022 * w_wa * smoothstep((-y) / 0.08)
            elif key_name == "HipWidth":
                # Strict pelvis/thigh weight: NEVER affects hands!
                w_hip = band(z, 0.72, 1.00, 0.08) * tlw
                push = 0.034 * w_hip
                dx = n.x * push + (0.018 * (1 if x >= 0 else -1) * w_hip if abs(x) > 0.03 else 0.0)
                dy = n.y * push

            kb.data[i].co = co + Vector((dx * mask, dy * mask, dz * mask))
    body_obj.active_shape_key_index = 0
    return hand_protect


def transfer_shape_keys_kdtree(body_obj: bpy.types.Object, garment_obj: bpy.types.Object, hand_protect_body=None, safety_scale: float = 1.10, min_morph_clearance: float = 0.0060):
    body_basis = body_obj.data.shape_keys.key_blocks["Basis"]
    kd = kdtree.KDTree(len(body_basis.data))
    for i, item in enumerate(body_basis.data):
        kd.insert(item.co, i)
    kd.balance()

    if garment_obj.data.shape_keys:
        garment_obj.shape_key_clear()
        for kb in list(garment_obj.data.shape_keys.key_blocks):
            garment_obj.shape_key_remove(kb)

    garment_obj.shape_key_add(name="Basis", from_mix=False).value = 1.0
    g_coords = [v.co.copy() for v in garment_obj.data.vertices]
    g_norms = [v.normal.copy() for v in garment_obj.data.vertices]

    nbr_weights = []
    g_hand_protect = []
    for co in g_coords:
        matches = kd.find_n(co, 12)
        d0 = max(matches[0][2], 1e-4)
        sigma = max(0.035, d0 * 1.6)
        inv_2s2 = 1.0 / (2.0 * sigma * sigma)
        pairs = []
        wsum = 0.0
        hp_val = 0.0
        for _, idx, dist in matches:
            w = math.exp(-(dist * dist) * inv_2s2)
            pairs.append((idx, w))
            wsum += w
        if wsum > 1e-8:
            pairs = [(idx, w / wsum) for idx, w in pairs]
            if hand_protect_body is not None:
                hp_val = sum(hand_protect_body[idx] * w for idx, w in pairs)
        else:
            pairs = [(matches[0][1], 1.0)]
            if hand_protect_body is not None:
                hp_val = hand_protect_body[matches[0][1]]
        nbr_weights.append(pairs)
        g_hand_protect.append(hp_val)

    for key_name in MORPH_NAMES:
        src_kb = body_obj.data.shape_keys.key_blocks[key_name]
        deltas = [src_kb.data[i].co - body_basis.data[i].co for i in range(len(body_basis.data))]
        dst_kb = garment_obj.shape_key_add(name=key_name, from_mix=False)
        dst_kb.value = 0.0

        bvh_morph = None
        if key_name != "Thin" and min_morph_clearance > 0.0:
            bm_m = bmesh.new()
            bm_m.from_mesh(body_obj.data)
            bm_m.verts.ensure_lookup_table()
            for bi, bv in enumerate(bm_m.verts):
                bv.co = src_kb.data[bi].co
            bm_m.faces.ensure_lookup_table()
            bm_m.normal_update()
            bvh_morph = BVHTree.FromBMesh(bm_m)
            bm_m.free()

        for vi, co in enumerate(g_coords):
            if g_hand_protect[vi] >= 0.99:
                dst_kb.data[vi].co = co
                continue
            avg_delta = Vector((0.0, 0.0, 0.0))
            for idx, w in nbr_weights[vi]:
                avg_delta += deltas[idx] * w
            avg_delta *= (1.0 - g_hand_protect[vi])
            out_proj = avg_delta.dot(g_norms[vi])
            if out_proj > 0.0:
                avg_delta *= safety_scale
            pos = co + avg_delta

            if bvh_morph is not None:
                loc, fnorm, _, dist = bvh_morph.find_nearest(pos)
                if loc is not None and dist < 0.055:
                    signed = (pos - loc).dot(fnorm)
                    if signed < min_morph_clearance:
                        pos = loc + fnorm * min_morph_clearance
            dst_kb.data[vi].co = pos
    garment_obj.active_shape_key_index = 0


def rotate_pose_bone_world(rig_obj: bpy.types.Object, bone_name: str, axis_world: Vector, angle_deg: float):
    pb = rig_obj.pose.bones.get(bone_name)
    if not pb or abs(angle_deg) < 1e-4:
        return
    bpy.context.view_layer.update()
    q_world = Quaternion(axis_world.normalized(), math.radians(angle_deg)).to_matrix().to_4x4()
    mat_w = rig_obj.matrix_world @ pb.matrix
    head_w = mat_w.translation.copy()
    new_w = q_world @ (mat_w.to_3x3().to_4x4())
    new_w.translation = head_w
    pb.matrix = rig_obj.matrix_world.inverted() @ new_w
    bpy.context.view_layer.update()


def pose_aaa_relaxed_stance(rig_obj: bpy.types.Object):
    """Pose shoulders, arms, wrists, and all 10 fingers naturally in POSE mode using exact world-space curl axes."""
    bpy.ops.object.select_all(action='DESELECT')
    rig_obj.select_set(True)
    bpy.context.view_layer.objects.active = rig_obj
    bpy.ops.object.mode_set(mode='POSE')

    for pb in rig_obj.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
    bpy.context.view_layer.update()

    for side_str, sgn in (("L", +1.0), ("R", -1.0)):
        # 1. Relax clavicle & lower upperarm smoothly down toward torso (~19 deg) keeping ~14 deg hip clearance at 108kg
        rotate_pose_bone_world(rig_obj, f"clavicle.{side_str}", Vector((0.0, 1.0, 0.0)), sgn * 2.0)
        rotate_pose_bone_world(rig_obj, f"upperarm01.{side_str}", Vector((0.0, 1.0, 0.0)), sgn * 19.0)

        # 2. Gentle natural elbow bend slightly forward (~8 deg)
        lw1 = rig_obj.pose.bones.get(f"lowerarm01.{side_str}")
        if lw1:
            lw_dir = ((rig_obj.matrix_world @ lw1.tail) - (rig_obj.matrix_world @ lw1.head)).normalized()
            fwd = Vector((0.0, -1.0, 0.0))
            bend_axis = lw_dir.cross(fwd)
            if bend_axis.length > 1e-4:
                rotate_pose_bone_world(rig_obj, f"lowerarm01.{side_str}", bend_axis, 8.5)

        # 3. Relax wrist subtly inward toward thigh (~6 deg)
        wr = rig_obj.pose.bones.get(f"wrist.{side_str}")
        if wr:
            wr_dir = ((rig_obj.matrix_world @ wr.tail) - (rig_obj.matrix_world @ wr.head)).normalized()
            inward_thigh = Vector((-sgn, 0.15, 0.0)).normalized()
            w_axis = wr_dir.cross(inward_thigh)
            if w_axis.length > 1e-4:
                rotate_pose_bone_world(rig_obj, f"wrist.{side_str}", w_axis, 6.0)

        # 4. Compute exact posed palm inward normal for natural relaxed finger curl
        wr_b = rig_obj.pose.bones.get(f"wrist.{side_str}")
        idx_b = rig_obj.pose.bones.get(f"finger2-1.{side_str}")
        pnk_b = rig_obj.pose.bones.get(f"finger5-1.{side_str}")
        palm_inward = Vector((-sgn * 0.85, 0.45, 0.0)).normalized()
        if wr_b and idx_b and pnk_b:
            p_w = rig_obj.matrix_world @ wr_b.head
            p_i = rig_obj.matrix_world @ idx_b.head
            p_p = rig_obj.matrix_world @ pnk_b.head
            palm_dir = (0.5 * (p_i + p_p) - p_w).normalized()
            across = (p_p - p_i).normalized()
            cand = across.cross(palm_dir).normalized()
            if cand.dot(Vector((-sgn * 0.85, 0.45, 0.0))) < 0.0:
                cand = -cand
            palm_inward = cand

        # Natural anatomical finger cascade: graceful relaxed curl
        finger_curls = {
            2: (6.0, 9.0, 7.0),    # Index
            3: (9.0, 13.0, 10.0),  # Middle
            4: (12.0, 16.0, 12.0), # Ring
            5: (15.0, 19.0, 15.0), # Pinky
        }
        for f_idx, (a1, a2, a3) in finger_curls.items():
            f1 = rig_obj.pose.bones.get(f"finger{f_idx}-1.{side_str}")
            if not f1:
                continue
            f1_dir = ((rig_obj.matrix_world @ f1.tail) - (rig_obj.matrix_world @ f1.head)).normalized()
            curl_axis = f1_dir.cross(palm_inward)
            if curl_axis.length < 1e-4:
                continue
            curl_axis.normalize()
            rotate_pose_bone_world(rig_obj, f"finger{f_idx}-1.{side_str}", curl_axis, a1)
            rotate_pose_bone_world(rig_obj, f"finger{f_idx}-2.{side_str}", curl_axis, a2)
            rotate_pose_bone_world(rig_obj, f"finger{f_idx}-3.{side_str}", curl_axis, a3)

        # Thumb (finger1): gently adduct and curl slightly toward palm/index
        t1 = rig_obj.pose.bones.get(f"finger1-1.{side_str}")
        if t1:
            t_dir = ((rig_obj.matrix_world @ t1.tail) - (rig_obj.matrix_world @ t1.head)).normalized()
            thumb_target = (palm_inward * 0.75 + Vector((-sgn * 0.25, -0.35, -0.45))).normalized()
            t_axis = t_dir.cross(thumb_target)
            if t_axis.length > 1e-4:
                t_axis.normalize()
                rotate_pose_bone_world(rig_obj, f"finger1-1.{side_str}", t_axis, 7.0)
                rotate_pose_bone_world(rig_obj, f"finger1-2.{side_str}", t_axis, 9.0)
                rotate_pose_bone_world(rig_obj, f"finger1-3.{side_str}", t_axis, 8.0)

    bpy.ops.object.mode_set(mode='OBJECT')


def bake_armature_with_shapekeys(mesh_obj: bpy.types.Object, arm_obj: bpy.types.Object):
    """Evaluate exact posed mesh across Basis + all Shape Keys via depsgraph, then remove Armature cleanly."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    if not mesh_obj.data.shape_keys:
        depsgraph.update()
        eval_obj = mesh_obj.evaluated_get(depsgraph)
        mesh_eval = eval_obj.to_mesh()
        coords = [v.co.copy() for v in mesh_eval.vertices]
        eval_obj.to_mesh_clear()
        for mod in list(mesh_obj.modifiers):
            if mod.type == 'ARMATURE':
                mesh_obj.modifiers.remove(mod)
        for i, v in enumerate(mesh_obj.data.vertices):
            v.co = coords[i]
        mesh_obj.data.update()
        return

    key_names = [kb.name for kb in mesh_obj.data.shape_keys.key_blocks]
    for kb in mesh_obj.data.shape_keys.key_blocks:
        kb.value = 0.0

    baked_coords = {}
    depsgraph.update()
    eval_obj = mesh_obj.evaluated_get(depsgraph)
    eval_basis = eval_obj.to_mesh()
    baked_coords["Basis"] = [v.co.copy() for v in eval_basis.vertices]
    eval_obj.to_mesh_clear()

    for name in key_names:
        if name == "Basis":
            continue
        kb = mesh_obj.data.shape_keys.key_blocks[name]
        kb.value = 1.0
        depsgraph.update()
        eo = mesh_obj.evaluated_get(depsgraph)
        eval_k = eo.to_mesh()
        baked_coords[name] = [v.co.copy() for v in eval_k.vertices]
        eo.to_mesh_clear()
        kb.value = 0.0

    mesh_obj.shape_key_clear()
    for kb in list(mesh_obj.data.shape_keys.key_blocks) if mesh_obj.data.shape_keys else []:
        mesh_obj.shape_key_remove(kb)
    for mod in list(mesh_obj.modifiers):
        if mod.type == 'ARMATURE':
            mesh_obj.modifiers.remove(mod)

    for i, v in enumerate(mesh_obj.data.vertices):
        v.co = baked_coords["Basis"][i]
    mesh_obj.data.update()

    basis = mesh_obj.shape_key_add(name="Basis", from_mix=False)
    basis.value = 1.0
    for name in key_names:
        if name == "Basis":
            continue
        sk = mesh_obj.shape_key_add(name=name, from_mix=False)
        sk.value = 0.0
        for i, co in enumerate(baked_coords[name]):
            sk.data[i].co = co
    mesh_obj.active_shape_key_index = 0


def normalize_scene_ground_and_height(all_objs: list[bpy.types.Object], basemesh: bpy.types.Object, target_height: float = 1.72):
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    for obj in all_objs:
        obj.parent = None
        obj.select_set(True)
    bpy.context.view_layer.objects.active = basemesh
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    min_z = min((obj.matrix_world @ v.co).z for obj in all_objs for v in obj.data.vertices)
    max_body_z = max((basemesh.matrix_world @ v.co).z for v in basemesh.data.vertices)
    cur_height = max(0.5, max_body_z - min_z)
    scale_fac = target_height / cur_height

    for obj in all_objs:
        mesh = obj.data
        if mesh.shape_keys and len(mesh.shape_keys.key_blocks) > 0:
            for kb in mesh.shape_keys.key_blocks:
                for item in kb.data:
                    item.co.z = (item.co.z - min_z) * scale_fac
                    item.co.x *= scale_fac
                    item.co.y *= scale_fac
        for v in mesh.vertices:
            v.co.z = (v.co.z - min_z) * scale_fac
            v.co.x *= scale_fac
            v.co.y *= scale_fac
        mesh.update()


def push_toes_inside_shoes(basemesh: bpy.types.Object, shoes: bpy.types.Object):
    bm_shoe = bmesh.new()
    bm_shoe.from_mesh(shoes.data)
    bvh = BVHTree.FromBMesh(bm_shoe)
    bm_shoe.free()

    bm = bmesh.new()
    bm.from_mesh(basemesh.data)
    bm.normal_update()
    for v in bm.verts:
        if v.co.z < 0.095:
            loc, _, _, dist = bvh.find_nearest(v.co)
            if loc is not None and dist < 0.008:
                v.co -= v.normal * 0.0038
    bm.normal_update()
    bm.to_mesh(basemesh.data)
    bm.free()
    basemesh.data.update()


def set_smooth_all(objs: list[bpy.types.Object]):
    for obj in objs:
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.shade_smooth()


def render_verification_shots(objs: list[bpy.types.Object], basemesh: bpy.types.Object, shots: list[dict]):
    scene = bpy.context.scene
    engines = {e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items}
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else ("BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "CYCLES")

    world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
    scene.world = world
    if world.use_nodes and world.node_tree.nodes.get("Background"):
        world.node_tree.nodes["Background"].inputs[0].default_value = (0.85, 0.88, 0.92, 1.0)
        world.node_tree.nodes["Background"].inputs[1].default_value = 0.8

    cam_data = bpy.data.cameras.new("CheckCam")
    cam_obj = bpy.data.objects.new("CheckCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    light_data = bpy.data.lights.new("CheckSun", type='SUN')
    light_data.energy = 2.8
    light_obj = bpy.data.objects.new("CheckSun", light_data)
    scene.collection.objects.link(light_obj)
    light_obj.rotation_euler = (math.radians(48), math.radians(-20), math.radians(28))

    for shot in shots:
        visible_names = shot["visible"]
        morphs = shot.get("morphs", {})
        for obj in objs:
            show = (obj.name == "Human_Body" or obj.name.startswith("Perm_") or obj.name in visible_names)
            obj.hide_render = not show
            obj.hide_viewport = not show
            if obj.data.shape_keys:
                for kb in obj.data.shape_keys.key_blocks:
                    if kb.name != "Basis":
                        kb.value = float(morphs.get(kb.name, 0.0))

        cam_data.lens = shot.get("lens", 45)
        cam_obj.location = Vector(shot["cam_loc"])
        direction = Vector(shot["look_at"]) - cam_obj.location
        cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        scene.render.resolution_x = shot.get("w", 768)
        scene.render.resolution_y = shot.get("h", 1024)
        scene.render.filepath = shot["out"]
        bpy.ops.render.render(write_still=True)

    # Reset all shape keys to 0 and unhide all before GLB export
    for obj in objs:
        obj.hide_render = False
        obj.hide_viewport = False
        if obj.data.shape_keys:
            for kb in obj.data.shape_keys.key_blocks:
                if kb.name != "Basis":
                    kb.value = 0.0
    bpy.data.objects.remove(cam_obj, do_unlink=True)
    bpy.data.objects.remove(light_obj, do_unlink=True)


def export_glb(out_glb: str):
    import shutil
    os.makedirs(os.path.dirname(out_glb), exist_ok=True)
    tmp_glb = os.path.join(tempfile.gettempdir(), f"export_{os.path.basename(out_glb)}")
    if os.path.exists(tmp_glb):
        os.remove(tmp_glb)
    valid_props = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
    desired = {
        "filepath": tmp_glb,
        "export_format": "GLB",
        "export_yup": True,
        "export_apply": False,
        "export_morph": True,
        "export_morph_normal": True,
        "export_materials": "EXPORT",
        "export_image_format": "AUTO",
        "export_texcoords": True,
        "export_normals": True,
        "export_attributes": False,
        "export_animations": False,
    }
    kwargs = {k: v for k, v in desired.items() if k in valid_props}
    bpy.ops.export_scene.gltf(**kwargs)
    if os.path.exists(out_glb):
        try:
            os.remove(out_glb)
        except OSError:
            old_tmp = out_glb + ".old"
            if os.path.exists(old_tmp):
                try: os.remove(old_tmp)
                except OSError: pass
            try:
                os.replace(out_glb, old_tmp)
            except OSError:
                pass
    shutil.copy2(tmp_glb, out_glb)
    print(f"[EXPORT] Wrote {out_glb} ({os.path.getsize(out_glb)/1024.0:.1f} KB)")


def build_avatar(gender: str, out_glb: str, preview_dir: str):
    clear_scene()
    is_female = (gender == "female")
    tex_temp = Path(tempfile.mkdtemp(prefix=f"mpfb_aaa_{gender}_"))

    # 1. Create clean base human with all 19,158 verts & bake macro details
    macro = TargetService.get_default_macro_info_dict()
    if is_female:
        macro.update({"gender": 0.0, "age": 0.26, "muscle": 0.38, "weight": 0.46, "height": 0.50, "cupsize": 0.52, "firmness": 0.55})
    else:
        macro.update({"gender": 1.0, "age": 0.30, "muscle": 0.55, "weight": 0.50, "height": 0.50})
    macro["race"] = {"asian": 0.45, "caucasian": 0.45, "african": 0.10}

    basemesh = HumanService.create_human(
        mask_helpers=False,
        detailed_helpers=True,
        extra_vertex_groups=True,
        feet_on_ground=True,
        scale=0.1,
        macro_detail_dict=macro,
    )
    basemesh.name = "Human_Body"
    basemesh.data.name = "Human_Body"
    TargetService.bake_targets(basemesh)

    # 2. Add official MPFB2 default Armature WITH vertex weights before stripping helpers
    rig_obj = HumanService.add_builtin_rig(basemesh, "default", import_weights=True)
    rig_obj.name = f"Human_Rig_{gender}"

    # 3. Apply warm realistic Skin material
    skin_rel = "skins/young_asian_female/young_asian_female.mhmat" if is_female else "skins/young_asian_male/young_asian_male.mhmat"
    skin_mhmat = resolve_user_asset(skin_rel)
    skin_diff, skin_norm = extract_mhmat_textures(Path(skin_mhmat))
    setup_clean_pbr_material(
        basemesh,
        "Human_Skin_Mat",
        temp_dir=tex_temp,
        diffuse_path=skin_diff,
        normal_path=skin_norm,
        base_color=(1.0, 1.0, 1.0, 1.0),
        roughness=0.48,
        use_alpha=False,
        rgb_mode="warm_skin",
        max_tex_dim=1024,
    )

    # 4. Fit Perm_* assets while basemesh still has all 19,158 MakeHuman verts
    perm_objs = []

    def add_perm(name: str, rel_mhclo: str, asset_type: str, mat_override_rel: str | None = None, use_alpha: bool = False, roughness=0.52, island_mode: str | None = None, lift_hair: bool = False):
        mhclo_path = resolve_user_asset(rel_mhclo)
        obj = HumanService.add_mhclo_asset(
            mhclo_path,
            basemesh,
            asset_type=asset_type,
            subdiv_levels=0,
            material_type="GAMEENGINE",
            set_up_rigging=False,
        )
        obj.parent = None
        obj.name = name
        obj.data.name = name
        for mod in list(obj.modifiers):
            obj.modifiers.remove(mod)
        if island_mode:
            split_islands_filter(obj, island_mode)

        mhmat = Path(resolve_user_asset(mat_override_rel)) if mat_override_rel else find_mhmat_for_mhclo(mhclo_path)
        diff_p, norm_p = extract_mhmat_textures(mhmat)
        setup_clean_pbr_material(
            obj,
            f"{gender}_{name}_Mat",
            temp_dir=tex_temp,
            diffuse_path=diff_p,
            normal_path=norm_p,
            base_color=(1.0, 1.0, 1.0, 1.0),
            roughness=roughness,
            use_alpha=use_alpha,
            rgb_mode="raw",
            lift_espresso_hair=lift_hair,
            max_tex_dim=512,
        )
        perm_objs.append(obj)
        return obj

    add_perm("Perm_Eyes", "eyes/high-poly/high-poly.mhclo", "Eyes", mat_override_rel="eyes/materials/brown.mhmat", use_alpha=True, roughness=0.04)
    add_perm("Perm_Eyebrows", "eyebrows/eyebrow002/eyebrow002.mhclo", "Eyebrows", use_alpha=True, roughness=0.72)
    add_perm("Perm_Eyelashes", "eyelashes/eyelashes01/eyelashes01.mhclo", "Eyelashes", use_alpha=True, roughness=0.62)
    hair_rel = "hair/culturalibre_hair_01/culturalibre_hair_01.mhclo" if is_female else "hair/short01/short01.mhclo"
    add_perm("Perm_Hair", hair_rel, "Hair", use_alpha=True, roughness=0.38, lift_hair=True)
    shoes_obj = add_perm("Perm_Shoes", "clothes/shoes05/shoes05.mhclo", "Clothes", use_alpha=False, roughness=0.48, island_mode="sneakers_only")

    # 5. Fit 8 real .mhclo garments with neutral AO-ready diffuse maps + clean cuffs 2cm before wrist
    garment_specs = [
        ("Top_TShirt", "clothes/toigo_basic_tucked_t-shirt/toigo_basic_tucked_t-shirt.mhclo", None, 0.78),
        ("Top_Polo", "clothes/namuhekam_male_polo_shirt/namuhekam_male_polo_shirt.mhclo", None, 0.76),
        ("Top_Shirt", "clothes/female_elegantsuit01/female_elegantsuit01.mhclo" if is_female else "clothes/male_casualsuit03/male_casualsuit03.mhclo", "top_only", 0.70),
        ("Top_Hoodie", "clothes/toigo_fisherman_sweater/toigo_fisherman_sweater.mhclo", None, 0.84),
        ("Bottom_Jeans", "clothes/female_casualsuit01/female_casualsuit01.mhclo" if is_female else "clothes/male_casualsuit03/male_casualsuit03.mhclo", "bottom_only", 0.78),
        ("Bottom_Trousers", "clothes/toigo_wool_pants/toigo_wool_pants.mhclo", None, 0.72),
        ("Bottom_Shorts", "clothes/cortu_jeans_shorts/cortu_jeans_shorts.mhclo", None, 0.78),
        ("Full_Dress", "clothes/toigo_shift_dress/toigo_shift_dress.mhclo", None, 0.68),
    ]

    garment_objs = []
    for g_name, rel_mhclo, island_mode, rough in garment_specs:
        mhclo_path = resolve_user_asset(rel_mhclo)
        g_obj = HumanService.add_mhclo_asset(
            mhclo_path,
            basemesh,
            asset_type="Clothes",
            subdiv_levels=0,
            material_type="GAMEENGINE",
            set_up_rigging=False,
        )
        g_obj.parent = None
        g_obj.name = g_name
        g_obj.data.name = g_name
        for mod in list(g_obj.modifiers):
            g_obj.modifiers.remove(mod)
        if island_mode:
            split_islands_filter(g_obj, island_mode)
        if g_name in {"Top_Shirt", "Top_Hoodie"}:
            trim_sleeves_before_wrists(g_obj, rig_obj, margin=0.020)

        mhmat = find_mhmat_for_mhclo(mhclo_path)
        diff_p, norm_p = extract_mhmat_textures(mhmat)
        setup_clean_pbr_material(
            g_obj,
            f"{gender}_{g_name}_Mat",
            temp_dir=tex_temp,
            diffuse_path=diff_p,
            normal_path=norm_p,
            base_color=(1.0, 1.0, 1.0, 1.0),
            roughness=rough,
            use_alpha=False,
            rgb_mode="neutral_cloth",
            max_tex_dim=512,
        )
        garment_objs.append(g_obj)

    # 6. Strip helper-* / joint-* on Human_Body now that all .mhclo fits are finished
    clean_human_helpers_keeping_weights(basemesh)
    recess_inner_mouth_cavity(basemesh)
    print(f"[HUMAN] Cleaned {gender} Human_Body -> {len(basemesh.data.vertices)} verts (with rig weights preserved)")

    # 7. Subdivide sparse clothes, enforce rest clearance (Bottom inner, Top outer), and bake pseudo-AO
    push_toes_inside_shoes(basemesh, shoes_obj)
    bottom_objs = [g for g in garment_objs if g.name.startswith("Bottom_")]
    top_objs = [g for g in garment_objs if g.name.startswith("Top_")]
    for g_obj in garment_objs:
        subdivide_if_sparse(g_obj, min_verts=2600)
        if g_obj.name == "Bottom_Shorts":
            clr = 0.0085
        elif g_obj.name.startswith("Top_"):
            clr = 0.0085
        else:
            clr = 0.0055
        push_garment_clearance(g_obj, basemesh, min_clearance=clr, max_dist=0.055)
    for t_obj in top_objs:
        # Smoothly lift any Top vertex within waist/hip band that penetrates Bottom_* along Top's own smooth normal
        bm_t = bmesh.new()
        bm_t.from_mesh(t_obj.data)
        bm_t.verts.ensure_lookup_table()
        bm_t.normal_update()
        b_bvhs = []
        for b_obj in bottom_objs:
            bm_b = bmesh.new()
            bm_b.from_mesh(b_obj.data)
            bm_b.faces.ensure_lookup_table()
            bm_b.normal_update()
            b_bvhs.append(BVHTree.FromBMesh(bm_b))
            bm_b.free()
        raw_disp = [0.0] * len(bm_t.verts)
        for vi, v in enumerate(bm_t.verts):
            if v.co.z >= 1.18:
                continue
            need = 0.0
            for bvh_b in b_bvhs:
                loc, fnorm, _, dist = bvh_b.find_nearest(v.co)
                if loc is not None and dist < 0.025:
                    signed = (v.co - loc).dot(fnorm)
                    if signed < 0.0042:
                        need = max(need, min(0.010, 0.0042 - signed))
            raw_disp[vi] = need
        # 2 smooth passes so shirt hem glides softly over jeans pockets without blocky steps
        disp = list(raw_disp)
        for _ in range(2):
            nxt = list(disp)
            for vi, v in enumerate(bm_t.verts):
                if v.link_edges:
                    avg = sum(disp[e.other_vert(v).index] for e in v.link_edges) / len(v.link_edges)
                    nxt[vi] = max(disp[vi], 0.6 * avg)
            disp = nxt
        for vi, v in enumerate(bm_t.verts):
            if disp[vi] > 1e-5:
                v.co += v.normal * disp[vi]
        bm_t.normal_update()
        bm_t.to_mesh(t_obj.data)
        bm_t.free()
        t_obj.data.update()
    for g_obj in garment_objs:
        bake_pseudo_ao_vertex_color(g_obj, basemesh)

    for p_obj in perm_objs:
        if p_obj.name == "Perm_Hair" and is_female:
            push_garment_clearance(p_obj, basemesh, min_clearance=0.0035, max_z=None)
            push_garment_clearance(p_obj, basemesh, min_clearance=0.0110, max_z=1.46)

    # 8. Transfer rig weights to all 8 garments & Perm_Hair, ensure Armature binding
    for g_obj in garment_objs:
        transfer_bone_weights_kdtree(basemesh, g_obj, rig_obj)
    for p_obj in perm_objs:
        if p_obj.name in {"Perm_Hair", "Perm_Shoes"}:
            transfer_bone_weights_kdtree(basemesh, p_obj, rig_obj)
        else:
            # Head facial parts lock rigidly to head bone
            vg = p_obj.vertex_groups.new(name="head")
            vg.add(list(range(len(p_obj.data.vertices))), 1.0, 'REPLACE')
            arm_mod = p_obj.modifiers.new("Armature", 'ARMATURE')
            arm_mod.object = rig_obj

    # 9. Create all 6 Shape Keys in Rest Pose WITH bone-weight hand protection
    hand_protect_body = build_six_shape_keys_on_body(basemesh, rig_obj)
    for g_obj in garment_objs:
        mclr = 0.0085 if g_obj.name == "Bottom_Shorts" else (0.0080 if g_obj.name.startswith("Top_") else 0.0055)
        transfer_shape_keys_kdtree(basemesh, g_obj, hand_protect_body=hand_protect_body, safety_scale=1.10, min_morph_clearance=mclr)

    # Keep Top_* hems cleanly outside Bottom_* across morphs too
    for kn in ("Fat", "WaistWidth", "HipWidth"):
        b_bvhs = []
        for b_obj in bottom_objs:
            bm_b = bmesh.new()
            bm_b.from_mesh(b_obj.data)
            bm_b.verts.ensure_lookup_table()
            kb_b = b_obj.data.shape_keys.key_blocks[kn]
            for bi, bv in enumerate(bm_b.verts):
                bv.co = kb_b.data[bi].co
            bm_b.faces.ensure_lookup_table()
            bm_b.normal_update()
            b_bvhs.append(BVHTree.FromBMesh(bm_b))
            bm_b.free()
        for t_obj in top_objs:
            kb_t = t_obj.data.shape_keys.key_blocks[kn]
            t_normals = [v.normal.copy() for v in t_obj.data.vertices]
            for i in range(len(kb_t.data)):
                co = kb_t.data[i].co
                if co.z > 1.15:
                    continue
                need = 0.0
                for bvh_b in b_bvhs:
                    loc, fnorm, _, dist = bvh_b.find_nearest(co)
                    if loc is not None and dist < 0.024:
                        signed = (co - loc).dot(fnorm)
                        if signed < 0.0042:
                            need = max(need, min(0.009, 0.0042 - signed))
                if need > 1e-5:
                    kb_t.data[i].co = co + t_normals[i] * need

    for p_obj in perm_objs:
        if p_obj.name == "Perm_Hair" and is_female:
            transfer_shape_keys_kdtree(basemesh, p_obj, hand_protect_body=hand_protect_body, safety_scale=1.12, min_morph_clearance=0.0110)
            basis_p = p_obj.data.shape_keys.key_blocks["Basis"]
            for kn in MORPH_NAMES:
                kb_p = p_obj.data.shape_keys.key_blocks[kn]
                for i, bco in enumerate(basis_p.data):
                    if bco.co.z >= 1.44:
                        kb_p.data[i].co = bco.co.copy()
                    else:
                        w = smoothstep((1.44 - bco.co.z) / 0.14)
                        kb_p.data[i].co = bco.co.lerp(kb_p.data[i].co, w)

    # 10. Pose Armature in POSE mode (relaxed arms + wrists + 10 naturally curled fingers)
    pose_aaa_relaxed_stance(rig_obj)

    # 11. Bake Armature pose across Basis + all 6 Shape Keys using evaluated_get(depsgraph)
    all_meshes = [basemesh] + perm_objs + garment_objs
    for m_obj in all_meshes:
        bake_armature_with_shapekeys(m_obj, rig_obj)
    bpy.data.objects.remove(rig_obj, do_unlink=True)

    # 12. Normalize height (1.72m from sneaker sole Z=0) & smooth normals (no merge_by_distance!)
    normalize_scene_ground_and_height(all_meshes, basemesh, target_height=1.72)
    set_smooth_all(all_meshes)
    bpy.ops.file.pack_all()

    # 13. Render mandatory Blender check shots before GLB export
    if not is_female:
        # Locate posed Left hand center for ultra-tight finger curl verification
        hand_verts = [v.co for i, v in enumerate(basemesh.data.vertices) if hand_protect_body[i] > 0.85 and v.co.x > 0.0]
        hc = sum(hand_verts, Vector((0, 0, 0))) / max(1, len(hand_verts))
        render_verification_shots(all_meshes, basemesh, [
            {
                "out": os.path.join(preview_dir, "check_hands_closeup.jpg"),
                "visible": {"Top_Shirt"},
                "cam_loc": (hc.x + 0.12, hc.y - 0.34, hc.z + 0.02),
                "look_at": (hc.x - 0.01, hc.y, hc.z),
                "lens": 75,
                "w": 768,
                "h": 768,
            },
            {
                "out": os.path.join(preview_dir, "check_male_108kg.jpg"),
                "visible": {"Top_Shirt", "Bottom_Jeans"},
                "morphs": {"Fat": 0.75, "WaistWidth": 0.60, "HipWidth": 0.45},
                "cam_loc": (0.0, -3.0, 0.96),
                "look_at": (0.0, 0.0, 0.90),
                "lens": 45,
                "w": 768,
                "h": 1024,
            },
            {
                "out": os.path.join(preview_dir, "check_male_face_closeup.jpg"),
                "visible": {"Top_TShirt"},
                "cam_loc": (0.0, -0.45, 1.56),
                "look_at": (0.0, 0.05, 1.56),
                "lens": 85,
                "w": 512,
                "h": 512,
            },
        ])
    else:
        render_verification_shots(all_meshes, basemesh, [
            {
                "out": os.path.join(preview_dir, "check_female_full.jpg"),
                "visible": {"Top_Hoodie", "Bottom_Jeans"},
                "cam_loc": (0.0, -3.0, 0.96),
                "look_at": (0.0, 0.0, 0.90),
                "lens": 45,
                "w": 768,
                "h": 1024,
            },
            {
                "out": os.path.join(preview_dir, "check_female_face_closeup.jpg"),
                "visible": {"Top_TShirt"},
                "cam_loc": (0.0, -0.45, 1.56),
                "look_at": (0.0, 0.05, 1.56),
                "lens": 85,
                "w": 512,
                "h": 512,
            },
        ])

    export_glb(out_glb)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--gender", choices=["male", "female", "both"], default="both")
    parser.add_argument("--out-dir", default=r"d:\DoAnCoSo\DoAnCoSo\wwwroot\models")
    parser.add_argument("--preview-dir", default=r"d:\DoAnCoSo\tools\blender")
    args = parser.parse_args(argv)

    for g in (["male", "female"] if args.gender == "both" else [args.gender]):
        build_avatar(g, os.path.join(args.out_dir, f"avatar_{g}.glb"), args.preview_dir)


if __name__ == "__main__":
    main()
