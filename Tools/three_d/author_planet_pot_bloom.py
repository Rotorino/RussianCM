# CMU14 - source art and placement checks for planter previews.
"""Rebuild the six plant-26 source frames. Fazansen, tgstation, CC-BY-SA-3.0."""
import json
from PIL import Image
from pathlib import Path
import yaml

def cover(pix, weight=4):
    left=set(pix)
    layers=[]
    while left:
        best=None
        for x,y in sorted(left):
            c=pix[x,y]
            w=32
            n=0
            rows=[]
            for j in range(y,32):
                if (x,j)not in pix:break
                w=min(w,next(i for i in range(1,33) if (x+i,j)not in pix))
                rows.append([int(pix[x+i,j]==c and (x+i,j)in left) for i in range(w)])
                counts=[0]*w
                for row in rows:
                    for i in range(w):counts[i]+=row[i]
                n=0
                for i in range(w):
                    n+=counts[i]
                    area=(i+1)*(j-y+1)
                    score=(n*weight-area,n,-area,x,y,x+i+1,j+1,c)
                    if best is None or score>best:best=score
        _,_,_,x,y,r,b,c=best
        for v in range(y,b):
            for u in range(x,r):
                if pix[u,v]==c:left.discard((u,v))
        layers.append((x,y,r,b,c))
        for pos in [k for k in pix if pix[k]==c and k not in left]:del pix[pos]
    return layers
def zones(im):
    groups={}
    for y in range(32):
        for x in range(32):
            c=im.getpixel((x,y))
            if not c[3]:continue
            region=('flower' if y<12 else 'planter' if y>=20 and c[0]>c[1] else 'left' if x<13 else 'right' if x>=20 else 'stem')
            groups.setdefault(region,{})[x,y]=c
    return groups

def parts(im):
    result=[]
    for zone,pix in zones(im).items():
        extent={"left":.105,"right":.105,"flower":.083,"stem":.036,"planter":.177}[zone]
        for index,(x,y,r,b,color) in enumerate(cover(pix)):
            # Later strokes sit proud of the underpaint on both faces.
            depth=extent+.0015*index
            result.append(dict(label=f"{zone} {index}", color="#%02X%02X%02X"%color[:3],
                min=f"{(x-16)/32}, {-depth:.5f}, {(31-b)/32}",
                max=f"{(r-16)/32}, {depth:.5f}, {(31-y)/32}"))
    return result


def build(root):
    path=root/'Resources/Textures/Structures/Furniture/potted_plants.rsi'
    state=next(s for s in json.loads((path/'meta.json').read_text())['states'] if s['name']=='plant-26')
    delays=state['delays'][0]
    assert delays==[5,.2,.2,.2,.2,.2]
    sheet=Image.open(path/'plant-26.png').convert('RGBA')
    frames=[]
    for i in range(len(delays)):
        y,x=divmod(i,sheet.width//32)
        frames.append(dict(parts=parts(sheet.crop((x*32,y*32,x*32+32,y*32+32)))))
    model=dict(type='cmu3DModel',id='CMU3DUpstreamPottedPlant26',label='Yellow-flowered drooping plant',
        status='draft',sourcePrototypes=['PottedPlant26'],referencePrototype='PottedPlant26',
        referenceRsi='Structures/Furniture/potted_plants.rsi',referenceState='plant-26',
        sourceDirections=1,placement='surface',sourceSpriteOffset='0, 0.3',
        description='Six plant-26 poses by Fazansen from tgstation (CC-BY-SA-3.0). Ceramic, leaf and flower depths inferred. The sprite offset leaves the base on its support.',
        parts=[p.copy() for p in frames[0]['parts']],spriteStates={'plant-26':dict(delays=delays,frames=frames)})
    return model


if __name__=='__main__':
    print(yaml.safe_dump([build(Path(__file__).resolve().parents[2])],sort_keys=False))
