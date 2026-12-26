"""Build the Hunter ship's fixed braziers, wall torches and empty fire bowls."""
from copy import deepcopy
import re

from PIL import Image

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes


def fire_parts(frame, foot, batch):
    # Fit the thickness to the painted width in each four-pixel band.
    parts = []
    projected = Image.new('RGBA',frame.size)
    for row in range(0,32,4):
        band = frame.crop((0,row,32,row+4))
        if not (bounds := band.getbbox()):
            continue
        depth = (bounds[2]-bounds[0])/128
        for l,t,r,b,crop in opaque_rects(band):
            projected.paste(crop,(l,t+row))
            parts.append(box('bowl and flame',(l/32-.5,-depth,(foot-row-b)/32),
                             (r/32-.5,depth,(foot-row-t)/32),'#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ'))
    assert projected.tobytes()==frame.tobytes() and 0<len(parts)<=128
    return parts


def main():
    batch = SurfaceBatch('hunter_braziers','HunterBrazierFixtures','CMU3DHunterFireArt')
    source = Sources()
    resolver = Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    maps = (bm.ROOT/'Content.CMU/Resources/Maps/CMU14/Ships/HunterShip').glob('*.yml')
    prefix = 'CMUHunterShipPlacedObjStructurePropBrazier'
    refs = {r.decode() for p in maps for r in re.findall(rb'(?m)^- proto: ('+prefix.encode()+rb'\w+)\s*$',p.read_bytes())}
    models = []
    for ref in sorted(refs):
        c = component_map(resolver.resolve(ref))
        sprite = c['Sprite']
        assert sprite['noRot']
        layer, = sprite.get('layers') or [{'state':sprite['state']}]
        assert set(layer)=={'state'}
        state,rsi = layer['state'],sprite['sprite']
        desc = source.frame(rsi,state)
        meta = source.metadata[rsi]
        pose = next(s for s in meta['states'] if s['name']==state)
        assert desc.size==(32,32) and pose.get('directions',1)==1
        delays, = pose.get('delays',[[1]])
        frames = [source.frame(rsi,state,frame=k) for k in range(len(delays))]
        foot = max(im.getbbox()[3] for im in frames)
        poses = [dict(parts=fire_parts(im,foot,batch)) for im in frames]
        offset = sprite.get('offset','0,0')
        model = dict(type='cmu3DModel',id='CMU3DHunterFire'+ref.removeprefix(prefix),label='Hunter '+state,
            status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=rsi,referenceState=state,
            sourceDirections=1,sourceSpriteOffset=offset,groundOffset=offset,parts=deepcopy(poses[0]['parts']),
            spriteStates={state:dict(frames=poses,delays=delays)},
            description='Original source profile, cutouts and frame timing. Bowl depth is inferred from the painted profile. Native light ownership is preserved.')
        if sprite.get('enableOverrideDir'):
            model.update(sourcePinnedFacing=True,referenceDirection=0)
        models.append(model)
        batch.credit(rsi,meta)
    batch.write(models)


if __name__=='__main__':
    main()
