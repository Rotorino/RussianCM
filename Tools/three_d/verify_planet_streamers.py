"""Replay every mapped Bobda streamer and compare its GLB against the corresponding RSI frame."""
import json
from pathlib import Path
from tempfile import gettempdir

import numpy as np
from PIL import Image

import author_planet_streamers as streamers
from author_planet_terrain_flora import GLB_STAGE
import build_models as bm
from export_scene import export_region
import inventory
from planet_placed_glb_check import placed_meshes
import scene


def check_shiva_composites(roots, trace, out, whole):
    from author_redux_coverage import Sources
    art = Sources()
    chairs = "_RMC14/Structures/Furniture/chairs.rsi"
    results = []
    for uid,state,neighbors in (
        (16559,"post_off1",[(898,chairs,"comfychair_orange",2,0,-.5,False),(16557,streamers.RSI,"post",0,0,-.5,True)]),
        (16560,"post_off3",[(16552,streamers.RSI,"streamer",2,0,.5,False),(16558,streamers.RSI,"post",1,0,-.5,True)])):
        # Stock sprite sorter puts the lower mast over the sleeve wherever
        # both are painted. The chair and orange span sort behind the sleeve.
        src = np.asarray(art.frame(streamers.RSI,state,0))
        y,x = np.where(src[:,:,3]>0)
        rays = np.column_stack(((x-15.5)/32,(y-15.5)/32))
        depth,actual = trace(roots[uid],rays,oblique=True)
        expected = src[y,x].copy()
        pairs = []
        for other,rsi,other_state,d,ox,oy,above in neighbors:
            frame = np.asarray(art.frame(rsi,other_state,d))
            col,row = x-int(ox*32),y+int(oy*32)
            valid = (col>=0)&(col<32)&(row>=0)&(row<32)
            col,row = col.clip(0,31),row.clip(0,31)
            overlap = valid&(frame[row,col,3]>0)
            if above:
                expected[overlap] = frame[row[overlap],col[overlap]]
            dx,dy,dz = np.array(roots[uid]["translation"])-roots[other]["translation"]
            h,color = trace(roots[other],rays+[dx,dz-dy],oblique=True)
            h -= dz+dy
            wins = h>depth+1e-5
            actual[wins],depth[wins] = color[wins],h[wins]
            pairs.append(dict(neighbor=other,sourceOverlap=int(overlap.sum()),neighborOnTop=above,
                              placedForeground=int(wins.sum())))
        for label,rgba in (("source",expected),("placed",actual)):
            image = np.zeros_like(src)
            image[y,x] = rgba
            Image.fromarray(image).save(out/f"shiva-{uid}-{whole}-{label}.png")
        wrong = int(np.any(actual!=expected,axis=1).sum())
        results.append(dict(uid=uid,pairs=pairs,wrong=wrong))
        assert wrong==0,(uid,whole,wrong)
    (out/f"shiva-composite-{whole}.json").write_text(json.dumps(results,indent=2))


def viewer_case(model):
    direction = model.get("referenceDirection",0)
    left,top = direction%2*32,direction//2*32
    sheet = Image.open(bm.resource_file(streamers.RSI)/(model["referenceState"]+".png")).convert("RGBA")
    frame = np.array(sheet.crop((left,top,left+32,top+32)))
    front = np.zeros((32,32),bool)
    surfaces = bm.surfaces.load_surfaces()
    for part in model["parts"]:
        if part.get("surfaceAxis")!="XZ":
            continue
        left = round(16+part["min"][0]*32)
        top = round(16-(part["min"][1]+part["max"][2])*32)
        alpha = np.asarray(surfaces[part["surface"]]["image"])[:,:,3]
        h,w = alpha.shape
        front[top:top+h,left:left+w] |= alpha>0
        if part["label"]=="Cord clamp":
            # The lip's upper face is visible for one row above its front.
            cap = round(16-(part["max"][1]+part["max"][2])*32)
            front[cap:top,left:left+w] = False
    return dict(id=model["id"],oblique=True,entities=[dict(id=1,modelId=model["id"],position=[0,0,0])],
                samples=[[64+x,95-y,frame[y,x].tolist(),bool(front[y,x])] for y in range(32) for x in range(32)])


