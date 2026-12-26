"""Replace the five legacy geological drafts using their original corner states."""
import argparse
import re
import yaml
from PIL import Image

import build_models as bm
from author_planet_terrain_flora import ART, RESOURCES, Wall, emit, make_wall

OUT = ART.with_name("planet_existing_rocks_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetExistingRocks"
FAMILIES = {
    "HybrisaRock": ("hybrisa_rock", "rock", 2.78, ("RMCWallHybrisaRock",)),
    "KutjevoRock": ("kutjevo_rock", "rock", 2.78, ("RMCWallKutjevoRock",)),
    "KutjevoRockBorder": ("kutjevo_rock", "rock_border", 2.78, ("RMCWallKutjevoRockBorder",)),
    "SolarisMineableRock": ("stone", "stone", 2.84, ("mineablesolarisrock", "mineablesolarisrocksteel")),
    "SteelOreRock": ("steelore", "strata_ice", 2.78, ("CMUWallMineableLV376Steel",)),
}


def main(check):
    textures = {}
    rows = []
    credits = set()
    revised = {}

    def key(image):
        return image.size, image.tobytes()

    for row in yaml.safe_load(ART.read_bytes()):
        image = Image.open(RESOURCES / row["texture"].lstrip("/")).convert("RGBA")
        textures.setdefault(key(image), row["id"])

    def register(image):
        pixels = key(image)
        if pixels not in textures:
            index = 28127 + len(rows)
            assert index <= 28199
            uid = f"CMU3DPlanetRockSurface{index}"
            path = TEXTURES / (uid + ".png")
            emit(path, bm.surfaces.png_bytes(image), check)
            rows.append(dict(type="cmu3DSurface", id=uid, atlasIndex=index,
                             texture="/" + path.relative_to(RESOURCES).as_posix()))
            textures[pixels] = uid
        return textures[pixels]

    for name, (rsi, state, height, prototypes) in FAMILIES.items():
        wall = Wall(name, rsi, state, 0, height, prototypes)
        custom = "CMU14/Structures/Walls/steelore.rsi" if name == "SteelOreRock" else None
        model, credit = make_wall(wall, {}, check, source_rsi=custom, register_surface=register)
        credits.add(credit)
        model.update(id="CMU3D" + name, description="Original IconSmooth crown. Side strata inferred from the exposed stone band. No mining damage overlay.")
        revised[model["id"]] = model

    found = set()
    for file in ("garrison_environment.yml", "garrison_interiors.yml"):
        path = ART.with_name(file)
        chunks = re.split(r"(?m)(?=^- type: cmu3DModel$)", path.read_text(encoding="utf-8"))
        for i, chunk in enumerate(chunks):
            binding = re.search(r"(?m)^  id: (\w+)$", chunk)
            if not binding or binding[1] not in revised:
                continue
            previous, = yaml.safe_load(chunk)
            model = revised[binding[1]]
            assert previous["sourcePrototypes"] == model["sourcePrototypes"]
            model["label"] = previous["label"]
            chunks[i] = yaml.safe_dump([model], sort_keys=False, width=110)
            found.add(binding[1])
        emit(path, "".join(chunks).encode(), check)
    assert found == revised.keys()
    emit(OUT, yaml.safe_dump(rows, sort_keys=False).encode(), check)
    emit(TEXTURES / "LICENSE.txt", ("\n\n".join(sorted(credits)) + "\n").encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in revised.values():
        emit(bm.OUTPUT / (model["id"] + ".glb"), bm.glb_bytes(bm.validate_model(model)), check)
    print(len(revised), "wall models,", len(rows), "new surfaces")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
