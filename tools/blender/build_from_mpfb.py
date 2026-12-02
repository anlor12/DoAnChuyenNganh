"""
Blender 5.3.0 Background Automation Script:
Chuyển đổi phôi người thật MPFB v2.0.18 (raw_male.blend / raw_female.blend)
thành Human_Body + 8 phôi trang phục có độ dày vải & 6 Shape Keys đồng bộ,
xuất ra DoAnCoSo/wwwroot/models/avatar_male.glb & avatar_female.glb.

Chạy:
  blender.exe --background raw_male.blend --python build_from_mpfb.py -- --out ../../DoAnCoSo/wwwroot/models/avatar_male.glb --gender male
"""

import argparse
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Matrix, kdtree

MORPH_NAMES = [
    "Fat",
    "Thin",
    "ShoulderWidth",
    "ChestSize",
    "WaistWidth",
    "HipWidth",
]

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
    nodes = mat.node_tree.nodes
    bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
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


def clean_mpfb_scene_and_body(is_female):
    # 1. Tìm mesh nhân vật MPFB chính (mesh có nhiều đỉnh nhất)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("Không tìm thấy Mesh nào trong file .blend!")
    human = max(meshes, key=lambda o: len(o.data.vertices))

    # Xóa toàn bộ các object thừa khác (Camera, Light, Cube, Rig...)
    for o in list(bpy.data.objects):
        if o != human:
            bpy.data.objects.remove(o, do_unlink=True)

    human.parent = None
    select_only(human)

    # 2. Xóa các modifier tạm của MPFB (ví dụ 'Hide helpers')
    for mod in list(human.modifiers):
        human.modifiers.remove(mod)

    # 3. Bake toàn bộ Shape Keys hiện hữu của MPFB (giữ nguyên hình thái Nam/Nữ)
    if human.data.shape_keys and len(human.data.shape_keys.key_blocks) > 0:
        bpy.ops.object.shape_key_remove(all=True, apply_mix=True)

    # 4. Xóa sạch đỉnh thuộc nhóm HelperGeometry, JointCubes, helper-*, joint-*
    kill_ids = set()
    for vg in human.vertex_groups:
        n_low = vg.name.lower()
        if n_low in ("helpergeometry", "jointcubes") or n_low.startswith("helper-") or n_low.startswith("joint-"):
            kill_ids.add(vg.index)

    if kill_ids:
        bm = bmesh.new()
        bm.from_mesh(human.data)
        dl = bm.verts.layers.deform.active
        if dl is not None:
            to_del = [v for v in bm.verts if any(g in kill_ids for g in v[dl].keys())]
            if to_del:
                bmesh.ops.delete(bm, geom=to_del, context="VERTS")
        bm.to_mesh(human.data)
        bm.free()
        human.data.update()

    # 5. Apply Rotation & Scale, kiểm tra hướng mặt (-Y trong Blender = +Z Three.js)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    verts = human.data.vertices
    zs = [v.co.z for v in verts]
    min_z, max_z = min(zs), max(zs)
    feet_y = [v.co.y for v in verts if v.co.z < min_z + 0.06]
    if feet_y and abs(max(feet_y)) > abs(min(feet_y)):
        # Mũi chân đang hướng về +Y -> xoay 180 độ quanh Z để nhìn về -Y
        human.rotation_euler = (0.0, 0.0, math.pi)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    # 6. Chuẩn hóa chiều cao đúng 1.70m, min_z = 0.0, tâm X = 0.0
    zs = [v.co.z for v in human.data.vertices]
    xs = [v.co.x for v in human.data.vertices]
    min_z, max_z = min(zs), max(zs)
    cx = 0.5 * (min(xs) + max(xs))
    scale_factor = 1.70 / max(0.01, (max_z - min_z))

    bm = bmesh.new()
    bm.from_mesh(human.data)
    for v in bm.verts:
        v.co.x = (v.co.x - cx) * scale_factor
        v.co.y = v.co.y * scale_factor
        v.co.z = (v.co.z - min_z) * scale_factor
    bm.normal_update()
    bm.to_mesh(human.data)
    bm.free()
    human.data.update()

    # 7. Đặt tên chuẩn Human_Body, làm mịn bề mặt & vật liệu PBR da người
    human.name = "Human_Body"
    human.data.name = "Human_Body"
    human.data.materials.clear()
    skin_rgba = (0.82, 0.63, 0.51, 1.0) if is_female else (0.76, 0.57, 0.45, 1.0)
    human.data.materials.append(make_pbr_material("Human_Body_Mat", skin_rgba, roughness=0.55, subsurface=0.06))

    select_only(human)
    bpy.ops.object.shade_smooth()
    print(f"[CLEAN] Human_Body: {len(human.data.vertices)} verts, Z=({min(v.co.z for v in human.data.vertices):.3f}, {max(v.co.z for v in human.data.vertices):.3f})")
    return human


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
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def extract_region_from_human(human, name, keep_face_fn, rgba, roughness, smooth_iters=10, displace_m=0.007, solidify_m=0.0025):
    mesh_copy = human.data.copy()
    mesh_copy.name = name
    obj = bpy.data.objects.new(name, mesh_copy)
    bpy.context.collection.objects.link(obj)
    obj.matrix_world = human.matrix_world.copy()

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    faces_to_del = []
    for f in bm.faces:
        c = f.calc_center_median()
        if not keep_face_fn(c, f):
            faces_to_del.append(f)
    if faces_to_del:
        bmesh.ops.delete(bm, geom=faces_to_del, context="FACES")

    # Xóa các đỉnh mồ côi
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")

    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    keep_largest_island_and_cleanup(obj)
    apply_tailoring_modifiers(obj, smooth_iters, displace_m, solidify_m)

    obj.data.materials.clear()
    obj.data.materials.append(make_pbr_material(f"{name}_Mat", rgba, roughness=roughness))
    return obj


