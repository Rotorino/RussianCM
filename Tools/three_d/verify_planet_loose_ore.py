"""Compare the saved loose ore and its foreground against the connected stock sprites."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
from PIL import Image

import build_models as bm
from planet_placed_glb_check import placed_meshes


def source_sprite(record):
    image = None
    for layer in record["layers"]:
        if not layer["Visible"]:
            continue
        folder = bm.resource_file(layer["rsi"] or record["baseRsi"])
        sheet = Image.open(folder/(layer["state"]+".png")).convert("RGBA")
        meta = json.loads((folder/"meta.json").read_bytes())
        w,h = meta["size"]["x"],meta["size"]["y"]
        state = next(s for s in meta["states"] if s["name"]==layer["state"])
        directions = state.get("directions",1)
        direction = ["South","North","East","West","SouthEast","SouthWest","NorthEast","NorthWest"].index(layer["dir"]) if directions>1 else 0
        cell = sum(map(len,state.get("delays",[[1]]*directions)[:direction]))
        row,col = divmod(cell,sheet.width//w)
        frame = sheet.crop((w*col,h*row,w*(col+1),h*(row+1)))
        assert layer["offset"] == "<0, 0>" and layer["tint"] == "#FFFFFFFF" and record["spriteColor"]=="#FFFFFFFF"
        if image is None:
            image = frame
        else:
            image.alpha_composite(frame)
    return np.asarray(image) if image is not None else None


def position(field):
    return np.fromstring(field[1:-1],sep=",")


def viewer_cases(directory, models):
    cases = []
    library = {m["id"]:m for m in models}
    for name in ("VaraderoMultiZ0","hybrisa0","hybrisametro"):
        roots,_ = placed_meshes(directory/(name+"-False.glb"))
        uid,x,y,_,_,colors = next(stock_samples(directory/"stock"/(name+".json")))
        ore = roots[uid]
        origin = np.array(ore["translation"])
        entities = []
        variants = {}
        for saved,node in roots.items():
            extras = node["extras"]
            model = library.get(extras["modelId"])
            delta = np.subtract(node["translation"],origin)
            if model is None or np.abs(delta[[0,2]]).max()>1:
                continue
            item = dict(id=saved,modelId=model["id"],position=[delta[0],-delta[2],delta[1]],yaw=extras["renderYaw"])
            preview = extras.get("spriteStatePreview")
            if preview and preview["state"] != model["referenceState"]:
                key = str(saved)
                variants[key] = model["spriteStates"][preview["state"]]["frames"][preview["frame"]]["parts"]
                item["geometryKey"] = key
            entities.append(item)
        # Magnify four source texels at a time to sample the same points in
        # the fractional coin placements with browser multisampling enabled.
        for bx,by in sorted(set(zip(x//4*4,y//4*4))):
            center = np.array([(bx+2-16)/32,(16-by-2)/32,0])-[.5/1024,.5/1024,0]
            shifted = [{**e,"position":(np.array(e["position"])-center).tolist()} for e in entities]
            patch = [[int(80+(cx-bx-1.5)*32),int(80+(by+1.5-cy)*32),pixel.tolist()]
                     for cx,cy,pixel in zip(x,y,colors) if cx//4==bx//4 and cy//4==by//4]
            cases.append(dict(id=f"{name} ore {bx},{by}",scale=12.8,entities=shifted,variants=variants,samples=patch))
    return cases


def stock_samples(stock, *, include_display=False):
    rows = [r for r in json.loads(stock.read_bytes()) if r["visible"]]
    def order(r):
        bottom = position(r["bounds"])[1]
        return r["DrawDepth"],r["RenderOrder"],-position(r["position"])[1]-bottom,r["clientUid"]
    rows.sort(key=order)
    images = {r["saved"]:source_sprite(r) for r in rows}
    sources = {"/Textures/Objects/Materials/ore.rsi"}
    if include_display:
        sources.update(("/Textures/Objects/Materials/ingots.rsi","/Textures/Objects/Misc/coins.rsi"))
    for ore in (r for r in rows if r["baseRsi"] in sources):
        uid = ore["saved"]
        src = images[uid]
        y,x = np.where(src[:,:,3])
        assert ore["entityYaw"]==0 and ore["offset"]=="<0, 0>"
        world = np.column_stack(((x-15.5)/32,(15.5-y)/32))+position(ore["position"])
        expected = src[y,x].copy()
        owners = np.full(len(y),uid)
        for peer in rows:
            if order(peer)<=order(ore):
                continue
            art = images[peer["saved"]]
            if art is None:
                continue
            assert peer["entityYaw"]==0
            local = world-position(peer["position"])-position(peer["offset"])
            h,w = art.shape[:2]
            cx = np.floor(w/2+local[:,0]*32).astype(int)
            cy = np.floor(h/2-local[:,1]*32).astype(int)
            sampled = art[cy.clip(0,h-1),cx.clip(0,w-1)]
            mask = (cx>=0)&(cx<w)&(cy>=0)&(cy<h)&(sampled[:,3]>0)
            assert np.all(sampled[mask,3]==255)
            expected[mask],owners[mask] = sampled[mask],peer["saved"]
        yield uid,x,y,world,owners,expected


def verify(stock, export, *, include_display=False):
    roots,trace = placed_meshes(export)
    report = []
    for uid,_,y,world,owners,expected in stock_samples(stock,include_display=include_display):
        depth = np.full(len(y),-np.inf)
        actual = np.zeros(len(y),int)
        rgba = np.zeros_like(expected)
        for other,node in roots.items():
            px,height,pz = node["translation"]
            delta = world*[1,-1]-[px,pz]
            if np.abs(delta).min(axis=0).max()>1.5:
                continue
            z,c = trace(node,delta,highest=True,srgb_factors=True)
            wins = z+height>depth
            actual[wins],rgba[wins],depth[wins] = other,c[wins],z[wins]+height
        report.append(dict(uid=uid,sourcePixels=len(y),owners=dict(Counter(map(int,owners))),
                           wrongOwner=int(np.sum(actual!=owners)),wrongPaint=int(np.any(expected!=rgba,axis=1).sum())))
    assert report
    return report


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock",type=Path,help="Connected stock sprite snapshot for this deck")
    parser.add_argument("exports",type=Path,nargs="+",help="Placed GLBs of the same neighborhood")
    parser.add_argument("--include-display",action="store_true",help="Also compare each ingot and coin footprint")
    args = parser.parse_args()
    result = {p.name:verify(args.stock,p,include_display=args.include_display) for p in args.exports}
    print(json.dumps(result,indent=2))
    assert not any(row["wrongOwner"] or row["wrongPaint"] for rows in result.values() for row in rows)
