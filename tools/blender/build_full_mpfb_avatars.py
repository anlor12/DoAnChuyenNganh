import os
import sys
import math
import argparse
import tempfile
from collections import deque
from pathlib import Path

import bpy
import bmesh
import addon_utils
from mathutils import Vector, kdtree
import numpy as np

MORPH_NAMES = ['Fat', 'Thin', 'ShoulderWidth', 'ChestSize', 'WaistWidth', 'HipWidth']

# Ensure MPFB extension is active
if not bpy.context.preferences.addons.get("bl_ext.blender_org.mpfb"):
    try:
        bpy.ops.preferences.addon_enable(module="bl_ext.blender_org.mpfb")
    except Exception as ex:
        print(f"[WARN] Could not explicitly enable bl_ext.blender_org.mpfb: {ex}")

from bl_ext.blender_org.mpfb.services.humanservice import HumanService
from bl_ext.blender_org.mpfb.services.targetservice import TargetService
from bl_ext.blender_org.mpfb.services.assetservice import AssetService
from bl_ext.blender_org.mpfb.services.locationservice import LocationService
from bl_ext.blender_org.mpfb.services.materialservice import MaterialService


def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for col in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.cameras, bpy.data.lights):
        for block in list(col):
            if block.users == 0:
                col.remove(block)


def resolve_user_asset(rel_path: str) -> str:
    user_data = Path(LocationService.get_user_data())
    p = user_data / rel_path
    if not p.exists():
        raise FileNotFoundError(f"MPFB2 asset not found: {p}")
    return str(p)


def _save_temp_image(img: bpy.types.Image, out_path: str, file_format: str = "JPEG", quality: int = 86):
    scene = bpy.context.scene
    scene.render.image_settings.file_format = file_format
    if file_format == "JPEG":
        scene.render.image_settings.color_mode = "RGB"
        scene.render.image_settings.quality = quality
    else:
        scene.render.image_settings.color_mode = "RGBA"
    img.filepath_raw = out_path
    img.file_format = file_format
    img.save_render(out_path, scene=scene) if False else img.save()


def create_resized_rgb_jpg(src_path: str, temp_dir: Path, tag_name: str, max_dim: int = 512, neutral_luminance: bool = False, colorspace: str = "sRGB") -> bpy.types.Image:
    """Create a resized, compact RGB JPEG file in temp_dir. If neutral_luminance=True, converts to ~0.88 luminance grayscale preserving stitches/folds."""
    img = bpy.data.images.load(src_path, check_existing=False)
    w, h = img.size
    if w > 0 and h > 0 and max(w, h) > max_dim:
        scale = max_dim / float(max(w, h))
        img.scale(max(64, int(round(w * scale))), max(64, int(round(h * scale))))
    w, h = img.size
    if neutral_luminance:
        arr = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(arr)
        arr = arr.reshape((h, w, 4))
        rgb = arr[:, :, :3]
        alpha = arr[:, :, 3]
        lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
        mask = alpha > 0.05
        mean_l = float(np.mean(lum[mask])) if np.any(mask) else 0.5
        neutral = np.clip(0.90 + (lum - mean_l) * 0.75, 0.45, 1.0)
        arr[:, :, 0] = neutral
        arr[:, :, 1] = neutral
        arr[:, :, 2] = neutral
        arr[:, :, 3] = 1.0
        img.pixels.foreach_set(arr.ravel())
        img.update()

    out_path = str(temp_dir / f"{tag_name}.jpg")
    img.filepath_raw = out_path
    img.file_format = "JPEG"
    try:
        bpy.context.scene.render.image_settings.file_format = "JPEG"
        bpy.context.scene.render.image_settings.color_mode = "RGB"
        bpy.context.scene.render.image_settings.quality = 86
    except Exception:
        pass
    img.save()
    bpy.data.images.remove(img)

    clean_img = bpy.data.images.load(out_path, check_existing=False)
    try:
        clean_img.colorspace_settings.name = colorspace
    except Exception:
        pass
    clean_img.pack()
    return clean_img