def apply_tailoring_modifiers(obj, smooth_iters=10, displace_m=0.007, solidify_m=0.0025):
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

    # Smart UV Project để gán bump map / texture vải không bị méo
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    try:
        bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.02)
    except Exception:
        pass
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.shade_smooth()


def build_full_dress(human, is_female):
    """
    Cắt thân trên (z >= 0.96) từ Human_Body rồi nối liền vòng eo thành 1 tà váy chữ A
    xòe xuống z = 0.45 bao trùm hoàn toàn 2 đùi, không tách ống quần.
    """
    name = "Full_Dress"
    mesh_copy = human.data.copy()
    mesh_copy.name = name
    obj = bpy.data.objects.new(name, mesh_copy)
    bpy.context.collection.objects.link(obj)
    obj.matrix_world = human.matrix_world.copy()

    # Giữ phần thân trên z >= 0.96, cắt tay ngắn ở |x| <= 0.285 và khoét cổ
    def keep_bodice(c, f):
        if c.z < 0.96 or c.z > 1.425:
            return False
        if abs(c.x) > 0.285:
            return False
        if c.y < -0.02 and c.z > 1.375 and abs(c.x) < 0.085:
            return False
        return True

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    del_faces = [f for f in bm.faces if not keep_bodice(f.calc_center_median(), f)]
    bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()

    keep_largest_island_and_cleanup(obj)

    # Tìm vòng biên eo (z < 1.03, là các boundary edges phía dưới thân áo)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    waist_edges = [
        e for e in bm.edges
        if e.is_boundary and 0.92 <= 0.5 * (e.verts[0].co.z + e.verts[1].co.z) <= 1.04
    ]
    waist_verts = list({v for e in waist_edges for v in e.verts})

    if len(waist_verts) >= 8:
        # Sắp xếp các đỉnh vòng eo theo góc cực quanh tâm (0, cy)
        cy_w = sum(v.co.y for v in waist_verts) / len(waist_verts)
        waist_verts.sort(key=lambda v: math.atan2(v.co.y - cy_w, v.co.x))

        # Đo bán kính bao quanh đùi/hông trên Human_Body ở vùng z từ 0.45 -> 0.96
        human_verts = human.data.vertices
        leg_verts = [v.co for v in human_verts if 0.43 <= v.co.z <= 0.96 and abs(v.co.x) < 0.26]
        max_leg_rx = max((abs(c.x) for c in leg_verts), default=0.17)
        max_leg_ry_front = max((-c.y for c in leg_verts), default=0.11)
        max_leg_ry_back = max((c.y for c in leg_verts), default=0.11)

        # Tạo 9 tầng váy nối trực tiếp từ vòng eo xuống z = 0.45 với độ xòe chữ A
        rings = [waist_verts]
        z_start = sum(v.co.z for v in waist_verts) / len(waist_verts)
        z_end = 0.45
        steps = 9
        base_rx = max(abs(v.co.x) for v in waist_verts)
        base_ry = max(abs(v.co.y - cy_w) for v in waist_verts)

        for s in range(1, steps + 1):
            t = s / steps
            z_cur = z_start + (z_end - z_start) * t
            # Tính bán kính xòe đảm bảo luôn rộng hơn đùi/hông thực tế của Human_Body
            target_rx = max(base_rx * (1.0 + 0.58 * t), max_leg_rx + 0.035 + 0.085 * t)
            target_ry = max(base_ry * (1.0 + 0.65 * t), max(max_leg_ry_front, max_leg_ry_back) + 0.035 + 0.075 * t)

            ring_verts = []
            for v0 in waist_verts:
                ang = math.atan2(v0.co.y - cy_w, v0.co.x)
                r0_x = max(0.01, base_rx)
                r0_y = max(0.01, base_ry)
                # Pha trộn mượt giữa hình dáng vòng eo gốc và hình chữ A xòe
                nx = math.cos(ang) * target_rx
                ny = cy_w * (1.0 - t * 0.4) + math.sin(ang) * target_ry
                vx = v0.co.x * (1.0 - t) + nx * t
                vy = v0.co.y * (1.0 - t) + ny * t
                nv = bm.verts.new((vx, vy, z_cur))
                ring_verts.append(nv)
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
    obj.data.update()

    apply_tailoring_modifiers(obj, smooth_iters=8, displace_m=0.008, solidify_m=0.0025)
    obj.data.materials.clear()
    obj.data.materials.append(make_pbr_material("Full_Dress_Mat", (0.78, 0.24, 0.34, 1.0), roughness=0.35))
    return obj


