"""Build planetary rock, ice and vegetation walls from their IconSmooth corner sheets."""
import argparse
from collections import Counter
from dataclasses import dataclass
import json
import re
import os
from pathlib import Path
from tempfile import NamedTemporaryFile, gettempdir

from PIL import Image
import yaml

import build_models as bm
from layout import corner_parts

RESOURCES = bm.ROOT / "Content.CMU/Resources"
WORLD = bm.WORLD_SOURCE / "planet_terrain_flora.yml"
ART = WORLD.with_name("planet_terrain_flora_art.yml")
TEXTURE_DIR = RESOURCES / "Textures/CMU14/ThreeD/PlanetTerrainFlora"
GLB_STAGE = Path(os.environ.get("CMU_PLANET_GLB_STAGE", Path(gettempdir()) / "cmu-planet-glb-stage"))


@dataclass(frozen=True)
class Wall:
    name: str
    rsi: str
    base: str
    first_slot: int
    height: float
    prototypes: tuple[str, ...]
    tint: str = "#FFFFFF"


WALLS = (
    Wall("Cave", "cave", "cavewall", 1491, 2.40, ("CMWallRock", "rockwallremovein"), "#826161"),
    Wall("Trijent", "cave", "cavewall", 1491, 2.40, ("RMCWallRockTrijent",), "#994A16"),
    Wall("Solaris", "solaris_rock", "solaris_rock", 4049, 2.35, ("CMWallSolarisRock", "RMCWallSolarisRockTimed")),
    Wall("StrataRock", "strata_rock", "strata_rock", 4068, 2.48, ("RMCWallStrataRock", "RMCWallStrataRockTimed")),
    Wall("StrataIce", "strata_ice", "strata_ice", 1548, 2.55, ("RMCWallStrataIce", "CMUWallLamentRock")),
    Wall("StrataDirtyIce", "strata_ice_dirty", "strata_ice_dirty", 2072, 2.55, ("RMCWallStrataIceDirty", "CMUWallLamentRockDark")),
    Wall("Jungle", "jungle", "jungle_veg", 2551, 2.05, ("CMWallJungle",)),
    Wall("StrataJungle", "strata_jungle", "strata_jungle", 2661, 2.05, ("RMCWallJungleStrata",)),
    Wall("Preserve", "stone-dirt", "stone", 2475, 2.44, ("CMUYautjaPreserveRock", "WallRock")),
    Wall("LamentFragile", "fragile_rock", "strata_ice", 20480, 2.55, ("CMUWallMineableLV376",)),
    Wall("HybrisaTimed", "hybrisa_rock", "rock", 20530, 2.48, ("RMCWallHybrisaRockTimed",)),
    Wall("ShivaBlackIce", "shiva_ice", "shiva_ice", 20600, 2.55, ("RCMWallShivaIce",)),
)


def emit(path, data, check):
    if path.suffix == ".glb":
        path = GLB_STAGE / path.name
    if check:
        if path.read_bytes() != data:
            raise ValueError(f"Generated asset differs: {path}")
    elif not path.is_file() or path.read_bytes() != data:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as staged:
            staged.write(data)
        try:
            os.replace(staged.name, path)
        finally:
            if os.path.exists(staged.name):
                os.unlink(staged.name)


def vec(point):
    return ", ".join(f"{value:.6g}" for value in point)


def patch(label, low, high, surface, axis, tint):
    return dict(label=label, min=vec(low), max=vec(high), color=tint, surface=surface, surfaceAxis=axis)


