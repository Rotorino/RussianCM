"""CMU14 split original foliage coverage at the planter's four-pixel rim."""
from pathlib import Path

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
RES = Path("Content.CMU/Resources")
WORLD = RES / "ThreeD/Prototypes/World"
TEXTURES = Path("Textures/CMU14/ThreeD")


def build(source=ROOT, output=ROOT):
    entries = []
    for original, start in ((33611, 54401), (33614, 54403)):
        source_file = f"CMU3DPlanetGroundcoverSurface{original}.png"
        with Image.open(source / RES / TEXTURES / "PlanetExistingFlowers" / source_file) as sheet:
            art = sheet.convert("RGBA")
        if art.size != (32, 32):
            raise ValueError("Flower lattice masks require a one-tile sprite")
        soil = Image.new("RGBA", art.size)
        soil.paste(art.crop((4, 4, 28, 28)), (4, 4))
        rim = art.copy()
        rim.paste((0, 0, 0, 0), (4, 4, 28, 28))
        for index, image in enumerate((soil, rim), start):
            name = f"CMU3DPlanetGroundcoverSurface{index}"
            path = TEXTURES / "PlanterFlowers" / (name + ".png")
            dest = output / RES / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            image.save(dest)
            entries.append(dict(type="cmu3DSurface", id=name, atlasIndex=index,
                                texture="/" + path.as_posix()))
    (output / WORLD).mkdir(parents=True, exist_ok=True)
    (output / WORLD / "planet_flower_lattice_surfaces.yml").write_bytes(
        yaml.safe_dump(entries, sort_keys=False).encode())


if __name__ == "__main__":
    build()
