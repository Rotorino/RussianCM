"""Check the original map poses and sample every cave-board source texel from both placed mesh layouts."""
import json
from pathlib import Path
import re
import subprocess
from tempfile import gettempdir, TemporaryDirectory

import numpy as np
from PIL import Image

from author_planet_cave_planks import MODELS, SOURCE
from author_planet_terrain_flora import GLB_STAGE, RESOURCES
import build_models as bm
from export_scene import export_region
import inventory
from planet_placed_glb_check import placed_meshes
import scene


def receiver_boxes():
    from layout import vector
    library={m["referencePrototype"]:m for m in inventory.load_yaml(MODELS.read_bytes())}
    result=[]
    for board in ("DecorFloorBoard12","DecorFloorBoard7"):
        boxes=[]
        for part in library[board]["parts"]:
            if part.get("surface"):
                continue
            low,high=vector(part["min"]),vector(part["max"])
            boxes.append([*[(a+b)/2 for a,b in zip(low,high)],*[(b-a)/2 for a,b in zip(low,high)],0])
        result.append(dict(boxes=boxes))
    return result


def native_replay(cases,render):
    results=[]
    for case,state,wood,count in zip(cases,("papers_2","foodstuff_2"),("boards_drought_we-6","boards_drought_we-1"),(106,95),strict=True):
        src=Image.open(SOURCE.with_name("world.rsi")/(state+".png")).convert("RGBA").crop((0,0,32,48))
        board=Image.open(SOURCE/(wood+".png")).convert("RGBA")
        cell=Image.new("RGBA",(128,128))
        cell.paste(src,(48,40))
        samples=[dict(name=f"{x},{y}",pixel=[48+x,79-y],cpuBoxIndex=-1,greenRange=[0,255])
                 for y in range(32) for x in range(32) if board.getpixel((x,y))[3] and src.getpixel((x,y+8))[3]]
        assert len(samples)==count
        def pixels(z,mode):
            plane=dict(x=0,y=0,z=z,width=4,height=4,tilt=-1.570796327,emissive=mode,rgbaPixels=cell.tobytes())
            data=render(dict(case,width=128,height=128,spriteCell=128,samples=samples,
                origin=[0,0,24],forward=[0,0,-1],right=[1,0,0],up=[0,1,0],tanHalfFov=2/24,billboard=plane))
            return [s["rgba"] for s in data["samples"]]
        expected=pixels(.08,-1)
        actual=pixels(.01,-1.4375)
        before=pixels(.01,-1)
        assert actual==expected,(state,sum(a!=b for a,b in zip(actual,expected)))
        assert all(a!=b for a,b in zip(before,expected)),state
        results.append(dict(state=state,visibleBefore=0,visibleAfter=count))
    return results


def check_pixels(root, trace, reference):
    food=reference.startswith("foodstuff_")
    folder=SOURCE.with_name("world.rsi") if food else SOURCE
    expected=np.array(Image.open(folder/(reference+".png")).convert("RGBA"))
    h,w=expected.shape[:2]
    yy,xx=np.mgrid[:h,:w]
    xy=np.stack(((xx.ravel()+.5-w/2)/32,(yy.ravel()+.5-h/2)/32),axis=1)
    height,rgba=trace(root,xy)
    painted=expected[:,:,3].ravel()>0
    assert np.array_equal(np.isfinite(height),painted),reference
    assert np.array_equal(rgba[painted],expected.reshape((-1,4))[painted]),reference
    if not food:
        assert set(np.round(height[painted],4))=={.04,.076},reference
    return int(painted.sum())


def solaris_contacts(records, defaults, transforms):
    """Measure the saved intersections at both sprite pivots before testing placed geometry."""
    world=SOURCE.with_name("world.rsi")
    contacts=[]
    for lower,upper,state in ((38147,38365,"papers_2"),(38168,38244,"foodstuff_2")):
        board=records[lower]["prototype"]
        assert records[upper]["prototype"]=={"papers_2":"DecorFloorPaper2","foodstuff_2":"DecorFloorFood2"}[state]
        assert transforms.resolve(lower)[:2]==transforms.resolve(upper)[:2]
        assert "Sprite" not in records[upper]["components"]
        board_state=defaults[board]["Sprite"]["state"]
        board_alpha=np.array(Image.open(SOURCE/(board_state+".png")).convert("RGBA"))[:,:,3]
        # Both layers have centered pivots. The paper selects south, and the
        # food has one nonrotating frame, even at the saved east-facing transform.
        sheet=Image.open(world/(state+".png")).convert("RGBA")
        paint=np.array(sheet.crop((0,8,32,40)))
        mask=(board_alpha>0)&(paint[:,:,3]>0)
        contacts.append(dict(board=lower,other=upper,paintedIntersections=int(mask.sum())))
    assert [r["paintedIntersections"] for r in contacts]==[106,95]
    return contacts


