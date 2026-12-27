"""Cut existing vine layers into supported strips at closed sandstone doors."""
import argparse
from io import BytesIO
from pathlib import Path
import re

from PIL import Image
import yaml


def generate(source, target, check):
    world = Path("ThreeD/Prototypes/World")
    art = world / "planet_vine_supports.yml"
    folder = Path("Textures/CMU14/ThreeD/PlanetVines")
    rows = []
    occupied = {int(i) for f in (source / world.parent).rglob("*.yml")
                if f != source / art for i in re.findall(rb"atlasIndex:\s*(\d+)", f.read_bytes())}

    def emit(path, data):
        if check:
            if path.read_bytes() != data:
                raise ValueError(path)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    for axis, first, margin, start_layer in ((0,35523,11,0), (1,35226,11,0),
                                              (0,31934,10,0), (1,29937,10,0), (1,29637,15,6)):
        for layer in range(start_layer, 18):
            img = Image.open(source / folder / f"CMU3DPlanetVinesSurface{36681 + layer}.png").convert("RGBA")
            assert img.size == (32, 32)
            for n, (start, stop) in enumerate(((0, margin), (margin, 32-margin), (32-margin, 32))):
                index = first + 3 * (layer-start_layer) + n
                if index in occupied:
                    raise ValueError(f"Occupied surface {index}")
                name = f"CMU3DPlanetVineStrip{index}"
                path = folder / (name + ".png")
                box = (start, 0, stop, 32) if axis == 0 else (0, 32-stop, 32, 32-start)
                piece = img.crop(box)
                assert piece.getbbox()
                data = BytesIO()
                piece.save(data, "PNG")
                emit(target / path, data.getvalue())
                rows.append(dict(type="cmu3DSurface", id=name, atlasIndex=index, texture="/" + path.as_posix()))
    # The pinned light_3 mat crosses a west sandstone edge and a northeast cap.
    for layer in range(2):
        img = Image.open(source / folder / f"CMU3DPlanetVinesSurface{36685 + layer}.png").convert("RGBA")
        for n, bounds in enumerate(((25,0,32,7), (0,0,25,7), (0,7,32,32), (0,0,7,32), (7,0,32,32))):
            index = 35577 + layer * 5 + n
            if index in occupied:
                raise ValueError(f"Occupied surface {index}")
            name = f"CMU3DPlanetVineStrip{index}"
            path = folder / (name + ".png")
            data = BytesIO()
            piece = img.crop(bounds)
            assert piece.getbbox()
            piece.save(data, "PNG")
            emit(target / path, data.getvalue())
            rows.append(dict(type="cmu3DSurface", id=name, atlasIndex=index, texture="/" + path.as_posix()))
    from planet_vine_walls import TREAD_CROPS, tread_slot
    for layer in range(12):
        img = Image.open(source / folder / f"CMU3DPlanetVinesSurface{36687 + layer}.png").convert("RGBA")
        for n, bounds in enumerate(TREAD_CROPS):
            index = tread_slot(layer, n)
            if index in occupied:
                raise ValueError(f"Occupied surface {index}")
            name = f"CMU3DPlanetVineStrip{index}"
            path = folder / (name + ".png")
            data = BytesIO()
            piece = img.crop(bounds)
            assert piece.getbbox()
            piece.save(data, "PNG")
            emit(target / path, data.getvalue())
            rows.append(dict(type="cmu3DSurface", id=name, atlasIndex=index, texture="/" + path.as_posix()))
    emit(target / art, yaml.safe_dump(rows, sort_keys=False).encode())


if __name__ == "__main__":
    default = Path(__file__).resolve().parents[2] / "Content.CMU/Resources"
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=default)
    parser.add_argument("--target", type=Path, default=default)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    generate(args.source, args.target, args.check)
