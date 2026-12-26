"""Compare ash piles and parasite props with their source in both placed GLB modes."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from tempfile import gettempdir

import numpy as np
from PIL import Image

import author_planet_ground_remains as art
import build_models as bm
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
import scene

OUT = Path(gettempdir())/"cmu-planet-ground-remains-review"

# Connected stock replay puts each item above this lower-draw-depth host.
# Expected heights come from the highest host face under a painted bottom pixel.
SUPPORTS = {
    ("SolarisRidgeMultiZ0", 27933): (465, .554),
    ("LV624MultiZ0", 21397): (21892, .722),
    ("ShivasSnowballMultiZ0", 11): (707, .032),
    ("ShivasSnowballMultiZ0", 13): (546, .032),
}


def original(proto):
    rsi,state = art.SOURCES[proto]
    return np.asarray(Image.open(bm.resource_file(rsi)/(state+".png")).convert("RGBA"))


def viewer_case(model):
    proto = model["referencePrototype"]
    if proto=="RMCToolHatchet":
        pixels = np.asarray(Image.open(bm.resource_file(model["referenceRsi"])/"icon.png").convert("RGBA"))
        return dict(id=model["id"],oblique=True,normalDot=(1+.6)/np.sqrt(2),
                    samples=[[64+x,95-y,pixels[y,x].tolist()] for y in range(32) for x in range(32)])
    pixels = original(proto)
    front = np.zeros((32,32),bool)
    for x in range(32):
        for t,b in np.flatnonzero(np.diff(np.r_[False,pixels[:,x,3]>0,False])).reshape(-1,2):
            h,_ = art.relief(proto,x,t,b)
            front[b-h:b,x] = True
    wrapped = model["id"].endswith("MetalWallFoot")
    if wrapped:
        centers = (np.arange(32)-15.5)/32
        for part in model["parts"]:
            if part["label"] in ("South panel","Plinth top"):
                columns = (centers>=part["min"][0]) & (centers<part["max"][0])
                front[:,columns] = part["label"] == "South panel"
    # The plinth ends inside a texel. The center of each 5x5 sample area
    # lies on one face even with browser multisampling.
    return dict(id=model["id"],oblique=True,scale=2 if wrapped else .4,samples=[
        [2+5*x if wrapped else 64+x,157-5*y if wrapped else 95-y,
         pixels[y,x].tolist(),bool(front[y,x])] for y in range(32) for x in range(32)])


def compare(file,targets):
    roots,trace = placed_meshes(file)
    rows = []
    for uid,proto in targets.items():
        n = roots[uid]
        pixels = original(proto)
        y,x = np.mgrid[:32,:32]
        rays = np.column_stack(((x.ravel()-15.5)/32,(y.ravel()-15.5)/32))
        h,color = trace(n,rays,oblique=True)
        ink = pixels[:,:,3].ravel()>0
        assert np.array_equal(np.isfinite(h),ink) and np.array_equal(color[ink],pixels.reshape(-1,4)[ink]),(file,uid)
        blocked = {}
        for other,peer in roots.items():
            if other==uid:
                continue
            dx,dy,dz = np.subtract(n["translation"],peer["translation"])
            if max(abs(dx),abs(dz))>2.5:
                continue
            ph,_ = trace(peer,rays[ink]+[dx,dz-dy],oblique=True)
            covered = int((ph-dy-dz>h[ink]+.00001).sum())
            if covered:
                blocked[other] = [peer["extras"]["sourcePrototype"],covered]
        if support := SUPPORTS.get((file.stem.rsplit("-",1)[0],uid)):
            peer, height = support
            assert peer in roots and peer not in blocked and abs(n["translation"][1]-height)<.00001, (file,uid,support,blocked)
        if file.name.startswith("hybrisa0-") and uid == 61:
            assert 24876 in roots and 24876 not in blocked
        if file.name.startswith("LV624MultiZ0-") and uid == 21394:
            assert 7872 in roots and 7872 not in blocked
        rows.append(dict(file=file.name,uid=uid,proto=proto,pixels=int(ink.sum()),height=n["translation"][1],overlap=blocked))
    return rows


def lv624_viewer_case(file,models):
    roots,_ = placed_meshes(file)
    center = np.array(roots[21394]["extras"]["sourcePosition"])
    entities = []
    for uid in (7872,21394,22149):
        n = roots[uid]
        pos = np.array(n["extras"]["sourcePosition"])-center
        entities.append(dict(id=uid,modelId=n["extras"]["modelId"],position=pos.tolist(),yaw=n["extras"]["renderYaw"]))
    assert entities[-1]["modelId"]=="CMU3DPlanetHatchetOnRemains"
    tool = np.array(Image.open(bm.resource_file("_RMC14/Objects/Tools/Hydroponics/hatchet.rsi")/"icon.png").convert("RGBA"))
    dx,dy,_ = entities[-1]["position"]
    parasite = next(m for m in models if m["id"]==entities[1]["modelId"])
    samples = []
    for px,py,color,front in viewer_case(parasite)["samples"]:
        if color[3]==0:
            continue
        x,y = (px-2)//5,(157-py)//5
        u,v = int(np.floor(x+.5-dx*32)),int(np.floor(y+.5+dy*32))
        normal = .6 if front else 1.
        if 0<=u<32 and 0<=v<32 and tool[v,u,3]:
            color, normal = tool[v,u].tolist(), 1.6/np.sqrt(2)
        samples.append([px,py,color,front,normal])
    return dict(id="LV624 wall, remains and hatchet",entities=entities,oblique=True,scale=2,samples=samples)


def hatchet_support(roots,trace,ink):
    """Measure the rear of the actual solid against both hosts and the floor."""
    y,x = np.nonzero(ink)
    centers = np.column_stack(((x-15.5)/32,(y-15.5)/32))
    offsets = np.linspace(-.499,.499,9)/32
    ox,oy = np.meshgrid(offsets,offsets)
    rays = (centers[:,None,:]+np.column_stack((ox.ravel(),oy.ravel()))).reshape(-1,2)
    tool = roots[22149]
    rear,_ = trace(tool,rays,oblique=True,lowest=True)
    heights = [rays[:,1]]
    for uid in (7872,21394):
        dx,dy,dz = np.subtract(tool["translation"],roots[uid]["translation"])
        h,_ = trace(roots[uid],rays+[dx,dz-dy],oblique=True,highest=True)
        heights.append(h-dy-dz)
    support = np.max(heights,axis=0)
    host = np.argmax(heights,axis=0)
    clearance = (rear-support)/2
    valid = np.isfinite(rear)
    contacts = [name for index,name in enumerate(("floor","wall","parasite"))
                if np.any(valid & (host==index) & (np.abs(clearance)<.0001))]
    return dict(samples=len(rays),missing=int((~valid).sum()),penetrations=int((clearance<-.00002).sum()),
                minimumGap=float(clearance[valid].min()),contacts=contacts)


def lv624_order(stock, exports):
    """Compare the original painted owners and colors at all parasite texels in the two placed scenes."""
    ids = (7872,21394,22149)
    records = {r["saved"]:r for r in json.loads(stock.read_bytes()) if r["saved"] in ids}
    assert all(r["visible"] and r["entityYaw"] == 0 and r["offset"] == "<0, 0>" for r in records.values())
    def position(uid):
        return np.fromstring(records[uid]["position"].strip("<>"),sep=",")

    order = sorted(records,key=lambda uid:(records[uid]["DrawDepth"],records[uid]["RenderOrder"],-position(uid)[1],uid))
    assert order == list(ids)
    y,x = np.mgrid[:32,:32]
    rays = np.column_stack(((x.ravel()-15.5)/32,(y.ravel()-15.5)/32))
    source = original("RMCParasiteProp").reshape(-1,4)
    rays, source = rays[source[:,3]>0], source[source[:,3]>0]
    owners = np.full(len(rays),21394)
    delta = position(21394)-position(22149)
    layer, = [l for l in records[22149]["layers"] if l["Visible"]]
    assert layer["state"] == "icon" and layer["dir"] == "South" and layer["frame"] == 0
    tool = np.array(Image.open(bm.resource_file(layer["rsi"].removeprefix("/Textures/"))/"icon.png").convert("RGBA"))
    uv = np.floor((rays+[delta[0],-delta[1]]+.5)*32).astype(int)
    ix = np.flatnonzero(((uv>=0)&(uv<32)).all(axis=1))
    paint = tool[uv[ix,1],uv[ix,0]]
    opaque = paint[:,3]>0
    owners[ix[opaque]], source[ix[opaque]] = 22149, paint[opaque]
    reports = []
    for whole,file in zip((False,True),exports):
        roots,trace = placed_meshes(file)
        depths, colors = [], []
        for uid in ids:
            assert np.allclose(roots[uid]["extras"]["sourcePosition"][:2],position(uid),rtol=0,atol=.00001)
            dx,dy,dz = np.subtract(roots[21394]["translation"],roots[uid]["translation"])
            h,c = trace(roots[uid],rays+[dx,dz-dy],oblique=True,highest=True,srgb_factors=True)
            depths.append(h-dy-dz)
            colors.append(c)
        winner = np.argmax(depths,axis=0)
        actual = np.array(ids)[winner]
        tool_wanted = owners==22149
        reports.append(dict(whole=whole,texels=len(rays),wallCover=int((actual==7872).sum()),
                            expectedHatchet=int(tool_wanted.sum()),actualHatchet=int((actual==22149).sum()),
                            missingHatchet=int((tool_wanted&(actual!=22149)).sum()),
                            excessHatchet=int((~tool_wanted&(actual==22149)).sum()),
                            absentHatchetGeometry=int((tool_wanted&~np.isfinite(depths[2])).sum()),
                            wrongColors=int(np.any(np.array(colors)[winner,np.arange(len(rays))]!=source,axis=1).sum()),
                            support=hatchet_support(roots,trace,tool[:,:,3]>0)))
    (exports[0].parent/"lv624-composite.json").write_text(json.dumps(reports,indent=2))
    print(json.dumps(reports,indent=2))
    assert not any(r["wallCover"] or r["missingHatchet"] or r["excessHatchet"] or r["wrongColors"] for r in reports)
    for row in reports:
        assert row["support"]["missing"]==0 and row["support"]["penetrations"]==0
        assert row["support"]["contacts"]==["floor","parasite"]


def check_contact_bounds():
    """Separate oblique sightlines from possible solid contact along vertical columns."""
    rows = []
    for file in sorted(OUT.glob("*-False.glb")):
        roots,trace = placed_meshes(file)
        y,x = np.mgrid[:32,:32]
        rays = np.column_stack(((x.ravel()-15.5)/32,(y.ravel()-15.5)/32))
        for uid,item in roots.items():
            if item["extras"]["sourcePrototype"] not in art.SOURCES:
                continue
            bottom,_ = trace(item,rays,lowest=True)
            top,_ = trace(item,rays,highest=True)
            present = np.isfinite(bottom) & np.isfinite(top)
            bounds = {}
            for oid,peer in roots.items():
                delta = np.subtract(item["translation"],peer["translation"])
                if uid==oid or max(abs(delta[[0,2]]))>2.5:
                    continue
                projected = rays[present]+delta[[0,2]]
                high,_ = trace(peer,projected,highest=True)
                possible = high>bottom[present]+delta[1]+.00001
                if not np.any(possible):
                    continue
                low,_ = trace(peer,projected[possible],lowest=True)
                count = np.sum(low<top[present][possible]+delta[1]-.00001)
                if count:
                    bounds[oid] = [peer["extras"]["sourcePrototype"],int(count)]
            rows.append(dict(map=file.stem.removesuffix("-False"),uid=uid,possibleVerticalContacts=bounds))
    (OUT/"vertical-contacts.json").write_text(json.dumps(rows,indent=2))
    print(len(rows),"placements,",sum(bool(row["possibleVerticalContacts"]) for row in rows),
          "with overlapping vertical bounds")


def main(only_map):
    idx = json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    builder = scene.SceneBuilder(bm.ROOT,idx,bm.WORLD_SOURCE)
    OUT.mkdir(exist_ok=True)
    report = []
    for m in idx["maps"]:
        path = bm.ROOT/m["path"]
        if (only_map and path.stem!=only_map) or not set(art.SOURCES).intersection(m["prototypeCounts"]):
            continue
        saved = {}
        for g in re.finditer(rb"(?ms)^- proto: (Ash|RMCParasiteProp)\r?\n(.*?)(?=^- proto:|\Z)",path.read_bytes()):
            for instance in re.split(rb"(?m)^  - uid: ",g[2])[1:]:
                uid = int(instance.splitlines()[0])
                pos = re.search(rb"(?m)^      pos: ([^\r\n]+)",instance)
                saved[uid] = (g[1].decode(),tuple(map(float,pos[1].split(b","))))
        xy = np.array([pos for _,pos in saved.values()])
        bounds = [*(xy.min(axis=0)-3),*(xy.max(axis=0)+3)]
        region = builder.level(path,m["path"],path.stem,0,bounds,0)
        targets = {e["id"]:e for e in region["instances"] if e["id"] in saved}
        hidden = set(scene.hidden_container_entities(scene.read_map(path)[1])) if targets.keys()!=saved.keys() else set()
        assert saved.keys()-targets.keys()<=hidden,(path,saved.keys()-targets.keys()-hidden)
        for uid,e in targets.items():
            proto,pos = saved[uid]
            expected = {("hybrisa0",61):"CMU3DPlanetAshWestStoneLip",
                        ("LV624MultiZ0",21394):"CMU3DPlanetRMCParasitePropMetalWallFoot"}.get((path.stem,uid),"CMU3DPlanet"+proto)
            assert e["modelId"]==expected and e["matchKind"]=="exact" and np.allclose(e["position"][:2],pos)
            assert e["spriteState"]==art.SOURCES[proto][1] and e["spriteFrame"]==0
        region["instances"] = [e for e in region["instances"] if e.get("modelId") and
                               any(max(abs(a-b) for a,b in zip(e["position"],t["position"]))<=2.5 for t in targets.values())]
        region["tiles"] = []
        models = bm.load_models(bm.WORLD_SOURCE,scene_model_ids={e["modelId"] for e in region["instances"]},parsed_files=builder.model_files)
        for whole in (False,True):
            raw,_ = export_region(region,models,[0,0,0],10000,False,False,whole_scene=whole)
            file = OUT/f"{path.stem}-{whole}.glb"
            file.write_bytes(raw)
            report.extend(compare(file,{uid:saved[uid][0] for uid in targets}))
        print(path.stem,len(saved),"saved,",len(targets),"visible",flush=True)
        (OUT/(f"{only_map}.json" if only_map else "placements.json")).write_text(json.dumps(report,indent=2))
    counts = Counter(r["proto"] for r in report if r["file"].endswith("False.glb"))
    print(counts,sum(bool(r["overlap"]) for r in report),"views with overlapping neighbors")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map")
    parser.add_argument("--contact-bounds",action="store_true")
    parser.add_argument("--lv624-contact",type=Path,metavar="STOCK_SPRITES")
    parser.add_argument("--lv624-exports",type=Path,nargs=2,metavar=("PLACED","WHOLE"),
                        default=[OUT/f"LV624MultiZ0-{mode}.glb" for mode in (False,True)])
    args = parser.parse_args()
    if args.lv624_contact:
        lv624_order(args.lv624_contact,args.lv624_exports)
    elif args.contact_bounds:
        check_contact_bounds()
    else:
        main(args.map)
