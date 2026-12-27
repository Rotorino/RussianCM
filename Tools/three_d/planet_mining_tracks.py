"""Track artwork and local ordering for the saved mining RSI."""
from collections import defaultdict

RSI = "CMU14/Bosenmori/Exact/44a56e13e3d8f9a708e3.rsi"
PREFIX = "CMU3DPlanetMiningTrack"
SHIVA = "CMU3DInheritedStructureCMCatwalkShivaCloud"


def select_track(instance, override, library):
    name = PREFIX+"South"
    if (instance.get("modelId") == "CMU3DMetalCatwalk" and name in library and
            (override.get("sprite") or "").removeprefix("/Textures/") == RSI and
            override.get("state") == "source" and not override.get("layers")):
        instance.update(modelId=name,candidateModelIds=[name],referenceState="source")


def order_tracks(instances, records):
    from placement import map_allocation_order
    groups = defaultdict(list)
    for e in instances:
        key = e.get("modelId") or ""
        if key != SHIVA and not key.startswith(PREFIX):
            continue
        parent = records[e["id"]]["components"]["Transform"].get("parent")
        groups[parent,tuple(e["position"]),e.get("elevation",0)].append(e)
    stacks = [group for group in groups.values() if len(group) > 1 and
              any(e["modelId"].startswith(PREFIX) for e in group)]
    if not stacks:
        return
    order = map_allocation_order(records, {e["id"] for g in stacks for e in g})
    for group in stacks:
        top = .007
        for e in sorted(group,key=lambda item:order[item["id"]]):
            if e["modelId"] == SHIVA:
                top = .035
                continue
            if top > .007:
                x,y,z = e.get("renderOffset",(0,0,0))
                e["renderOffset"] = [x,y,z+top-.007]
            top += .010
