"""
Blender 5.3.0 Background Automation Script (Stage 2 - Realistic MPFB v2.0.18):
Chuyển đổi phôi người thật raw_male.blend / raw_female.blend thành:
  - Human_Body (Da người mịn + Đôi mắt có hồn tách riêng Material Slot 1)
  - 8 Phôi trang phục cắt rập giải phẫu, tách tay chữ A chuẩn, độ dày vải, UV sạch:
    Top_TShirt, Top_Polo, Top_Shirt, Top_Hoodie,
    Bottom_Jeans, Bottom_Trousers, Bottom_Shorts, Full_Dress
  - 6 Shape Keys đồng bộ 100% qua SURFACE_DEFORM (kèm KDTree fallback)

Chạy:
  blender.exe --background raw_male.blend --python build_mpfb_realistic.py -- --out ../../DoAnCoSo/wwwroot/models/avatar_male.glb --gender male
"""

import argparse
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, kdtree

MORPH_NAMES = ["Fat", "Thin", "ShoulderWidth", "ChestSize", "WaistWidth", "HipWidth"]

GARMENT_NAMES = [
    "Top_TShirt",
    "Top_Polo",
    "Top_Shirt",
    "Top_Hoodie",
    "Bottom_Jeans",
    "Bottom_Trousers",
    "Bottom_Shorts",
    "Full_Dress",
]


