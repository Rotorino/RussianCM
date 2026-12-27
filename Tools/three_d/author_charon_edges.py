"""CMU14 - broken Strata edges and paired through-level ropes on Charon."""
from pathlib import Path
from copy import deepcopy
import hashlib
import json

import yaml
from PIL import Image, ImageOps

from author_portable_items import partition
from surfaces import png_bytes

HERE = Path(__file__).resolve().parent
FIRST = 63328


def vec(*v):
    return ','.join(format(x,'.8g') for x in v)


def build(project, output):
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/CharonEdges'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    models, surfaces, seen = [], [], {}

    def piece(label, low, high, paint, axis):
        key = paint.size, paint.tobytes()
        if key not in seen:
            idx = FIRST + len(surfaces)
            alpha = paint.getchannel('A').getextrema()[0] < 255
            sid = ('CMU3DPortableAlpha' if alpha else 'CMU3DCharonEdgeArt') + str(idx)
            dest = art / (sid+'.png')
            dest.write_bytes(png_bytes(paint))
            surfaces.append(dict(type='cmu3DSurface',id=sid,atlasIndex=idx,
                                 texture='/' + dest.relative_to(resources).as_posix()))
            seen[key] = sid
        parts.append(dict(label=label,min=vec(*low),max=vec(*high),
                          color='#FFFFFF',surface=seen[key],surfaceAxis=axis))

    for owner, source in json.loads((HERE/'charon_edges.json').read_bytes()).items():
        folder = project / source['folder']
        for file, digest in source['hashes'].items():
            if hashlib.sha256((folder/file).read_bytes()).hexdigest() != digest:
                raise ValueError((owner,file))
        state = source['state']
        frame = Image.open(folder/(state+'.png')).convert('RGBA')
        parts = []
        model = dict(type='cmu3DModel',id='CMU3DCharonEdge'+owner,label=source['label'],status='draft',
                     sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=source['rsi'],
                     referenceState=state,parts=parts)
        if owner == 'RMCPlatformStrataBroken':
            # Match CMU3DPlatformStrata at both surviving ends. South shows the cap.
            # The opposite frame exposes the vertical plate and its torn lower lip.
            cap = frame.crop((0,0,32,32))
            face = ImageOps.mirror(frame.crop((32,0,64,32)))
            for layer, im in [('cap',cap),('face',face)]:
                mask = {}
                for y in range(32):
                    for x in range(32):
                        a = im.getpixel((x,y))[3]
                        if a:
                            mask[x,y] = (a, y < 28 if layer=='cap' else y>=16)
                for l,t,r,b,(a,torn) in partition(mask):
                    paint = im.crop((l,t,r,b))
                    x0,x1 = l/32-.5,r/32-.5
                    if layer=='cap':
                        top = .38 if not torn else (.342 if a==255 else .33)
                        piece('Torn cap' if torn else 'Edge cap',
                              (x0,.5-b/32,.31),(x1,.5-t/32,top),paint,'XY')
                    else:
                        back = -.435 if torn else -.38
                        piece('Torn lower plate' if torn else 'Edge fascia',
                              (x0,-.5,.05625+.25375*(23-b)/23),(x1,back,.05625+.25375*(23-t)/23),paint,'XZ')
            # Clear the lattice and loose rods under the ripped lower edge.
            # The recessed rear rail carries the plate on two narrow feet.
            steel = '#%02X%02X%02X' % face.getpixel((0,0))[:3]
            parts.append(dict(label='Rear rail',min=vec(-.47,-.38,.24),
                              max=vec(.47,-.315,.31),color=steel))
            # Three isolated cap fragments in the south frame need backing.
            for x in (-.359375,-.140625,.359375):
                parts.append(dict(label='Retaining tab',min=vec(x-.0125,-.315,.282),
                                  max=vec(x+.0125,-.19,.31),color=steel))
            for x in (-.0625,.0625):
                parts.append(dict(label='Rail foot',min=vec(x-.027,-.37075,0),
                                  max=vec(x+.027,-.31675,.24),color=steel))
            model.update(sourceDirections=4,referenceTint='#FFFFFF',bakedSpriteTint='#FFFFFF',
                         description='Saved broken edge. Cap and opposite fascia from the Strata sheet. No change to landing heights.')
        else:
            up = owner == 'CMUZLevelRopeThroughUp'
            # Continuous shaft from the lower floor to the upper floor. The upper
            # sprite contributes its original fading end once, above the landing.
            for segment in range(6 if up else 1):
                for l,r,depth in [(13,15,.011),(15,17,.03125),(17,19,.011)]:
                    t = 16 if up else 4
                    low = segment/2
                    piece('Climbing line' if l==15 else 'Frayed edge',
                          (l/32-.5,-depth,low),(r/32-.5,depth,low+(32-t)/32),
                          frame.crop((l,t,r,32)),'XZ')
            model.update(sourceDirections=1,referenceDirection=0,useEntityRotation=True,
                         sourceSpriteOffset='0,0',
                         spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
                         description='Rope at an existing inter-level connection. Three-tile spacing. Original frayed end at the upper landing.')
            model['ceilingOpening' if up else 'floorOpening'] = dict(min='-0.1875,-0.1875',max='0.1875,0.1875')
        models.append(model)
    if FIRST + len(surfaces) > 65536:
        raise ValueError('Surface limit')
    for name, data in [('cmu_charon_edges',models),('cmu_charon_edges_art',surfaces)]:
        (world/(name+'.yml')).write_bytes(yaml.safe_dump(data,sort_keys=False,width=112).encode())
    return models,surfaces


if __name__ == '__main__':
    root = HERE.parents[1]
    build(root,root)
