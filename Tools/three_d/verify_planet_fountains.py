"""Replay the six Hunter fountain placements against their original frames and neighboring geometry."""
import json
from pathlib import Path
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import Image

import author_planet_fountains as fountain
import build_models as bm
from export_scene import export_region
from author_planet_terrain_flora import GLB_STAGE
from planet_placed_glb_check import placed_meshes
import scene


def main():
    out = Path(gettempdir())/"cmu-hunter-fountains"
    out.mkdir(exist_ok=True)
    index = json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    entry, = [r for r in index["maps"] if any(p.startswith(fountain.PREFIX) for p in r["prototypeCounts"])]
    path = bm.ROOT/entry["path"]
    builder = scene.SceneBuilder(bm.ROOT,index,bm.WORLD_SOURCE)
    region = builder.level(path,entry["path"],path.stem,0,(32,71,58,77),0)
    region["tiles"] = []
    targets = [e for e in region["instances"] if e["prototype"].startswith(fountain.PREFIX)]
    assert len(targets)==6 and all(e.get("matchKind")=="exact" for e in targets), targets
    region["instances"] = [e for e in region["instances"] if e.get("modelId") and
                           any(max(abs(a-b) for a,b in zip(e["position"][:2],f["position"][:2]))<=2 for f in targets)]
    ids = {e["modelId"] for e in region["instances"]}
    models = bm.load_models(bm.WORLD_SOURCE,scene_model_ids=ids,parsed_files=builder.model_files)
    library = {m["id"]:m for m in models}
    source_models = [m for m in models if m.get("referencePrototype","").startswith(fountain.PREFIX)]
    for model in source_models:
        check_animation(model)
    (out/"catalog.json").write_text(json.dumps(dict(models=source_models,parents={},staticModels=True,spritePoses=source_models)))
    subprocess.run(["pwsh","-NoProfile","-File",str(Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"),str(out/"catalog.json")],check=True)
    (out/"region.json").write_text(json.dumps(region))
    for whole in (False,True):
        raw,_ = export_region(region,models,[44,74,0],10000,False,False,whole_scene=whole)
        glb = out/f"hunter-fountains-{whole}.glb"
        glb.write_bytes(raw)
        replay(glb,targets,library)


def replay(glb,targets,models):
    roots,trace = placed_meshes(glb)
    yy,xx = np.mgrid[:32,:32]
    report = []
    for target in targets:
        uid = target["id"]
        root = roots[uid]
        model = models[target["modelId"]]
        flowing = model["referenceState"]=="fountain_head_flowing"
        source = np.array(Image.open(bm.resource_file(fountain.RSI)/(model["referenceState"]+".png")).convert("RGBA"))[:32,:32].reshape(-1,4)
        support = .018 if flowing else .055
        xy = np.column_stack(((xx.ravel()-15.5)/32,(yy.ravel()-31.5)/32-support))
        face,rgba = trace(root,xy,oblique=True)
        ink = source[:,3]>0
        assert np.array_equal(np.isfinite(face),ink) and np.array_equal(rgba[ink],source[ink]), (uid,np.sum(np.isfinite(face)!=ink),np.any(rgba[ink]!=source[ink],axis=1).sum())
        footprint = np.mgrid[:64,:32]
        plan = np.column_stack(((footprint[1].ravel()-15.5)/64,-(footprint[0].ravel()+.5)/64))
        bottom,_ = trace(root,plan,lowest=True)
        top,_ = trace(root,plan,highest=True)
        neighbors = 0
        for other,node in roots.items():
            dx,dy,dz = np.array(root["translation"])-node["translation"]
            if other==uid or max(abs(dx),abs(dz))>2.5:
                continue
            neighbors += 1
            other_face,_ = trace(node,xy[ink]+[dx,dz-dy],oblique=True)
            hidden = other_face>face[ink]+dz+dy+.0001
            assert not hidden.any(), (uid,other,"occluded pixels",int(hidden.sum()))
            high,_ = trace(node,plan+[dx,dz],highest=True)
            low,_ = trace(node,plan+[dx,dz],lowest=True)
            contact = np.isfinite(top)&np.isfinite(high)&(high>bottom+dy+.0001)&(low<top+dy-.0001)
            assert not contact.any(), (uid,other,"overlapping columns",int(contact.sum()))
        report.append(dict(uid=uid,painted=int(ink.sum()),neighbors=neighbors,hidden=0,intersections=0))
    glb.with_suffix(".json").write_text(json.dumps(report,indent=2))
    print(report,flush=True)


def check_animation(model):
    state = model["referenceState"]
    pose = model["spriteStates"][state]
    animated = len(pose["frames"])>1
    source = np.array(Image.open(bm.resource_file(fountain.RSI)/(state+".png")).convert("RGBA"))
    y,x = np.mgrid[:32,:32]
    xy = np.column_stack(((x.ravel()-15.5)/32,(y.ravel()-31.5)/32-(.018 if animated else .055)))
    for i in range(4 if animated else 1):
        group = i%len(pose["frames"])
        t,l = group//(source.shape[1]//32)*32,group%(source.shape[1]//32)*32
        frame = source[t:t+32,l:l+32].reshape(-1,4)
        roots,trace = placed_meshes(GLB_STAGE/(model["id"]+".glb"),standalone=True,
                                    animation=state if animated else None,seconds=i*.1+.001)
        height,rgba = trace(roots[None],xy,oblique=True)
        mask = frame[:,3]>0
        assert np.array_equal(np.isfinite(height),mask) and np.array_equal(rgba[mask],frame[mask]), (state,i)


def viewer_cases(model):
    sheet = np.array(Image.open(bm.resource_file(fountain.RSI)/(model["referenceState"]+".png")).convert("RGBA"))
    pose = model["spriteStates"][model["referenceState"]]
    support = .018 if len(pose["frames"])>1 else .055
    for i in range(len(pose["frames"])+1):
        frame = i%len(pose["frames"])
        y,x = frame//(sheet.shape[1]//32)*32,frame%(sheet.shape[1]//32)*32
        pixels = sheet[y:y+32,x:x+32]
        front = np.zeros((32,32),bool)
        for part in pose["frames"][frame]["parts"]:
            if part.get("surfaceAxis")!="XZ":
                continue
            l = round(16+part["min"][0]*32)
            t = round(32-(part["min"][1]+part["max"][2]-support)*32)
            skin = np.asarray(bm.surfaces.load_surfaces()[part["surface"]]["image"])[:,:,3]
            h,w = skin.shape
            front[t:t+h,l:l+w] |= skin>0
        yield dict(id=model["id"]+" frame "+str(i),oblique=True,seconds=i*.1+.001,entities=[
            dict(id=1,modelId=model["id"],position=[0,0,-.5-support])],
            samples=[[64+x,95-y,pixels[y,x].tolist(),bool(front[y,x])] for y in range(32) for x in range(32)])


def native_shadows(ground,render):
    result = []
    samples = [dict(name="fountain cast shadow",pixel=[x,y],cpuBoxIndex=-1,greenRange=[0,255])
               for y in range(17,48) for x in range(17,48)]
    for state,height in (("fountain_head_static",.055),("fountain_head_flowing",.018)):
        source = np.asarray(Image.open(bm.resource_file(fountain.RSI)/(state+".png")).convert("RGBA"))[:32,:32]
        plane = dict(ground["billboard"],height=1,width=1,slot=1,cutout=False,z=height,emissive=-1)
        base = dict(plane,z=.004,slot=0,rgbaPixels=bytes((0,255,0,255))*1024)
        levels = []
        for alpha in (0,46,255):
            image = np.zeros_like(source)
            image[:,:,3] = np.where(source[:,:,3]==46,alpha,0)
            check = dict(ground,spriteCell=32,billboard=base,additionalBillboards=[dict(plane,rgbaPixels=image.tobytes())],
                         samples=samples)
            levels.append(np.array([s["rgba"][1] for s in render(check)["samples"]]))
        clear,actual,solid = levels
        mask = (clear>245)&(solid<4)
        assert mask.any() and np.all(actual[~mask]==clear[~mask]) and np.all((actual[mask]>190)&(actual[mask]<245)), state
        result.append(dict(state=state,pixels=int(mask.sum()),green=np.unique(actual[mask]).tolist()))
    return result


if __name__=="__main__":
    main()
