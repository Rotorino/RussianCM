"""Replay all eight mapped vases with their neighboring models and actual support geometry."""
import json
from pathlib import Path
from tempfile import gettempdir

import numpy as np

import build_models as bm
import scene
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from vase_placement import VASES


def main():
    out = Path(gettempdir())/"cmu-vase-contact-review"
    out.mkdir(exist_ok=True)
    inventory = json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    builder = scene.SceneBuilder(bm.ROOT,inventory,bm.WORLD_SOURCE)
    expected_hosts = {43917:43914,47391:47344,47599:44050,118768:118769}
    report = []
    for entry in inventory["maps"]:
        if not {"RMCFlowerVase","RMCFlowerVaseBlue"}.intersection(entry["prototypeCounts"]):
            continue
        path = bm.ROOT/entry["path"]
        region = builder.level(path,entry["path"],path.stem,0,None,0)
        targets = [e for e in region["instances"] if e.get("modelId") in VASES]
        if not targets:
            continue
        region["tiles"] = []
        region["instances"] = [e for e in region["instances"] if e.get("modelId") and
                               any(max(abs(x-y) for x,y in zip(e["position"][:2],v["position"][:2]))<=2 for v in targets)]
        ids = {e["modelId"] for e in region["instances"]}
        models = bm.load_models(bm.WORLD_SOURCE,scene_model_ids=ids,parsed_files=builder.model_files)
        yy,xx = np.mgrid[:48,:48]
        grid = np.column_stack(((xx.ravel()-23.5)/64,(yy.ravel()-23.5)/64))
        for whole in (False,True):
            raw,_ = export_region(region,models,[0,0,0],10000,False,False,whole_scene=whole)
            glb = out/f"{path.stem}-{whole}.glb"
            glb.write_bytes(raw)
            roots,trace = placed_meshes(glb)
            for vase in targets:
                uid = vase["id"]
                node = roots[uid]
                anchor = np.array(node["translation"])
                top,_ = trace(node,grid,highest=True)
                bottom,_ = trace(node,grid,lowest=True)
                foot = np.isclose(bottom,0,atol=1e-6)
                comparisons,supported = 0,0
                for other,neighbor in roots.items():
                    delta = anchor-neighbor["translation"]
                    if other==uid or max(abs(delta[[0,2]]))>1.5:
                        continue
                    comparisons += 1
                    xy = grid+delta[[0,2]]
                    hi,_ = trace(neighbor,xy,highest=True)
                    lo,_ = trace(neighbor,xy,lowest=True)
                    contacts = np.isfinite(top)&np.isfinite(hi)&(hi>bottom+delta[1]+1e-4)&(lo<top+delta[1]-1e-4)
                    assert not contacts.any(), (path.name,uid,other,int(contacts.sum()))
                    if expected_hosts.get(uid)==other:
                        supported = int(np.sum(foot & np.isclose(hi,delta[1]-.002,atol=1e-4)))
                if uid in expected_hosts:
                    assert vase["support"]["entity"]==expected_hosts[uid] and supported==foot.sum() and supported>0, (uid,vase,supported)
                if uid==6421:
                    assert np.allclose(vase["renderOffset"],[0,.178125,0])
                report.append(dict(map=path.stem,whole=whole,uid=uid,anchor=anchor.tolist(),
                                   neighbors=comparisons,footColumns=int(foot.sum()),supported=supported))
    assert len(report)==16 and len({r["uid"] for r in report})==8
    (out/"contacts.json").write_text(json.dumps(report,indent=2))
    print(f"All eight vases cleared {sum(r['neighbors'] for r in report)} neighbor comparisons across both exports.")
    for row in report:
        if row["whole"]:
            print(row)


if __name__=="__main__":
    main()
