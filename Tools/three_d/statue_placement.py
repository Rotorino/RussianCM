"""Join co-located pinned statues to the printed cap of their Hunter pedestal."""
from placement import part_surface, vector


def apply(instances, library, records):
    def location(entity):
        return records[entity["id"]]["components"].get("Transform", {}).get("parent"), tuple(entity["position"])

    pedestals = {}
    statues = []
    for e in instances:
        if e.get("matchKind") != "exact":
            continue
        if e.get("modelId") in ("CMU3DPlanetHunterStatuePedestal", "CMU3DPlanetColossalStatuePedestal"):
            pedestals[location(e)] = e
        elif (e.get("modelId") or "").startswith(("CMU3DPlanetCMUHunterShipPlacedCMUYautjaStructureAncientsmallstatue",
                                                  "CMU3DPlanetColossalWarrior")):
            statues.append(e)
    for statue in statues:
        pedestal = pedestals.get(location(statue))
        colossal = statue["modelId"].startswith("CMU3DPlanetColossalWarrior")
        if not pedestal or colossal != (pedestal["modelId"] == "CMU3DPlanetColossalStatuePedestal"):
            continue
        cap = part_surface(library[pedestal["modelId"]], "Central cap")
        feet = [(vector(p["min"]),vector(p["max"])) for p in library[statue["modelId"]]["parts"]
                if p["label"] == "Carved stone" and vector(p["min"])[2] == 0]
        if not cap or not feet:
            continue
        offset = pedestal["renderOffset"]
        height = cap[1][2] + offset[2]
        # In the source oblique view, a sprite row projects along y+z.
        # Preserve the baseline of the original 32- or 112-pixel frame.
        preferred = list(vector(library[statue["modelId"]]["sourceSpriteOffset"]))
        preferred[1] -= (1.75 if colossal else .5) + height
        contact = []
        for i in (0,1):
            lo = offset[i]+cap[0][i]-min(a[i] for a,b in feet)
            hi = offset[i]+cap[1][i]-max(b[i] for a,b in feet)
            if lo > hi:
                break
            contact.append(min(hi,max(lo,preferred[i])))
        if len(contact) == 2:
            statue["renderOffset"] = [*contact, height+.002]
            statue["support"] = dict(entity=pedestal["id"], height=height, method="statue pedestal")
