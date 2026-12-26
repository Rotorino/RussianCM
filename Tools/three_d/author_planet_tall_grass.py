"""Build source-oriented tussocks for the Strata, ice and desert tallgrass variants."""
import argparse
import json
from pathlib import Path

from PIL import Image
import yaml

import build_models as bm
import inventory
from author_planet_terrain_flora import emit, vec

OUTPUT = bm.WORLD_SOURCE / "planet_tall_grass.yml"
SOURCE = bm.ROOT / "Resources/Prototypes/_RMC14/Entities/Structures/Flora/tallgrass.yml"


def blades(frame, tint):
    # Work in the source tile plane. Select two visible blade roots per occupied
    # patch, weighted toward the two different X halves of the source clump.
    parts = []
    for y in range(0, 32, 4):
        for x in range(0, 32, 4):
            for half in (0, 2):
                pixels = [(i, j) for j in range(y, y+4) for i in range(x+half, x+half+2)
                          if frame.getpixel((i, j))[3] >= 128]
                if not pixels:
                    continue
                # Brightness distinguishes ridges from shaded stems on the source art.
                px, py = max(pixels, key=lambda p: sum(frame.getpixel(p)[:3]))
                rgb = frame.getpixel((px, py))[:3]
                colour = "#" + "".join(f"{round(a*b/255):02X}" for a, b in zip(rgb, tint))
                cx = (px+.5)/32-.5
                cy = .5-(py+.5)/32
                width = min(.052, .5-abs(cx))
                depth = min(.035, .5-abs(cy))
                height = .36 + .31*len(pixels)/8 + .21*max(rgb)/255
                parts.append(dict(label=f"tapered blade {px},{py}",
                                  min=vec((cx-width, cy-depth, 0)), max=vec((cx+width, cy+depth, height)),
                                  color=colour, shape="WedgeY" if (px+py)%2 else "WedgeYReverse"))
    assert 0 < len(parts) <= 128
    return parts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    # The bases inherit gameplay fixtures from other prototypes. Resolve the Sprite
    # fields locally since these three base definitions fully specify their art.
    rows = {row["id"]:row for row in inventory.load_yaml(SOURCE.read_text())}
    out, credits = [], set()
    for biome in ("Strata", "Ice", "Desert"):
        for suffix in ("", "Sides", "Corner"):
            uid = f"RMCGrassTall{suffix}{biome}"
            source = rows[uid]
            sprite = {}
            chain = []
            while source["id"] in rows:
                chain.append(source)
                parent = source.get("parent")
                if parent not in rows:
                    break
                source = rows[parent]
            for row in reversed(chain):
                sprite.update(inventory.component_map(row).get("Sprite", {}))
            rsi, state = sprite["sprite"], sprite["state"]
            folder = bm.ROOT / "Resources/Textures" / rsi
            meta = json.loads((folder / "meta.json").read_text())
            credits.add(f"{rsi} ({meta['license']})\n{meta['copyright']}")
            definition = next(s for s in meta["states"] if s["name"] == state)
            directions = definition.get("directions", 1)
            sheet = Image.open(folder / (state + ".png")).convert("RGBA")
            ids = [f"CMU3DPlanetTallGrass{biome}{suffix}{d}" for d in range(directions)]
            tint = sprite.get("color", "#FFFFFF").upper()
            for d, model_id in enumerate(ids):
                columns = sheet.width//32
                x, y = d%columns*32, d//columns*32
                frame = sheet.crop((x, y, x+32, y+32))
                model = dict(type="cmu3DModel", id=model_id, label=f"{biome} tallgrass {state}",
                             sourcePrototypes=[uid] if d==0 else [], referencePrototype=uid,
                             referenceRsi=rsi, referenceState=state, sourceDirections=directions,
                             referenceTint=tint, bakedSpriteTint=tint, status="draft",
                             description="Source-coloured tapered blades across the occupied source footprint. "
                                         "Culm heights and thicknesses are inferred. The over-mob sprite pass "
                                         "is owned by TallGrassOcclusionOverlay.",
                             parts=blades(frame, bytes.fromhex(tint[1:])))
                if directions == 4:
                    model.update(referenceDirection=d, directionalModels=ids.copy(), sourceCardinalFacings=[0]*4)
                out.append(model)
    emit(OUTPUT, yaml.safe_dump(out, sort_keys=False, width=110).encode(), args.check)
    for model in out:
        checked = bm.validate_model(model)
        emit(bm.OUTPUT / (model["id"] + ".glb"), bm.glb_bytes(checked), args.check)
    note = "# Planetary tallgrass\n\nThe source opacity, colour and direction select blade roots across each tile.\n\n"
    emit(bm.OUTPUT / "SOURCES_PLANET_TALL_GRASS.md", (note+"\n\n".join(sorted(credits))+"\n").encode(), args.check)
    print(f"{len(out)} source direction assemblies for 9 placed tallgrass prototypes.")


if __name__ == "__main__":
    main()
