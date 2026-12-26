"""Build Charon's four opaque pyrotrinium stack levels from one sheet."""
import argparse
from copy import deepcopy
import json

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import emit, vec

SOURCE = bm.WORLD_SOURCE / "planet_pyrotrinium_sheets.yml"
RSI = "CMU14/Objects/CharonsCrucible/pyrotrinium.rsi"
STATES = ("pyrotrinium", "pyrotrinium_2", "pyrotrinium_3", "pyrotrinium_4")
PROTO = "CMUSheetPyrotrinium"
MODEL = "CMU3DPlanetPyrotriniumSheet"


def sheet(image, index, dx):
    # Source rectangles for the stamped face, two rails and rolled edges.
    for n, (left, top, right, bottom) in enumerate((
        (10,8,11,23), (21,8,22,23), (11,8,21,9), (11,9,12,21), (20,9,21,21),
        (12,9,20,21), (11,21,21,22), (11,22,21,23), (10,23,11,24),
        (21,23,22,24), (11,23,12,24), (20,23,21,24), (12,23,20,24), (10,24,22,25),
    )):
        colors = image.crop((left,top,right,bottom)).getcolors()
        assert len(colors) == 1 and colors[0][1][3] == 255
        low = ((left+dx)/32-.5, .5-(bottom-2*index)/32, index/16)
        # Leave a fine seam at the exposed edge, keeping the broad faces in contact.
        bevel = 1/128 if top >= 23 or left == 10 or right == 22 else 0
        high = ((right+dx)/32-.5, .5-(top-2*index)/32, (index+1)/16-bevel)
        yield dict(label=f"Sheet {index+1} section {n}", min=vec(low), max=vec(high),
                   color="#%02X%02X%02X" % colors[0][1][:3])


def generate(check):
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    original = Image.open(folder/"pyrotrinium.png").convert("RGBA")
    result = Image.new("RGBA", (32,32))
    parts, poses = [], {}
    for i, (state, x) in enumerate(zip(STATES, (0,0,-1,1))):
        result.alpha_composite(original, (x,-2*i))
        ref = Image.open(folder/(state+".png")).convert("RGBA")
        assert ref.getchannel("A").tobytes() == result.getchannel("A").tobytes()
        assert Image.alpha_composite(Image.new("RGBA", ref.size), ref).tobytes() == result.tobytes()
        parts.extend(sheet(original, i, x))
        poses[state] = dict(frames=[dict(parts=deepcopy(parts))], delays=[1.])
    model = dict(type="cmu3DModel", id=MODEL, label="Charon pyrotrinium sheets", status="draft",
                 sourcePrototypes=[PROTO], referencePrototype=PROTO, referenceRsi=RSI, referenceState=STATES[0],
                 sourceDirections=1, placement="surface", sourceSpriteRotates=True, useEntityRotation=True,
                 sourceSpriteOffset="0,0", parts=deepcopy(poses[STATES[0]]["frames"][0]["parts"]), spriteStates=poses,
                 description=f"Source palette and layer offsets from {RSI} ({meta['license']}). {meta['copyright']}")
    emit(SOURCE, yaml.safe_dump([model], sort_keys=False).encode(), check)
    checked, = bm.load_models(SOURCE)
    emit(bm.OUTPUT/(MODEL+".glb"), bm.glb_bytes(checked), check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    generate(parser.parse_args().check)