def create_resized_rgba_png(src_path: str, temp_dir: Path, tag_name: str, max_dim: int = 512) -> bpy.types.Image:
    """Create a resized RGBA PNG image (preserving alpha channel for hair/eyebrows/eyelashes/eyes)."""
    img = bpy.data.images.load(src_path, check_existing=False)
    w, h = img.size
    if w > 0 and h > 0 and max(w, h) > max_dim:
        scale = max_dim / float(max(w, h))
        img.scale(max(64, int(round(w * scale))), max(64, int(round(h * scale))))
    out_path = str(temp_dir / f"{tag_name}.png")
    img.filepath_raw = out_path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)

    clean_img = bpy.data.images.load(out_path, check_existing=False)
    try:
        clean_img.colorspace_settings.name = "sRGB"
    except Exception:
        pass
    clean_img.pack()
    return clean_img


def extract_mhmat_textures(mhmat_path: Path):
    """Parse diffuseTexture and normalmapTexture paths from an .mhmat file."""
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


def setup_clean_pbr_material(
    obj: bpy.types.Object,
    mat_name: str,
    temp_dir: Path,
    diffuse_path: str | None = None,
    normal_path: str | None = None,
    base_color=(1.0, 1.0, 1.0, 1.0),
    roughness: float = 0.72,
    use_alpha: bool = False,
    neutral_diffuse: bool = False,
    max_tex_dim: int = 512,
):
    while len(obj.data.materials) > 0:
        obj.data.materials.pop()
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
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
        bsdf.inputs["Specular IOR Level"].default_value = 0.25

    if diffuse_path and os.path.exists(diffuse_path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.location = (-360, 140)
        if use_alpha:
            img = create_resized_rgba_png(diffuse_path, temp_dir, f"{mat_name}_diff", max_dim=max_tex_dim)
        else:
            img = create_resized_rgb_jpg(diffuse_path, temp_dir, f"{mat_name}_diff", max_dim=max_tex_dim, neutral_luminance=neutral_diffuse, colorspace="sRGB")
        tex.image = img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if use_alpha:
            nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])

    if normal_path and os.path.exists(normal_path):
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.location = (-560, -180)
        nimg = create_resized_rgb_jpg(normal_path, temp_dir, f"{mat_name}_norm", max_dim=min(max_tex_dim, 512), neutral_luminance=False, colorspace="Non-Color")
        ntex.image = nimg
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.location = (-220, -180)
        nmap.inputs["Strength"].default_value = 0.60
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    obj.data.materials.append(mat)
    return mat


def split_islands_filter(obj: bpy.types.Object, mode: str):
    """Filter disconnected mesh islands inside a multi-part .mhclo asset."""
    bpy.context.view_layer.objects.active = obj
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

    island_stats = []
    for comp in islands:
        zs = [v.co.z for v in comp]
        island_stats.append((comp, min(zs), max(zs), sum(zs) / len(zs)))

    global_max_z = max(s[2] for s in island_stats) if island_stats else 0.0
    global_min_z = min(s[1] for s in island_stats) if island_stats else 0.0

    to_delete = []
    for comp, min_z, max_z, mean_z in island_stats:
        if mode == "top_only":
            # Keep islands whose top reaches upper chest/collar near global_max_z
            if max_z < global_max_z - 0.18:
                to_delete.extend(comp)
        elif mode == "bottom_only":
            # Keep leg/pants islands near lower body (global_min_z)
            if min_z > global_min_z + 0.30:
                to_delete.extend(comp)
        elif mode == "sneakers_only":
            if len(comp) < 300:
                to_delete.extend(comp)

    if to_delete:
        bmesh.ops.delete(bm, geom=list(set(to_delete)), context='VERTS')
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def subdivide_if_sparse(obj: bpy.types.Object, min_verts: int = 2600):
    """Apply Catmull-Clark subdivision on low-poly garments so curved thighs/breasts/ribcage
    conform smoothly without triangle chord sagitta clipping into high-poly skin."""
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


