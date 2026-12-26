"""Clip saved WallTops artwork against the actual horizontal crown parts in a region."""
import math
from collections import defaultdict
from functools import lru_cache

from layout import vector


def coincident_groups(stains):
    groups = defaultdict(list)
    for e in stains:
        if e.get("outdoorPresentation") != "saved blood stain" or e.get("geometryKey"):
            continue
        groups[(e.get("level",0),tuple(e["position"]),tuple(e.get("renderOffset",(0,0,0))),
                e.get("renderYaw",e["yaw"]))].append(e)
    # These source frames share the same WallTops depth and 64x96 pivot. Their
    # projected screen bounds coincide at these saved cardinal poses.
    return [sorted(group,key=lambda e:(e.get("stainRenderOrder",0),e["id"]))
            for group in groups.values() if len(group)>1]


def portable_stain_layers(selected, library):
    from build_models import reference_frame
    from PIL import Image
    keys, composites = {}, {}
    for group in coincident_groups(selected):
        frame = Image.new("RGBA",(64,96))
        ids = []
        for entity in group:
            source, _ = reference_frame(library[entity["modelId"]], {})
            assert source.size == frame.size
            frame.alpha_composite(source)
            key = entity.get("sceneKey",entity["id"])
            ids.append(key)
            keys[key] = "$coincident-stain-layer"
        key = "$composed-stain/" + str(ids[-1])
        keys[ids[-1]] = key
        composites[key] = (frame, ids)
    return keys, composites


@lru_cache(maxsize=2)
def remains_pixels(rsi, state):
    from build_models import resource_file
    from PIL import Image
    with Image.open(resource_file(rsi)/(state+".png")) as sheet:
        alpha = sheet.convert("RGBA").getchannel("A")
        assert alpha.size == (32,32)
        return [((x+.5)/32-.5,.5-(y+.5)/32) for y in range(32) for x in range(32) if alpha.getpixel((x,y))]


def tread_touches_paint(pixels, cx, cy, hw, hh, angle):
    # Rectangle intersection on both sets of axes, including partial edge texels.
    c,s = math.cos(angle),math.sin(angle)
    pixel = 1/64
    for x,y in pixels:
        dx,dy = x-cx,y-cy
        if (abs(dx) < abs(c)*hw+abs(s)*hh+pixel and abs(dy) < abs(s)*hw+abs(c)*hh+pixel and
            abs(c*dx+s*dy) < hw+pixel*(abs(c)+abs(s)) and abs(c*dy-s*dx) < hh+pixel*(abs(c)+abs(s))):
            return True
    return False


