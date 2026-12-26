"""Sample saved unmasked plant lights in linear color space."""
# CMU14 prior: """Saved unmasked Charon lamps. Evaluate the two source colors in linear light."""
import base64
import math

import numpy as np

from planet_glow_lighting import visibility


PREFIX = "CMUCharonsCrucibleFloraAlien"
LAMPS = {PREFIX+kind+str(i): color for kind,count,color in (
    ("ChilliBush",4,"#00f4ff"), ("RedBulb",6,"#794aa4")) for i in range(1,count+1)}
# CMU14 - four saved pots have the cyan lamp component. Ordinary pots have none.
LAMPS["CMPottedPlant20"] = "#00f4ff"
# CMU14 - shorter unmasked sources share the broad phase with Charon lamps.
SHORT_LAMPS = {"RMCAlienBush1": "#ffffff", "PottedPlantBioluminscent": "#2cb2e8"}
LAMPS.update(SHORT_LAMPS)
REACH = math.sqrt(2.5**2-1)


def valid_lamp(proto, light):
    # CMU14 prior: return (proto in LAMPS and not light.get("lightMask") and float(light.get("radius",0)) == 2.5
    radius = 2.0 if proto in SHORT_LAMPS else 2.5
    return (proto in LAMPS and not light.get("lightMask") and float(light.get("radius",0)) == radius
            # CMU14 prior: and str(light.get("color","")).lower() in (LAMPS[proto], LAMPS[proto]+"ff")
            and str(light.get("color","#ffffff")).lower() in (LAMPS[proto], LAMPS[proto]+"ff")
            and float(light.get("falloff",6.8)) == 6.8 and float(light.get("curveFactor",0)) == 0
            and float(light.get("softness",1)) == 1)


def sample(buckets, root, x, y):
    x,y = np.broadcast_arrays(x,y)
    rgb = np.zeros(x.shape+(3,))
    for i in range(math.floor((x.min()-REACH)/4),math.floor((x.max()+REACH)/4)+1):
        for j in range(math.floor((y.min()-REACH)/4),math.floor((y.max()+REACH)/4)+1):
            for src in buckets.get((root,i,j),()):
                dx,dy = x-src["x"],y-src["y"]
                r2 = dx*dx+dy*dy
                # CMU14 prior: if not np.any(r2 < REACH**2):
                radius = src.get("radius", 2.5)
                if not np.any(r2 < radius*radius-1):
                    continue
                # CMU14 prior: s = np.minimum(np.sqrt(1+r2)/2.5,1)
                s = np.minimum(np.sqrt(1+r2)/radius,1)
                dose = src["energy"]*(1-s*s)**2/(1+6.8*s)
                if src["edges"]:
                    dose *= visibility(dx,dy,src["edges"],True)
                color = np.array(list(bytes.fromhex(src["color"][1:]))) / 255
                linear = np.where(color<=.04045,color/12.92,((color+.055)/1.055)**2.4)
                rgb += dose[...,None]*linear
    return rgb


