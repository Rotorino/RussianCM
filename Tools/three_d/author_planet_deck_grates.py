"""Frame and crossed slats from the original deck and elevator grate artwork."""
import argparse
import json
import re
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

SOURCE = bm.WORLD_SOURCE / "garrison_environment.yml"
ART = bm.WORLD_SOURCE / "planet_deck_grates_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetDeckGrates"
RSI = "_RMC14/Structures/catwalk.rsi"
STATES = (("CMU3DMetalCatwalk","CMCatwalk","catwalk","Metal catwalk"),
          ("CMU3DHybrisaElevatorGrate","RMCCatwalkHybrisaElevator","solidgrate5","Hybrisa elevator grate"),
          ("CMU3DPrisonCatwalk","CMCatwalkPrison","prison_catwalk","Prison grate"))


def pieces():
    # Preserve the asymmetric four and five pixel margins and the 0.035 support plane.
    yield "North rim", (0,0,32,4), .007, .035
    yield "South rim", (0,27,32,32), .007, .035
    yield "West rim", (0,4,4,27), .007, .035
    yield "East rim", (27,4,32,27), .007, .035
    for i in range(6,27,3):
        yield f"Beam {i}", (i,4,i+1,27), .007, .021
        yield f"Crossbar {i}", (4,i,27,i+1), .021, .035


def generate(check):
    folder = bm.resource_file(RSI)
    meta = json.loads((folder / "meta.json").read_bytes())
    taken = {int(n) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
             for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)",f.read_bytes())}
    text = SOURCE.read_text(encoding="utf8")
    art, models, lookup = [], [], {}
    for name, prototype, state, label in STATES:
        assert {"name":state} in meta["states"]
        image = Image.open(folder/(state+".png")).convert("RGBA")
        assert image.size == (32,32)
        parts = []
        rebuilt = Image.new("RGBA", (32,32))
        for part, rect, low, high in pieces():
            l,t,r,b = rect
            crop = image.crop(rect)
            assert crop.getchannel("A").getextrema() == (255,255)
            rebuilt.paste(crop,(l,t))
            key = crop.size,crop.tobytes()
            if key not in lookup:
                slot = 27388 + len(art)
                if slot in taken or slot >= 27424:
                    raise ValueError(f"Unavailable deck surface {slot}")
                sid = f"CMU3DPlanetDeckGrateArt{slot}"
                path = FOLDER/(sid+".png")
                lookup[key] = sid
                emit(path,bm.surfaces.png_bytes(crop),check)
                art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=slot,
                                texture="/"+path.relative_to(RESOURCES).as_posix()))
            parts.append(patch(part,(l/32-.5,.5-b/32,low),(r/32-.5,.5-t/32,high),lookup[key],"XY","#FFFFFF"))
        assert rebuilt.getchannel("A").tobytes() == image.getchannel("A").tobytes()
        model = dict(type="cmu3DModel",id=name,label=label,status="draft",sourcePrototypes=[prototype],
                     referencePrototype=prototype,referenceRsi=RSI,referenceState=state,sourceDirections=1,
                     useEntityRotation=True,parts=parts,
                     description="Original four-sided rim with crossed steel bars and 256 open pixels.")
        text,n = re.subn(r"(?m)^- type: cmu3DModel\n  id: "+name+r"\n(?:  [^\n]*\n)*",
                         yaml.safe_dump([model],sort_keys=False),text)
        if n != 1:
            raise ValueError(f"Expected one existing model for {prototype}")
        models.append(model)
    emit(SOURCE,text.encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(FOLDER/"LICENSE.txt",f"{RSI} / catwalk, solidgrate5, prison_catwalk ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in models:
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(bm.validate_model(model)),check)
    print(len(models),"models",len(art),"surfaces")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    generate(parser.parse_args().check)
