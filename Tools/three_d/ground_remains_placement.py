"""Seat small terrain remains on the painted furniture and grating below their footprint."""
import math

from placement import vector
from cut_flower_placement import source_order
from sprite_states import vector2


HOSTS = {"CMU3DBed", "CMU3DStool", "CMU3DInheritedStructureCMCatwalkShivaCloud"}
REMAINS = {"CMU3DPlanetAsh", "CMU3DPlanetRMCParasiteProp"}
STONE_ASH = "CMU3DPlanetAshWestStoneLip"
WALL_PARASITE = "CMU3DPlanetRMCParasitePropMetalWallFoot"
HATCHET_ON_REMAINS = "CMU3DPlanetHatchetOnRemains"


def at_contact(item, host, offset, records, defaults, *, relative_yaw=0, draws_after=True):
    if records[item["id"]]["components"]["Transform"]["parent"] != records[host["id"]]["components"]["Transform"]["parent"]:
        return False
    yaw = host.get("renderYaw", host["yaw"])
    if abs(math.remainder(item.get("renderYaw", item["yaw"])-yaw-relative_yaw, math.tau)) > .00001:
        return False
    dx, dy = (a-b for a,b in zip(item["position"][:2], host["position"][:2]))
    x = dx*math.cos(yaw) + dy*math.sin(yaw)
    y = dy*math.cos(yaw) - dx*math.sin(yaw)
    if abs(x-offset[0]) >= .00002 or abs(y-offset[1]) >= .00002:
        return False
    host_order = source_order(host,sprite(host,records,defaults))
    item_order = source_order(item,sprite(item,records,defaults))
    return item_order > host_order if draws_after else item_order < host_order


def select_wall_parasite(instances, library, records, defaults):
    parasites = [e for e in instances if e.get("modelId") == "CMU3DPlanetRMCParasiteProp" and e.get("matchKind") == "exact"]
    if not parasites or WALL_PARASITE not in library:
        return
    walls = [e for e in instances if e.get("modelId") == "CMU3DMetalStructuralWall" and e.get("matchKind") == "exact"
             and e.get("connectionMask") == 0 and not records[e["id"]]["components"].get("Sprite")]
    for item in parasites:
        if any(at_contact(item,wall,(.67651,.26151),records,defaults) for wall in walls):
            item["modelId"] = WALL_PARASITE

    wrapped = [e for e in parasites if e["modelId"] == WALL_PARASITE and not records[e["id"]]["components"].get("Sprite")]
    if not wrapped or HATCHET_ON_REMAINS not in library:
        return
    for tool in instances:
        if tool.get("modelId") == "CMU3DLooseHatchet" and tool.get("matchKind") == "exact" and any(
                at_contact(tool,host,(.096807,-.127454),records,defaults) for host in wrapped):
            tool["modelId"] = HATCHET_ON_REMAINS


def sprite(item, records, defaults):
    return {"drawdepth":0, **defaults[item["prototype"]]["Sprite"], **records[item["id"]]["components"].get("Sprite", {})}


def select_stone_ash(instances, library, records, defaults):
    if STONE_ASH not in library:
        return
    def pivot(item):
        return records[item["id"]]["components"]["Transform"].get("parent"), tuple(item["position"])

    caps = {pivot(item):item for item in instances if item.get("matchKind") == "exact" and
            item.get("modelId") == "CMU3DColonyPlatformRMCPlatformHybrisaStone"}
    if not caps:
        return
    for ash in instances:
        if ash.get("matchKind") != "exact" or ash.get("modelId") != "CMU3DPlanetAsh":
            continue
        cap = caps.get(pivot(ash))
        if cap is None:
            continue
        cap_sprite = sprite(cap,records,defaults)
        if (cap_sprite.get("state") != "stone" or "layers" in records[cap["id"]]["components"].get("Sprite", {}) or
                vector2(cap_sprite.get("offset",(0,0))) != (0,0) or vector2(cap_sprite.get("scale",(1,1))) != (1,1) or
                source_order(cap,cap_sprite) >= source_order(ash,sprite(ash,records,defaults))):
            continue
        delta = cap.get("renderYaw",cap["yaw"]) - ash.get("renderYaw",ash["yaw"])
        if abs(math.remainder(delta + math.pi/2, math.tau)) < .00001:
            ash["modelId"] = STONE_ASH


