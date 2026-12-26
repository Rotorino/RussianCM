"""Sample the saved Bosenmori remains and actual stair meshes from a placed GLB."""
import argparse
from collections import Counter
import math
from pathlib import Path

import numpy as np
from PIL import Image

import build_models as bm
from layout import vector


def tread_boxes():
    stair = next(m for m in bm.load_models(bm.WORLD_SOURCE/"colony_architecture_tinted_steps.yml")
                 if m["id"] == "CMU3DHybrisaPerspectiveStairs")
    angle = -math.pi/4
    boxes = []
    for part in stair["parts"]:
        if part.get("surfaceAxis") != "XY":
            continue
        low,high = vector(part["min"]),vector(part["max"])
        x,y,z = [(a+b)/2 for a,b in zip(low,high)]
        boxes.append([math.cos(angle)*x-math.sin(angle)*y,math.sin(angle)*x+math.cos(angle)*y,z,
                      *[(b-a)/2 for a,b in zip(low,high)],angle])
    return boxes


def native_replay(basis, render):
    src = Image.open(bm.resource_file("CMU14/HunterShip/effects/blood.rsi/remainsxeno.png")).convert("RGBA")
    cell = Image.new("RGBA",(128,128))
    cell.paste(src,(48,48))
    samples = [dict(name=f"{x},{y}",pixel=[48+x,79-y],cpuBoxIndex=-1,greenRange=[0,255])
               for y in range(32) for x in range(32) if src.getpixel((x,y))[3]]
    def pixels(z, flag):
        plane = dict(x=0,y=0,z=z,width=4,height=4,tilt=-1.570796327,emissive=flag,rgbaPixels=cell.tobytes())
        result = render(dict(basis,width=128,height=128,spriteCell=128,samples=samples,
            origin=[0,0,24],forward=[0,0,-1],right=[1,0,0],up=[0,1,0],tanHalfFov=2/24,billboard=plane))
        return [s["rgba"] for s in result["samples"]]
    before = pixels(.01,-1)
    actual = pixels(.01,-1.375)
    reference = pixels(.54,-1)
    assert len(samples)==159 and actual==reference
    visible = sum(a!=b for a,b in zip(before,actual))
    assert visible==159,[(samples[i]["name"],a,b) for i,(a,b) in enumerate(zip(before,actual)) if a==b]
    return dict(visibleBefore=0,visibleAfter=visible,referenceMatches=len(reference))


def replay(path):
    from planet_placed_glb_check import placed_meshes
    roots,trace = placed_meshes(path)
    remains, stair = roots[131781], roots[131782]
    assert remains["translation"] == stair["translation"] == [154.5,-1,-193.5]
    src = np.array(Image.open(bm.resource_file("CMU14/HunterShip/effects/blood.rsi/remainsxeno.png")).convert("RGBA"))
    yy,xx = np.nonzero(src[:,:,3])
    xy = np.stack(((xx+.5-16)/32,(yy+.5-16)/32), axis=1)
    assert len(xy) == 159

    ground,_ = trace(stair,xy)
    height,paint = trace(remains,xy)
    visible = height>ground
    print(path.name,"visible",sum(visible),"/159; tread heights",Counter(ground.round(3)))
    assert np.allclose(height-ground,.012,atol=.00001)
    assert np.array_equal(paint,src[yy,xx])


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("glbs",nargs="+",type=Path)
    for path in parser.parse_args().glbs:
        replay(path)
