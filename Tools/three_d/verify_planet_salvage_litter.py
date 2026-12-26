"""Check unselected saves and all runtime body choices for the salvage debris families."""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
from tempfile import gettempdir
import numpy as np
from PIL import Image

import build_models as bm
from author_planet_floor_litter import RSI
from author_planet_terrain_flora import GLB_STAGE, RESOURCES
from coverage import presentation_target
from export_scene import export_region
import inventory
from planet_outdoor_appearance import SALVAGE_FIXED, SALVAGE_LITTER
from planet_placed_glb_check import placed_meshes
from placement import vector
import scene


def verify_sheet_support(out, path, header, records, roots, inv, models, defaults):
    """Replay the saved Chance's Claim sheet over each real trash-bag pose."""
    sheet, heap = 3697, 24499
    relative = path.relative_to(bm.ROOT).as_posix()
    relevant = {**roots, sheet:records[sheet], heap:records[heap]}
    parts = bm.load_models(bm.WORLD_SOURCE/"garrison_material_stacks.yml", scene_model_ids={"CMU3DCMSheetMetal10"})
    library = models + parts
    report = []
    # Pick the first seed for each distinct pose, including the public seed zero.
    for seed in range(256):
        digest = hashlib.sha256(json.dumps([seed,relative,heap,"SalvageSpawnerTrashbags"]).encode()).digest()
        state = "trashbags_" + str(1 + int.from_bytes(digest,"big") % 6)
        if any(row["state"] == state for row in report):
            continue
        deck = scene.build_scene(header,relevant,inv,library,defaults,scenery_preview=(seed,relative))
        deck["map"]["path"] = relative
        deck["tiles"] = []
        items = {e["id"]:e for e in deck["instances"]}
        assert items[heap]["randomSpriteState"] == state
        assert items[sheet]["support"]["entity"] == heap
        measured = []
        for whole in (False,True):
            file = out/f"chances-sheet-{state}-{whole}.glb"
            raw,_ = export_region(deck,library,items[heap]["position"],3,False,False,whole_scene=whole)
            file.write_bytes(raw)
            placed,trace = placed_meshes(file)
            upper,lower = placed[sheet],placed[heap]
            dx,dy,dz = np.subtract(upper["translation"],lower["translation"])
            assert abs(dx)+abs(dz) < 1e-5
            yy,xx = np.mgrid[-32:32,-32:32]
            rays = np.column_stack((xx.ravel()+.5,yy.ravel()+.5))/64
            # A knot can support the sheet on a strip narrower than one sample.
            # Also probe just inside the overlapping part bounds at this unrotated site.
            bag = next(m for m in models if m["id"] == items[heap]["modelId"])
            extra = []
            for part in bag["parts"]:
                for face in parts[0]["parts"]:
                    low = np.maximum(vector(part["min"]),vector(face["min"]))[:2]
                    high = np.minimum(vector(part["max"]),vector(face["max"]))[:2]
                    if (high-low > .0002).all():
                        for x in (low[0]+.0001,(low[0]+high[0])/2,high[0]-.0001):
                            for y in (low[1]+.0001,(low[1]+high[1])/2,high[1]-.0001):
                                extra.append((x,-y))
            rays = np.unique(np.vstack((rays,extra)),axis=0)
            top,_ = trace(lower,rays,highest=True)
            bottom,_ = trace(upper,rays,lowest=True)
            gap = (bottom+dy-top)[np.isfinite(bottom)&np.isfinite(top)]
            assert len(gap) and abs(gap.min()) < .0001,(state,whole)
            measured.append((len(gap),round(float(gap.min()),5)))
        assert measured[0] == measured[1]
        report.append(dict(state=state,seed=seed,columns=measured[0][0],minimumGap=measured[0][1],
                           support=items[sheet]["support"]))
        if len(report) == 6:
            break
    assert len(report) == 6
    (out/"chances-sheet-support.json").write_text(json.dumps(report,indent=2))