def push_garment_clearance(garment: bpy.types.Object, body: bpy.types.Object, min_clearance: float = 0.0065, max_z: float | None = None, max_dist: float = 0.045):
    """Watertight BVHTree surface projection: pushes any garment vertex that sits inside or closer than
    min_clearance to any triangle of Human_Body out along the exact surface normal, keeping loose folds untouched."""
    from mathutils.bvhtree import BVHTree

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
        if loc is None:
            continue
        if dist < max_dist:
            signed = (v.co - loc).dot(fnorm)
            if signed < min_clearance:
                v.co = loc + fnorm * min_clearance
    bm.normal_update()
    bm.to_mesh(garment.data)
    bm.free()
    bm_body.free()
    garment.data.update()


def bake_and_clean_human(basemesh: bpy.types.Object):
    """Bake MPFB2 macro targets into geometry, strip MASK/ARMATURE/SUBSURF and helper/joint vertices."""
    bpy.context.view_layer.objects.active = basemesh
    if basemesh.data.shape_keys and len(basemesh.data.shape_keys.key_blocks) > 0:
        TargetService.bake_targets(basemesh)

    for mod in list(basemesh.modifiers):
        basemesh.modifiers.remove(mod)

    # Identify all vertices belonging to helper-* or joint-* groups (plus HelperGeometry/JointCubes)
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
        for v in basemesh.data.vertices:
            for g in v.groups:
                if g.group == vg.index and g.weight > 0.01:
                    if is_helper:
                        del_indices.add(v.index)
                    elif body_grp and g.group == body_grp.index:
                        body_indices.add(v.index)

    # Keep 'body' vertices intact (never accidentally delete skin), remove all helper/joint verts (including helper-l-eye/r-eye because we use Perm_Eyes)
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


def push_toes_inside_shoes(basemesh: bpy.types.Object, shoes: bpy.types.Object):
    """Subtly inset foot vertices completely encased inside Perm_Shoes so toes never poke through sneaker mesh."""
    bm_shoe = bmesh.new()
    bm_shoe.from_mesh(shoes.data)
    bvh = None
    try:
        from mathutils.bvhtree import BVHTree
        bvh = BVHTree.FromBMesh(bm_shoe)
    finally:
        bm_shoe.free()
    if not bvh:
        return

    bm = bmesh.new()
    bm.from_mesh(basemesh.data)
    bm.normal_update()
    for v in bm.verts:
        if v.co.z < 0.095:
            loc, _, _, dist = bvh.find_nearest(v.co)
            if loc is not None and dist < 0.008:
                # Gently shrink feet 3.5mm inward inside sneakers
                v.co -= v.normal * 0.0035
    bm.normal_update()
    bm.to_mesh(basemesh.data)
    bm.free()
    basemesh.data.update()


def smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def build_six_shape_keys_on_body(body_obj: bpy.types.Object):
    """Create Basis and the 6 standardized parametric Shape Keys on clean Human_Body.
    Strictly freezes Head/Neck above z > 1.44 and Shoes/Ankles below z < 0.14."""
    bpy.context.view_layer.objects.active = body_obj
    if body_obj.data.shape_keys:
        body_obj.shape_key_clear()
        for kb in list(body_obj.data.shape_keys.key_blocks):
            body_obj.shape_key_remove(kb)

    basis = body_obj.shape_key_add(name="Basis", from_mix=False)
    basis.value = 1.0
    basis_coords = [v.co.copy() for v in body_obj.data.vertices]
    normals = [v.normal.copy() for v in body_obj.data.vertices]

    def freeze_mask(z: float) -> float:
        low = smoothstep((z - 0.14) / 0.10)
        high = 1.0 - smoothstep((z - 1.38) / 0.06)
        return low * high

    def band(z: float, z0: float, z1: float, falloff: float = 0.08) -> float:
        return smoothstep((z - (z0 - falloff)) / falloff) * (1.0 - smoothstep((z - z1) / falloff))

    for key_name in MORPH_NAMES:
        kb = body_obj.shape_key_add(name=key_name, from_mix=False)
        kb.value = 0.0
        for i, co in enumerate(basis_coords):
            n = normals[i]
            x, y, z = co.x, co.y, co.z
            mask = freeze_mask(z)
            if mask <= 0.0001:
                kb.data[i].co = co
                continue

            dx, dy, dz = 0.0, 0.0, 0.0
            # Keep fingers/hands clean from puffiness
            arm_mask = 1.0 - smoothstep((abs(x) - 0.56) / 0.14)
            torso_mask = 1.0 - smoothstep((abs(x) - 0.24) / 0.06)

            if key_name == "Fat":
                # Smooth natural weight gain across torso, belly, chest, upper arms, thighs
                w_torso = band(z, 0.80, 1.36, 0.10) * torso_mask
                w_thigh = band(z, 0.42, 0.84, 0.10)
                w_upper_arm = band(z, 0.95, 1.38, 0.08) * (1.0 - torso_mask) * arm_mask
                front_belly = smoothstep((-y - 0.01) / 0.10)
                push = 0.042 * w_torso + 0.026 * w_thigh + 0.014 * w_upper_arm
                dx = n.x * push + (0.012 * (1 if x >= 0 else -1) * w_torso if abs(x) > 0.03 else 0.0)
                dy = n.y * push - 0.030 * w_torso * band(z, 0.88, 1.15, 0.10) * front_belly
            elif key_name == "Thin":
                w_body = band(z, 0.35, 1.38, 0.12) * arm_mask
                pull = -0.022 * w_body
                dx = n.x * pull * (0.6 if abs(x) < 0.05 else 1.0)
                dy = n.y * pull
            elif key_name == "ShoulderWidth":
                w_sh = band(z, 1.18, 1.43, 0.07) * smoothstep((abs(x) - 0.08) / 0.07)
                dx = (0.040 if x >= 0 else -0.040) * w_sh
                dy = n.y * 0.008 * w_sh
            elif key_name == "ChestSize":
                w_ch = band(z, 1.10, 1.36, 0.07) * torso_mask
                front_w = smoothstep((-y) / 0.08)
                push = 0.026 * w_ch
                dx = n.x * push * 0.75
                dy = n.y * push - 0.026 * w_ch * front_w
            elif key_name == "WaistWidth":
                w_wa = band(z, 0.94, 1.14, 0.07) * torso_mask
                push = 0.032 * w_wa
                dx = n.x * push + (0.014 * (1 if x >= 0 else -1) * w_wa if abs(x) > 0.03 else 0.0)
                dy = n.y * push - 0.022 * w_wa * smoothstep((-y) / 0.08)
            elif key_name == "HipWidth":
                w_hip = band(z, 0.72, 1.00, 0.08)
                push = 0.034 * w_hip
                dx = n.x * push + (0.018 * (1 if x >= 0 else -1) * w_hip if abs(x) > 0.03 else 0.0)
                dy = n.y * push

            kb.data[i].co = co + Vector((dx * mask, dy * mask, dz * mask))


