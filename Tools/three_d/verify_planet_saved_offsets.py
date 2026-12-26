"""Replay Bosenmori's 41 translated Joshua trees and boulders in both portable modes."""
import json
from pathlib import Path
import re
import struct
from tempfile import gettempdir

import numpy as np
import yaml

import build_models as bm
from export_scene import export_region
import scene
from sprite_states import vector2


def main():
    index = json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    source = next(m["path"] for m in index["maps"] if m["path"].endswith("/BosenmoriBashoMultiZ0.yml"))
    path = bm.ROOT/source
    targets = {}
    for group in re.finditer(rb"(?ms)^- proto: (RMCTreeJoshua|RMCBoulderLarge1?|RMCBoulderWide)\r?\n.*?(?=^- proto:|\Z)",path.read_bytes()):
        proto = yaml.safe_load(group[0])[0]
        for row in proto["entities"]:
            comps = {c["type"]:c for c in row["components"]}
            if "offset" in comps.get("Sprite", {}):
                position = tuple(map(float, comps["Transform"]["pos"].split(",")))
                targets[row["uid"]] = (proto["proto"], position, vector2(comps["Sprite"]["offset"]))
    assert len(targets) == 41
    builder = scene.SceneBuilder(bm.ROOT,index,bm.WORLD_SOURCE)
    xy = np.array([pos for _,pos,_ in targets.values()])
    bounds = [*(xy.min(axis=0)-1),*(xy.max(axis=0)+1)]
    region = builder.level(path,source,path.stem,0,bounds,0)
    region["instances"] = [e for e in region["instances"] if e["id"] in targets]
    assert {e["id"] for e in region["instances"]} == set(targets)
    region["tiles"] = []
    models = bm.load_models(bm.WORLD_SOURCE,scene_model_ids={e["modelId"] for e in region["instances"]},parsed_files=builder.model_files)
    library = {m["id"]:m for m in models}
    out = Path(gettempdir())/"cmu-planet-saved-offsets"
    out.mkdir(exist_ok=True)
    report = []
    for whole in (False,True):
        raw,_ = export_region(region,models,[0,0,0],10000,False,False,whole_scene=whole)
        (out/f"Bosenmori-{whole}.glb").write_bytes(raw)
        doc = json.loads(raw[20:20+struct.unpack_from("<I",raw,12)[0]])
        roots = {e["savedUid"]:n for n in doc["nodes"] if "savedUid" in (e:=n.get("extras",{}))}
        assert set(roots) == set(targets)
        for uid,(proto,pos,offset) in targets.items():
            node = roots[uid]
            extra = node["extras"]
            model = library[extra["modelId"]]
            dx,dy = np.subtract(offset,vector2(model["sourceSpriteOffset"]))
            assert extra["sourcePrototype"] == proto and extra["matchKind"] == "exact"
            assert extra["referenceState"] == model["referenceState"] and extra["sourceYaw"] == 0
            assert np.allclose(extra["sourcePosition"],[*pos,0])
            assert np.allclose(node["translation"],[pos[0]+dx,0,-pos[1]-dy])
            assert node.get("children") or "mesh" in node
            report.append(dict(uid=uid,prototype=proto,whole=whole,offset=offset,translation=node["translation"]))
    (out/"placements.json").write_text(json.dumps(report,indent=2))
    print(f"{len(targets)} saved offsets, {len(report)} placed roots and transforms")


if __name__ == "__main__":
    main()