def make_wall(wall, art, check, *, source_rsi=None, texture_dir=TEXTURE_DIR, register_surface=None):
    stock = wall.rsi in ("stone", "stone-dirt")
    prefix = "" if stock else ("CMU14/" if wall.rsi == "fragile_rock" else "_RMC14/")
    folder = source_rsi or prefix + f"Structures/Walls/{wall.rsi}.rsi"
    source = bm.resource_file(folder)
    meta = json.loads((source / "meta.json").read_text())
    source_state = "full" if stock else wall.base
    split = 16 if stock else 6
    rects = ((16, split, 32, 32), (0, 0, 16, split), (16, 0, 32, split), (0, split, 16, 32))
    images, frames, slots, unique = {}, {}, [], {}

    def register(img):
        if register_surface is not None:
            uid = register_surface(img)
            images[uid] = img
            return uid
        key = (img.size, img.tobytes())
        if key not in unique:
            index = wall.first_slot + len(unique)
            uid = f"CMU3DPlanetTerrainSurface{index}"
            unique[key] = uid
            file = texture_dir / (uid + ".png")
            row = dict(type="cmu3DSurface", id=uid, atlasIndex=index,
                       texture="/" + file.relative_to(RESOURCES).as_posix())
            if uid in art and (art[uid] != row or file.read_bytes() != bm.surfaces.png_bytes(img)):
                raise ValueError(f"Conflicting terrain surface {uid}")
            art[uid] = row
            emit(file, bm.surfaces.png_bytes(img), check)
            images[uid] = img
        return unique[key]

    states = {item["name"]: item for item in meta["states"]}
    assert source_state in states
    for state in range(8):
        name = f"{wall.base}{state}"
        assert states[name]["directions"] == 4 and "delays" not in states[name]
        sheet = Image.open(source / (name + ".png")).convert("RGBA")
        assert sheet.size == (64, 64)
        for direction, rect in enumerate(rects):
            x, y = direction % 2 * 32, direction // 2 * 32
            frame = sheet.crop((x, y, x + 32, y + 32))
            assert frame.getbbox() == rect
            crop = frame.crop(rect)
            assert crop.getchannel("A").getextrema() == (255, 255)
            frames[state, direction] = frame
            slots.append(register(crop))

    # Preserve the source's off-centre division between the north and south corner art.
    z = wall.height
    parts = []
    for label, direction in (("SE", 0), ("NE", 2), ("NW", 1), ("SW", 3)):
        l, t, r, b = rects[direction]
        parts.append(patch(label + " crown", (l/32-.5, .5-b/32, z-.018), (r/32-.5, .5-t/32, z),
                           slots[direction], "XY", wall.tint))

    # The broad exposed south face provides the material for the inferred vertical walls.
    face = Image.new("RGBA", (32, 32))
    for direction in range(4):
        face.alpha_composite(frames[0, direction])
    band = face.crop((0, split, 32, 32))
    # At 32 pixels per tile a single 16- or 26-row band would stretch over two
    # storeys. Mirror adjacent courses at their shared edge to keep the material
    # continuous while preserving the source pixel scale.
    side_art = Image.new("RGBA", (32, round(z*32)))
    for row in range(0, side_art.height, band.height):
        course = band if row // band.height % 2 == 0 else band.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        side_art.paste(course, (0, row))
    side = register(side_art)
    skirt = "foliage" if "Jungle" in wall.name else "outcrop"
    leaf = skirt == "foliage"
    edge = .44 if leaf else .5
    inner = edge-.006
    if leaf:
        parts.append(patch("canopy front and rear", (-inner, -edge, 0), (inner, edge, z-.018),
                           side, "XZ", wall.tint))
    else:
        # Solid rock continues to the adjacent tile. The four thin faces close
        # the backing on all sides and retain the original uninterrupted grain.
        assert side_art.getchannel("A").getextrema() == (255, 255)
        rgb = band.getpixel((band.width//2,band.height//2))[:3]
        tint = bytes.fromhex(wall.tint[1:])
        core_color = "#" + "".join(f"{round(c*t/255):02X}" for c,t in zip(rgb,tint))
        parts.append(dict(label="solid geological backing", min=vec((-inner,-inner,0)),
                          max=vec((inner,inner,z-.018)), color=core_color))
        for name, near, far in (("south",-edge,-inner),("north",inner,edge)):
            parts.append(patch(name+" rock face",(-inner,near,0),(inner,far,z-.018),side,"XZ",wall.tint))
    for label, left, right in (("west", -edge, -inner), ("east", inner, edge)):
        parts.append(patch(f"{label} {skirt} face", (left, -edge, 0), (right, edge, z-.018), side, "YZ", wall.tint))
    # Trace a prominent cluster on either side of the original facade. The inset
    # leaves room for the inferred physical relief inside the tile footprint.
    def brightness(point):
        r, g, b, _ = face.getpixel(point)
        return 2*r + 4*g + b
    for lane, (left, right) in enumerate(((3, 14), (18, 29)) if leaf else (), start=1):
        top, bottom = split+2, 22
        points = sorted(((x, y) for x in range(left, right) for y in range(top, bottom)), key=brightness)
        x, y = points[len(points)*3//4]
        rgb = face.getpixel((x, y))[:3]
        tint = bytes.fromhex(wall.tint[1:])
        colour = "#" + "".join(f"{round(c*t/255):02X}" for c, t in zip(rgb, tint))
        centre = (x + .5)/32 - .5
        half_width = .045
        depth = .5-edge
        z_high = min(z-.10, max(.38, z * (1 - (y-split+.5)/(32-split)) + .52))
        z_low = max(.10, z_high-.24)
        # Part yaw rotates around its own centre. Rotate the centre around the tile too.
        for name, cx, cy, yaw in (("south", centre, -edge, 0), ("west", -edge, -centre, -90),
                                  ("north", -centre, edge, 180), ("east", edge, centre, 90)):
            parts.append(dict(label=f"{name} {skirt} relief {lane}",
                              min=vec((cx-half_width, cy-depth, z_low)),
                              max=vec((cx+half_width, cy+depth, z_high)),
                              shape="Ellipsoid",
                              color=colour, yaw=yaw))
    model = dict(type="cmu3DModel", id="CMU3DPlanetTerrain" + wall.name, label=wall.name + " terrain wall",
                 status="draft", sourcePrototypes=list(wall.prototypes), referencePrototype=wall.prototypes[0],
                 referenceRsi=folder, referenceState=source_state, sourceDirections=1, referenceTint=wall.tint,
                 bakedSpriteTint=wall.tint, cornerSurfaces=slots, parts=parts)

    # Independent pixel reconstruction exercises every cardinal and diagonal connection.
    for mask in range(256):
        north, south, east, west, ne, se, sw, nw = [int(bool(mask & (1 << i))) for i in range(8)]
        indices = (east+2*se+4*south, north+2*ne+4*east, west+2*nw+4*north, south+2*sw+4*west)
        expected, actual = Image.new("RGBA", (32, 32)), Image.new("RGBA", (32, 32))
        for part, index, direction in zip(corner_parts(model, mask), indices, (0, 2, 1, 3)):
            expected.alpha_composite(frames[index, direction])
            actual.alpha_composite(images[part["surface"]], rects[direction][:2])
        assert actual.tobytes() == expected.tobytes(), (wall.name, mask)
    credit = f"{folder} ({meta['license']})\n{meta['copyright']}"
    return model, credit


def count_placements():
    counts = Counter()
    targets = {uid.encode() for wall in WALLS for uid in wall.prototypes}
    for path in (RESOURCES / "Maps").rglob("*.yml"):
        if "garrison" in path.relative_to(RESOURCES / "Maps").as_posix().lower():
            continue
        for group in re.split(rb"(?m)^- proto: ", path.read_bytes())[1:]:
            uid = group.partition(b"\n")[0].strip()
            if uid in targets:
                counts[uid.decode()] += group.count(b"\n  - uid: ")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--placements", action="store_true")
    args = parser.parse_args()
    models, art, credits = [], {}, []
    for wall in WALLS:
        model, credit = make_wall(wall, art, args.check)
        models.append(model)
        if credit not in credits:
            credits.append(credit)
    for file, rows in ((ART, list(art.values())), (WORLD, models)):
        emit(file, yaml.safe_dump(rows, sort_keys=False, width=110).encode(), args.check)
    license_text = ("Planetary terrain and vegetation walls\n\n"
                    "The connected crowns use eight four-direction source states, cropped and deduplicated. "
                    "Each wall side repeats the isolated state's lower band with mirrored courses at 32 pixels "
                    "per tile. Heights, side projection, canopy overhang and relief depths are inferred. "
                    "Clusters on the isolated face supply the "
                    "relief positions and colours. Cave and Trijent reuse the cave artwork with their prototype tints. "
                    "The derived textures and models retain the source licenses.\n\n" + "\n\n".join(credits) + "\n")
    emit(TEXTURE_DIR / "LICENSE.txt", license_text.encode(), args.check)
    for model in models:
        checked = bm.validate_model(model)
        emit(bm.OUTPUT / (model["id"] + ".glb"), bm.glb_bytes(checked), args.check)
    print(f"{len(models)} models, {len(art)} surfaces, {len(models)*256} neighbour masks checked")
    if args.placements:
        counts = count_placements()
        print(json.dumps(counts, sort_keys=True, indent=2))
        print(f"{sum(counts.values())} saved placements")


if __name__ == "__main__":
    main()