def transfer_shape_keys_kdtree(body_obj: bpy.types.Object, garment_obj: bpy.types.Object, safety_scale: float = 1.10, min_morph_clearance: float = 0.0060):
    """Transfer all 6 Shape Keys from Human_Body to garment using smooth 12-nearest KDTree Gaussian
    interpolation, followed by per-shape-key BVHTree anti-clipping verification against the morphed body."""
    from mathutils.bvhtree import BVHTree

    body_basis = body_obj.data.shape_keys.key_blocks["Basis"]
    kd = kdtree.KDTree(len(body_basis.data))
    for i, item in enumerate(body_basis.data):
        kd.insert(item.co, i)
    kd.balance()

    if garment_obj.data.shape_keys:
        garment_obj.shape_key_clear()
        for kb in list(garment_obj.data.shape_keys.key_blocks):
            garment_obj.shape_key_remove(kb)

    g_basis = garment_obj.shape_key_add(name="Basis", from_mix=False)
    g_coords = [v.co.copy() for v in garment_obj.data.vertices]
    g_norms = [v.normal.copy() for v in garment_obj.data.vertices]

    nbr_weights = []
    for co in g_coords:
        matches = kd.find_n(co, 12)
        d0 = max(matches[0][2], 1e-4)
        sigma = max(0.035, d0 * 1.6)
        inv_2s2 = 1.0 / (2.0 * sigma * sigma)
        pairs = []
        wsum = 0.0
        for _, idx, dist in matches:
            w = math.exp(-(dist * dist) * inv_2s2)
            pairs.append((idx, w))
            wsum += w
        if wsum > 1e-8:
            pairs = [(idx, w / wsum) for idx, w in pairs]
        else:
            pairs = [(matches[0][1], 1.0)]
        nbr_weights.append(pairs)

    for key_name in MORPH_NAMES:
        src_kb = body_obj.data.shape_keys.key_blocks[key_name]
        deltas = [src_kb.data[i].co - body_basis.data[i].co for i in range(len(body_basis.data))]
        dst_kb = garment_obj.shape_key_add(name=key_name, from_mix=False)
        dst_kb.value = 0.0

        # Build BVHTree of Human_Body deformed cleanly by this exact Shape Key (skip Thin contraction)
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
            avg_delta = Vector((0.0, 0.0, 0.0))
            for idx, w in nbr_weights[vi]:
                avg_delta += deltas[idx] * w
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


def normalize_scene_ground_and_height(all_objs: list[bpy.types.Object], basemesh: bpy.types.Object, target_height: float = 1.72):
    bpy.context.view_layer.update()
    # Apply transforms first
    bpy.ops.object.select_all(action='DESELECT')
    for obj in all_objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = basemesh
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Ensure facing -Y in Blender (in MakeHuman, nose is already at negative Y, verify and keep)
    min_z = min((obj.matrix_world @ v.co).z for obj in all_objs for v in obj.data.vertices)
    # Use human body top of head (ignoring tall hair if any)
    max_body_z = max((basemesh.matrix_world @ v.co).z for v in basemesh.data.vertices)
    cur_height = max(0.5, max_body_z - min_z)
    scale_fac = target_height / cur_height

    for obj in all_objs:
        mesh = obj.data
        for v in mesh.vertices:
            v.co.z = (v.co.z - min_z) * scale_fac
            v.co.x *= scale_fac
            v.co.y *= scale_fac
        mesh.update()


def set_smooth_all(objs: list[bpy.types.Object]):
    for obj in objs:
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.shade_smooth()


def render_preview(objs: list[bpy.types.Object], out_png: str):
    """Render a quick full-body front preview right from Blender to verify hair, face, shoes, and clothes."""
    scene = bpy.context.scene
    # Show Human_Body + Perm_* + Top_Shirt + Bottom_Jeans for preview
    for obj in objs:
        n = obj.name
        show = (n == "Human_Body" or n.startswith("Perm_") or n in {"Top_Shirt", "Bottom_Jeans"})
        obj.hide_render = not show
        obj.hide_viewport = not show

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = 45
    cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = (0.0, -3.1, 0.96)
    direction = Vector((0.0, 0.0, 0.90)) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam_obj

    light_data = bpy.data.lights.new("PreviewSun", type='SUN')
    light_data.energy = 2.6
    light_obj = bpy.data.objects.new("PreviewSun", light_data)
    scene.collection.objects.link(light_obj)
    light_obj.rotation_euler = (math.radians(55), math.radians(-18), math.radians(25))

    world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
    scene.world = world
    if world.use_nodes and world.node_tree.nodes.get("Background"):
        world.node_tree.nodes["Background"].inputs[0].default_value = (0.86, 0.89, 0.93, 1.0)
        world.node_tree.nodes["Background"].inputs[1].default_value = 0.85

    # Prefer BLENDER_EEVEE / BLENDER_EEVEE_NEXT depending on Blender version
    engines = {e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items}
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else ("BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "CYCLES")
    scene.render.resolution_x = 768
    scene.render.resolution_y = 1024
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)

    # Unhide all for GLB export
    for obj in objs:
        obj.hide_render = False
        obj.hide_viewport = False
    bpy.data.objects.remove(cam_obj, do_unlink=True)
    bpy.data.objects.remove(light_obj, do_unlink=True)