def build_all_garments(human, is_female):
    garments = {}

    # 1. Top_TShirt: Áo thun cổ tròn tay ngắn
    garments["Top_TShirt"] = extract_region_from_human(
        human,
        "Top_TShirt",
        lambda c, f: (0.93 <= c.z <= 1.42) and (abs(c.x) <= 0.285) and not (c.y < -0.02 and c.z > 1.375 and abs(c.x) < 0.085),
        rgba=(0.96, 0.97, 0.98, 1.0),
        roughness=0.86,
        smooth_iters=10,
        displace_m=0.006,
        solidify_m=0.0025,
    )

    # 2. Top_Polo: Áo Polo tay ngắn ôm vừa, cổ cao hơn chút
    garments["Top_Polo"] = extract_region_from_human(
        human,
        "Top_Polo",
        lambda c, f: (0.93 <= c.z <= 1.445) and (abs(c.x) <= 0.29) and not (c.y < -0.03 and c.z > 1.395 and abs(c.x) < 0.07),
        rgba=(0.12, 0.23, 0.37, 1.0),
        roughness=0.86,
        smooth_iters=10,
        displace_m=0.007,
        solidify_m=0.0025,
    )

    # 3. Top_Shirt: Áo sơ mi tay dài tới cổ tay
    garments["Top_Shirt"] = extract_region_from_human(
        human,
        "Top_Shirt",
        lambda c, f: (0.91 <= c.z <= 1.445) and (abs(c.x) <= 0.445) and not (c.y < -0.03 and c.z > 1.395 and abs(c.x) < 0.07),
        rgba=(0.94, 0.95, 0.98, 1.0),
        roughness=0.78,
        smooth_iters=10,
        displace_m=0.0085,
        solidify_m=0.0025,
    )

    # 4. Top_Hoodie: Áo nỉ/hoodie form rộng tay dài + phủ cổ cao
    garments["Top_Hoodie"] = extract_region_from_human(
        human,
        "Top_Hoodie",
        lambda c, f: (0.89 <= c.z <= 1.47) and (abs(c.x) <= 0.445) and not (c.y < -0.02 and c.z > 1.415),
        rgba=(0.35, 0.38, 0.44, 1.0),
        roughness=0.94,
        smooth_iters=14,
        displace_m=0.014,
        solidify_m=0.003,
    )

    # 5. Bottom_Jeans: Quần jeans dài ôm vừa (tránh lấy tay ở |x| > 0.23)
    garments["Bottom_Jeans"] = extract_region_from_human(
        human,
        "Bottom_Jeans",
        lambda c, f: (0.09 <= c.z <= 1.00) and (abs(c.x) <= 0.23),
        rgba=(0.17, 0.30, 0.49, 1.0),
        roughness=0.92,
        smooth_iters=8,
        displace_m=0.0065,
        solidify_m=0.0025,
    )

    # 6. Bottom_Trousers: Quần tây ống suông rộng hơn
    garments["Bottom_Trousers"] = extract_region_from_human(
        human,
        "Bottom_Trousers",
        lambda c, f: (0.07 <= c.z <= 1.01) and (abs(c.x) <= 0.23),
        rgba=(0.10, 0.10, 0.12, 1.0),
        roughness=0.84,
        smooth_iters=14,
        displace_m=0.0115,
        solidify_m=0.0025,
    )

    # 7. Bottom_Shorts: Quần short ngang gối
    garments["Bottom_Shorts"] = extract_region_from_human(
        human,
        "Bottom_Shorts",
        lambda c, f: (0.50 <= c.z <= 1.00) and (abs(c.x) <= 0.23),
        rgba=(0.25, 0.38, 0.18, 1.0),
        roughness=0.88,
        smooth_iters=10,
        displace_m=0.009,
        solidify_m=0.0025,
    )

    # 8. Full_Dress: Đầm liền thân tà chữ A xòe
    garments["Full_Dress"] = build_full_dress(human, is_female)
    return garments


