"""
glTF 2.0 / GLB helpers.

write_stub_glb produces a small colored tetrahedron as a stand-in 3D model
so the processing pipeline and Three.js viewer have a real, spec-valid
asset when no real model was uploaded -- stdlib only (json + struct), no
need for a full glTF library just to emit four hardcoded vertices.

is_valid_glb is a lightweight structural check (magic bytes + version) used
to validate uploaded .glb files — deliberately not a full parse, just enough
to reject a file that clearly isn't a GLB.

recenter_model_positions does need pygltflib/numpy -- unlike the above, it
has to actually read and rewrite arbitrary uploaded models' vertex buffers.
"""
import base64
import json
import struct
from pathlib import Path

import numpy as np
import pygltflib

_POSITIONS = [
    (0.0, 1.0, 0.0),
    (-1.0, -1.0, 1.0),
    (1.0, -1.0, 1.0),
    (0.0, -1.0, -1.0),
]
_INDICES = [0, 1, 2, 0, 2, 3, 0, 3, 1, 1, 3, 2]

_COMPONENT_TYPE_FLOAT = 5126
_COMPONENT_TYPE_UNSIGNED_SHORT = 5123
_TARGET_ARRAY_BUFFER = 34962
_TARGET_ELEMENT_ARRAY_BUFFER = 34963
_TRIANGLES = 4

_GLB_MAGIC = b"glTF"


def _pad(data: bytes, pad_byte: bytes) -> bytes:
    remainder = len(data) % 4
    return data if remainder == 0 else data + pad_byte * (4 - remainder)


def write_stub_glb(path: Path) -> None:
    pos_bytes = b"".join(struct.pack("<3f", *vertex) for vertex in _POSITIONS)
    idx_bytes = b"".join(struct.pack("<H", i) for i in _INDICES)
    bin_chunk = pos_bytes + idx_bytes

    xs, ys, zs = zip(*_POSITIONS)

    gltf = {
        "asset": {"version": "2.0", "generator": "drone-mapping-stub-engine"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "StubSurveyModel"}],
        "meshes": [
            {
                "name": "StubTetrahedron",
                "primitives": [
                    {"attributes": {"POSITION": 0}, "indices": 1, "material": 0, "mode": _TRIANGLES}
                ],
            }
        ],
        "materials": [
            {
                "name": "StubMaterial",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [0.75, 0.55, 0.25, 1.0],
                    "metallicFactor": 0.1,
                    "roughnessFactor": 0.8,
                },
            }
        ],
        "accessors": [
            {
                "bufferView": 0,
                "byteOffset": 0,
                "componentType": _COMPONENT_TYPE_FLOAT,
                "count": len(_POSITIONS),
                "type": "VEC3",
                "max": [max(xs), max(ys), max(zs)],
                "min": [min(xs), min(ys), min(zs)],
            },
            {
                "bufferView": 1,
                "byteOffset": 0,
                "componentType": _COMPONENT_TYPE_UNSIGNED_SHORT,
                "count": len(_INDICES),
                "type": "SCALAR",
            },
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pos_bytes), "target": _TARGET_ARRAY_BUFFER},
            {
                "buffer": 0,
                "byteOffset": len(pos_bytes),
                "byteLength": len(idx_bytes),
                "target": _TARGET_ELEMENT_ARRAY_BUFFER,
            },
        ],
        "buffers": [{"byteLength": len(bin_chunk)}],
    }

    json_chunk = _pad(json.dumps(gltf).encode("utf-8"), b" ")
    bin_chunk_padded = _pad(bin_chunk, b"\x00")
    total_length = 12 + (8 + len(json_chunk)) + (8 + len(bin_chunk_padded))

    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total_length))
        f.write(struct.pack("<I4s", len(json_chunk), b"JSON"))
        f.write(json_chunk)
        f.write(struct.pack("<I4s", len(bin_chunk_padded), b"BIN\x00"))
        f.write(bin_chunk_padded)


