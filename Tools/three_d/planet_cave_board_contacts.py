"""Project overlapping floor litter onto loose timber at the saved sprite pivot."""
import math
from collections import defaultdict

from layout import vector
from planet_hunter_glow_projection import row_parts


def project_litter(instances, models, variants):
    boards=defaultdict(list)
    litter=[]
    for entity in instances:
        model_id=entity.get("modelId") or ""
        if model_id in ("CMU3DPlanetCaveFloorBoard7","CMU3DPlanetCaveFloorBoard12"):
            boards[tuple(entity["position"])].append(entity)
        elif model_id.startswith("CMU3DDecorFloorPaper2") or model_id=="CMU3DPlanetDecorFloorFood2":
            litter.append(entity)
    if not boards or not litter:
        return
    from surfaces import load_surfaces
    art=load_surfaces()
    for item in litter:
        supports=boards.get(tuple(item["position"]),[])
        if not supports or any(item.get("renderOffset",())):
            continue
        surfaces=[]
        for board in supports:
            if any(board.get("renderOffset",())):
                continue
            for part in models[board["modelId"]]["parts"]:
                if part.get("surfaceAxis")=="XY" and part.get("surface"):
                    surfaces.append((vector(part["min"]),vector(part["max"]),art[part["surface"]]["image"]))
        model=models[item["modelId"]]
        parts=variants.get(item.get("geometryKey"),model["parts"])
        if item["modelId"]=="CMU3DPlanetDecorFloorFood2":
            # The first-person contact pass draws the original 32x48 floor
            # sprite across the wood. Reassemble its source skins at that pivot.
            skins=[]
            for part in parts:
                if part.get("surfaceAxis")=="XY" and part.get("surface"):
                    skins.append({**part,"min":[*vector(part["min"])[:2],.009],
                                  "max":[*vector(part["max"])[:2],.010]})
            parts=skins
        angle=item.get("renderYaw",item["yaw"])
        c,s=math.cos(angle),math.sin(angle)
        extra=[]
        for part in parts:
            if part.get("surfaceAxis")!="XY" or not part.get("surface"):
                continue
            image=art[part["surface"]]["image"]
            l,b,_=vector(part["min"])
            r,t,plane=vector(part["max"])
            samples={}
            for y in range(image.height):
                for x in range(image.width):
                    if not image.getpixel((x,y))[3]:
                        continue
                    u=l+(x+.5)*(r-l)/image.width
                    v=t-(y+.5)*(t-b)/image.height
                    px,py=c*u-s*v,s*u+c*v
                    for (x0,y0,_),(x1,y1,z),skin in surfaces:
                        if z<=plane or not (x0<=px<x1 and y0<py<=y1):
                            continue
                        col=int((px-x0)*skin.width/(x1-x0))
                        row=int((y1-py)*skin.height/(y1-y0))
                        if skin.getpixel((col,row))[3]:
                            samples[x,y]=max(z,samples.get((x,y),0))
            extra.extend(row_parts(part,samples,image.size))
        if extra:
            key=f'{item["modelId"]}/cave-boards/{item["id"]}'
            variants[key]=[*parts,*extra]
            item["geometryKey"]=key
            item["outdoorPresentation"]="floor litter on timber"
