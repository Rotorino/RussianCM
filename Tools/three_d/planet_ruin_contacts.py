"""Select the broken shaft resting against a stump using saved grid contacts."""
import math

from placement import vector

SHAFT = "CMU3DPlanetRuinsPillarsFallenLongPose0"
STUMP = "CMU3DPlanetRuinsPillarsFallenDamagedPose0"
LEANING = "CMU3DPlanetRuinsLeaningShaft"


def fit_ruins(instances, records, defaults, library, hidden, normalize_tint):
    if LEANING not in library:
        return
    stumps,shafts = set(),[]
    for item in instances:
        model = item.get("modelId")
        if model not in (SHAFT,STUMP) or item.get("matchKind")!="exact" or item["id"] in hidden:
            continue
        components = records[item["id"]]["components"]
        inherited = defaults.get(item["prototype"],{})
        tr = components.get("Transform",{})
        grid = tr.get("parent")
        if not grid:
            continue
        x,y = vector(tr.get("pos","0,0"))
        if model==STUMP:
            sprite = {**inherited.get("Sprite",{}),**components.get("Sprite",{})}
            anchored = tr.get("anchored",inherited.get("Transform",{}).get("anchored",True))
            tint = normalize_tint(sprite.get("color","#FFFFFF"))
            if anchored and sprite.get("visible",True) and not (len(tint)==9 and tint.endswith("00")):
                stumps.add((grid,x,y))
        else:
            angle = float(str(tr.get("rot","0")).split()[0])
            if abs(math.remainder(angle-math.pi,math.tau))<1e-5:
                shafts.append((item,(grid,x-1,y)))
    for item,point in shafts:
        if point in stumps:
            item.update(modelId=LEANING,candidateModelIds=[LEANING])
