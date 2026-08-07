"""
Converts a textured PLY export (the multi-texture-atlas variant produced by
DJI Terra and similar tools: per-face/"wedge" texture coordinates plus a
per-face texnumber selecting one of several separately-declared JPG texture
tiles) into a single self-contained, web-sized GLB.

The source mesh is typically far too large and too finely detailed for a
browser -- millions of triangles, tens to hundreds of MB of full-resolution
textures. This decimates per texture group (preserving UV/texture
assignment through simplification via pymeshlab's texture-aware quadric
edge-collapse) and downscales textures before embedding, trading fine
detail for something that actually loads in a reasonable time.
"""
import io
import struct
import tempfile
from pathlib import Path

import numpy as np
import pygltflib
import pymeshlab
from PIL import Image
from plyfile import PlyData

TARGET_TOTAL_TRIANGLES = 300_000
TEXTURE_TILE_SIZE = 1024

_COMPONENT_TYPE_FLOAT = 5126
_TARGET_ARRAY_BUFFER = 34962


def sniff_multi_texture_ply(path: Path) -> list[str] | None:
    """
    Reads just the ASCII header (cheap even for a huge binary-body PLY) to
    detect the multi-texture-atlas variant. Returns the ordered list of
    texture filenames (list index == texnumber value), or None if this
    doesn't look like that variant.
    """
    texture_files: list[str] = []
    has_texcoord = False
    has_texnumber = False
    try:
        with open(path, "rb") as f:
            if f.readline().strip() != b"ply":
                return None
            for _ in range(2000):
                line = f.readline()
                if not line:
                    return None
                text = line.decode("ascii", errors="ignore").strip()
                if text == "end_header":
                    break
                if text.startswith("comment TextureFile"):
                    parts = text.split(None, 2)
                    if len(parts) == 3:
                        texture_files.append(parts[2])
                elif text.startswith("property") and "texcoord" in text:
                    has_texcoord = True
                elif text.startswith("property") and "texnumber" in text:
                    has_texnumber = True
    except OSError:
        return None

    if has_texcoord and has_texnumber and texture_files:
        return texture_files
    return None


def _write_group_ply(dest: Path, positions: np.ndarray, face_vidx: np.ndarray, face_texcoord: np.ndarray, texture_filename: str) -> None:
    """Writes a single-texture, wedge-UV PLY for one texnumber group -- the
    input format pymeshlab's texture-preserving decimation filter expects."""
    with open(dest, "wb") as f:
        header = (
            "ply\n"
            "format binary_little_endian 1.0\n"
            f"comment TextureFile {texture_filename}\n"
            f"element vertex {len(positions)}\n"
            "property float x\nproperty float y\nproperty float z\n"
            f"element face {len(face_vidx)}\n"
            "property list uchar uint vertex_indices\n"
            "property list uchar float texcoord\n"
            "end_header\n"
        )
        f.write(header.encode("ascii"))
        f.write(np.ascontiguousarray(positions, dtype="<f4").tobytes())
        three = struct.pack("<B", 3)
        six = struct.pack("<B", 6)
        for tri, tex in zip(face_vidx, face_texcoord):
            f.write(three)
            f.write(np.asarray(tri, dtype="<u4").tobytes())
            f.write(six)
            f.write(np.asarray(tex, dtype="<f4").tobytes())


