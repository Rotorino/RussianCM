"""Allocate coincident FloorTiles grates to consecutive depth bands in stock order."""
from collections import defaultdict
from placement import map_allocation_order, vector

MODELS = {
    "CMU3DMetalCatwalk", "CMU3DPrisonCatwalk", "CMU3DHybrisaElevatorGrate",
    "CMU3DHybrisaLatticeCatwalk", "CMU3DStrataCatwalk", "CMU3DColonyGratingRMCGrate",
}


def fit_grates(instances, library, records, variants):
    groups = defaultdict(list)
    for item in instances:
        if item.get("matchKind") != "exact" or item.get("modelId") not in MODELS:
            continue
        tr = records[item["id"]]["components"]["Transform"]
        groups[tr.get("parent"),tuple(item["position"]),item.get("elevation",0)].append(item)
    stacks = [row for row in groups.values() if len(row) > 1]
    if not stacks:
        return
    order = map_allocation_order(records,{e["id"] for row in stacks for e in row})
    for row in stacks:
        sources = [variants.get(e.get("geometryKey"),library[e["modelId"]]["parts"]) for e in row]
        # Keep the original highest support face. The deck overlay ends at 0.006.
        high = max(vector(p["max"])[2] for parts in sources for p in parts)
        span = (high - .007) / len(row)
        if span <= 0:
            continue
        for rank,(e,parts) in enumerate(sorted(zip(row,sources),key=lambda pair:order[pair[0]["id"]])):
            key = f"{e.get('geometryKey') or e['modelId']}/deck/{high:.6f}/{rank}/{len(row)}"
            if key not in variants:
                bottom = min(vector(p["min"])[2] for p in parts)
                top = max(vector(p["max"])[2] for p in parts)
                scale = span / (top - bottom)
                pieces = []
                for p in parts:
                    lo,hi = list(vector(p["min"])),list(vector(p["max"]))
                    lo[2] = .007 + rank * span + (lo[2]-bottom)*scale
                    hi[2] = .007 + rank * span + (hi[2]-bottom)*scale
                    pieces.append(dict(p,min=lo,max=hi))
                variants[key] = pieces
            e["geometryKey"] = key