def select_only(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def make_pbr_material(name, rgba, roughness=0.75, metallic=0.0, subsurface=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = rgba
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = metallic
        if subsurface > 0 and "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = subsurface
    return mat


def bake_mpfb_human_and_strip_helpers(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # 1. Nướng (Bake) toàn bộ Shape Keys giới tính/tuổi/cân nặng hiện tại của MPFB2 vào lưới gốc
    if obj.data.shape_keys and len(obj.data.shape_keys.key_blocks) > 0:
        mix_key = obj.shape_key_add(name="__MPFB_Baked__", from_mix=True)
        for kb in list(obj.data.shape_keys.key_blocks):
            if kb != mix_key:
                obj.shape_key_remove(kb)
        obj.shape_key_remove(mix_key)

    # 2. Gỡ bỏ các Modifier ẩn/xương mặc định của MPFB2
    for mod in list(obj.modifiers):
        if mod.type in {"MASK", "ARMATURE", "SUBSURF"}:
            obj.modifiers.remove(mod)

    # 3. Lọc sạch khung lưới phụ (HelperGeometry, JointCubes, helper-*, joint-*), giữ lại body & mắt nếu có
    vg_names = {vg.index: vg.name.lower() for vg in obj.vertex_groups}
    body_gids = {i for i, n in vg_names.items() if n == "body"}
    eye_gids = {i for i, n in vg_names.items() if n in ("helper-l-eye", "helper-r-eye", "l-eye", "r-eye")}
    bad_gids = {
        i for i, n in vg_names.items()
        if (n.startswith("helper") or n.startswith("joint")) and i not in eye_gids
    }

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    deform = bm.verts.layers.deform.active
    eye_vert_indices = set()

    if deform is not None:
        to_delete = []
        for v in bm.verts:
            weights = v[deform]
            in_body = any(gid in weights and weights[gid] > 0.01 for gid in body_gids)
            in_eye = any(gid in weights and weights[gid] > 0.01 for gid in eye_gids)
            in_bad = any(gid in weights and weights[gid] > 0.01 for gid in bad_gids)
            if body_gids:
                if not (in_body or in_eye):
                    to_delete.append(v)
            elif in_bad and not in_eye:
                to_delete.append(v)
        if to_delete:
            bmesh.ops.delete(bm, geom=to_delete, context="VERTS")

        bm.verts.ensure_lookup_table()
        for v in bm.verts:
            weights = v[deform]
            if any(gid in weights and weights[gid] > 0.01 for gid in eye_gids):
                eye_vert_indices.add(v.index)

    bm.to_mesh(obj.data)
    bm.free()
    obj.vertex_groups.clear()
    obj.data.update()
    return eye_vert_indices


def add_sculpted_eyeballs_if_missing(human, eye_vert_indices):
    """
    Nếu MPFB2 không tách sẵn group helper-l-eye / helper-r-eye, tự động dò hốc mắt
    trên lưới đã chuẩn hóa (1.70m, nhìn -Y) và đặt 2 cầu mắt mịn nằm ngay sau mí mắt.
    """
    if eye_vert_indices:
        return eye_vert_indices

    bm = bmesh.new()
    bm.from_mesh(human.data)
    bm.verts.ensure_lookup_table()

    new_eye_indices = set()
    for side in (-1, 1):
        # Dò các đỉnh mí mắt phía trước (x cùng phía, z ~ 1.54..1.60, y < -0.10)
        lid_verts = [
            v.co for v in bm.verts
            if 0.015 <= side * v.co.x <= 0.055 and 1.535 <= v.co.z <= 1.605 and v.co.y < -0.10
        ]
        if lid_verts:
            cx = sum(c.x for c in lid_verts) / len(lid_verts)
            cy = max(c.y for c in lid_verts) + 0.008  # lùi nhẹ vào trong hốc mắt
            cz = sum(c.z for c in lid_verts) / len(lid_verts)
        else:
            cx, cy, cz = side * 0.032, -0.125, 1.568

        ret = bmesh.ops.create_uvsphere(
            bm,
            u_segments=16,
            v_segments=12,
            radius=0.0125,
        )
        eye_verts = ret["verts"]
        for ev in eye_verts:
            ev.co += Vector((cx, cy, cz))

    bm.verts.ensure_lookup_table()
    # Toàn bộ các đỉnh mới thêm vào cuối là cầu mắt
    orig_count = len(human.data.vertices)
    for v in bm.verts:
        if v.index >= orig_count:
            new_eye_indices.add(v.index)

    bm.normal_update()
    bm.to_mesh(human.data)
    bm.free()
    human.data.update()
    return new_eye_indices


def prepare_human_body(is_female):
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("Không tìm thấy mesh nhân vật trong file .blend!")
    human = max(meshes, key=lambda o: len(o.data.vertices))

    for o in list(bpy.data.objects):
        if o != human:
            bpy.data.objects.remove(o, do_unlink=True)

    human.parent = None
    eye_vert_indices = bake_mpfb_human_and_strip_helpers(human)

    select_only(human)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Kiểm tra hướng mũi bàn chân (z < min_z + 0.06) để đảm bảo nhìn về -Y Blender (= +Z Three.js)
    zs = [v.co.z for v in human.data.vertices]
    min_z = min(zs)
    feet_y = [v.co.y for v in human.data.vertices if v.co.z < min_z + 0.06]
    if feet_y and abs(max(feet_y)) > abs(min(feet_y)):
        human.rotation_euler = (0.0, 0.0, math.pi)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    # Chuẩn hóa chiều cao đúng 1.70m, min_z = 0.0, tâm X = 0.0
    zs = [v.co.z for v in human.data.vertices]
    xs = [v.co.x for v in human.data.vertices]
    min_z, max_z = min(zs), max(zs)
    cx = 0.5 * (min(xs) + max(xs))
    scale = 1.70 / max(0.01, (max_z - min_z))

    bm = bmesh.new()
    bm.from_mesh(human.data)
    for v in bm.verts:
        v.co.x = (v.co.x - cx) * scale
        v.co.y = v.co.y * scale
        v.co.z = (v.co.z - min_z) * scale
    bm.normal_update()
    bm.to_mesh(human.data)
    bm.free()
    human.data.update()

    # Lưu bản sao sạch KHÔNG có cầu mắt để cắt rập quần áo
    garment_source_mesh = human.data.copy()
    garment_source_mesh.name = "__GarmentSource_NoEyes__"
    if eye_vert_indices:
        bm_s = bmesh.new()
        bm_s.from_mesh(garment_source_mesh)
        bm_s.verts.ensure_lookup_table()
        del_v = [v for v in bm_s.verts if v.index in eye_vert_indices]
        if del_v:
            bmesh.ops.delete(bm_s, geom=del_v, context="VERTS")
        bm_s.to_mesh(garment_source_mesh)
        bm_s.free()

    # Đặt cầu mắt nếu MPFB2 chưa tách sẵn
    eye_vert_indices = add_sculpted_eyeballs_if_missing(human, eye_vert_indices)

    human.name = "Human_Body"
    human.data.name = "Human_Body"
    human.data.materials.clear()

    skin_rgba = (0.86, 0.68, 0.56, 1.0) if is_female else (0.82, 0.64, 0.52, 1.0)
    skin_mat = make_pbr_material("Human_Skin_Mat", skin_rgba, roughness=0.54, subsurface=0.06)
    eye_mat = make_pbr_material("Human_Eye_Mat", (0.045, 0.028, 0.020, 1.0), roughness=0.15)
    human.data.materials.append(skin_mat)
    human.data.materials.append(eye_mat)

    for poly in human.data.polygons:
        if any(vi in eye_vert_indices for vi in poly.vertices):
            poly.material_index = 1
        else:
            poly.material_index = 0

    select_only(human)
    bpy.ops.object.shade_smooth()
    print(f"[HUMAN] {human.name}: {len(human.data.vertices)} verts, eye_verts={len(eye_vert_indices)}, Z=(0.000, 1.700)")
    return human, garment_source_mesh


def smooth_boundary_loops(bm, iterations=6, factor=0.45):
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    for _ in range(iterations):
        updates = {}
        for v in bm.verts:
            if not v.is_boundary:
                continue
            b_neighbors = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
            if len(b_neighbors) == 2:
                mid = (b_neighbors[0].co + b_neighbors[1].co) * 0.5
                updates[v] = v.co.lerp(mid, factor)
        for v, new_co in updates.items():
            v.co = new_co


def keep_largest_island_and_cleanup(obj, min_verts=40):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    visited = set()
    islands = []
    for v in bm.verts:
        if v.index in visited:
            continue
        stack = [v]
        comp = []
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in visited:
                    visited.add(ov.index)
                    stack.append(ov)
        islands.append(comp)

    if len(islands) > 1:
        islands.sort(key=len, reverse=True)
        main_len = len(islands[0])
        to_del = []
        for idx, isl in enumerate(islands):
            if idx > 0 and len(isl) < max(min_verts, int(main_len * 0.25)):
                to_del.extend(isl)
        if to_del:
            bmesh.ops.delete(bm, geom=to_del, context="VERTS")

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    smooth_boundary_loops(bm, iterations=6, factor=0.45)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def finish_garment_modifiers(obj, smooth_iters=18, displace_m=0.007, solidify_m=0.0025, straighten_below_z=None):
    if straighten_below_z is not None:
        # Làm suông thẳng ống quần tây dưới vùng đùi
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        for v in bm.verts:
            if v.co.z < straighten_below_z:
                side = 1.0 if v.co.x >= 0 else -1.0
                # Nới nhẹ phần bắp chân/cổ chân để ống quần suông thẳng
                cx_leg = side * 0.092
                t = min(1.0, (straighten_below_z - v.co.z) / max(0.01, straighten_below_z - 0.08))
                v.co.x = cx_leg + (v.co.x - cx_leg) * (1.0 + 0.16 * t)
                v.co.y = v.co.y * (1.0 + 0.14 * t)
        bm.normal_update()
        bm.to_mesh(obj.data)
        bm.free()

    select_only(obj)

    if smooth_iters > 0:
        sm = obj.modifiers.new("SmoothGarment", "CORRECTIVE_SMOOTH")
        sm.factor = 0.72
        sm.iterations = smooth_iters
        sm.smooth_type = "LENGTH_WEIGHTED"
        bpy.ops.object.modifier_apply(modifier=sm.name)

    if displace_m != 0:
        dp = obj.modifiers.new("OffsetGarment", "DISPLACE")
        dp.direction = "NORMAL"
        dp.mid_level = 0.0
        dp.strength = displace_m
        bpy.ops.object.modifier_apply(modifier=dp.name)

    if solidify_m > 0:
        sf = obj.modifiers.new("SolidifyGarment", "SOLIDIFY")
        sf.thickness = solidify_m
        sf.offset = 1.0
        sf.use_rim = True
        bpy.ops.object.modifier_apply(modifier=sf.name)

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    try:
        bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.02)
    except Exception:
        pass
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.shade_smooth()


def arm_dist(x, z):
    ax = abs(x)
    if ax <= 0.175:
        return 0.0
    return max(0.0, (ax - 0.16) * 0.58 + (1.37 - z) * 0.81)


def extract_garment(source_mesh, human, name, keep_face_fn, rgba, roughness, smooth_iters=18, displace_m=0.008, solidify_m=0.0025, straighten_below_z=None):
    mesh_copy = source_mesh.copy()
    mesh_copy.name = name
    obj = bpy.data.objects.new(name, mesh_copy)
    bpy.context.collection.objects.link(obj)
    obj.matrix_world = human.matrix_world.copy()

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    del_faces = [f for f in bm.faces if not keep_face_fn(f.calc_center_median())]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()

    keep_largest_island_and_cleanup(obj)
    finish_garment_modifiers(obj, smooth_iters, displace_m, solidify_m, straighten_below_z)

    obj.data.materials.clear()
    obj.data.materials.append(make_pbr_material(f"{name}_Mat", rgba, roughness=roughness))
    return obj


def build_full_dress(source_mesh, human):
    """
    Thân trên lấy từ vai/cổ (z <= 1.39, tay ngắn arm_dist <= 0.14) xuống eo (z >= 1.01).
    Chân váy dựng lưới tà váy liền 1 ống chữ A xòe mượt từ eo (z=1.01) xuống qua gối (z=0.44)
    có gợn sóng nhẹ ở gấu váy, không bao giờ tách thành 2 ống quần.
    """
    name = "Full_Dress"
    mesh_copy = source_mesh.copy()
    mesh_copy.name = name
    obj = bpy.data.objects.new(name, mesh_copy)
    bpy.context.collection.objects.link(obj)
    obj.matrix_world = human.matrix_world.copy()

    def keep_bodice(c):
        if c.z < 1.01 or c.z > 1.41:
            return False
        if abs(c.x) > 0.175 and arm_dist(c.x, c.z) > 0.14:
            return False
        # Khoét cổ tròn gọn gàng phía trước
        r_neck = math.hypot(c.x, c.y + 0.015)
        if c.z > 1.37 and r_neck < 0.088:
            return False
        if c.y < -0.02 and c.z > 1.345 and abs(c.x) < 0.080:
            return False
        return True

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    del_faces = [f for f in bm.faces if not keep_bodice(f.calc_center_median())]
    bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()

    keep_largest_island_and_cleanup(obj)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    waist_edges = [
        e for e in bm.edges
        if e.is_boundary and 0.98 <= 0.5 * (e.verts[0].co.z + e.verts[1].co.z) <= 1.07
    ]
    waist_verts = list({v for e in waist_edges for v in e.verts})

    if len(waist_verts) >= 8:
        cy_w = sum(v.co.y for v in waist_verts) / len(waist_verts)
        waist_verts.sort(key=lambda v: math.atan2(v.co.y - cy_w, v.co.x))

        leg_verts = [v.co for v in source_mesh.vertices if 0.43 <= v.co.z <= 1.01 and abs(v.co.x) < 0.235]
        max_leg_rx = max((abs(c.x) for c in leg_verts), default=0.17)
        max_leg_ry = max((max(-c.y, c.y) for c in leg_verts), default=0.115)

        rings = [waist_verts]
        z_start = sum(v.co.z for v in waist_verts) / len(waist_verts)
        z_end = 0.44
        steps = 10
        base_rx = max(abs(v.co.x) for v in waist_verts)
        base_ry = max(abs(v.co.y - cy_w) for v in waist_verts)

        for s in range(1, steps + 1):
            t = s / steps
            z_cur = z_start + (z_end - z_start) * t
            target_rx = max(base_rx * (1.0 + 0.65 * t), max_leg_rx + 0.040 + 0.095 * t)
            target_ry = max(base_ry * (1.0 + 0.70 * t), max_leg_ry + 0.040 + 0.085 * t)

            ring_verts = []
            for v0 in waist_verts:
                ang = math.atan2(v0.co.y - cy_w, v0.co.x)
                # Gợn sóng nhẹ tự nhiên ở gấu váy
                wave = math.sin(ang * 7.0) * (0.011 * (t ** 1.4))
                nx = math.cos(ang) * (target_rx + wave)
                ny = cy_w * (1.0 - t * 0.45) + math.sin(ang) * (target_ry + wave)
                vx = v0.co.x * (1.0 - t) + nx * t
                vy = v0.co.y * (1.0 - t) + ny * t
                vz = z_cur + math.cos(ang * 7.0) * (0.006 * (t ** 1.6))
                ring_verts.append(bm.verts.new((vx, vy, vz)))
            rings.append(ring_verts)

        n_ring = len(waist_verts)
        for r_idx in range(len(rings) - 1):
            rA = rings[r_idx]
            rB = rings[r_idx + 1]
            for i in range(n_ring):
                ni = (i + 1) % n_ring
                try:
                    bm.faces.new((rA[i], rA[ni], rB[ni], rB[i]))
                except ValueError:
                    pass

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()

    finish_garment_modifiers(obj, smooth_iters=14, displace_m=0.009, solidify_m=0.0025)
    obj.data.materials.clear()
    obj.data.materials.append(make_pbr_material("Full_Dress_Mat", (0.78, 0.24, 0.34, 1.0), roughness=0.32))
    return obj


def build_all_garments(source_mesh, human):
    garments = {}

    # 1. Top_TShirt: Thân 0.94..1.42, cổ tròn, tay ngắn arm_dist <= 0.19
    garments["Top_TShirt"] = extract_garment(
        source_mesh, human, "Top_TShirt",
        lambda c: (0.94 <= c.z <= 1.425)
                  and not (abs(c.x) > 0.175 and arm_dist(c.x, c.z) > 0.19)
                  and not (c.z > 1.38 and math.hypot(c.x, c.y + 0.015) < 0.085)
                  and not (c.y < -0.02 and c.z > 1.355 and abs(c.x) < 0.075),
        rgba=(0.96, 0.97, 0.98, 1.0), roughness=0.86, smooth_iters=18, displace_m=0.0085,
    )

    # 2. Top_Polo: Thân 0.94..1.455, cổ trụ cao + xẻ chữ V trước ngực, tay ngắn arm_dist <= 0.20
    garments["Top_Polo"] = extract_garment(
        source_mesh, human, "Top_Polo",
        lambda c: (0.94 <= c.z <= 1.455)
                  and not (abs(c.x) > 0.175 and arm_dist(c.x, c.z) > 0.20)
                  and not (c.y < -0.025 and c.z > 1.395 and abs(c.x) < 0.030)
                  and not (c.y < -0.03 and 1.34 <= c.z <= 1.40 and abs(c.x) < 0.018),
        rgba=(0.12, 0.23, 0.37, 1.0), roughness=0.86, smooth_iters=18, displace_m=0.0095,
    )

    # 3. Top_Shirt: Sơ mi tay dài tới cổ tay arm_dist <= 0.45
    garments["Top_Shirt"] = extract_garment(
        source_mesh, human, "Top_Shirt",
        lambda c: (0.93 <= c.z <= 1.455)
                  and not (abs(c.x) > 0.175 and arm_dist(c.x, c.z) > 0.45)
                  and not (c.y < -0.025 and c.z > 1.40 and abs(c.x) < 0.035),
        rgba=(0.94, 0.95, 0.98, 1.0), roughness=0.78, smooth_iters=18, displace_m=0.010,
    )

    # 4. Top_Hoodie: Form rộng 0.91..1.49, tay dài arm_dist <= 0.46, giữ cổ sau gáy
    garments["Top_Hoodie"] = extract_garment(
        source_mesh, human, "Top_Hoodie",
        lambda c: (0.91 <= c.z <= 1.49)
                  and not (abs(c.x) > 0.175 and arm_dist(c.x, c.z) > 0.46)
                  and not (c.y < -0.02 and c.z > 1.415),
        rgba=(0.35, 0.38, 0.44, 1.0), roughness=0.94, smooth_iters=18, displace_m=0.014,
    )

    # 5. Bottom_Jeans: Tách sạch tay chữ A (|x| <= 0.235 khi z > 0.72)
    garments["Bottom_Jeans"] = extract_garment(
        source_mesh, human, "Bottom_Jeans",
        lambda c: (0.09 <= c.z <= 1.02) and not (c.z > 0.72 and abs(c.x) > 0.235) and abs(c.x) <= 0.25,
        rgba=(0.17, 0.30, 0.49, 1.0), roughness=0.92, smooth_iters=18, displace_m=0.0075,
    )

    # 6. Bottom_Trousers: Quần tây ống suông thẳng
    garments["Bottom_Trousers"] = extract_garment(
        source_mesh, human, "Bottom_Trousers",
        lambda c: (0.08 <= c.z <= 1.03) and not (c.z > 0.72 and abs(c.x) > 0.235) and abs(c.x) <= 0.25,
        rgba=(0.10, 0.10, 0.12, 1.0), roughness=0.84, smooth_iters=18, displace_m=0.0095, straighten_below_z=0.72,
    )

    # 7. Bottom_Shorts: Quần short ngang gối
    garments["Bottom_Shorts"] = extract_garment(
        source_mesh, human, "Bottom_Shorts",
        lambda c: (0.52 <= c.z <= 1.02) and not (c.z > 0.72 and abs(c.x) > 0.235) and abs(c.x) <= 0.25,
        rgba=(0.25, 0.38, 0.18, 1.0), roughness=0.88, smooth_iters=18, displace_m=0.0085,
    )

    # 8. Full_Dress: Đầm liền thân chữ A
    garments["Full_Dress"] = build_full_dress(source_mesh, human)
    return garments


def eval_spatial_morph(x, y, z, morph_name, is_female):
    def gauss(v, c, s):
        return math.exp(-((v - c) / s) ** 2)

    if z > 1.46 or z < 0.07:
        return (0.0, 0.0, 0.0)
    mask = 1.0
    if z > 1.38:
        mask = (1.46 - z) / 0.08
    elif z < 0.14:
        mask = (z - 0.07) / 0.07

    torso_x_mask = math.exp(-max(0.0, abs(x) - 0.22) ** 2 / 0.025)
    dx, dy, dz = 0.0, 0.0, 0.0
    body_core = gauss(z, 1.01, 0.26) + 0.55 * gauss(z, 0.68, 0.22)

    if morph_name == "Fat":
        dx = x * (0.22 * body_core) * torso_x_mask
        dy = y * (0.28 * body_core) * torso_x_mask + (-0.042 if y <= 0 else 0.018) * gauss(z, 1.00, 0.16) * torso_x_mask
    elif morph_name == "Thin":
        dx = -x * (0.14 * body_core) * torso_x_mask
        dy = -y * (0.16 * body_core) * torso_x_mask
    elif morph_name == "ShoulderWidth":
        w = gauss(z, 1.34, 0.10)
        dx = (1.0 if x >= 0 else -1.0) * min(abs(x) * 0.22, 0.048) * w
    elif morph_name == "ChestSize":
        w = gauss(z, 1.19 if is_female else 1.22, 0.085) * torso_x_mask
        dx = x * 0.14 * w
        dy = ((-0.052 if is_female else -0.032) if y <= 0 else 0.012) * w
    elif morph_name == "WaistWidth":
        w = gauss(z, 1.01, 0.11) * torso_x_mask
        dx = x * 0.24 * w
        dy = (-0.040 if y <= 0 else 0.020) * w
    elif morph_name == "HipWidth":
        w = gauss(z, 0.87, 0.12) * torso_x_mask
        dx = x * 0.22 * w
        dy = (0.042 if y > 0 else -0.018) * w

    return (dx * mask, dy * mask, dz * mask)


def create_6_shapekeys_on_human(human, is_female):
    select_only(human)
    if not human.data.shape_keys:
        human.shape_key_add(name="Basis", from_mix=False)

    basis_verts = [v.co.copy() for v in human.data.vertices]
    for m_name in MORPH_NAMES:
        sk = human.shape_key_add(name=m_name, from_mix=False)
        for i, co in enumerate(basis_verts):
            dx, dy, dz = eval_spatial_morph(co.x, co.y, co.z, m_name, is_female)
            sk.data[i].co = Vector((co.x + dx, co.y + dy, co.z + dz))
        sk.value = 0.0


def transfer_shapekeys_via_surface_deform(human, garments):
    for kb in human.data.shape_keys.key_blocks:
        kb.value = 0.0
    bpy.context.view_layer.update()

    basis_co = [v.co.copy() for v in human.data.vertices]
    kd = kdtree.KDTree(len(basis_co))
    for idx, co in enumerate(basis_co):
        kd.insert(co, idx)
    kd.balance()

    for g_name, garment in garments.items():
        select_only(garment)
        if not garment.data.shape_keys:
            garment.shape_key_add(name="Basis", from_mix=False)

        sd = garment.modifiers.new(name="SurfaceDeform", type="SURFACE_DEFORM")
        sd.target = human
        sd.falloff = 4.0

        bound_ok = False
        try:
            bpy.ops.object.surfacedeform_bind(modifier=sd.name)
            bound_ok = sd.is_bound
        except Exception as ex:
            print(f"[WARN] SurfaceDeform bind error on {g_name}: {ex}")
            bound_ok = False

        if bound_ok:
            for m_name in MORPH_NAMES:
                for kb in human.data.shape_keys.key_blocks:
                    kb.value = 1.0 if kb.name == m_name else 0.0
                bpy.context.view_layer.update()

                bpy.ops.object.modifier_apply_as_shapekey(keep_modifier=True, modifier=sd.name)
                new_kb = garment.data.shape_keys.key_blocks[-1]
                new_kb.name = m_name
                new_kb.value = 0.0

            garment.modifiers.remove(sd)
            print(f"[OK] SURFACE_DEFORM transferred 6 Shape Keys -> {g_name}")
        else:
            garment.modifiers.remove(sd)
            print(f"[FALLBACK] KDTree transfer -> {g_name}")
            g_basis = [v.co.copy() for v in garment.data.vertices]
            for m_name in MORPH_NAMES:
                h_kb = human.data.shape_keys.key_blocks[m_name]
                sk = garment.shape_key_add(name=m_name, from_mix=False)
                for vi, co in enumerate(g_basis):
                    neighbors = kd.find_n(co, 4)
                    tw = 0.0
                    delta = Vector((0.0, 0.0, 0.0))
                    for _, h_idx, dist in neighbors:
                        w = 1.0 / (max(dist, 1e-4) ** 2)
                        delta += (h_kb.data[h_idx].co - basis_co[h_idx]) * w
                        tw += w
                    if tw > 0:
                        delta /= tw
                    sk.data[vi].co = co + delta
                sk.value = 0.0

        for kb in human.data.shape_keys.key_blocks:
            kb.value = 0.0
        bpy.context.view_layer.update()


def export_glb(out_path):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for name in ["Human_Body", *GARMENT_NAMES]:
        obj = bpy.data.objects.get(name)
        if obj:
            obj.select_set(True)

    valid_props = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
    desired_kwargs = {
        "filepath": out_path,
        "export_format": "GLB",
        "use_selection": True,
        "export_yup": True,
        "export_apply": False,
        "export_morph": True,
        "export_morph_normal": False,
        "export_materials": "EXPORT",
        "export_extras": True,
    }
    filtered_kwargs = {k: v for k, v in desired_kwargs.items() if k in valid_props}
    bpy.ops.export_scene.gltf(**filtered_kwargs)
    print(f"[EXPORT] Wrote GLB -> {out_path} ({os.path.getsize(out_path) / 1024:.1f} KB)")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, help="Output .glb path")
    parser.add_argument("--gender", default="male", choices=["male", "female"])
    args = parser.parse_args(argv)

    is_female = args.gender == "female"
    human, garment_source_mesh = prepare_human_body(is_female)
    garments = build_all_garments(garment_source_mesh, human)
    bpy.data.meshes.remove(garment_source_mesh)

    create_6_shapekeys_on_human(human, is_female)
    transfer_shapekeys_via_surface_deform(human, garments)
    export_glb(args.out)


if __name__ == "__main__":
    main()
