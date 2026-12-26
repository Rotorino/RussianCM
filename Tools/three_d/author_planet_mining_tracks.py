"""Build eight directional track frames for the saved Bosenmori catwalk appearance."""
import argparse
import json
import re
import yaml
from PIL import Image

import build_models as bm
from author_planet_canal_grates import strips
from author_planet_terrain_flora import RESOURCES, emit, patch
from planet_mining_tracks import PREFIX, RSI

MODELS = bm.WORLD_SOURCE / "planet_mining_tracks.yml"
ART = bm.WORLD_SOURCE / "planet_mining_tracks_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetMiningTracks"


def generate(check):
    taken = {int(n) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
             for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}
    folder = bm.resource_file(RSI)
    meta = json.loads((folder / "meta.json").read_bytes())
    assert {"name":"source", "directions":8} in meta["states"]
    sheet = Image.open(folder / "source.png").convert("RGBA")
    assert sheet.size == (256, 32)
    art, models, lookup = [], [], {}
    names = [PREFIX + name for name in ("South","North","East","West","SouthEast","SouthWest","NorthEast","NorthWest")]
    for i,name in enumerate(names):
        im = sheet.crop((i*32, 0, i*32+32, 32))
        mask = Image.new("RGBA", im.size, "white")
        mask.putalpha(im.getchannel("A"))
        parts = []
        for rect, _ in strips(mask):
            l,t,r,b = rect
            crop = im.crop(rect)
            key = crop.size, crop.tobytes()
            if key not in lookup:
                index = 27277 + len(art)
                if index >= 27500 or index in taken:
                    raise ValueError(f"Unavailable track surface {index}")
                sid = f"CMU3DPlanetMiningTrackArt{index}"
                path = FOLDER / (sid+".png")
                lookup[key] = sid
                emit(path, bm.surfaces.png_bytes(crop), check)
                art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=index,
                                texture="/"+path.relative_to(RESOURCES).as_posix()))
            parts.append(patch(f"Track {len(parts)+1}",(l/32-.5,.5-b/32,.007),
                               (r/32-.5,.5-t/32,.017),lookup[key],"XY","#FFFFFF"))
        models.append(dict(type="cmu3DModel",id=name,label="Mine track "+name[len(PREFIX):],
                           status="draft",sourcePrototypes=[],referencePrototype="CMCatwalk",
                           referenceRsi=RSI,referenceState="source",referenceDirection=i,
                           sourceDirections=8,directionalModels=names.copy(),useEntityRotation=True,
                           yawOffset=(0,-180,-90,90,-45,45,-135,135)[i],parts=parts))
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(FOLDER/"LICENSE.txt",f"{RSI} / source ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for m in bm.load_models(MODELS):
        emit(bm.OUTPUT/(m["id"]+".glb"),bm.glb_bytes(m),check)
    print(len(models),"directions",len(art),"surfaces")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    generate(parser.parse_args().check)