def light_plants(instances, library, transforms, buckets):
    yy,xx = np.mgrid[:32,:32]
    ty,tx = np.mgrid[:128,:96]
    for item in instances:
        model = (library or {}).get(item.get("modelId"))
        if not model or item.get("matchKind") != "exact":
            continue
        if (model["id"].startswith("CMU3DPlanetAshrose") and
                item["prototype"].startswith("CMUCharonsCrucibleFloraTreeAlienTree") and not item.get("renderYaw")):
            from placement import vector
            # Project the full Overdoors sprite onto the stock light buffer at offset (0,1.5).
            x,y,_,root = transforms.resolve(item["id"])
            rgb = sample(buckets,root,x+(tx-47.5)/32,y+(111.5-ty)/32)
            peak = float(rgb.max())
            if peak > 0:
                rects = {}
                for part in model["parts"]:
                    left,_,bottom = vector(part["min"])
                    right,_,top = vector(part["max"])
                    rects[part["label"]] = (round(48+32*left),round(128-32*top),
                                            round(48+32*right),round(128-32*bottom))
                raw = np.rint(rgb*(65535/peak)).astype("<u2").tobytes()
                item["glowshroomReceiver"] = dict(peak=peak,samples=base64.b64encode(raw).decode(),
                                                   sourceRects=rects,radialRGB=True,width=96,height=128)
            continue
        if (item["prototype"].startswith(("CMUPlatformLava","CMUPlatformCornerLava"))
                and model["id"].startswith("CMU3DPlanetPlatform") and
                abs(math.remainder(item["renderYaw"],math.tau)) < 1e-5):
            from placement import vector
            x,y,_,root = transforms.resolve(item["id"])
            rgb = sample(buckets,root,x+(xx-15.5)/32,y+(15.5-yy)/32)
            rects = {}
            for part in model["parts"]:
                left,bottom,_ = vector(part["min"])
                right,top,_ = vector(part["max"])
                crop = round(16+32*left),round(16-32*top),round(16+32*right),round(16-32*bottom)
                a,b,c,d = crop
                if rgb[b:d,a:c].any():
                    rects[part["label"]] = crop
            if rects:
                peak = float(rgb.max())
                raw = np.rint(rgb*(65535/peak)).astype("<u2").tobytes()
                item["glowshroomReceiver"] = dict(peak=peak,samples=base64.b64encode(raw).decode(),
                                                   sourceRects=rects,radialRGB=True,byPart=True)
            continue
        if (item["prototype"] in ("CMUPlanterBoxPlatedDark", "CMUPlanterBoxPlatedDarkEmpty")
                and model["id"] == "CMU3DPlanet"+item["prototype"][3:] and not item.get("renderYaw")):
            from placement import vector
            x,y,_,root = transforms.resolve(item["id"])
            rgb = sample(buckets,root,x+(xx-15.5)/32,y+(15.5-yy)/32)
            peak = float(rgb.max())
            if peak > 0:
                # Each panel repeats a source crop at atlas resolution. Match that transform for light.
                rects,fields = {},[]
                for i,part in enumerate(model["parts"]):
                    left,bottom,_ = vector(part["min"])
                    right,top,_ = vector(part["max"])
                    u = np.floor(16+32*left+(xx+.5)*(right-left)).astype(int)
                    v = np.floor(16-32*top+(yy+.5)*(top-bottom)).astype(int)
                    fields.append(rgb[v,u])
                    rects[part["label"]] = (0,32*i,32,32*(i+1))
                raw = np.rint(np.concatenate(fields)*(65535/peak)).astype("<u2").tobytes()
                item["glowshroomReceiver"] = dict(peak=peak,samples=base64.b64encode(raw).decode(),
                                                   sourceRects=rects,radialRGB=True,byPart=True,
                                                   width=32,height=32*len(fields))
            continue
        # CMU14 prior: if not item["prototype"].startswith(PREFIX):
        # CMU14 - the pitcher sprite uses ordinary shaded paint, including on
        # the four pots carrying a saved light. Sprite offset is (0, .3) and the foot ends at row 31.
        # CMU14 prior: if model["id"] == "CMU3DPottedPlant20" and item["prototype"] == "CMPottedPlant20":
        # CMU14 - map each upright plant to its original RSI rows, including the pot offset.
        bush = model["id"] == "CMU3DPlanetRMCAlienBush1" and item["prototype"] == "RMCAlienBush1"
        pot = model["id"] == "CMU3DPlanetPottedPlantBioluminscent" and item["prototype"] == "PottedPlantBioluminscent"
        if bush or pot or (model["id"] == "CMU3DPottedPlant20" and item["prototype"] == "CMPottedPlant20"):
            foot, offset = (32, 0.) if bush else (31, .3)
            from placement import vector
            x, y, _, root = transforms.resolve(item["id"])
            # CMU14 prior: rgb = sample(buckets, root, x+(xx-15.5)/32, y+.3+(15.5-yy)/32)
            rgb = sample(buckets, root, x+(xx-15.5)/32, y+offset+(15.5-yy)/32)
            peak = float(rgb.max())
            if peak > 0:
                # Stem labels and some surface IDs repeat at different heights.
                rects = {}
                for index, part in enumerate(model["parts"]):
                    left, _, bottom = vector(part["min"])
                    right, _, top = vector(part["max"])
                    # CMU14 prior: rects[str(index)] = (round(16+32*left), round(31-32*top),
                    # CMU14 prior: round(16+32*right), round(31-32*bottom))
                    rects[str(index)] = (round(16+32*left), round(foot-32*top),
                                         round(16+32*right), round(foot-32*bottom))
                raw = np.rint(rgb*(65535/peak)).astype("<u2").tobytes()
                item["glowshroomReceiver"] = dict(peak=peak, samples=base64.b64encode(raw).decode(),
                    sourceRects=rects, radialRGB=True, byIndex=True,
                    # CMU14 prior: projection=dict(center=16, bottom=31, rise=1))
                    projection=dict(center=16, bottom=foot, rise=1))
                if bush:
                    item["glowshroomReceiver"]["animatedStrips"] = True
            continue
        if not item["prototype"].startswith(PREFIX):
            continue
        if item["prototype"] in LAMPS:
            item["charonEmitter"] = any(src["uid"]==item["id"] for row in buckets.values() for src in row)
        if not model["id"].startswith("CMU3DPlanetCharon") or item.get("renderYaw"):
            continue
        x,y,_,root = transforms.resolve(item["id"])
        rgb = sample(buckets,root,x+(xx-15.5)/32,y+(15.5-yy)/32)
        peak = float(rgb.max())
        if peak <= 0:
            continue
        rects = {p["label"]:(0,0,32,32) for p in model["parts"]
                 if p.get("surfaceAxis")=="XY" and p["label"] not in ("Ground shadow","Contact shadow")}
        if rects:
            raw = np.rint(rgb*(65535/peak)).astype("<u2").tobytes()
            item["glowshroomReceiver"] = dict(peak=peak,samples=base64.b64encode(raw).decode(),
                                               sourceRects=rects,radialRGB=True)
