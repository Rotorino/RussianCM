"""Project Hunter glow texels onto earlier raised deck art in native sprite order."""
import math
from collections import defaultdict

from layout import vector


def row_parts(part, samples, size):
    left,bottom,low = vector(part["min"])
    right,top,high = vector(part["max"])
    w,h = size
    rows = defaultdict(list)
    for (x,y),height in samples.items():
        rows[y,height].append(x)
    for (y,height),columns in sorted(rows.items()):
        columns.sort()
        start = last = columns[0]
        for x in [*columns[1:],None]:
            if x == last+1:
                last = x
                continue
            u0,u1,v0,v1 = start/w,(last+1)/w,y/h,(y+1)/h
            yield {**part,"min":[left+u0*(right-left),top-v1*(top-bottom),height+.001],
                   "max":[left+u1*(right-left),top-v0*(top-bottom),height+.001+(high-low)],
                   "stainUV":[u0,v0,u1,v1]}
            start = last = x


def project(instances, models, variants, defaults):
    glows = [e for e in instances if e.get("outdoorPresentation")=="unshaded Hunter glow"]
    pelts = [e for e in instances if (e.get("modelId") or "").startswith("CMU3DPlanetCMUHunterShipPlacedObjStructurePropIceColonyTigerRug")]
    if not glows and not pelts:
        return
    decks = [e for e in instances if (e.get("modelId") or "").startswith("CMU3DHunterDeck")]
    if not decks:
        return
    from surfaces import load_surfaces
    surfaces = load_surfaces()
    def origin(e):
        return [v+d for v,d in zip(e["position"],e.get("renderOffset",(0,0,0)))]
    # The solid pelt geometry already has its saved height. A later deck's
    # translucent trim still needs its blended top face wherever the two meet.
    if pelts:
        centers = [origin(e) for e in pelts]
        fractional = {}
        for deck in decks:
            dx,dy,dz=origin(deck)
            if not any(abs(z-dz)<.5 and max(abs(x-dx),abs(y-dy))<1.51 for x,y,z in centers):
                continue
            parts=variants.get(deck.get("geometryKey"),models[deck["modelId"]]["parts"])
            for i,part in enumerate(parts):
                surface=part.get("surface")
                if not surface or part.get("surfaceAxis")!="XY":
                    continue
                if surface not in fractional:
                    fractional[surface]=any(surfaces[surface]["image"].getchannel("A").histogram()[1:128])
                if fractional[surface] and i not in deck.get("glowCoverParts",[]):
                    deck.setdefault("glowCoverParts",[]).append(i)
    for glow in glows:
        part, = models[glow["modelId"]]["parts"]
        gx,gy,gz = origin(glow)
        l,b,_ = vector(part["min"])
        r,t,plane = vector(part["max"])
        frame = surfaces[part["surface"]]["image"]
        w,h = frame.size
        paint = frame.load()
        painted = [(x,y,gx+l+(x+.5)*(r-l)/w,gy+t-(y+.5)*(t-b)/h)
                   for y in range(h) for x in range(w) if paint[x,y][3]]
        # The nonrotating HighFloorObjects glow and fake platforms have fixed
        # sprite directions. Their map Y and screen bounds decide the source order.
        glow_key = (-gy-b,glow["id"])
        raised,blocked = {},set()
        for deck in decks:
            dx,dy,dz = origin(deck)
            if abs(dx-gx)>5 or abs(dy-gy)>5 or abs(dz-gz)>.5:
                continue
            sprite = defaults.get(deck["prototype"],{}).get("Sprite",{})
            depth = sprite.get("drawdepth",sprite.get("drawDepth"))
            offset_y = float(str(sprite.get("offset","0,0")).split(",")[1])
            # Raised deck caps come from 32x32 source frames.
            earlier = depth in ("FloorTiles","FloorObjects") or (depth=="HighFloorObjects" and
                       (-(deck["position"][1]+offset_y-.5),deck["id"]) < glow_key)
            angle = deck.get("renderYaw",deck["yaw"])
            c,s = math.cos(angle),math.sin(angle)
            for index,cap in enumerate(variants.get(deck.get("geometryKey"),models[deck["modelId"]]["parts"])):
                if cap.get("surfaceAxis") != "XY" or not cap.get("surface"):
                    continue
                x0,y0,_ = vector(cap["min"])
                x1,y1,cap_z = vector(cap["max"])
                height = dz+cap_z-gz
                if height<=plane:
                    continue
                image = surfaces[cap["surface"]]["image"]
                tex = image.load()
                cover = False
                for x,y,wx,wy in painted:
                    px,py = wx-dx,wy-dy
                    q,u = c*px+s*py,-s*px+c*py
                    if not x0<=q<x1 or not y0<=u<y1:
                        continue
                    col = int((q-x0)/(x1-x0)*image.width)
                    row = min(image.height-1,int((y1-u)/(y1-y0)*image.height))
                    alpha = tex[col,row][3]
                    if not alpha:
                        continue
                    if earlier:
                        raised[x,y] = max(raised.get((x,y),0),height)
                    else:
                        blocked.add((x,y))
                        cover |= alpha < 128
                if cover and index not in deck.get("glowCoverParts",[]):
                    deck.setdefault("glowCoverParts",[]).append(index)
        for point in blocked:
            raised.pop(point,None)
        if raised:
            key = f'{glow["modelId"]}:deck:{glow["id"]}'
            variants[key] = [part,*row_parts(part,raised,(w,h))]
            glow["geometryKey"] = key