def is_valid_glb(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            header = f.read(12)
            if len(header) < 12:
                return False
            magic, version, _length = struct.unpack("<4sII", header)
            return magic == _GLB_MAGIC and version == 2
    except OSError:
        return False


def is_valid_gltf_json(path: Path) -> bool:
    """
    Structural check for the plain-JSON variant of glTF 2.0 (as opposed to
    the binary .glb packaging is_valid_glb checks) — deliberately not a full
    schema validation, just enough to distinguish an actual glTF document
    from an arbitrary .json file: per spec, every glTF asset has a top-level
    "asset" object with a "version" starting with "2".
    """
    try:
        with open(path, "rb") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return False
    if not isinstance(data, dict):
        return False
    asset = data.get("asset")
    if not isinstance(asset, dict):
        return False
    return str(asset.get("version", "")).startswith("2")


def _read_vec3_accessor(blob: bytes, gltf: pygltflib.GLTF2, accessor_index: int) -> np.ndarray:
    accessor = gltf.accessors[accessor_index]
    buffer_view = gltf.bufferViews[accessor.bufferView]
    base_offset = (buffer_view.byteOffset or 0) + (accessor.byteOffset or 0)
    stride = buffer_view.byteStride or 12  # tightly packed VEC3 float32 by default
    if stride == 12:
        return (
            np.frombuffer(blob, dtype="<f4", count=accessor.count * 3, offset=base_offset)
            .reshape(accessor.count, 3)
            .copy()
        )
    result = np.empty((accessor.count, 3), dtype="<f4")
    for i in range(accessor.count):
        result[i] = np.frombuffer(blob, dtype="<f4", count=3, offset=base_offset + i * stride)
    return result


def _write_vec3_accessor(blob: bytearray, gltf: pygltflib.GLTF2, accessor_index: int, data: np.ndarray) -> None:
    accessor = gltf.accessors[accessor_index]
    buffer_view = gltf.bufferViews[accessor.bufferView]
    base_offset = (buffer_view.byteOffset or 0) + (accessor.byteOffset or 0)
    stride = buffer_view.byteStride or 12
    packed = np.ascontiguousarray(data, dtype="<f4")
    if stride == 12:
        blob[base_offset : base_offset + packed.nbytes] = packed.tobytes()
        return
    for i in range(len(packed)):
        offset = base_offset + i * stride
        blob[offset : offset + 12] = packed[i].tobytes()


def recenter_model_positions(path: Path) -> bool:
    """
    Shifts a glTF/GLB's POSITION data so its bounding-box center sits at the
    origin, rewriting the file in place.

    Source tools (photogrammetry software, CAD exports, whatever produced
    the upload) frequently bake in real-world/survey coordinates -- UTM, a
    local site grid, etc. -- that put the geometry thousands of units from
    the origin. That's fine for the data itself, but it breaks the 3D
    viewer's camera near/far-plane framing (which scales off the model's
    size, not its position) and wastes float32 precision on the offset
    rather than on actual geometric detail. This applies uniformly to any
    model reaching the viewer -- a direct .glb/.json upload or a
    PLY-converted one -- rather than leaving it to be patched per-source or
    worked around in the viewer.

    Returns False (no rewrite) if there's no POSITION data, or the model is
    already centered closely enough not to matter.
    """
    ext = path.suffix.lower()
    if ext == ".glb":
        gltf = pygltflib.GLTF2().load_binary(str(path))
        blob = bytearray(gltf.binary_blob() or b"")
    elif ext == ".json":
        gltf = pygltflib.GLTF2().load_json(str(path))
        # Unlike a .glb, a plain-JSON glTF has no embedded binary chunk --
        # binary_blob() is always empty here. The actual buffer bytes live
        # wherever buffers[0].uri points (a data: URI in practice, since
        # that's what our own upload validation requires -- see
        # is_valid_gltf_json / classify_and_verify), and need decoding via
        # get_data_from_buffer_uri rather than read directly.
        if not gltf.buffers or not gltf.buffers[0].uri:
            return False
        blob = bytearray(gltf.get_data_from_buffer_uri(gltf.buffers[0].uri) or b"")
    else:
        return False

    if not blob:
        return False

    position_accessor_indices = {
        prim.attributes.POSITION
        for mesh in gltf.meshes
        for prim in mesh.primitives
        if prim.attributes.POSITION is not None
    }
    if not position_accessor_indices:
        return False

    arrays = {idx: _read_vec3_accessor(blob, gltf, idx) for idx in position_accessor_indices}
    combined = np.concatenate(list(arrays.values()), axis=0)
    center = (combined.min(axis=0) + combined.max(axis=0)) / 2

    if np.max(np.abs(center)) < 1.0:
        return False

    for idx, positions in arrays.items():
        shifted = positions - center
        _write_vec3_accessor(blob, gltf, idx, shifted)
        gltf.accessors[idx].min = shifted.min(axis=0).tolist()
        gltf.accessors[idx].max = shifted.max(axis=0).tolist()

    if ext == ".glb":
        gltf.set_binary_blob(bytes(blob))
        gltf.save_binary(str(path))
    else:
        gltf.buffers[0].uri = "data:application/octet-stream;base64," + base64.b64encode(bytes(blob)).decode("ascii")
        gltf.save_json(str(path))
    return True