def export_glb(out_glb: str):
    os.makedirs(os.path.dirname(out_glb), exist_ok=True)
    valid_props = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
    desired = {
        "filepath": out_glb,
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
    size_kb = os.path.getsize(out_glb) / 1024.0
    print(f"[EXPORT] Wrote {out_glb} ({size_kb:.1f} KB)")


def build_avatar(gender: str, out_glb: str, preview_png: str):
    clear_scene()
    is_female = (gender == "female")

    # 1. Create clean base human with ALL MakeHuman verts intact for .mhclo accuracy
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
    print(f"[HUMAN] Created {gender} basemesh with {len(basemesh.data.vertices)} verts")

    # 2. Apply realistic Skin texture (face, lips, hands PNG preserved!)
    tex_temp = Path(tempfile.mkdtemp(prefix=f"mpfb_{gender}_tex_"))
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
        roughness=0.56,
        use_alpha=False,
        neutral_diffuse=False,
        max_tex_dim=1024,
    )

    # 3. Attach Perm_* permanent assets while basemesh still has all 19,158 MakeHuman vertices!
    perm_objs = []

    def add_perm(name: str, rel_mhclo: str, asset_type: str, mat_override_rel: str | None = None, use_alpha: bool = False, color=(1, 1, 1, 1), roughness=0.55, island_mode: str | None = None):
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
            base_color=color,
            roughness=roughness,
            use_alpha=use_alpha,
            neutral_diffuse=False,
            max_tex_dim=512,
        )
        perm_objs.append(obj)
        print(f"[PERM] Added {name} from {rel_mhclo} ({len(obj.data.vertices)} verts)")
        return obj

    add_perm("Perm_Eyes", "eyes/high-poly/high-poly.mhclo", "Eyes", mat_override_rel="eyes/materials/brown.mhmat", use_alpha=True, roughness=0.10)
    add_perm("Perm_Eyebrows", "eyebrows/eyebrow002/eyebrow002.mhclo", "Eyebrows", use_alpha=True, roughness=0.75)
    add_perm("Perm_Eyelashes", "eyelashes/eyelashes01/eyelashes01.mhclo", "Eyelashes", use_alpha=True, roughness=0.65)
    hair_rel = "hair/culturalibre_hair_01/culturalibre_hair_01.mhclo" if is_female else "hair/short01/short01.mhclo"
    add_perm("Perm_Hair", hair_rel, "Hair", use_alpha=True, roughness=0.52)
    shoes_obj = add_perm("Perm_Shoes", "clothes/shoes05/shoes05.mhclo", "Clothes", use_alpha=False, roughness=0.48, island_mode="sneakers_only")

    # 4. Fit 8 real .mhclo garments with Luminance-Preserved Neutral Map
    garment_specs = [
        ("Top_TShirt", "clothes/toigo_basic_tucked_t-shirt/toigo_basic_tucked_t-shirt.mhclo", None, 0.78),
        ("Top_Polo", "clothes/namuhekam_male_polo_shirt/namuhekam_male_polo_shirt.mhclo", None, 0.76),
        (
            "Top_Shirt",
            "clothes/female_elegantsuit01/female_elegantsuit01.mhclo" if is_female else "clothes/male_casualsuit03/male_casualsuit03.mhclo",
            "top_only",
            0.70,
        ),
        ("Top_Hoodie", "clothes/toigo_fisherman_sweater/toigo_fisherman_sweater.mhclo", None, 0.84),
        (
            "Bottom_Jeans",
            "clothes/female_casualsuit01/female_casualsuit01.mhclo" if is_female else "clothes/male_casualsuit03/male_casualsuit03.mhclo",
            "bottom_only",
            0.78,
        ),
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
            neutral_diffuse=True,
            max_tex_dim=512,
        )
        garment_objs.append(g_obj)
        print(f"[GARMENT] Fitted {g_name} from {rel_mhclo} ({len(g_obj.data.vertices)} verts)")

    # 5. Clean Human_Body AFTER all .mhclo fits are finished
    bake_and_clean_human(basemesh)
    print(f"[HUMAN] Cleaned Human_Body -> {len(basemesh.data.vertices)} verts")

    # 6. Ground and normalize full height (1.72m), prevent toes poking through sneakers
    all_objs = [basemesh] + perm_objs + garment_objs
    normalize_scene_ground_and_height(all_objs, basemesh, target_height=1.72)
    push_toes_inside_shoes(basemesh, shoes_obj)
    for g_obj in garment_objs:
        subdivide_if_sparse(g_obj, min_verts=2600)
        clr = 0.0095 if g_obj.name == "Bottom_Shorts" else 0.0065
        push_garment_clearance(g_obj, basemesh, min_clearance=clr, max_dist=0.055)

    for p_obj in perm_objs:
        if p_obj.name == "Perm_Hair" and is_female:
            push_garment_clearance(p_obj, basemesh, min_clearance=0.0110, max_z=1.46)

    set_smooth_all(all_objs)

    # 7. Create 6 Shape Keys on Human_Body & transfer to all 8 garments via KDTree + BVHTree verification
    build_six_shape_keys_on_body(basemesh)
    basemesh.active_shape_key_index = 0
    for g_obj in garment_objs:
        mclr = 0.0095 if g_obj.name == "Bottom_Shorts" else 0.0060
        transfer_shape_keys_kdtree(basemesh, g_obj, safety_scale=1.10, min_morph_clearance=mclr)
        print(f"[MORPH] Transferred 6 Shape Keys -> {g_obj.name}")

    # Transfer lower-shoulder/chest morphs cleanly onto long female hair below neck (z < 1.44)
    for p_obj in perm_objs:
        if p_obj.name == "Perm_Hair" and is_female:
            transfer_shape_keys_kdtree(basemesh, p_obj, safety_scale=1.12, min_morph_clearance=0.0110)
            basis_p = p_obj.data.shape_keys.key_blocks["Basis"]
            for kn in MORPH_NAMES:
                kb_p = p_obj.data.shape_keys.key_blocks[kn]
                for i, bco in enumerate(basis_p.data):
                    if bco.co.z >= 1.44:
                        kb_p.data[i].co = bco.co.copy()
                    else:
                        w = smoothstep((1.44 - bco.co.z) / 0.14)
                        kb_p.data[i].co = bco.co.lerp(kb_p.data[i].co, w)

    # Pack all textures cleanly inside .blend/.glb
    bpy.ops.file.pack_all()
    render_preview(all_objs, preview_png)
    export_glb(out_glb)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--gender", choices=["male", "female", "both"], default="both")
    parser.add_argument("--out-dir", default=r"d:\DoAnCoSo\DoAnCoSo\wwwroot\models")
    parser.add_argument("--preview-dir", default=r"d:\DoAnCoSo\tools\blender")
    args = parser.parse_args(argv)

    genders = ["male", "female"] if args.gender == "both" else [args.gender]
    for g in genders:
        out_glb = os.path.join(args.out_dir, f"avatar_{g}.glb")
        preview_png = os.path.join(args.preview_dir, f"preview_{g}.png")
        build_avatar(g, out_glb, preview_png)


if __name__ == "__main__":
    main()
