"""Native GPU contact replay for the co-located Shiva ash 6 and aluminium foam 13940."""
import base64

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from foam_wall_states import compose_parts
from author_planet_ground_remains import MODELS
from placement import vector


def fixture():
    world = bm.WORLD_SOURCE
    ash = next(m for m in yaml.safe_load(MODELS.read_text()) if m["id"] == "CMU3DPlanetAsh")
    wall, = yaml.safe_load((world / "garrison_foam_wall.yml").read_text())
    # Connected stock layers at 13940 are base, north and west.
    foam = compose_parts(wall, 12)
    textures = {}
    parts = []
    sources = {}
    for name in ("garrison_foam_wall_art.yml", "planet_ground_remains_art.yml"):
        for surface in yaml.safe_load((world / name).read_text()):
            sources[surface["id"]] = surface
    for p in [*ash["parts"], *foam]:
        surface = sources[p["surface"]]
        slot = surface["atlasIndex"]
        if slot not in textures:
            with Image.open(bm.resource_file(surface["texture"])) as im:
                textures[slot] = dict(slot=slot, size=im.size, rgba=base64.b64encode(im.convert("RGBA").tobytes()).decode())
        low, high = np.asarray(vector(p["min"])), np.asarray(vector(p["max"]))
        parts.append(dict(center=((low+high)/2).tolist(), half=((high-low)/2).tolist(),
            axis=p.get("surfaceAxis","Floor"), shape=p.get("shape","Box"), slot=slot,
            color=p["color"], flip=p.get("surfaceFlipU",False)))
    return dict(parts=parts, textures=list(textures.values()), ashCount=len(ash["parts"]))


def replay(scene, render, native_srgb):
    # Toggle only box paint alpha in a common C#-encoded scene. Keep the cell
    # lists, tilt, atlas sampling and ray unchanged between the four controls.
    original = base64.b64decode(scene["boxPixels"])
    samples = [dict(name=f"{x},{y}",pixel=[x,y],cpuBoxIndex=-1,greenRange=[0,255])
               for y in range(16,48) for x in range(16,48)]
    def pixels(ash, foam, second=False, *, edges=None, backing=True, foreground=False, atmosphere=None):
        packed = bytearray(original)
        if not backing:
            packed[16:19] = bytes(3)
        for i in range(1,2*scene["partCount"]-scene["ashCount"]+1):
            enabled = ash if i <= scene["ashCount"] else foam if i <= scene["partCount"] else second
            if not enabled:
                packed[24*i+19] = 0
        case = dict(scene, width=64,height=64,origin=[0,0,12],forward=[0,0,-1],right=[1,0,0],up=[0,1,0],
            tanHalfFov=1/12,boxPixels=base64.b64encode(packed).decode(),samples=samples)
        if edges:
            case.update(width=96,height=96,origin=[0,0,64],tanHalfFov=1.5/64,samples=edges)
        if foreground:
            case["billboard"] = dict(x=0,y=0,z=2.5,width=2,height=2,tilt=-np.pi/2,
                                     emissive=1,rgb=[0,255,0],alpha=255,cutout=False)
        if atmosphere:
            height, green = atmosphere
            case["billboard"] = dict(x=0,y=0,z=height,width=2,height=2,tilt=-np.pi/2,
                                     emissive=-1,rgb=[0,green,0],alpha=200,cutout=False)
        return np.asarray([s["rgba"][:3] for s in render(case)["samples"]])/255.
    def linear(rgb):
        return np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
    # Both production fragment wrappers encode the final linear color for display.
    blank, pile, coat, both = [linear(pixels(a,f)) for a,f in ((False,False),(True,False),(False,True),(True,True))]
    delta = pile-blank
    channel = np.abs(delta).argmax(axis=1)
    rows = np.arange(len(samples))
    measurable = np.abs(delta[rows,channel])>.08
    values = ((both-coat)[rows,channel][measurable]/delta[rows,channel][measurable])
    assert len(values)==71, len(values)
    clear_pair, covered_pair = (linear(pixels(a,True,True)) for a in (False,True))
    pair = ((covered_pair-clear_pair)[rows,channel][measurable]/delta[rows,channel][measurable])
    edges = []
    for direction, dx, dy in (("north",0,32),("west",-32,0)):
        src = bm.resource_file("Effects/foam.rsi")/f"metal_foam-{direction}.png"
        with Image.open(src) as frame:
            y, x = np.where(np.asarray(frame.convert("RGBA"))[:,:,3] == 240)
        edges.extend(dict(name=f"{direction}-{u}-{v}",pixel=[int(32+u+dx), int(63-v+dy)],
                          cpuBoxIndex=-1,greenRange=[0,255]) for u,v in zip(x,y))
    assert edges, "Expected partial-alpha pixels on the two visible foam edges"
    def edge_delta(foam):
        return linear(pixels(False,foam,edges=edges))-linear(pixels(False,foam,edges=edges,backing=False))
    transmission = edge_delta(True)/edge_delta(False)
    edge_expected = 1-.8*240/255
    actor = pixels(False,False,foreground=True)
    actor_over_foam = pixels(True,True,True,foreground=True)
    assert np.all(actor[:,1]>.95) and np.all(actor[:,[0,2]]<.04)
    one_matches = int((abs(values-.2)<.015).sum())
    two_match = int((abs(pair-.04)<.015).sum())
    edge_matches = int((abs(transmission-edge_expected).max(axis=1)<.015).sum())
    foreground_changed = int(np.count_nonzero(np.any(actor_over_foam!=actor,axis=1)))
    fog = {}
    for label, height, expected in (("behind", .4, .2), ("inFront", 2.5, 1.)):
        def green_delta(with_foam):
            bright = linear(pixels(False,with_foam,atmosphere=(height,200)))[:,1]
            dark = linear(pixels(False,with_foam,atmosphere=(height,0)))[:,1]
            return bright-dark
        control = green_delta(False)
        assert np.all(control>.1)
        ratio = green_delta(True)/control
        fog[label] = dict(samples=len(ratio), expected=expected,mean=float(ratio.mean()),
                          withinTolerance=int((abs(ratio-expected)<.015).sum()))
    fog_matches = all(row["withinTolerance"] == row["samples"] for row in fog.values())
    return dict(nativeSrgb=native_srgb, samples=len(values), withinTolerance=one_matches,
                passed=one_matches==two_match==len(values) and edge_matches==len(edges) and foreground_changed==0 and fog_matches,
                fullyOccluded=int((abs(values)<.035).sum()), fullyExposed=int((abs(values-1)<.035).sum()),
                minimum=float(values.min()), maximum=float(values.max()), mean=float(values.mean()),
                twoOwnerControl=dict(expected=.04,withinTolerance=two_match,mean=float(pair.mean())),
                edges=dict(samples=len(edges),expected=edge_expected,withinTolerance=edge_matches,mean=float(transmission.mean())),
                foregroundActor=dict(samples=len(actor),changed=foreground_changed), atmosphere=fog)
