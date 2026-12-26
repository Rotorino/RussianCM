"""Replay the saved N14 book and bottle poses, including their colocated map geometry."""
import json
from pathlib import Path
import re
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import Image

import author_planet_discarded_books as books
import author_planet_discarded_glass as glass
from author_planet_terrain_flora import GLB_STAGE, RESOURCES
import build_models as bm
import inventory
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
import scene

NEIGHBORS={"CMApc","CMWallSolarisRock","RMCPlatformHybrisaThree","RMCPlatformHybrisaThreeCornerSmall"}
OUT=Path(gettempdir())/"cmu-discarded-scenery-review"


def book_pixels(root,trace,model):
    source=np.array(Image.open(books.SOURCE/(model["referenceState"]+".png")).convert("RGBA"))
    yy,xx=np.mgrid[:48,:32]
    xy=np.stack(((xx.ravel()+.5-16)/32,(yy.ravel()+.5-24)/32),axis=1)
    h,rgba=trace(root,xy)
    paint=source.reshape(-1,4)
    assert np.array_equal(np.isfinite(h),paint[:,3]>0)
    assert np.array_equal(rgba[np.isfinite(h)],paint[np.isfinite(h)])
    assert len(np.unique(np.round(h[np.isfinite(h)],4)))>=2
    return int(np.isfinite(h).sum())


def bottle_pixels(root,trace):
    image,groups=glass.bottles()
    # Composite an independent head-on view from the four original cutouts,
    # sampling within each source texel at the bottle's physical height.
    coords=[]
    patches=[]
    for _,mask,scale in groups:
        yy,xx=np.where(mask)
        bottom=int(yy.max()+1)
        coords.extend(zip((xx+.5-16)/32,(bottom-yy-.5)*scale/32))
        patches.append((bottom,mask,scale))
    # An upright texel center can coincide exactly with a fallen bottle's
    # half-height texel boundary. Probe inside that texel on both sides.
    coords=np.concatenate([np.array(coords)+[0,offset] for offset in (-.00002,.00002)])
    expected=np.zeros((len(coords),4),dtype=np.uint8)
    projected=np.full(len(coords),-np.inf)
    for bottom,mask,scale in patches:
        xx=np.floor(coords[:,0]*32+16).astype(int)
        yy=np.floor(bottom-coords[:,1]*32/scale).astype(int)
        valid=(yy>=0)&(yy<48)&mask[yy.clip(0,47),xx]
        depth=(bottom-24)/32
        near=valid&(depth>projected)
        expected[near]=image[yy[near],xx[near]]
        projected[near]=depth
    h,rgba=trace(root,coords,front=True)
    assert len(coords)==444 and np.allclose(h,projected,atol=.00001)
    assert np.array_equal(rgba,expected),(rgba!=expected).any(axis=1).sum()
    return len(coords)//2


