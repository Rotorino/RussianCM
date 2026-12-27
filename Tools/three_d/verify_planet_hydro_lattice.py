"""Sample the exported lattice animation, native frame selector and all saved map placements."""
from copy import deepcopy
import json
from pathlib import Path
import struct
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import Image

import author_planet_hydro_lattice as lattice
from author_planet_terrain_flora import GLB_STAGE, RESOURCES
import build_models as bm
from export_scene import export_region
import inventory
from planet_placed_glb_check import placed_meshes
import scene


def check_pixels(root,trace,source):
    yy,xx=np.mgrid[:32,:32]
    xy=np.stack(((xx.ravel()-15.5)/32,(yy.ravel()-15.5)/32),axis=1)
    height,paint=trace(root,xy)
    mask=source[:,:,3].ravel()>0
    assert np.array_equal(np.isfinite(height),mask)
    assert np.array_equal(paint[mask],source.reshape(-1,4)[mask])
    shadow=source[:,:,3].ravel()==120
    assert shadow.any() and np.allclose(height[shadow],.006)
    assert np.isclose(height[mask].max(),.142)


def main():
    out=Path(gettempdir())/"cmu-root-lattice-review"
    out.mkdir(exist_ok=True)
    model,=bm.load_models(lattice.MODELS)
    original=np.array(Image.open(bm.resource_file(lattice.RSI)/(lattice.STATE+".png")).convert("RGBA"))
    sources=np.split(original,2)
    raw=(GLB_STAGE/(model["id"]+".glb")).read_bytes()
    assert raw==bm.glb_bytes(model)
    size,=struct.unpack_from("<I",raw,12)
    doc=json.loads(raw[20:20+size])
    binary=raw[28+size:]
    clip,=doc["animations"]
    assert clip["name"]==lattice.STATE and clip["extras"]["loop"]
    def floats(index):
        accessor=doc["accessors"][index]
        view=doc["bufferViews"][accessor["bufferView"]]
        count=accessor["count"]
        width=1 if accessor["type"]=="SCALAR" else 3
        return np.frombuffer(binary,"<f4",count*width,view.get("byteOffset",0)+accessor.get("byteOffset",0)).reshape(count,width)
    for key,expected in enumerate((0,1,0)):
        at=deepcopy(doc)
        for ch in clip["channels"]:
            sampler=clip["samplers"][ch["sampler"]]
            assert sampler["interpolation"]=="STEP" and np.allclose(floats(sampler["input"]).ravel(),[0,.9,2.2])
            assert ch["target"]["path"]=="scale"
            at["nodes"][ch["target"]["node"]]["scale"]=floats(sampler["output"])[key].tolist()
        at["scenes"][0]["nodes"]=[i for i in at["scenes"][0]["nodes"] if all(at["nodes"][i]["scale"])]
        file=out/f"clip-key-{key}.glb"
        file.write_bytes(bm.encode_glb(at,binary))
        roots,trace=placed_meshes(file,standalone=True)
        check_pixels(roots[None],trace,sources[expected])
    fixture=out/"catalog.json"
    fixture.write_text(json.dumps(dict(models=[model],parents={},staticModels=True,animatedLattice=model)),encoding="utf8")
    subprocess.run(["pwsh","-NoProfile","-File",str(Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"),str(fixture)],check=True)
    inv=json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]["entity"])
    defaults={lattice.PROTO:inventory.component_map(resolver.resolve(lattice.PROTO))}
    counts={}
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        if b"- proto: RMCHydroponicsLattice" not in path.read_bytes():
            continue
        header,records=scene.read_map(path,inv.get("mapPrototypeMigrations"))
        targets={uid for uid,r in records.items() if r["prototype"]==lattice.PROTO}
        selected={uid:r for uid,r in records.items() if uid in targets or {"Map","MapGrid"}.intersection(r["components"])}
        region=scene.build_scene(header,selected,inv,[model],defaults)
        region["map"]["path"]=str(path)
        region["tiles"]=[]
        region["instances"]=[e for e in region["instances"] if e["id"] in targets]
        world=scene.WorldTransforms(records,defaults)
        for e in region["instances"]:
            assert e["matchKind"]=="exact" and e["modelId"]==model["id"] and e["spriteFrame"]==0
            assert e["outdoorPresentation"]=="floating root lattice"
        for whole in (False,True):
            raw,_=export_region(region,[model],[0,0,0],10000,False,False,whole_scene=whole)
            file=out/f"{path.stem}-{whole}.glb"
            file.write_bytes(raw)
            roots,trace=placed_meshes(file)
            assert roots.keys()==targets
            for uid,root in roots.items():
                x,y,yaw,_=world.resolve(uid)
                assert yaw==0 and np.allclose(root["translation"],[x,0,-y])
                check_pixels(root,trace,sources[0])
        (out/"viewer-entity.json").write_text(json.dumps(region["instances"][0]),encoding="utf8")
        counts[path.stem]=len(targets)
    assert counts=={"ShivasSnowballMultiZ0":8,"VaraderoMultiZ0":11},counts
    print(counts,"saved first-frame exports; source animation keys passed at 0, 0.9 and 2.2 seconds")


if __name__=="__main__":
    main()
