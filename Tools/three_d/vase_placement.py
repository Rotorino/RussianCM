"""Fit raised vase artwork to its co-located furniture and keep loose flowers clear of the foot."""
from collections import defaultdict
import math

from placement import vector

HOSTS = {"CMU3DBookcase":"shelf board","CMU3DFilingCabinet":"top cap","CMU3DRequisitionDesk":"tabletop inset"}
VASES = {"CMU3DPlanetRMCFlowerVase","CMU3DPlanetRMCFlowerVaseBlue"}
LEANING_BLUE = "CMU3DPlanetBlueVaseOverHorizonFlower"
MEMORIAL_EDGE = "CMU3DPlanetMemorialFlowerEdge"


HORIZON = "CMU3DPlanetRMCHorizonFlower"
POPPY = "CMU3DPlanetFoodPoppy"
WREATH = "CMU3DPlanetClothingHeadHatFlowerWreath"
MEDAL = "CMU3DPlanetRMCMedalBronzeService"
EMERALD = "CMU3DPlanetRMCMedalEmeraldService"
# Each offset is the flower's position in the other object's local frame.
# The last flag records which object draws above the other in stock.
FITTED = {
    "CMU3DPlanetRMCFlowerVaseBlue": (LEANING_BLUE, "RMCFlowerVaseBlue", [(HORIZON,(.082651,.495626),False)]),
    "CMU3DCMMemorialMaintainersDecorFinalCloud": (MEMORIAL_EDGE, "CMMemorial", [(HORIZON,(.725414,-.064697),True)]),
    WREATH: (WREATH+"OnFlowers", "ClothingHeadHatFlowerWreath", [(POPPY,(-.292684,.193258),False)]),
    MEDAL: (MEDAL+"OnFlowers", "RMCMedalBronzeService", [(HORIZON,(-.185668,.264558),False),(POPPY,(.338428,.114197),False)]),
    EMERALD: (EMERALD+"OnFlowers", "RMCMedalEmeraldService", [(WREATH,(-.114858,.269268),False)]),
    POPPY: (POPPY+"OnMedal", "FoodPoppy", [(EMERALD,(.275446,.084886),False),(WREATH,(.160588,.354154),False)]),
}


def select_flower_contacts(instances, library, records, defaults):
    from ground_remains_placement import at_contact
    flowers = defaultdict(list)
    candidates = []
    for item in instances:
        model = item.get("modelId")
        if model not in FITTED and model not in (HORIZON,POPPY):
            continue
        if item.get("matchKind")!="exact" or records[item["id"]]["components"].get("Sprite"):
            continue
        if model in FITTED:
            candidates.append(item)
        if model in (HORIZON,POPPY,WREATH,EMERALD):
            flowers[model].append(item)
    for item in candidates:
        model = item["modelId"]
        pose,prototype,contacts = FITTED[model]
        if item["prototype"]!=prototype or pose not in library:
            continue
        for flower,(x,y),above in contacts:
            relative_yaw = math.pi if flower == WREATH else 0
            if not any(at_contact(peer,item,(x,y),records,defaults,relative_yaw=relative_yaw,draws_after=above)
                       for peer in flowers[flower]):
                break
        else:
            item["modelId"] = pose


def rotate(x,y,yaw):
    c,s = math.cos(yaw),math.sin(yaw)
    return c*x-s*y,s*x+c*y


def apply(instances,library,records):
    hosts = defaultdict(list)
    flowers = defaultdict(list)
    horizons = defaultdict(list)
    vases = []
    for e in instances:
        if e.get("matchKind")!="exact":
            continue
        model = e.get("modelId")
        parent = records[e["id"]]["components"].get("Transform",{}).get("parent")
        if model in HOSTS:
            hosts[parent,tuple(e["position"])].append(e)
        elif model=="CMU3DPlanetFoodPoppy":
            flowers[parent].append(e)
        elif model=="CMU3DPlanetRMCHorizonFlower":
            horizons[parent].append(e)
        elif model in VASES:
            vases.append((e,parent))
    for vase,parent in vases:
        ox,oy,oz = vase.get("renderOffset",(0,0,0))
        yaw = vase.get("renderYaw",vase["yaw"])
        foot = [(vector(p["min"]),vector(p["max"])) for p in library[vase["modelId"]]["parts"]
                if p["label"].startswith("vessel") and vector(p["min"])[2]==0]
        low = [min(a[i] for a,b in foot) for i in range(2)]
        high = [max(b[i] for a,b in foot) for i in range(2)]
        if hosts.get((parent,tuple(vase["position"]))):
            for host in sorted(hosts[parent,tuple(vase["position"])],key=lambda h:h["id"]):
                if abs(math.remainder(host.get("renderYaw",host["yaw"])-yaw,math.tau))>1e-5:
                    continue
                caps = [p for p in library[host["modelId"]]["parts"] if p["label"]==HOSTS[host["modelId"]]]
                if not caps:
                    continue
                cap = max(caps,key=lambda p:vector(p["max"])[2])
                a,b = vector(cap["min"]),vector(cap["max"])
                hx,hy,hz = host.get("renderOffset",(0,0,0))
                u,v = rotate(ox-hx,oy-hy,-yaw)
                if v<0 or abs(u)>1 or v>1.5:
                    continue
                # Keep a vase already over the top at its printed location.
                # When the sprite projects past the back, seat its foot at the edge.
                px = min(b[0]-high[0],max(a[0]-low[0],u))
                py = min(b[1]-high[1],max(a[1]-low[1],v))
                dx,dy = rotate(px,py,yaw)
                vase["renderOffset"] = [hx+dx,hy+dy,hz+b[2]+.002]
                vase["support"] = dict(entity=host["id"],height=hz+b[2],method="vase on furniture")
                break
        elif not (ox or oy or oz):
            for flower in flowers[parent]:
                fx,fy,fz = flower.get("renderOffset",(0,0,0))
                dx,dy = rotate(flower["position"][0]+fx-vase["position"][0],
                               flower["position"][1]+fy-vase["position"][1],-yaw)
                if (fz or max(abs(dx),abs(dy))>1 or
                    abs(math.remainder(flower.get("renderYaw",flower["yaw"])-yaw,math.tau))>1e-5):
                    continue
                for part in library[flower["modelId"]]["parts"]:
                    if part.get("surface"):
                        continue
                    a,b = vector(part["min"]),vector(part["max"])
                    if low[0]<dx+b[0] and high[0]>dx+a[0] and low[1]<dy+b[1] and high[1]>dy+a[1]:
                        seat = (0,-(low[1]+high[1])/2)
                        if (vase["modelId"]=="CMU3DPlanetRMCFlowerVase" and
                            math.dist((dx,dy),(.291554,-.229553))<.00002):
                            for bloom in horizons[parent]:
                                if (any(bloom.get("renderOffset",())) or
                                    abs(math.remainder(bloom.get("renderYaw",bloom["yaw"])-yaw,math.tau))>1e-5):
                                    continue
                                relative = rotate(bloom["position"][0]-vase["position"][0],
                                                  bloom["position"][1]-vase["position"][1],-yaw)
                                if math.dist(relative,(-.232542,-.079192))<.00002:
                                    # Nearest half-pixel seat keeping every vase solid clear
                                    # of the two flowers and medal by at least .002 tiles.
                                    seat = (6/64,11/64)
                                    break
                        rx,ry = rotate(*seat,yaw)
                        vase["renderOffset"] = [rx,ry,oz]
                        break
                if "renderOffset" in vase and any(vase["renderOffset"][:2]):
                    break
