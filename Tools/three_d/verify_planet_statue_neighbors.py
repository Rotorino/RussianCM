"""Compare fresh statue meshes with the adjacent models in a frozen configured-map export."""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct
from tempfile import gettempdir

import numpy as np
from PIL import Image
import yaml

import author_planet_statue_pedestal as pedestal
import build_models as bm
from planet_placed_glb_check import placed_meshes
from placement import vector
from wall_paper import draw_depths

TORCH = "CMUHunterShipPlacedObjStructurePropBrazierTorchTorchSouthOffset0xNeg5"


def torch_frames():
    path = bm.WORLD_SOURCE / "colony_architecture_hunter_braziers.yml"
    torch = next(m for m in yaml.load(path.read_bytes(), Loader=yaml.CSafeLoader)
                 if TORCH in m.get("sourcePrototypes", []))
    assert draw_depths()["Objects"] < draw_depths()["BelowMobs"]
    base = np.asarray(Image.open(bm.resource_file(pedestal.RSI)/"small_statue_base_colorable.png").convert("RGBA"))
    sheet = Image.open(bm.resource_file(torch["referenceRsi"])/"torch.png").convert("RGBA")
    frames = torch["spriteStates"]["torch"]["frames"]
    pixels = []
    for i, frame in enumerate(frames):
        x,y = i%2*32,i//2*32
        image = np.asarray(sheet.crop((x,y,x+32,y+32)))
        # The base has a +4 px saved offset, and the torch has -5 px.
        rows, cols = np.where(image[:,:,3] > 0)
        assert (rows+9 < 32).all() and (base[rows+9,cols,3] == 255).all()
        pixels.append(int(rows.size))
        for part in frame["parts"]:
            assert part.get("shape","Box") == "Box" and not part.get("pitch") and not part.get("yaw")
            yield vector(part["min"]), vector(part["max"])
    assert pixels == [77,80,80,77]


def run(snapshot):
    out = Path(gettempdir())/"cmu-statue-review"
    yy,xx = np.mgrid[:32,:32]
    grid = np.column_stack(((xx.ravel()-15.5)/32, (yy.ravel()-15.5)/32))
    checks, enclosed = Counter(), Counter()
    torch_parts = list(torch_frames())
    for pattern in ("CMUYautjaHunterShip-*.glb", "CMULV624-*.glb"):
        path, = snapshot.glob(pattern)
        with path.open("rb") as stream:
            header = stream.read(20)
            document = json.loads(stream.read(struct.unpack_from("<I",header,12)[0]))
        levels = [document["nodes"][i]["extras"] for i in document["scenes"][0]["nodes"]]
        del document
        surroundings, neighbor_trace = placed_meshes(path)
        for level in levels:
            name = Path(level["sourceMap"]).stem
            if name not in ("huntership","huntership_lower","huntership_upper","LV624MultiZ0"):
                continue
            height = level["physicalHeight"]
            targets, trace = placed_meshes(out/(name+"-False.glb"))
            neighbors = [(u,n,np.asarray(n["translation"])) for u,n in surroundings.items()
                         if u not in targets and n["extras"]["sourcePosition"][2] == height]
            for uid, root in targets.items():
                position = np.asarray(root["translation"]) + [0,height,0]
                low,_ = trace(root,grid,lowest=True)
                high,_ = trace(root,grid,highest=True)
                mask = np.isfinite(low)
                for other, node, center in neighbors:
                    delta = position-center
                    if max(abs(delta[[0,2]])) > 1:
                        continue
                    checks[name] += 1
                    points = grid[mask]+delta[[0,2]]
                    top,_ = neighbor_trace(node,points,highest=True)
                    possible = top > low[mask]+delta[1]+.0001
                    if not possible.any():
                        continue
                    bottom,_ = neighbor_trace(node,points[possible],lowest=True)
                    hits = bottom < high[mask][possible]+delta[1]-.0001
                    if not hits.any():
                        continue
                    assert root["extras"]["modelId"] == pedestal.MODEL and node["extras"]["sourcePrototype"] == TORCH, (
                        name,uid,other,node["extras"]["sourcePrototype"],int(hits.sum()))
                    for a,b in torch_parts:
                        # Local Y increases opposite glTF Z. Every animated box is
                        # contained by the pedestal's central solid stone course.
                        assert -.3125 <= a[0]-delta[0] <= b[0]-delta[0] <= .28125
                        assert -.499 <= a[1]+delta[2] <= b[1]+delta[2] <= -.03125
                        assert 0 <= a[2]-delta[1] <= b[2]-delta[1] <= 15/32-.001
                    enclosed[name] += 1
    assert enclosed == {"huntership_lower":4} and len(checks) == 4
    print(dict(checks), "neighbor comparisons;",sum(enclosed.values()), "source-hidden torches across all four frames")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    run(parser.parse_args().snapshot)