def viewer_samples(models):
    import author_planet_mine_scenery as mine
    cases=[]
    for model in models:
        if model["referenceRsi"].removeprefix("/Textures/")==mine.RSI:
            im=Image.open(mine.SOURCE/(model["referenceState"]+".png")).convert("RGBA")
            bottom=im.getbbox()[3]
            samples=[[48+x,80+2*bottom-1-y,im.getpixel((x//2,y//2))] for y in range(64) for x in range(64)]
            cases.append(dict(id=model["id"],front=True,samples=samples))
            continue
        front=model["referencePrototype"]==glass.PROTO
        samples=[]
        if front:
            image,groups=glass.bottles()
            # The southernmost piece owns a shared front-view sample.
            for py in range(80,108):
                for px in range(64,108):
                    x=int(np.floor((px+.5-80)/2+16))
                    z=(py+.5-80)/64
                    winner=-1
                    rgba=[0,0,0,0]
                    for _,mask,scale in groups:
                        bottom=int(np.where(mask)[0].max()+1)
                        y=int(np.floor(bottom-z*32/scale))
                        if 0<=y<48 and mask[y,x] and bottom>winner:
                            winner=bottom
                            rgba=image[y,x].tolist()
                    samples.append([px,py,rgba])
        else:
            image=Image.open(books.SOURCE/(model["referenceState"]+".png")).convert("RGBA")
            samples=[[64+x,103-y,image.getpixel((x,y))] for y in range(48) for x in range(32)]
        cases.append(dict(id=model["id"],front=front,samples=samples))
    return cases


def main():
    OUT.mkdir(exist_ok=True)
    subjects=bm.load_models(books.MODELS)+bm.load_models(glass.MODELS)
    by={m["referencePrototype"]:m for m in subjects}
    native=OUT/"catalog.json"
    native.write_text(json.dumps(dict(staticModels=True,models=subjects,parents={})),encoding="utf8")
    subprocess.run(["pwsh","-NoProfile","-File",str(Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"),str(native)],check=True)
    source_samples=0
    for m in subjects:
        roots,trace=placed_meshes(GLB_STAGE/(m["id"]+".glb"),standalone=True)
        source_samples+=bottle_pixels(roots[None],trace) if m["referencePrototype"]==glass.PROTO else book_pixels(roots[None],trace,m)
    print("Standalone source samples:",source_samples,flush=True)
    kinds=inventory.load_prototypes(bm.ROOT,include_art=False)[0]
    resolver=inventory.Resolver(kinds["entity"])
    defaults={p:inventory.component_map(resolver.resolve(p)) for p in by.keys()|NEIGHBORS}
    for p,m in by.items():
        sprite=defaults[p]["Sprite"]
        assert sprite["state"]==m["referenceState"] and sprite["noRot"] and sprite["sprite"]==books.RSI
    inv=json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    library=subjects.copy()
    for file in ("cmu_map_area_power.yml","garrison_environment.yml","planet_terrain_flora.yml"):
        library.extend(bm.load_models(bm.WORLD_SOURCE/file))
    total=0
    contacts=[]
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        ids={s.decode() for s in re.findall(rb"(?m)^- proto: (DecorFloor(?:Glass|BookPile|Bookstack)\d+)\r?$",path.read_bytes())}
        if not ids.intersection(by):
            continue
        header,records=scene.read_map(path)
        targets={uid for uid,r in records.items() if r["prototype"] in by}
        transforms=scene.WorldTransforms(records,defaults)
        positions={uid:transforms.resolve(uid) for uid in targets}
        selected={uid:r for uid,r in records.items() if uid in targets or {"MapGrid","Map"} & r["components"].keys()}
        neighbors={}
        for uid,record in records.items():
            if record["prototype"] not in NEIGHBORS:
                continue
            x,y,_,root=transforms.resolve(uid)
            for tid,(tx,ty,_,tr) in positions.items():
                if tr==root and abs(x-tx)<=1.01 and abs(y-ty)<=1.01:
                    selected[uid]=record
                    if abs(x-tx)+abs(y-ty)<1e-5:
                        neighbors.setdefault(tid,[]).append(uid)
        placed=scene.build_scene(header,selected,inv,library,defaults)
        placed["map"]["path"]=str(path)
        placed["tiles"]=[]
        entities={e["id"]:e for e in placed["instances"]}
        assert targets<=entities.keys()
        for whole in (False,True):
            data,_=export_region(placed,library,[0,0,0],10000,False,False,whole_scene=whole)
            file=OUT/(path.stem+("-whole.glb" if whole else "-region.glb"))
            file.write_bytes(data)
            roots,trace=placed_meshes(file)
            for uid in targets:
                e=entities[uid]
                model=by[e["prototype"]]
                x,y,_,_=positions[uid]
                assert e["matchKind"]=="exact" and e["modelId"]==model["id"]
                assert np.allclose(roots[uid]["translation"],[x,0,-y]) and np.allclose(roots[uid]["rotation"],[0,0,0,1])
                if e["prototype"]==glass.PROTO:
                    bottle_pixels(roots[uid],trace)
                else:
                    book_pixels(roots[uid],trace,model)
                if uid in neighbors:
                    yy,xx=np.mgrid[:48,:32]
                    xy=np.stack(((xx.ravel()+.5-16)/32,(yy.ravel()+.5-24)/32),axis=1)
                    h,_=trace(roots[uid],xy)
                    for other in neighbors[uid]:
                        assert other in roots,(other,entities.get(other))
                        delta=np.array(roots[uid]["translation"])-roots[other]["translation"]
                        oh,_=trace(roots[other],xy+delta[[0,2]])
                        both=np.isfinite(h)&np.isfinite(oh)
                        counts=dict(samples=int(both.sum()),neighborAbove=int((both&(oh>h+delta[1])).sum()),
                                    ties=int((both&(np.abs(np.where(both,oh,0)-np.where(both,h+delta[1],0))<1e-5)).sum()))
                        contacts.append(dict(map=path.stem,subject=uid,neighbor=other,whole=whole,**counts))
        total+=len(targets)
        print(path.stem,len(targets),"matched in both export modes",flush=True)
    assert total==23
    assert [r|{"whole":True} for r in contacts if not r["whole"]]==[r for r in contacts if r["whole"]]
    expected={(7490,14999):0,(7490,15296):1,(7491,14978):0,(38177,525):6,(38271,10140):122}
    assert {(r["subject"],r["neighbor"]):r["samples"] for r in contacts}==expected
    assert all(r["samples"]==r["neighborAbove"] and r["ties"]==0 for r in contacts)
    (OUT/"contacts.json").write_text(json.dumps(contacts,indent=2))
    print("Placed:",total,"contacts:",[r for r in contacts if r["whole"]])


if __name__=="__main__":
    main()
