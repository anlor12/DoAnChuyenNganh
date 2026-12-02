"""
Blender Python Script: Đồng bộ 6 Shape Keys từ Human_Body sang 8 phôi trang phục
và xuất ra file .glb chuẩn cho Phòng Thử Đồ 3D (MPFB2 / Custom Avatar Pipeline).

Chạy bằng Blender CLI:
  blender --background avatar_source.blend --python sync_shapekeys_export.py -- --out avatar_male.glb
"""

import argparse
import math
import sys
import bpy
from mathutils import kdtree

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


def build_basis_kdtree(obj):
    verts = obj.data.vertices
    kd = kdtree.KDTree(len(verts))
    for i, v in enumerate(verts):
        kd.insert(obj.matrix_world @ v.co, i)
    kd.balance()
    return kd


def transfer_shape_keys(source_obj, target_obj, k_neighbors=4):
    if not source_obj.data.shape_keys or not source_obj.data.shape_keys.key_blocks:
        raise RuntimeError(f"Object '{source_obj.name}' chưa có Shape Keys.")

    src_keys = source_obj.data.shape_keys.key_blocks
    src_basis = src_keys.get("Basis") or src_keys[0]

    # Tạo Basis cho target nếu chưa có
    if not target_obj.data.shape_keys:
        target_obj.shape_key_add(name="Basis", from_mix=False)

    kd = build_basis_kdtree(source_obj)
    tgt_verts = target_obj.data.vertices
    tgt_world = [target_obj.matrix_world @ v.co for v in tgt_verts]
    tgt_inv = target_obj.matrix_world.inverted()

    for morph_name in MORPH_NAMES:
        src_block = src_keys.get(morph_name)
        if src_block is None:
            print(f"[WARN] Thiếu shape key '{morph_name}' trên {source_obj.name}, bỏ qua.")
            continue

        # Xóa key cũ nếu trùng tên để ghi mới
        if target_obj.data.shape_keys.key_blocks.get(morph_name):
            idx = target_obj.data.shape_keys.key_blocks.find(morph_name)
            target_obj.active_shape_key_index = idx
            bpy.ops.object.shape_key_remove(all=False)

        tgt_block = target_obj.shape_key_add(name=morph_name, from_mix=False)

        for vi, world_co in enumerate(tgt_world):
            neighbors = kd.find_n(world_co, k_neighbors)
            total_w = 0.0
            delta_world = target_obj.matrix_world.to_3x3().zero() @ world_co  # zero vec
            delta_world.zero()

            for co, src_idx, dist in neighbors:
                w = 1.0 / (max(dist, 1e-5) ** 2)
                src_delta_local = src_block.data[src_idx].co - src_basis.data[src_idx].co
                src_delta_world = source_obj.matrix_world.to_3x3() @ src_delta_local
                delta_world += src_delta_world * w
                total_w += w

            if total_w > 0:
                delta_world /= total_w

            tgt_delta_local = tgt_inv.to_3x3() @ delta_world
            tgt_block.data[vi].co = tgt_verts[vi].co + tgt_delta_local

        print(f"[OK] Đã đồng bộ Shape Key '{morph_name}' -> {target_obj.name}")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="avatar_export.glb", help="Đường dẫn file .glb xuất ra")
    args = parser.parse_args(argv)

    human = bpy.data.objects.get("Human_Body")
    if human is None:
        raise RuntimeError("Không tìm thấy mesh 'Human_Body' trong scene Blender.")

    for g_name in GARMENT_NAMES:
        garment = bpy.data.objects.get(g_name)
        if garment is None:
            print(f"[INFO] Không thấy phôi '{g_name}', bỏ qua.")
            continue
        transfer_shape_keys(human, garment)

    # Chọn toàn bộ Human_Body + 8 phôi trang phục và export glTF Binary (.glb)
    bpy.ops.object.select_all(action="DESELECT")
    for name in ["Human_Body", *GARMENT_NAMES]:
        obj = bpy.data.objects.get(name)
        if obj:
            obj.select_set(True)

    bpy.ops.export_scene.gltf(
        filepath=args.out,
        export_format="GLB",
        use_selection=True,
        export_morph=True,
        export_morph_normal=False,
        export_apply=False,
    )
    print(f"[DONE] Đã xuất GLB thành công -> {args.out}")


if __name__ == "__main__":
    main()
