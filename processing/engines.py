"""
Reconstruction step of the pipeline (uploaded images -> orthomosaic + 3D
mesh) is isolated behind this interface. Real photogrammetry (e.g. an
OpenDroneMap wrapper) needs Docker or a heavy native toolchain that isn't
available here — swap PROCESSING_ENGINE in settings to point at a real
implementation once one exists; nothing else in the pipeline needs to change.
"""
from abc import ABC, abstractmethod
from pathlib import Path

from PIL import Image, ImageDraw

from processing.glb import write_stub_glb


class ProcessingEngine(ABC):
    @abstractmethod
    def generate_orthomosaic(self, survey, preview_paths: list[Path], output_path: Path) -> None: ...

    @abstractmethod
    def generate_mesh(self, survey, output_path: Path) -> None: ...


class StubEngine(ProcessingEngine):
    """Composites uploaded-image previews into a placeholder mosaic and emits
    a small stand-in 3D mesh — enough for the pipeline and viewers to work
    end to end without real photogrammetry."""

    TILE_SIZE = 220
    COLUMNS = 4

    def generate_orthomosaic(self, survey, preview_paths: list[Path], output_path: Path) -> None:
        if not preview_paths:
            canvas = Image.new("RGB", (self.TILE_SIZE * self.COLUMNS, self.TILE_SIZE), color=(210, 210, 210))
            draw = ImageDraw.Draw(canvas)
            draw.text((10, 10), "No preview images available", fill=(90, 90, 90))
            canvas.save(output_path, "JPEG", quality=85)
            return

        rows = -(-len(preview_paths) // self.COLUMNS)  # ceil division
        canvas = Image.new("RGB", (self.TILE_SIZE * self.COLUMNS, self.TILE_SIZE * rows), color=(25, 25, 25))
        for index, preview_path in enumerate(preview_paths):
            with Image.open(preview_path) as tile:
                tile = tile.convert("RGB").resize((self.TILE_SIZE, self.TILE_SIZE))
                x = (index % self.COLUMNS) * self.TILE_SIZE
                y = (index // self.COLUMNS) * self.TILE_SIZE
                canvas.paste(tile, (x, y))

        draw = ImageDraw.Draw(canvas)
        draw.rectangle([0, 0, canvas.width, 22], fill=(0, 0, 0))
        draw.text((6, 4), "STUB ORTHOMOSAIC — composited from upload previews, not real photogrammetry", fill=(255, 255, 255))
        canvas.save(output_path, "JPEG", quality=85)

    def generate_mesh(self, survey, output_path: Path) -> None:
        write_stub_glb(output_path)
