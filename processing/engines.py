"""
Placeholder-asset generation for surveys that don't have a real uploaded
orthomosaic/model. Since uploads are now restricted to pre-processed
deliverables (a georeferenced .tif orthomosaic and/or a .glb model — see
uploads/services.py), there's no raw imagery left for a "real photogrammetry
engine" to ever reconstruct from; this interface now only exists so a survey
with nothing usable uploaded still gets a valid placeholder asset instead of
a missing file, and so that story is swappable if raw-photo processing is
reintroduced later.
"""
from abc import ABC, abstractmethod
from pathlib import Path

from PIL import Image, ImageDraw

from common.glb import write_stub_glb


class ProcessingEngine(ABC):
    @abstractmethod
    def generate_orthomosaic(self, survey, output_path: Path) -> None: ...

    @abstractmethod
    def generate_mesh(self, survey, output_path: Path) -> None: ...


class StubEngine(ProcessingEngine):
    """Emits placeholder assets — used whenever a survey has no real
    georeferenced orthomosaic / 3D model uploaded."""

    PLACEHOLDER_SIZE = (880, 220)

    def generate_orthomosaic(self, survey, output_path: Path) -> None:
        canvas = Image.new("RGB", self.PLACEHOLDER_SIZE, color=(210, 210, 210))
        draw = ImageDraw.Draw(canvas)
        draw.text((10, 10), "No orthomosaic uploaded for this survey", fill=(90, 90, 90))
        canvas.save(output_path, "JPEG", quality=85)

    def generate_mesh(self, survey, output_path: Path) -> None:
        write_stub_glb(output_path)
