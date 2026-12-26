"""Replay storage drum source colors and contacts in focused regional and whole-scene exports."""
import argparse
from pathlib import Path
from collections import Counter
import json

import numpy as np
from PIL import Image

import build_models as bm
from author_planet_storage_drums import ENTRIES
from planet_placed_glb_check import placed_meshes

def source_faces():
    return {
        "CMU3DPlanetStorageDrum"+color: np.asarray(
            Image.open(bm.resource_file(rsi)/(state+".png")).convert("RGBA"))
        for _, rsi, state, color in ENTRIES
    }


def prove(name, node, trace, frames):
    reference = frames[name].reshape(-1,4)
    y,x = np.mgrid[:32,:32]
    # Stay off triangle edges. The two unused bottom rows are below the foot.
    rays = np.column_stack(((x.ravel()+.503-16)/32, (30-y.ravel()-.495)/32))
    height, color = trace(node, rays, front=True, srgb_factors=True)
    mask = reference[:,3]>0
    assert np.array_equal(mask, np.isfinite(height)), name
    assert np.array_equal(color[mask], reference[mask]), name
    return int(mask.sum())


def contacts(uid, node, roots, trace):
    y,x = np.mgrid[:64,:64]
    plan = np.column_stack(((x.ravel()+.51-32)/64, (y.ravel()+.497-32)/64))
    high,_ = trace(node, plan, highest=True)
    low,_ = trace(node, plan, lowest=True)
    valid = np.isfinite(high)
    for other, peer in roots.items():
        dx,dy,dz = np.subtract(node["translation"], peer["translation"])
        if other==uid or max(abs(dx),abs(dz))>1.4:
            continue
        rays = plan[valid]+[dx,dz]
        top,_ = trace(peer, rays, highest=True)
        bottom,_ = trace(peer, rays, lowest=True)
        hit = (top>low[valid]+dy+.0001) & (bottom<high[valid]+dy-.0001)
        if not hit.any():
            continue
        shell, neighbor = [], []
        trace(node, plan[valid][hit], highest=True, box_intervals=shell)
        try:
            trace(peer, rays[hit], highest=True, box_intervals=neighbor)
        except AssertionError as error:
            if str(error) not in ("Box intervals require indexed cuboids", "Expected a separate cuboid"):
                raise
            neighbor = [(bottom[hit], top[hit])]
        inside = np.zeros(int(hit.sum()), bool)
        for lo,hi in shell:
            if np.isfinite(lo).any():
                for pl,ph in neighbor:
                    inside |= (ph>lo+dy+.0001) & (pl<hi+dy-.0001)
        if inside.any():
            yield other, int(inside.sum())


def verify(files, standalone):
    frames = source_faces()
    for mid in frames:
        roots,tr=placed_meshes(standalone/(mid+'.glb'),standalone=True)
        prove(mid,roots[None],tr,frames)
    expected = Counter()
    inventory = json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    for path,record in {m["path"]:m for m in inventory["maps"]}.items():
        for proto,_,_,finish in ENTRIES:
            n = record["prototypeCounts"].get(proto,0)
            if n:
                for mode in ("False","True"):
                    expected[(Path(path).stem+"-"+mode+".glb","CMU3DPlanetStorageDrum"+finish)] += n
    assert expected
    reports = []
    for file in files:
        roots, trace = placed_meshes(file)
        for uid, node in roots.items():
            mid = node["extras"]["modelId"]
            if mid not in frames:
                continue
            pixels = prove(mid, node, trace, frames)
            hits = list(contacts(uid, node, roots, trace))
            reports.append(dict(file=file.name, uid=uid, model=mid, pixels=pixels, contacts=hits))
    assert Counter((r["file"],r["model"]) for r in reports) == expected
    failures = [r for r in reports if r["contacts"]]
    assert not failures, failures
    return reports


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Focused GLBs named MapStem-False.glb and MapStem-True.glb")
    parser.add_argument("--standalone", type=Path, default=bm.OUTPUT)
    args = parser.parse_args()
    rows = verify(sorted(args.folder.glob("*.glb")), args.standalone)
    print(len(rows), "placements,", sum(r["pixels"] for r in rows), "painted texels")