def main():
    out = Path(gettempdir())/"cmu-planet-streamer-review"
    out.mkdir(exist_ok=True)
    y,x = np.mgrid[:32,:32]
    rays = np.column_stack(((x.ravel()-15.5)/32,(y.ravel()-15.5)/32))
    models = inventory.load_yaml(streamers.MODELS.read_bytes())
    for model in models:
        direction = model.get("referenceDirection",0)
        sheet = Image.open(bm.resource_file(streamers.RSI)/(model["referenceState"]+".png")).convert("RGBA")
        left,top = direction%2*32,direction//2*32
        frame = np.array(sheet.crop((left,top,left+32,top+32))).reshape(-1,4)
        mask = frame[:,3]>0
        roots,trace = placed_meshes(GLB_STAGE/(model["id"]+".glb"),standalone=True)
        depth,rgba = trace(roots[None],rays,oblique=True)
        assert np.array_equal(np.isfinite(depth),mask) and np.array_equal(rgba[mask],frame[mask]), model["id"]
    print(f"{len(models)} staged poses matched all 1024 source pixels each.",flush=True)

    index = json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    builder = scene.SceneBuilder(bm.ROOT,index,bm.WORLD_SOURCE)
    sites = {"BosenmoriBashoMultiZ0":(54,55,64,60),"ShivasSnowballMultiZ0":(102,50,109,59)}
    for row in index["maps"]:
        if not any(p.startswith("RMCStreamer") for p in row["prototypeCounts"]):
            continue
        path = bm.ROOT/row["path"]
        bounds = sites.pop(path.stem)
        region = builder.level(path,row["path"],path.stem,0,bounds,0)
        targets = [e for e in region["instances"] if e["prototype"].startswith("RMCStreamer")]
        assert len(targets)==sum(n for p,n in row["prototypeCounts"].items() if p.startswith("RMCStreamer"))
        assert all(e.get("matchKind")=="exact" for e in targets), targets
        for e in targets:
            if path.stem=="BosenmoriBashoMultiZ0":
                delta = .75 if e["id"] in (43694,43696) else -.75
                assert np.allclose(e["materialOffset"],[0,delta]), e
        region["instances"] = [e for e in region["instances"] if e.get("modelId") and
                               any(max(abs(a-b) for a,b in zip(e["position"][:2],target["position"][:2]))<=2
                                   for target in targets)]
        region["tiles"] = []
        library = bm.load_models(bm.WORLD_SOURCE,scene_model_ids={e["modelId"] for e in region["instances"]},parsed_files=builder.model_files)
        by_id = {m["id"]:m for m in library}
        for whole in (False,True):
            data,_ = export_region(region,library,list(bounds[:2])+[0],10000,False,False,whole_scene=whole)
            glb = out/f"{path.stem}-{whole}.glb"
            glb.write_bytes(data)
            roots,trace = placed_meshes(glb)
            contacts = []
            for target in targets:
                uid = target["id"]
                model = by_id[target["modelId"]]
                direction = model.get("referenceDirection",0)
                sheet = Image.open(bm.resource_file(streamers.RSI)/(model["referenceState"]+".png")).convert("RGBA")
                left,top = direction%2*32,direction//2*32
                frame = np.array(sheet.crop((left,top,left+32,top+32))).reshape(-1,4)
                root = roots[uid]
                depth,rgba = trace(root,rays,oblique=True)
                ink = frame[:,3]>0
                assert np.array_equal(np.isfinite(depth),ink) and np.array_equal(rgba[ink],frame[ink]),uid
                x,y = target["position"][:2]
                dx,dy = target.get("materialOffset",(0,0))
                if uid in (16556,16559,16560):
                    dy += .5
                assert np.allclose(root["translation"],[x+dx,0,-y-dy]),uid
                gy,gx = np.mgrid[:128,:64]
                plan = np.column_stack(((gx.ravel()-31.5)/64,(gy.ravel()-.5)/64-.5))
                high,_ = trace(root,plan,highest=True)
                low,_ = trace(root,plan,lowest=True)
                painted = np.isfinite(high)
                plan,high,low = plan[painted],high[painted],low[painted]
                for other,node in roots.items():
                    dx,dy,dz = np.array(root["translation"])-node["translation"]
                    if uid==other or max(abs(dx),abs(dz))>2.5:
                        continue
                    oh,_ = trace(node,plan+[dx,dz],highest=True)
                    ol,_ = trace(node,plan+[dx,dz],lowest=True)
                    overlap = np.isfinite(high)&np.isfinite(oh)&(oh>low+dy+.0001)&(ol<high+dy-.0001)
                    if overlap.any():
                        if {uid,other}=={16552,16560}:
                            # The end of the orange tie passes through the east
                            # post. Only its single painted column meets the
                            # shaft, within two source pixels of the line end.
                            world = plan[overlap] + np.array(root["translation"])[[0,2]]
                            assert np.all((world[:,0]>106.9375)&(world[:,0]<106.96875))
                            assert np.all((world[:,1]>-52.0625)&(world[:,1]<-52))
                            assert overlap.sum()==4
                        else:
                            contacts.append((uid,other,int(overlap.sum())))
            assert not contacts, (path.stem,whole,contacts)
            if 16559 in roots:
                check_shiva_composites(roots,trace,out,whole)
                # Both upper poles lap the north face of the corresponding
                # lower shaft. Inspect the interior of both at the same height.
                for lower,upper,x in ((16557,16559,-.45),(16558,16560,.45)):
                    base = roots[lower]
                    sleeve = roots[upper]
                    boundary = base["translation"][2]+.5-1/32
                    for node,delta in ((base,.001),(sleeve,-.001)):
                        plan = np.array([[x,boundary+delta-node["translation"][2]]])
                        bottom,_ = trace(node,plan,lowest=True)
                        top,_ = trace(node,plan,highest=True)
                        assert bottom[0]<.75<top[0], (lower,upper,bottom,top)
        print(f"{path.stem}: {len(targets)} exact saved placements in both exports.",flush=True)
    assert not sites


if __name__=="__main__":
    main()
