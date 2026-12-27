"""Check the landing signs at their original map locations and with the source animation clock."""
import argparse
import json
from pathlib import Path
from tempfile import gettempdir

import numpy as np
from PIL import Image, ImageDraw
import yaml

import author_planet_landing_signs as signs
import build_models as bm
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
import scene
from terrain_cutouts import part_bounds
from placement import vector


# All listed peers draw before the OverMobs sign in the stock map. Sample
# their nearest visible face in the same oblique view as the sign's source.
ORDER_PEERS = {
    ("BosenmoriBashoMultiZ0",40243): (37301,37303),
    ("BosenmoriBashoMultiZ0",43297): (46015,46017,46019,36786),
    ("hybrisa0",20000): (14310,),
    ("hybrisa0",20002): (13618,13619),
    ("hybrisa0",20003): (13616,13617),
    ("hybrisametro",12172): (9841,),
    ("hybrisametro",12173): (8527,8583,9665),
    ("hybrisametro",12174): (9143,9144),
    ("portneroidmultiz0",24260): (17896,),
    ("portneroidmultiz0",24261): (21395,21634,22718),
}


def compare_order(root, model, roots, trace, peers, frame_index=0, sign_trace=None):
    baseline = 32-round(vector(model["groundOffset"])[1]*32)
    sheet = Image.open(bm.resource_file(signs.RSI)/(model["referenceState"]+".png")).convert("RGBA")
    l,t = frame_index%(sheet.width//64)*64, frame_index//(sheet.width//64)*64
    frame = np.array(sheet.crop((l,t,l+64,t+64)))
    y,x = np.where(frame[:,:,3]>0)
    rays = np.column_stack(((x-31.5)/32,(y+.5-baseline)/32))
    z,color = (sign_trace or trace)(root,rays,oblique=True)
    assert np.array_equal(color,frame[y,x]),model["id"]
    obscured = {}
    for uid in peers:
        peer = roots[uid]
        dx,dy,dz = np.subtract(root["translation"],peer["translation"])
        ph,pc = trace(peer,rays+[dx,dz-dy],oblique=True)
        covered = (ph-dz-dy>z+.00001)&(pc[:,3]>0)
        obscured[uid] = int(covered.sum())
    return dict(sourcePixels=len(x),obscured=obscured)


def compare_animation(root,model,roots,trace,peers):
    state = model["referenceState"]
    delays = model["spriteStates"][state]["delays"]
    results = []
    for i in range(1,len(delays)):
        animated,pose_trace = placed_meshes(signs.GLB_STAGE/(model["id"]+".glb"),standalone=True,
                                            animation=state,seconds=sum(delays[:i])+.001)
        pose = {**root,**animated[None]}
        pose.pop("mesh",None)
        results.append(compare_order(pose,model,roots,trace,peers,i,pose_trace))
    return results


def viewer_cases(model):
    state = model["referenceState"]
    delays = model["spriteStates"][state]["delays"]
    sheet = Image.open(bm.resource_file(signs.RSI)/(state+".png")).convert("RGBA")
    columns = sheet.width//64
    for i in range(len(delays)+(len(delays)>1)):
        j = i%len(delays)
        x,y = j%columns*64,j//columns*64
        frame = np.asarray(sheet.crop((x,y,x+64,y+64)))
        yield dict(id=model["id"],oblique=True,seconds=sum(delays[:i])+.001,
                   entities=[dict(id=1,modelId=model["id"],position=[0,0,model["groundOffset"][1]])],
                   samples=[[48+x,111-y,frame[y,x].tolist(),True] for y in range(64) for x in range(64)])


def comparison(previous):
    """Compare both placed files against stock sign-over-neighbors ordering."""
    models = {m["id"]:m for m in yaml.safe_load(signs.MODELS.read_bytes())}
    current = Path(gettempdir())/"cmu-planet-landing-sign-review"
    report = []
    sheet = Image.new("RGB",(620,len(ORDER_PEERS)*163+23),(32,36,42))
    draw = ImageDraw.Draw(sheet)
    for i,label in enumerate(("Source order","Stage 46","Current region","Current whole")):
        draw.text((8+155*i,5),label,fill="white")
    for row,((name,uid),peers) in enumerate(ORDER_PEERS.items()):
        modes = ((previous,False),(previous,True),(current,False),(current,True))
        for index,(directory,whole) in enumerate(modes):
            roots,trace = placed_meshes(directory/(name+f"-{whole}.glb"))
            root = roots[uid]
            model = models[root["extras"]["modelId"]]
            baseline = 32-round(vector(model["groundOffset"])[1]*32)
            source = Image.open(bm.resource_file(signs.RSI)/(model["referenceState"]+".png")).convert("RGBA").crop((0,0,64,64))
            y,x = np.mgrid[:64,:64]
            rays = np.column_stack(((x.ravel()-31.5)/32,(y.ravel()+.5-baseline)/32))
            z,sign = trace(root,rays,oblique=True)
            depth = np.full(len(z),-np.inf)
            behind = np.zeros((len(z),4),dtype=np.uint8)
            for other in peers:
                peer = roots[other]
                dx,dy,dz = np.subtract(root["translation"],peer["translation"])
                ph,paint = trace(peer,rays+[dx,dz-dy],oblique=True)
                nearer = ph-dy-dz>depth+.00001
                behind[nearer],depth[nearer] = paint[nearer],ph[nearer]-dy-dz
            background = Image.new("RGBA",(64,64),(48,56,62,255))
            background.alpha_composite(Image.fromarray(behind.reshape(64,64,4)))
            expected = Image.alpha_composite(background,source)
            sign[z<depth-.00001] = 0
            actual = Image.alpha_composite(background,Image.fromarray(sign.reshape(64,64,4)))
            changed = int(np.any(np.asarray(expected)!=np.asarray(actual),axis=2).sum())
            report.append(dict(map=name,uid=uid,previous=index<2,whole=whole,changed=changed))
            if index>=2 and (frames:=compare_animation(root,model,roots,trace,peers)):
                report[-1]["animatedFrames"] = frames
            column = [1,None,2,3][index]
            y0 = 22+row*163
            if column is not None:
                sheet.paste(actual.resize((128,128),Image.Resampling.NEAREST),(8+155*column,y0))
                draw.text((8+155*column,y0+130),f"{changed} changed",fill="white")
            if index==2:
                sheet.paste(expected.resize((128,128),Image.Resampling.NEAREST),(8,y0))
                draw.text((8,y0+130),f"{name[:14]} {uid}",fill="white")
    (current/"mounted-sign-comparison.json").write_text(json.dumps(report,indent=2))
    sheet.save(current/"mounted-sign-comparison.png")
    assert all(r["changed"]==0 for r in report if not r["previous"])
    assert all(not any(f["obscured"].values()) for r in report for f in r.get("animatedFrames",[]))
    print(report)


def sign_inventory():
    index = json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    protos = {p["id"] for p in index["prototypes"] if (p.get("sprite") or {}).get("sprite")==signs.RSI}
    counts = {}
    for row in index["maps"]:
        count = sum(row["prototypeCounts"].get(proto, 0) for proto in protos)
        if count:
            assert counts.setdefault(row["path"], count) == count, row["path"]
    assert counts and len({Path(path).stem for path in counts}) == len(counts)
    return index, protos, counts


def source_gap(sign, other, sprites):
    """Return a conservative separation in source pixels for unscaled cardinal sprites."""
    ranges = []
    for node in (sign, other):
        info = node["extras"]
        sprite = sprites[info["sourcePrototype"]]
        if ("Sprite" in info.get("stateOverrideComponents", []) or not sprite.get("sprite")
                or any(key in sprite for key in ("scale", "offset"))
                or any(any(key in layer for key in ("sprite", "scale", "offset", "rotation"))
                       for layer in sprite.get("layers", []))
                or abs(np.sin(2*info["sourceYaw"])) > .00001):
            return None
        size = json.loads((bm.resource_file(sprite["sprite"])/"meta.json").read_bytes())["size"]
        if size["x"] != size["y"]:
            return None
        ranges.append((np.array(info["sourcePosition"][:2])*32, size["x"]/2))
    # Allow a pixel of rounding at each end of the projected axis.
    return float(max(abs(ranges[0][0]-ranges[1][0]))-sum(side for _,side in ranges)-2)


def all_neighbors():
    """Compare the original two-tile source neighborhood and report farther occluders separately."""
    out = Path(gettempdir())/"cmu-planet-landing-sign-review"
    models = {m["id"]:m for m in yaml.safe_load(signs.MODELS.read_bytes())}
    rows = []
    index, _, counts = sign_inventory()
    sprites = {p["id"]:p.get("sprite") or {} for p in index["prototypes"]}
    expected = {Path(path).stem+f"-{whole}.glb": count
                for path, count in counts.items() for whole in (False, True)}
    for filename, count in sorted(expected.items()):
        glb = out/filename
        start = len(rows)
        roots,trace = placed_meshes(glb)
        for uid,root in roots.items():
            model = models.get(root["extras"]["modelId"])
            if model is None:
                continue
            peers = [other for other,node in roots.items() if other!=uid and
                     max(abs(a-b) for a,b in zip(root["translation"],node["translation"]))<=3]
            # A tall foreground wall can hide the sign in an oblique 3D camera
            # even when its original sprite never overlaps the sign. Record that
            # separately only when the two source frame bounds prove separation.
            xy = root["extras"]["sourcePosition"][:2]
            far = {p for p in peers if max(abs(a-b) for a,b in
                   zip(xy,roots[p]["extras"]["sourcePosition"][:2])) > 2}
            state = model["referenceState"]
            delays = model["spriteStates"][state]["delays"]
            frames = []
            for i in range(len(delays) + (len(delays)>1)):
                frame = i % len(delays)
                pose, sample = (placed_meshes(glb, animation=state, seconds=sum(delays[:i])+.001)
                                if len(delays)>1 else (roots, trace))
                result = compare_order(pose[uid],model,pose,sample,peers,frame)
                covered = {p:n for p,n in result["obscured"].items() if n}
                gap = {p:source_gap(root,roots[p],sprites) for p in far if p in covered}
                distant = {p:covered[p] for p,g in gap.items() if g is not None and g>0}
                frames.append(dict(frame=frame, sourcePixels=result["sourcePixels"],
                                   distant=distant, clearancePixels=gap,
                                   obscured={p:n for p,n in covered.items() if p not in distant}))
            rows.append(dict(file=glb.name,uid=uid,peers=len(peers),frames=frames,
                             sourcePixels=sum(row["sourcePixels"] for row in frames),
                             obscured={p:n for row in frames for p,n in row["obscured"].items()}))
        assert len(rows)-start == count, (filename, len(rows)-start, count)
    (out/"all-sign-neighbors.json").write_text(json.dumps(rows,indent=2))
    assert len(rows)==sum(expected.values()) and sum(len(r["obscured"]) for r in rows)==0, [r for r in rows if r["obscured"]]
    print(len(rows),"placed sign views;",sum(r["peers"] for r in rows),"neighbors;",
          sum(r["sourcePixels"] for r in rows),"painted source samples")


def main(only_maps=None):
    index, protos, counts = sign_inventory()
    builder = scene.SceneBuilder(bm.ROOT,index,bm.WORLD_SOURCE)
    out = Path(gettempdir())/"cmu-planet-landing-sign-review"
    out.mkdir(exist_ok=True)
    reports = []
    paths = set(counts)
    if only_maps:
        paths = {p for p in paths if Path(p).stem in only_maps}
        assert len(paths)==len(set(only_maps)), only_maps
    for relative in sorted(paths):
        path = bm.ROOT/relative
        region = builder.level(path,relative,path.stem,0,None,0)
        targets = [e for e in region["instances"] if e["prototype"] in protos]
        assert len(targets)==counts[relative], (relative,len(targets),counts[relative])
        assert targets and all(e.get("matchKind")=="exact" and e.get("spriteState") for e in targets),targets
        region["instances"] = [e for e in region["instances"] if e.get("modelId") and
                               any(max(abs(a-b) for a,b in zip(e["position"][:2],target["position"][:2]))<=3
                                   for target in targets)]
        region["tiles"] = []
        models = bm.load_models(bm.WORLD_SOURCE,scene_model_ids={e["modelId"] for e in region["instances"]},
                                parsed_files=builder.model_files)
        library = {m["id"]:m for m in models}
        for whole in (False,True):
            raw,_ = export_region(region,models,targets[0]["position"],10000,False,False,whole_scene=whole)
            glb = out/(path.stem+f"-{whole}.glb")
            glb.write_bytes(raw)
            roots,trace = placed_meshes(glb)
            for target in targets:
                uid = target["id"]
                root = roots[uid]
                bounds = [part_bounds(p) for p in library[target["modelId"]]["parts"]]
                x0,y0 = np.floor(np.min([low[:2] for low,_ in bounds],axis=0)*64).astype(int)
                x1,y1 = np.ceil(np.max([high[:2] for _,high in bounds],axis=0)*64).astype(int)
                gy,gx = np.mgrid[y0:y1,x0:x1]
                plan = np.column_stack(((gx.ravel()+.5)/64,-(gy.ravel()+.5)/64))
                for part in library[target["modelId"]]["parts"]:
                    if part["label"] not in ("Ground shoe","Counter shoe","Platform shoe"):
                        continue
                    a,b = vector(part["min"]),vector(part["max"])
                    foot = np.array([[(a[0]+b[0])/2,-(a[1]+b[1])/2]])
                    bottom,_ = trace(root,foot,lowest=True)
                    support = 0
                    if part["label"]!="Ground shoe":
                        support = -np.inf
                        for other in ((46017,) if part["label"]=="Counter shoe" else (37301,37303)):
                            host = roots[other]
                            dx,dy,dz = np.subtract(root["translation"],host["translation"])
                            top,_ = trace(host,foot+[dx,dz],highest=True)
                            support = max(support,top[0]-dy)
                    assert abs(bottom[0]-support)<.0001,(uid,"unsupported shoe",foot,bottom[0],support)
                high,_ = trace(root,plan,highest=True)
                low,_ = trace(root,plan,lowest=True)
                ink = np.isfinite(high)
                contacts = []
                for other,node in roots.items():
                    dx,dy,dz = np.array(root["translation"])-node["translation"]
                    if other==uid or max(abs(dx),abs(dz))>3:
                        continue
                    oh,_ = trace(node,plan[ink]+[dx,dz],highest=True)
                    ol,_ = trace(node,plan[ink]+[dx,dz],lowest=True)
                    overlap = np.isfinite(oh)&(oh>low[ink]+dy+.0001)&(ol<high[ink]+dy-.0001)
                    if overlap.any():
                        # Disconnected legs, rungs and the spaces under them
                        # share a bounding envelope with the casing. Intersect
                        # the individual occupied intervals along each column.
                        rays = plan[ink][overlap]
                        intervals, sign_intervals = [],[]
                        try:
                            trace(node,rays+[dx,dz],highest=True,box_intervals=intervals)
                        except AssertionError as error:
                            if str(error) not in ("Box intervals require indexed cuboids", "Expected a separate cuboid"):
                                raise
                            # Scenery can include masked triangles. Use the conservative
                            # visible vertical range on each ray for those neighbors.
                            intervals = [(ol[overlap], oh[overlap])]
                        trace(root,rays,highest=True,box_intervals=sign_intervals)
                        hits = np.zeros(len(rays),bool)
                        for sl,sh in sign_intervals:
                            for pl,ph in intervals:
                                hits |= np.isfinite(sh)&np.isfinite(ph)&(ph>sl+dy+.0001)&(pl<sh+dy-.0001)
                        if hits.any():
                            contacts.append([other,int(hits.sum())])
                row = dict(path=relative,whole=whole,uid=uid,model=target["modelId"],contacts=contacts)
                if peers:=ORDER_PEERS.get((path.stem,uid)):
                    model = library[target["modelId"]]
                    row.update(compare_order(root,model,roots,trace,peers))
                    if frames:=compare_animation(root,model,roots,trace,peers):
                        row["animatedFrames"] = frames
                reports.append(row)
        report = out/(f"{path.stem}-contacts.json" if only_maps else "contacts.json")
        report.write_text(json.dumps([r for r in reports if r["path"]==relative] if only_maps else reports,indent=2))
        print(path.stem,len(targets),"saved signs",flush=True)
    assert len(reports)==2*sum(counts[path] for path in paths),len(reports)
    failures = [r for r in reports if r["contacts"] or any(r.get("obscured",{}).values()) or
                any(any(f["obscured"].values()) for f in r.get("animatedFrames",[]))]
    assert not failures, failures
    print(f"{len(reports)//2} saved signs admitted in both exports; {sum(bool(r['contacts']) for r in reports)} sign views need contact review.")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map",action="append")
    parser.add_argument("--compare",type=Path,help="Replay current files against an earlier placed export directory")
    parser.add_argument("--all-order",action="store_true",help="Replay every saved sign against the surrounding exported meshes")
    args = parser.parse_args()
    if args.all_order:
        all_neighbors()
    elif args.compare:
        comparison(args.compare)
    else:
        main(args.map)