def _decimate_group(group_ply: Path, target_faces: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Loads a single-texture wedge-UV PLY, decimates it to (approximately)
    target_faces, and returns flat/unwelded (positions, uvs) arrays ready
    for a non-indexed glTF primitive, one row per triangle corner."""
    ms = pymeshlab.MeshSet()
    ms.load_new_mesh(str(group_ply))
    mesh = ms.current_mesh()
    if mesh.face_number() > target_faces:
        ms.meshing_decimation_quadric_edge_collapse_with_texture(targetfacenum=max(target_faces, 4))
        mesh = ms.current_mesh()

    positions = mesh.vertex_matrix()
    face_vidx = mesh.face_matrix()
    wedge_uv = mesh.wedge_tex_coord_matrix()

    flat_positions = positions[face_vidx.reshape(-1)]
    flat_uv = wedge_uv.reshape(-1, 2)
    return flat_positions.astype("<f4"), flat_uv.astype("<f4"), face_vidx


def convert_ply_to_glb(
    ply_path: Path,
    texture_dir: Path,
    texture_filenames: list[str],
    dest_glb: Path,
    *,
    target_total_triangles: int = TARGET_TOTAL_TRIANGLES,
    texture_tile_size: int = TEXTURE_TILE_SIZE,
) -> None:
    """Reads the full source PLY once, splits it by texnumber, decimates and
    downscales each texture group, and assembles the result into one GLB
    with one primitive+material per texture group."""
    ply = PlyData.read(str(ply_path))
    verts = ply["vertex"]
    positions = np.column_stack([verts["x"], verts["y"], verts["z"]]).astype("<f4")

    # Source PLY coordinates are in the survey's raw local coordinate system,
    # often thousands of units from the origin. Re-center before anything
    # else: GLB stores positions as 32-bit float, and far from the origin
    # that precision is wasted on the offset instead of on actual geometric
    # detail -- the practical effect is the 3D viewer being unable to zoom
    # in close without the camera's near-clip plane (and float precision)
    # falling apart. Every downstream step operates on the recentered
    # coordinates, so the GLB comes out centered near the origin naturally.
    bbox_center = (positions.min(axis=0) + positions.max(axis=0)) / 2
    positions = positions - bbox_center.astype("<f4")

    faces = ply["face"]
    face_vidx_all = np.stack(faces["vertex_indices"]).astype(np.int64)
    face_texcoord_all = np.stack(faces["texcoord"]).astype("<f4")
    texnumbers = np.asarray(faces["texnumber"])

    total_faces = len(face_vidx_all)
    primitives_data = []  # list of (flat_positions, flat_uv, image_bytes)

    with tempfile.TemporaryDirectory(prefix="ply_convert_") as tmp:
        tmp_dir = Path(tmp)
        for tex_index in np.unique(texnumbers):
            if tex_index < 0 or tex_index >= len(texture_filenames):
                continue
            mask = texnumbers == tex_index
            group_face_vidx = face_vidx_all[mask]
            if len(group_face_vidx) == 0:
                continue
            group_texcoord = face_texcoord_all[mask]

            unique_vids, inverse = np.unique(group_face_vidx.reshape(-1), return_inverse=True)
            local_face_vidx = inverse.reshape(-1, 3)
            local_positions = positions[unique_vids]

            texture_filename = texture_filenames[int(tex_index)]
            group_ply = tmp_dir / f"group_{tex_index}.ply"
            _write_group_ply(group_ply, local_positions, local_face_vidx, group_texcoord, texture_filename)

            group_share = len(group_face_vidx) / total_faces
            target_faces = max(int(target_total_triangles * group_share), 4)

            flat_positions, flat_uv, _ = _decimate_group(group_ply, target_faces)

            texture_path = texture_dir / texture_filename
            image_bytes = _load_and_downscale_texture(texture_path, texture_tile_size)

            primitives_data.append((flat_positions, flat_uv, image_bytes))

    _assemble_glb(primitives_data, dest_glb)


def _load_and_downscale_texture(path: Path, max_dimension: int) -> bytes:
    import io

    with Image.open(path) as img:
        rgb = img.convert("RGB")
        rgb.thumbnail((max_dimension, max_dimension))
        buf = io.BytesIO()
        rgb.save(buf, "JPEG", quality=85)
        return buf.getvalue()


def _assemble_glb(primitives_data: list[tuple[np.ndarray, np.ndarray, bytes]], dest_glb: Path) -> None:
    gltf = pygltflib.GLTF2()
    gltf.asset = pygltflib.Asset(generator="drone-mapping-ply-convert")
    gltf.scene = 0
    gltf.scenes = [pygltflib.Scene(nodes=[0])]
    gltf.nodes = [pygltflib.Node(mesh=0)]
    gltf.samplers = [pygltflib.Sampler()]

    binary_blob = bytearray()
    buffer_views: list[pygltflib.BufferView] = []
    accessors: list[pygltflib.Accessor] = []
    materials: list[pygltflib.Material] = []
    textures: list[pygltflib.Texture] = []
    images: list[pygltflib.Image] = []
    primitives: list[pygltflib.Primitive] = []

    for positions, uv, image_bytes in primitives_data:
        if len(positions) == 0:
            continue

        pos_offset = len(binary_blob)
        binary_blob.extend(positions.tobytes())
        buffer_views.append(
            pygltflib.BufferView(buffer=0, byteOffset=pos_offset, byteLength=len(positions.tobytes()), target=_TARGET_ARRAY_BUFFER)
        )
        pos_view_index = len(buffer_views) - 1
        accessors.append(
            pygltflib.Accessor(
                bufferView=pos_view_index,
                componentType=_COMPONENT_TYPE_FLOAT,
                count=len(positions),
                type="VEC3",
                max=positions.max(axis=0).tolist(),
                min=positions.min(axis=0).tolist(),
            )
        )
        pos_accessor_index = len(accessors) - 1

        while len(binary_blob) % 4 != 0:
            binary_blob.append(0)
        uv_offset = len(binary_blob)
        binary_blob.extend(uv.tobytes())
        buffer_views.append(
            pygltflib.BufferView(buffer=0, byteOffset=uv_offset, byteLength=len(uv.tobytes()), target=_TARGET_ARRAY_BUFFER)
        )
        uv_view_index = len(buffer_views) - 1
        accessors.append(
            pygltflib.Accessor(bufferView=uv_view_index, componentType=_COMPONENT_TYPE_FLOAT, count=len(uv), type="VEC2")
        )
        uv_accessor_index = len(accessors) - 1

        while len(binary_blob) % 4 != 0:
            binary_blob.append(0)
        img_offset = len(binary_blob)
        binary_blob.extend(image_bytes)
        buffer_views.append(pygltflib.BufferView(buffer=0, byteOffset=img_offset, byteLength=len(image_bytes)))
        img_view_index = len(buffer_views) - 1
        images.append(pygltflib.Image(bufferView=img_view_index, mimeType="image/jpeg"))
        image_index = len(images) - 1

        textures.append(pygltflib.Texture(source=image_index, sampler=0))
        texture_index = len(textures) - 1

        materials.append(
            pygltflib.Material(
                pbrMetallicRoughness=pygltflib.PbrMetallicRoughness(
                    baseColorTexture=pygltflib.TextureInfo(index=texture_index),
                    metallicFactor=0.0,
                    roughnessFactor=1.0,
                ),
                # A photogrammetry mesh like this is a draped surface, not a
                # closed watertight solid -- it has no consistent "outside",
                # so a single-sided material (the glTF default) renders as
                # invisible the moment the camera crosses to a triangle's
                # back side, which happens easily zooming toward the center
                # of a thin/elongated mesh like a scanned road or corridor.
                doubleSided=True,
            )
        )
        material_index = len(materials) - 1

        primitives.append(
            pygltflib.Primitive(
                attributes=pygltflib.Attributes(POSITION=pos_accessor_index, TEXCOORD_0=uv_accessor_index),
                material=material_index,
                mode=pygltflib.TRIANGLES,
            )
        )

        while len(binary_blob) % 4 != 0:
            binary_blob.append(0)

    gltf.meshes = [pygltflib.Mesh(primitives=primitives)]
    gltf.materials = materials
    gltf.textures = textures
    gltf.images = images
    gltf.bufferViews = buffer_views
    gltf.accessors = accessors
    gltf.buffers = [pygltflib.Buffer(byteLength=len(binary_blob))]
    gltf.set_binary_blob(bytes(binary_blob))

    dest_glb.parent.mkdir(parents=True, exist_ok=True)
    gltf.save_binary(str(dest_glb))
