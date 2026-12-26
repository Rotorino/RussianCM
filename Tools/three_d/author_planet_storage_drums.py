"""Map the two outdoor storage drums from their distinct original RSI states."""
import argparse
from copy import deepcopy
import json
from PIL import Image
import yaml
from author_map_steeldrums import geometry
from author_planet_terrain_flora import emit, vec
import build_models as bm

ENTRIES = (
    ("CMUBarrelBrown", "CMU14/Structures/CM13/barrels.rsi", "barrel_tan", "Tan"),
    ("RMCBarrelBlack", "_RMC14/Structures/barrels.rsi", "barrel_black", "Black"),
)


def models():
    for proto, rsi, state, finish in ENTRIES:
        folder = bm.resource_file(rsi)
        meta = json.loads((folder / "meta.json").read_bytes())
        assert meta["size"] == {"x": 32, "y": 32}
        assert {"name": state} in meta["states"]
        source = Image.open(folder / (state+".png")).convert("RGBA")
        parts = list(geometry(source))
        assert len(parts) <= 128
        for part in parts:
            for key in ("min", "max"):
                # The tan variant stands in front of a wall and a case with
                # a quarter tile of room behind its pivot. Keep the face width
                # and rim relief, and give its inferred shell a shallower depth.
                if finish == "Tan":
                    part[key][1] *= .85
                part[key] = vec(part[key])
        yield dict(type="cmu3DModel", id="CMU3DPlanetStorageDrum"+finish, status="draft",
                   label=finish+" storage drum", sourcePrototypes=[proto], referencePrototype=proto,
                   referenceRsi=rsi, referenceState=state, sourceDirections=1, sourceSpriteOffset="0,0",
                   sourceSpriteRotates=False, placement="floor", parts=parts,
                   spriteStates={state: dict(frames=[dict(parts=deepcopy(parts))], delays=[1])},
                   description=f"{meta['copyright']} ({meta['license']}). Inferred steel shell depth and raised enamel.")


def main(check):
    file = bm.WORLD_SOURCE/"planet_storage_drums.yml"
    emit(file, yaml.safe_dump(list(models()), sort_keys=False).encode(), check)
    for model in bm.load_models(file):
        emit(bm.OUTPUT/(model["id"]+".glb"), bm.glb_bytes(model), check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
