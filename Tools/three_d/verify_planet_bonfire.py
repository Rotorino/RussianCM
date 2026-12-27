"""Replay the three bonfire poses and the two saved noRot placements."""
import json
from pathlib import Path
from tempfile import gettempdir

import numpy as np
from PIL import Image

import author_planet_bonfire as fire
import build_models as bm
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
import scene


def viewer_cases(model):
    folder = bm.resource_file(fire.RSI)
    base = np.asarray(Image.open(folder/"bonfire.png").convert("RGBA"))
    sheet = Image.open(folder/"burning.png").convert("RGBA")
    delays = model["spriteStates"]["burning"]["delays"]
    for key in range(len(delays)+1):
        i = key%len(delays)
        frame = np.asarray(sheet.crop((32*i,0,32*i+32,32)))
        front = np.zeros((32,32),bool)
        for x in range(32):
            seam = np.where(base[:,x,3]>0)[0].max()+1-min(6,2+min(x,31-x))
            front[seam:,x] = True
            front[:,x] |= (frame[:,x,3]>0)&np.any(frame[:,x]!=base[:,x],axis=1)&((frame[:,x,0]==255)|(base[:,x,3]==0))
        yield dict(id=model["id"],oblique=True,seconds=sum(delays[:key])+.001,
                   samples=[[64+x,95-y,frame[y,x].tolist(),bool(front[y,x])] for y in range(32) for x in range(32)])


def main():
    out = Path(gettempdir())/"cmu-planet-bonfire-review"
    out.mkdir(exist_ok=True)
    inventory = json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    builder = scene.SceneBuilder(bm.ROOT,inventory,bm.WORLD_SOURCE)
    expected = {"portneroidmultiz0":(188,127.5,37.5),"LV624":(416,-41.5,125.5)}
    paths = [m for m in inventory["maps"] if m["prototypeCounts"].get("Bonfire")]
    assert {Path(m["path"]).stem for m in paths}==expected.keys()
    frame = np.asarray(Image.open(bm.resource_file(fire.RSI)/"burning.png").convert("RGBA").crop((0,0,32,32)))
    y,x = np.mgrid[:32,:32]
    rays = np.column_stack(((x.ravel()-15.5)/32,(y.ravel()-15.5)/32))
    records = []
    for m in paths:
        path = bm.ROOT/m["path"]
        uid,x,y = expected[path.stem]
        region = builder.level(path,m["path"],path.stem,0,(x-2,y-2,x+2,y+2),0)
        region["tiles"] = []
        target, = (e for e in region["instances"] if e["id"]==uid)
        assert target["modelId"]=="CMU3DPlanetBonfire" and target["matchKind"]=="exact"
        assert target["spriteState"]=="burning" and target["spriteFrame"]==0
        assert np.isclose(target["yaw"],-np.pi/2 if uid==188 else 0)
        models = bm.load_models(bm.WORLD_SOURCE,scene_model_ids={e["modelId"] for e in region["instances"] if e.get("modelId")},
                                parsed_files=builder.model_files)
        for whole in (False,True):
            data,_ = export_region(region,models,[x,y,0],3,False,False,whole_scene=whole)
            file = out/f"{path.stem}-{whole}.glb"
            file.write_bytes(data)
            roots,trace = placed_meshes(file)
            n = roots[uid]
            assert np.allclose(n["translation"],[x,0,-y])
            height,paint = trace(n,rays,oblique=True)
            mask = frame[:,:,3].ravel()>0
            assert np.array_equal(np.isfinite(height),mask) and np.array_equal(paint[mask],frame.reshape(-1,4)[mask])
            peers = {}
            for other,peer in roots.items():
                if other==uid:
                    continue
                dx,dy,dz = np.subtract(n["translation"],peer["translation"])
                ph,_ = trace(peer,rays+[dx,dz-dy],oblique=True)
                count = int((mask&(ph-dy-dz>height+.00001)).sum())
                if count:
                    peers[other] = count
            records.append(dict(map=path.stem,whole=whole,uid=uid,sourcePixels=int(mask.sum()),peers=peers))
        (out/"placements.json").write_text(json.dumps(records,indent=2))
    assert not any(row["peers"] for row in records),records
    print(records)


if __name__=="__main__":
    main()