def apply(instances, library, records, defaults):
    hosts = [e for e in instances if e.get("modelId") in HOSTS and e.get("matchKind") == "exact"]
    # CMU14 - Shiva grate clearance
    # A saved puddle is a single floor plane. Keep its full footprint above
    # a coincident Shiva grate when stock sprite ordering puts it on top.
    grates = {(records[h["id"]]["components"]["Transform"].get("parent"), tuple(h["position"])): h
              for h in hosts if h["modelId"] == "CMU3DInheritedStructureCMCatwalkShivaCloud"}
    for item in instances:
        if grates and (item.get("modelId") or "").startswith("CMU3DPlanetSavedPuddle") and item.get("matchKind") == "exact":
            parent = records[item["id"]]["components"]["Transform"].get("parent")
            host = grates.get((parent, tuple(item["position"])))
            if host and source_order(host, sprite(host, records, defaults)) < source_order(item, sprite(item, records, defaults)):
                top = max(vector(part["max"])[2] for part in library[host["modelId"]]["parts"])
                face = max(vector(part["max"])[2] for part in library[item["modelId"]]["parts"])
                dx, dy, dz = item.get("renderOffset", (0, 0, 0))
                item["renderOffset"] = [dx, dy, max(dz, round(top + .002 - face, 6))]
                item["support"] = dict(entity=host["id"], height=top, method="Shiva grate")
        if item.get("modelId") not in REMAINS or item.get("matchKind") != "exact":
            continue
        transform = records[item["id"]]["components"]["Transform"]
        offset = item.get("renderOffset", [0, 0, 0])
        for host in hosts:
            if records[host["id"]]["components"]["Transform"].get("parent") != transform.get("parent"):
                continue
            hx, hy, hz = host.get("renderOffset", [0, 0, 0])
            dx = item["position"][0] + offset[0] - host["position"][0] - hx
            dy = item["position"][1] + offset[1] - host["position"][1] - hy
            if dx*dx + dy*dy > .5**2:
                continue
            if source_order(host,sprite(host,records,defaults)) >= source_order(item,sprite(item,records,defaults)):
                continue
            yaw = host.get("renderYaw", host["yaw"])
            c, s = math.cos(yaw), math.sin(yaw)
            x, y = c*dx+s*dy, c*dy-s*dx
            angle = item.get("renderYaw", item["yaw"]) - yaw
            c, s = math.cos(angle), math.sin(angle)
            faces = [(vector(p["min"]), vector(p["max"])) for p in library[host["modelId"]]["parts"]]
            for part in library[item["modelId"]]["parts"]:
                lo, hi = vector(part["min"]), vector(part["max"])
                if abs(lo[2]) > .00001:
                    continue
                # Each modeled column is one source pixel wide and one or more pixels deep.
                count = max(1, round((hi[1]-lo[1])*32))
                u = (lo[0]+hi[0])/2
                for row in range(count):
                    v = lo[1] + (row+.5)*(hi[1]-lo[1])/count
                    px, py = x+c*u-s*v, y+s*u+c*v
                    for low, high in faces:
                        height = round(hz+high[2]+.002, 6)
                        if height > offset[2] and low[0] <= px <= high[0] and low[1] <= py <= high[1]:
                            offset = [*offset[:2], height]
                            item["renderOffset"] = offset
                            item["support"] = dict(entity=host["id"], height=round(height-.002, 6),
                                                   method="painted ground remains footprint")