def eval_spatial_morph(x, y, z, morph_name, is_female):
    """
    Trường biến dạng giải phẫu trên hệ tọa độ Blender (Z-up, 0..1.70m, mặt hướng -Y).
    Giữ nguyên đầu (z > 1.47) và bàn chân (z < 0.07).
    """
    def gauss(v, c, s):
        return math.exp(-((v - c) / s) ** 2)

    if z > 1.47 or z < 0.07:
        return (0.0, 0.0, 0.0)
    mask = 1.0
    if z > 1.39:
        mask = (1.47 - z) / 0.08
    elif z < 0.14:
        mask = (z - 0.07) / 0.07

    # Không làm méo cẳng tay/bàn tay ngoài quá mức khi tăng cân phần bụng
    torso_x_mask = math.exp(-max(0.0, abs(x) - 0.22) ** 2 / 0.025)

    dx, dy, dz = 0.0, 0.0, 0.0
    body_core = gauss(z, 1.01, 0.26) + 0.55 * gauss(z, 0.68, 0.22)

    if morph_name == "Fat":
        dx = x * (0.22 * body_core) * torso_x_mask
        # Trong Blender mặt nhìn về -Y nên bụng nhô ra hướng -Y (y < 0)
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
    # Reset tất cả shape keys về 0 trước khi bind
    for kb in human.data.shape_keys.key_blocks:
        kb.value = 0.0
    bpy.context.view_layer.update()

    # Chuẩn bị KD-Tree + spatial fallback phòng trường hợp rare edge không bind được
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
                # Đổi tên shape key vừa thêm (mặc định mang tên modifier) thành m_name
                new_kb = garment.data.shape_keys.key_blocks[-1]
                new_kb.name = m_name
                new_kb.value = 0.0

            garment.modifiers.remove(sd)
            print(f"[OK] SURFACE_DEFORM transferred 6 Shape Keys -> {g_name}")
        else:
            garment.modifiers.remove(sd)
            print(f"[FALLBACK] IDW closest-vertex transfer -> {g_name}")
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
    human = clean_mpfb_scene_and_body(is_female)
    garments = build_all_garments(human, is_female)
    create_6_shapekeys_on_human(human, is_female)
    transfer_shapekeys_via_surface_deform(human, garments)
    export_glb(args.out)


if __name__ == "__main__":
    main()
