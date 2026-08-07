"""
glTF 2.0 binary (GLB) helpers — stdlib only (json + struct).

write_stub_glb produces a small colored tetrahedron as a stand-in 3D model
so the processing pipeline and Three.js viewer have a real, spec-valid
asset when no real model was uploaded.

is_valid_glb is a lightweight structural check (magic bytes + version) used
to validate uploaded .glb files — deliberately not a full parse, just enough
to reject a file that clearly isn't a GLB.
"""
import json
import struct
from pathlib import Path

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