def main():
    out=Path(gettempdir())/"cmu-discarded-scenery-review"
    out.mkdir(exist_ok=True)
    sources={base+str(i) for base,_ in SALVAGE_LITTER.values() for i in range(1,7)}|SALVAGE_FIXED.keys()
    models=[]
    for path in bm.WORLD_SOURCE.glob("*.yml"):
        raw=path.read_bytes()
        if not any(re.search(rb"(?m)^  - "+source.encode()+rb"\r?$",raw) for source in sources):
            continue
        entries=inventory.load_yaml(raw)
        ids={m["id"] for m in entries if m.get("type")=="cmu3DModel" and sources.intersection(m.get("sourcePrototypes",[]))}
        ids.update(child for m in entries if m.get("id") in ids for child in m.get("directionalModels",[]))
        if ids:
            models.extend(bm.load_models(path,scene_model_ids=ids,parsed_files=[(path,entries)]))
    containers=bm.load_models(bm.WORLD_SOURCE/"planet_salvage_pots.yml")+bm.load_models(bm.WORLD_SOURCE/"planet_salvage_bins.yml")
    for container in containers:
        path=GLB_STAGE/(container["id"]+".glb")
        assert path.read_bytes()==bm.glb_bytes(container)
        roots,trace=placed_meshes(path,standalone=True)
        state=container["referenceState"]
        src=np.array(Image.open(bm.resource_file(RSI)/(state+".png")).convert("RGBA"))
        bottom=int(np.where(src[:,:,3])[0].max()+1)
        yy,xx=np.mgrid[:48,:32]
        height,color=trace(roots[None],np.stack(((xx.ravel()-15.5)/32,(bottom-.5-yy.ravel())/32),axis=1),front=True)
        mask=src[:,:,3].ravel()>0
        assert np.array_equal(np.isfinite(height),mask)
        assert np.array_equal(color[mask],src.reshape(-1,4)[mask])
        # The mouth is recessed relative to the middle of the curved near wall.
        if state=="pot_1":
            assert height.reshape(48,32)[31,13]<height.reshape(48,32)[35,16]
        if state=="trashbin":
            assert height.reshape(48,32)[32,16]<height.reshape(48,32)[39,16]
    models.extend(containers)
    variants=scene.random_sprite_index(models)
    inv=json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    registry={p["id"]:p for p in inv["prototypes"]}
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]["entity"])
    aliases={alias:source for source,(alias,_) in SALVAGE_FIXED.items()}
    defaults={p:inventory.component_map(resolver.resolve(p)) for p in variants.keys()|aliases.keys()|SALVAGE_FIXED.keys()}
    fixed={}
    for alias,source in aliases.items():
        assert defaults[alias]["Sprite"]==defaults[source]["Sprite"]
        assert "RandomSprite" not in defaults[alias]
        model,=scene.model_index(models)[alias]
        fixed[alias]=[model["directionalModels"][i] for i in (0,4,2,6,1,7,3,5)]
        sheet=Image.open(bm.resource_file(RSI+"/"+model["referenceState"]+".png")).convert("RGBA")
        for i,target in enumerate(model["directionalModels"]):
            x,y=i%(sheet.width//32)*32,i//(sheet.width//32)*48
            assert bool(target)==bool(sheet.crop((x,y,x+32,y+48)).getbbox())
    choices=[]
    for proto,group in variants.items():
        count=len(defaults[proto]["RandomSprite"]["available"][0]["body"])
        assert len(group)==count and len({m["id"] for m in group.values()})==count
        assert presentation_target(registry[proto],group.values())=="conditional-salvage-model"
        assert presentation_target(registry[proto],list(group.values())[:-1])!="conditional-salvage-model"
        choices.append(dict(id=proto,rsi=RSI,layer="body",states=sorted(s for _,s in group)))
    fixture=out/"salvage-catalog.json"
    fixture.write_text(json.dumps(dict(models=models,parents={},trees=choices,fog=[],sourceCases=[],
        fixedCases=[dict(id=p,order=order) for p,order in fixed.items()])),encoding="utf8")
    subprocess.run(["pwsh","-NoProfile","-File",str(Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"),str(fixture)],check=True)
    saved=0
    seeded_litter=0
    direct=0
    simulated={}
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        if not set(re.findall(rb"(?m)^- proto: (SalvageSpawner\w+)\r?$",path.read_bytes())).intersection(p.encode() for p in set(variants)|aliases.keys()):
            continue
        header,records=scene.read_map(path)
        targets={uid:r for uid,r in records.items() if r["prototype"] in variants or r["prototype"] in aliases}
        roots={uid:r for uid,r in records.items() if {"Map","MapGrid"}.intersection(r["components"])}
        if path.stem == "chances":
            defaults["CMSheetMetal1"] = inventory.component_map(resolver.resolve("CMSheetMetal1"))
            verify_sheet_support(out,path,header,records,roots,inv,models,defaults)
        baseline=scene.build_scene(header,{**roots,**targets},inv,models,defaults)
        results={e["id"]:e for e in baseline["instances"] if e["id"] in targets}
        assert results.keys()==targets.keys()
        litter = {uid:r["prototype"] for uid,r in targets.items() if r["prototype"] in SALVAGE_LITTER}
        if litter:
            relative = path.relative_to(bm.ROOT).as_posix()
            preview = scene.build_scene(header,{**roots,**targets},inv,models,defaults,scenery_preview=(0,relative))
            preview.update(instances=[e for e in preview["instances"] if e["id"] in litter],tiles=[])
            preview["map"]["path"] = relative
            for whole in (False,True):
                file = out / f"{path.stem}-seeded-litter-{whole}.glb"
                raw,_ = export_region(preview,models,[0,0,0],10000,False,False,whole_scene=whole)
                file.write_bytes(raw)
                placed,_ = placed_meshes(file)
                assert placed.keys() == litter.keys()
                for uid,proto in litter.items():
                    choices = sorted(defaults[proto]["RandomSprite"]["available"][0]["body"])
                    digest = hashlib.sha256(json.dumps([0,relative,uid,proto]).encode()).digest()
                    state = choices[int.from_bytes(digest,"big") % len(choices)]
                    attrs = placed[uid]["extras"]
                    assert (attrs["sourcePrototype"],attrs["matchKind"],attrs["sceneryPreviewSeed"],
                            attrs["randomSpriteState"],attrs["modelId"]) == (
                                proto,"scenery-preview",0,state,variants[proto]["body",state]["id"])
            seeded_litter += len(litter)
        generated={}
        for uid,record in targets.items():
            assert "Sprite" not in record["components"] and "RandomSprite" not in record["components"]
            if record["prototype"] in aliases:
                row=results[uid]
                turn=math.floor(row["yaw"]/(math.pi/4)+.5)%8
                assert row["modelId"]==fixed[record["prototype"]][turn] and row["matchKind"]=="exact"
                direct+=1
                continue
            assert results[uid]["modelId"] is None and results[uid]["unsupportedState"]=="Random sprite selection is not saved"
            proto=record["prototype"]
            if proto in simulated:
                continue
            simulated[proto]=True
            for state,suffix in [(s,i) for i,(_,s) in enumerate(sorted(variants[proto]))]+[("unknown",6)]:
                key=max(records)+100+list(variants).index(proto)*10+suffix
                copy=deepcopy(record)
                copy["id"]=key
                copy["components"]["RandomSprite"]={"selected":{"body":[state,None]}}
                generated[key]=copy
        if generated:
            posed=scene.build_scene(header,{**roots,**generated},inv,models,defaults)
            rows={e["id"]:e for e in posed["instances"] if e["id"] in generated}
            assert rows.keys()==generated.keys()
            for key,rec in generated.items():
                state=rec["components"]["RandomSprite"]["selected"]["body"][0]
                row=rows[key]
                if state=="unknown":
                    assert row["modelId"] is None
                    continue
                expected=variants[rec["prototype"]]["body",state]
                assert row["modelId"]==expected["id"] and row["matchKind"]=="exact",(rec["prototype"],state,row)
            container_poses=[row for row in rows.values() if row["modelId"] and
                             row["prototype"] in ("SalvageSpawnerPots","SalvageSpawnerTrashbin")]
            if container_poses:
                assert all(defaults[row["prototype"]]["Sprite"]["noRot"] for row in container_poses)
                posed["instances"]=container_poses
                posed["map"]["path"]=str(path)
                posed["tiles"]=[]
                for whole in (False,True):
                    glb=out/f"{path.stem}-selected-salvage-{whole}.glb"
                    raw,_=export_region(posed,models,[0,0,0],10000,False,False,whole_scene=whole)
                    glb.write_bytes(raw)
                    placed,trace=placed_meshes(glb)
                    assert placed.keys()=={row["id"] for row in container_poses}
                    for row in container_poses:
                        uid=row["id"]
                        state=generated[uid]["components"]["RandomSprite"]["selected"]["body"][0]
                        source=np.array(Image.open(bm.resource_file(RSI)/(state+".png")).convert("RGBA"))
                        bottom=int(np.where(source[:,:,3])[0].max()+1)
                        yy,xx=np.mgrid[:48,:32]
                        xy=np.stack(((xx.ravel()-15.5)/32,(bottom-yy.ravel()-.5)/32),axis=1)
                        height,color=trace(placed[uid],xy,front=True)
                        mask=source[:,:,3].ravel()>0
                        assert np.array_equal(np.isfinite(height),mask) and np.array_equal(color[mask],source.reshape(-1,4)[mask])
        saved+=sum(r["prototype"] in variants for r in targets.values())
        print(path.stem,len(results),"saved placements verified",flush=True)
    assert saved==28 and direct==18 and seeded_litter==21 and simulated.keys()==variants.keys()
    print("32 source body choices, 6 unknown controls, 28 unselected saves, 18 exact static placements,",
          "21 seeded debris placements verified in both exports")


if __name__=="__main__":
    main()
