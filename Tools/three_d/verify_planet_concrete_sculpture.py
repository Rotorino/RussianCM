"""Compare each Port Nereid monument with its RSI and the neighboring models at its saved site."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import Image

import author_planet_basalt_obelisk as obelisk
import author_planet_concrete_sculpture as sculpture
import build_models as bm
import scene
from export_scene import export_region
from planet_placed_glb_check import placed_meshes


def main(basalt):
    author,uid,px,py = (obelisk,16575,-4.5,-18.5) if basalt else (sculpture,18749,39.5,120.5)
    out = Path(gettempdir())/("cmu-port-nereid-obelisk" if basalt else "cmu-port-nereid-sculpture")
    out.mkdir(exist_ok=True)
    model, = bm.load_models(author.MODELS)
    frame = np.array(Image.open(bm.resource_file(model["referenceRsi"])/(model["referenceState"]+".png")).convert("RGBA"))
    baseline = np.where(frame[:,:,3])[0].max()+1
    mask = frame[:,:,3].ravel()!=0
    h,w = frame.shape[:2]
    yy,xx = np.mgrid[:h,:w]
    xy = np.column_stack(((xx.ravel()+.5-w/2)/32,(yy.ravel()+.5-baseline)/32))

    def check(glb, uid):
        roots,trace = placed_meshes(glb,standalone=uid is None)
        root = roots[uid]
        heights,rgba = trace(root,xy,oblique=True)
        assert np.array_equal(np.isfinite(heights),mask), (glb,int(np.sum(np.isfinite(heights)!=mask)))
        assert np.array_equal(rgba[mask],frame.reshape(-1,4)[mask]), (glb,int(np.any(rgba[mask]!=frame.reshape(-1,4)[mask],axis=1).sum()))
        return roots,trace

    from author_planet_terrain_flora import GLB_STAGE
    check(GLB_STAGE/(author.MODEL+".glb"),None)
    index = json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    cases = [row for row in index["maps"] if row["prototypeCounts"].get(author.PROTO)]
    entry, = cases
    assert entry["prototypeCounts"][author.PROTO]==1
    path = bm.ROOT/entry["path"]
    builder = scene.SceneBuilder(bm.ROOT,index,bm.WORLD_SOURCE)
    sprite = scene.art_inventory.component_map(builder.resolver.resolve(author.PROTO))["Sprite"]
    source_offset = list(map(float,sprite.get("offset","0,0").split(",")))
    assert np.allclose(source_offset,model["sourceSpriteOffset"])
    fixture = out/"catalog.json"
    fixture.write_text(json.dumps(dict(models=[model],staticModels=True,parents={},
                                       spritePoses=[dict(model,sourceNoRot=sprite.get("noRot",False))])))
    subprocess.run(["pwsh","-NoProfile","-File",str(Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"),str(fixture)],check=True)
    region = builder.level(path,entry["path"],path.stem,0,(px-3,py-4,px+3,py+3),0)
    region["tiles"] = []
    ids = {e["modelId"] for e in region["instances"] if e.get("modelId")}
    models = bm.load_models(bm.WORLD_SOURCE,scene_model_ids=ids,parsed_files=builder.model_files)
    report = []
    for whole in (False,True):
        raw,_ = export_region(region,models,[px,py,0],10000,False,False,whole_scene=whole)
        glb = out/f"port-nereid-{whole}.glb"
        glb.write_bytes(raw)
        roots,trace = check(glb,uid)
        root = roots[uid]
        assert root["extras"]["matchKind"]=="exact" and root["extras"]["modelId"]==author.MODEL
        assert np.allclose(root["translation"],[px+source_offset[0],0,-py-source_offset[1]+(baseline-h/2)/32]), root["translation"]
        top,_ = trace(root,xy,highest=True)
        low,_ = trace(root,xy,lowest=True)
        face,_ = trace(root,xy[mask],oblique=True)
        for other,node in roots.items():
            if other==uid:
                continue
            dx,dy,dz = np.array(root["translation"])-node["translation"]
            hi,_ = trace(node,xy+[dx,dz],highest=True)
            lo,_ = trace(node,xy+[dx,dz],lowest=True)
            count = int((np.isfinite(top)&np.isfinite(hi)&(top+dy>lo+.0001)&(low+dy<hi-.0001)).sum())
            assert count==0, (uid,other,"intersecting solid columns",count)
            visible,_ = trace(node,xy[mask]+[dx,dz-dy],oblique=True)
            occlusion = int(np.sum(visible>=face+dz+dy-1e-5))
            assert occlusion==0, (uid,other,"hidden source pixels",occlusion)
        report.append(dict(savedUid=uid,whole=whole,world=root["translation"],model=author.MODEL,
                           comparedPixels=int(mask.size),paintedPixels=int(mask.sum()),neighbors=len(roots)-1))
    (out/"report.json").write_text(json.dumps(report,indent=2))
    print(f"All {mask.size:,} sample points match in the private model and both placed GLBs. "
          f"{len(roots)-1} modeled neighbors, zero sampled intersections or hidden source pixels.")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obelisk",action="store_true")
    main(parser.parse_args().obelisk)
