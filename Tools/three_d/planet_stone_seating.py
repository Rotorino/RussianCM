"""Seat temple props on their actual carved ledges while preserving the stock projection."""
from math import floor
from placement import vector

SOUTH = "CMU3DPlanetPlatformEngineerStone0"
NORTH = "CMU3DPlanetPlatformEngineerStone1"
# The foot of the vessel meets the cap, the banner stays meet the second
# band and the torn hem just clears the lowest riser. Units are tiles.
MOUNTS = {
    "CMU3DPlanetTempleVessel1Pose0": (SOUTH,0,.19),
    "CMU3DPlanetTempleSmallRuinbanner1": (NORTH,9/32,.16),
    "CMU3DPlanetTempleOldRuinbanner2": (NORTH,16/32,.04),
}


def fit_stone_edges(instances, library, records):
    if SOUTH not in library and NORTH not in library:
        return
    supports,props = set(),[]
    for item in instances:
        model = item.get("modelId")
        if model not in (SOUTH,NORTH) and model not in MOUNTS:
            continue
        if item.get("matchKind")!="exact" or item.get("renderYaw",item.get("yaw",0))!=0:
            continue
        tr = records[item["id"]]["components"]["Transform"]
        grid = tr.get("parent")
        if not grid:
            continue
        x,y = vector(tr.get("pos","0,0"))
        if model in (SOUTH,NORTH):
            supports.add((grid,model,x,y))
        else:
            edge,dy,rise = MOUNTS[model]
            center = floor(x)+.5
            if abs(x-center)<=2/32:
                props.append((item,(grid,edge,center,y-dy),rise))
    for item,key,rise in props:
        if key in supports:
            x,y,z = item.get("renderOffset",(0,0,0))
            item["renderOffset"] = [x,round(y-rise,6),round(z+rise,6)]