def main():
    from author_planet_floor_litter import MODELS as litter_models
    models=bm.load_models(MODELS)+bm.load_models(litter_models)
    by={m["referencePrototype"]:m for m in models}
    inventory_file=bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json"
    inv=json.loads(inventory_file.read_bytes())
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]["entity"])
    defaults={p:inventory.component_map(resolver.resolve(p)) for p in (*by,"DecorFloorPaper2")}
    papers=bm.load_models(bm.WORLD_SOURCE/"garrison_floor_papers.yml")
    with TemporaryDirectory() as temp:
        fixture=Path(temp)/"boards.json"
        rows=[{k:m[k] for k in ("id","sourcePrototypes","referenceRsi","referenceState")} for m in models]
        fixture.write_text(json.dumps(dict(staticModels=True,models=rows,parents={})),encoding="utf8")
        script=Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"
        subprocess.run(["pwsh","-NoProfile","-File",str(script),str(fixture)],check=True)
    painted=0
    for proto,model in by.items():
        assert defaults[proto]["Sprite"]["noRot"] and model["useEntityRotation"] is False
        roots,trace=placed_meshes(GLB_STAGE/(model["id"]+".glb"),standalone=True)
        painted+=check_pixels(roots[None],trace,model["referenceState"])
    output=Path(gettempdir())/"cmu-cave-board-review"
    output.mkdir(exist_ok=True)
    total=0
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        ids={s.decode() for s in re.findall(rb"(?m)^- proto: (DecorFloor(?:Food|Board)\d+)\r?$",path.read_bytes())}
        if not ids.intersection(by):
            continue
        header,records=scene.read_map(path)
        targets={uid:r for uid,r in records.items() if r["prototype"] in by}
        checks=set(targets)
        if path.stem=="Solaris":
            checks.add(38365)
        selected={uid:r for uid,r in records.items() if uid in checks or {"Map","MapGrid"} & r["components"].keys()}
        library=[*models,*papers] if path.stem=="Solaris" else models
        result=scene.build_scene(header,selected,inv,library,defaults)
        result["map"]["path"]=str(path)
        result["tiles"]=[]
        result["instances"]=[e for e in result["instances"] if e["id"] in checks]
        assert {e["id"] for e in result["instances"]}==checks
        transforms=scene.WorldTransforms(records,defaults)
        if path.stem=="Solaris":
            print("Saved Solaris floor-layer contacts:",solaris_contacts(records,defaults,transforms),flush=True)
            (output/"solaris-floor-litter.json").write_text(json.dumps(
                dict(instances=[e for e in result["instances"] if e["id"] in (38147,38365,38168,38244)],
                     geometryVariants=result["geometryVariants"])),encoding="utf8")
        for whole in (False,True):
            data,_=export_region(result,library,[0,0,0],10000,False,False,whole_scene=whole)
            placed=output/(path.stem+("-whole.glb" if whole else "-region.glb"))
            placed.write_bytes(data)
            roots,trace=placed_meshes(placed)
            assert roots.keys()==checks
            for e in result["instances"]:
                if path.stem=="Solaris" and e["id"] in (38365,38244):
                    uid=e["id"]
                    board,state,count=(38147,"papers_2",106) if uid==38365 else (38168,"foodstuff_2",95)
                    yy,xx=np.mgrid[:32,:32]
                    xy=np.stack(((xx.ravel()+.5-16)/32,(yy.ravel()+.5-16)/32),axis=1)
                    paper_h,paper_rgba=trace(roots[uid],xy)
                    board_h,_=trace(roots[board],xy)
                    frame=np.array(Image.open(SOURCE.with_name("world.rsi")/(state+".png")).convert("RGBA").crop((0,8,32,40))).reshape(-1,4)
                    overlap=np.isfinite(board_h)&(frame[:,3]>0)
                    assert overlap.sum()==count and np.all(paper_h[overlap]>board_h[overlap])
                    assert np.array_equal(paper_rgba[overlap],frame[overlap])
                    if uid==38365:
                        continue
                uid=e["id"];model=by[e["prototype"]]
                assert e["matchKind"]=="exact" and e["modelId"]==model["id"]
                x,y,_,_=transforms.resolve(uid)
                assert np.allclose(roots[uid]["translation"],[x,0,-y])
                assert np.allclose(roots[uid]["rotation"],[0,0,0,1])
                check_pixels(roots[uid],trace,model["referenceState"])
        total+=len(targets)
        print(path.stem,len(targets),"saved roots and both GLB modes matched",flush=True)
    assert total==44
    print(len(models),"staged models;",painted,"painted source texels;",total,"saved placements")


if __name__=="__main__":
    main()