def project(instances, models, variants, defaults, records, source_art):
    stains = [e for e in instances if e.get("outdoorPresentation") in ("saved blood stain", "saved wall artwork")]
    remains = [e for e in instances if e["prototype"] in
               ("CMUYautjaHumanButcheredRemains","CMUYautjaXenoButcheredRemains") and e.get("modelId") in models]
    if not stains and not remains:
        return
    walls = []
    stairs = []
    for e in instances:
        if e.get("modelId") not in models:
            continue
        smooth = {**defaults.get(e["prototype"], {}).get("IconSmooth", {}),
                  **records.get(e["id"], {}).get("components", {}).get("IconSmooth", {})}
        if ((smooth.get("key") == "walls" and smooth.get("enabled", True)) or
                e["prototype"] in ("RMCWeyaWallStandard79", "RMCWeyaWindow103")):
            walls.append(e)
        if e["prototype"] == "RMCHybrisaStairsPerspective":
            stairs.append(e)
    for stain in remains:
        model = models[stain["modelId"]]
        source, = model["parts"]
        floor_low, floor_high = vector(source["min"])[2], vector(source["max"])[2]
        paint = remains_pixels(model["referenceRsi"],model["referenceState"])
        projected = [source]
        sx,sy,sz = [a+b for a,b in zip(stain["position"],stain.get("renderOffset",(0,0,0)))]
        yaw = stain.get("renderYaw",stain["yaw"])
        for stair in stairs:
            x,y,z = [a+b for a,b in zip(stair["position"],stair.get("renderOffset",(0,0,0)))]
            if max(abs(x-sx),abs(y-sy)) >= 1.5 or abs(z-sz) >= 1:
                continue
            dx = math.cos(yaw)*(x-sx) + math.sin(yaw)*(y-sy)
            dy = math.cos(yaw)*(y-sy) - math.sin(yaw)*(x-sx)
            angle = stair.get("renderYaw",stair["yaw"]) - yaw
            for part in variants.get(stair.get("geometryKey"),models[stair["modelId"]]["parts"]):
                if part.get("surfaceAxis") != "XY" or not part.get("surface"):
                    continue
                l,b,_ = vector(part["min"])
                r,t,h = vector(part["max"])
                hw,hh = (r-l)/2,(t-b)/2
                cx = dx + math.cos(angle)*(l+hw) - math.sin(angle)*(b+hh)
                cy = dy + math.sin(angle)*(l+hw) + math.cos(angle)*(b+hh)
                height = h+z-sz
                if height <= 0 or not tread_touches_paint(paint,cx,cy,hw,hh,angle):
                    continue
                projected.append({**source,"min":[cx-hw,cy-hh,height+floor_low],
                                  "max":[cx+hw,cy+hh,height+floor_high],"yaw":math.degrees(angle),
                                  "treadUV":[.5+cx,.5-cy,2*hw,2*hh,angle]})
        if len(projected)>1:
            key = f'{stain["modelId"]}:treads:{stain["id"]}'
            variants[key] = projected
            stain["geometryKey"] = key
    for stain in stains:
        yaw = stain.get("renderYaw", stain["yaw"])
        c, s = math.cos(yaw), math.sin(yaw)
        def origin(e):
            return [a+b for a,b in zip(e["position"], e.get("renderOffset", (0,0,0)))]
        x, y, z = origin(stain)
        crowns = []
        for wall in walls:
            wx, wy, wz = origin(wall)
            if abs(wx-x)>3 or abs(wy-y)>3 or abs(wz-z)>=3:
                continue
            angle = wall.get("renderYaw", wall["yaw"]) - yaw
            turn = round(angle/(math.pi/2))
            if abs(angle-turn*math.pi/2)>1e-6:
                continue
            co, si = (1,0,-1,0)[turn%4], (0,1,0,-1)[turn%4]
            dx, dy = c*(wx-x)+s*(wy-y), -s*(wx-x)+c*(wy-y)
            for part in variants.get(wall.get("geometryKey"), models[wall["modelId"]]["parts"]):
                if part.get("surfaceAxis") != "XY" or not part.get("surface") or part.get("shape","Box") != "Box" or part.get("yaw") or part.get("pitch"):
                    continue
                l,b,_ = vector(part["min"])
                r,t,h = vector(part["max"])
                height = wz+h-z
                if not 0 < height < 3:
                    continue
                xx = [dx+co*l-si*b, dx+co*r-si*t]
                yy = [dy+si*l+co*b, dy+si*r+co*t]
                crowns.append((min(xx),min(yy),max(xx),max(yy),height))
        if not crowns:
            continue
        projected = []
        raised = False
        for part in models[stain["modelId"]]["parts"]:
            l,b,lo = vector(part["min"])
            r,t,hi = vector(part["max"])
            touches = [q for q in crowns if q[0]<r and q[2]>l and q[1]<t and q[3]>b]
            xs = sorted({l,r,*[v for q in touches for v in (q[0],q[2]) if l<v<r]})
            ys = sorted({b,t,*[v for q in touches for v in (q[1],q[3]) if b<v<t]})
            for x0,x1 in zip(xs,xs[1:]):
                for y0,y1 in zip(ys,ys[1:]):
                    if min(x1-x0,y1-y0)<1e-8:
                        continue
                    px,py = (x0+x1)/2,(y0+y1)/2
                    h = max((q[4] for q in touches if q[0]<=px<=q[2] and q[1]<=py<=q[3]), default=0)
                    raised |= h>0
                    projected.append({**part,"min":[x0,y0,lo+h],"max":[x1,y1,hi+h],
                        "stainUV":[(x0-l)/(r-l),(t-y1)/(t-b),(x1-l)/(r-l),(t-y0)/(t-b)]})
        if raised:
            key = f'{stain["modelId"]}:crown:{stain["id"]}'
            variants[key] = projected
            stain["geometryKey"] = key
    for stain in stains:
        sprite = {**defaults.get(stain["prototype"],{}).get("Sprite",{}),
                  **records.get(stain["id"],{}).get("components",{}).get("Sprite",{})}
        if sprite.get("renderOrder"):
            stain["stainRenderOrder"] = sprite["renderOrder"]
    for group in coincident_groups(stains):
        from hashlib import sha256
        from planet_tile_edges import data_url
        _, composites = portable_stain_layers(group, models)
        frame, _ = next(iter(composites.values()))
        key = "stain:" + sha256(frame.tobytes()).hexdigest()
        source_art[key] = {"size":list(frame.size), "textureUrl":data_url(frame)}
        for rank, stain in enumerate(group):
            stain["stainStackRank"] = rank
            stain["stainStackSize"] = len(group)
            stain["stainComposite"] = key
