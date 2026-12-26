"""Build the missing traversal ladders from the native RSI states and travel components."""
from copy import deepcopy
import math

import yaml

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes


def ladder(batch, art, ref, state, rsi, up, down, offset, pinned=False):
    image = art.frame(rsi,state)
    # The single source draws translucent shadows between the rungs. These spaces are open in 3D.
    rung_y = next(y for y in range(32) if all(image.getpixel((16,y+i))[3]==255 for i in range(4)))
    rail_y = rung_y
    shift = float(offset.split(',')[1])
    near,far = -.4375+shift,-.09375+shift
    bottom,top = (-.8 if down else 0),(2.95 if up else .6875)
    parts = []
    def skin(label,lo,hi,rect,axis):
        parts.append(box(label,lo,hi,'#FFFFFF',surface=batch.surface(image.crop(rect)),surfaceAxis=axis))
    for n in range(math.ceil((top-bottom)*4)):
        low = bottom+n*.25
        high = min(low+.25,top)
        for x in (7,22):
            skin('rail',((x-16)/32,far-.0625,low),((x-13)/32,far,high),(x,rail_y,x+3,rail_y+8),'XZ')
        if low+.125 <= high:
            skin('rung',(-.1875,far-.078125,low+.03125),(.1875,far,low+.125),
                 (10,rung_y,22,rung_y+4),'XZ')
    if down and state in ('ladder01','ladder11'):
        for x in (2,25):
            skin('shaft edging',((x-16)/32,near-.03125,.002),((x-11)/32,far+.03125,.047),
                 (x,20,x+5,31),'XY')
        skin('front shaft lip',(-.28125,near-.03125,.002),(.28125,near,.047),(7,28,25,31),'XY')
    aperture = dict(min=f'-0.28125, {near:.6f}',max=f'0.28125, {far:.6f}')
    model = dict(type='cmu3DModel',id='CMU3DArch'+ref,label=ref,status='draft',referencePrototype=ref,
        sourcePrototypes=[ref],referenceRsi=rsi,referenceState=state,sourceDirections=1,referenceDirection=0,
        sourceSpriteOffset=offset,parts=parts,spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
        description='Original rail and rung paint on an open ladder. The rung spacing, shaft footprint and continuation depth are inferred.')
    if pinned:
        model['sourcePinnedFacing'] = True
    else:
        model['useEntityRotation'] = True
    if up:
        model['ceilingOpening'] = aperture.copy()
    if down:
        model['floorOpening'] = aperture.copy()
    batch.credit(rsi,art.metadata[rsi])
    return model


def main():
    batch = SurfaceBatch('traversal_ladders','TraversalLadders','CMU3DTraversalPaint')
    art = Sources()
    resolver = Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    models = []
    base = yaml.load((bm.WORLD_SOURCE/'garrison_ladders.yml').read_bytes(),Loader=yaml.CSafeLoader)
    for ref,existing in [('RMCLadderUp','CMU3DLadderThroughUp3'),('RMCLadderThrough','CMU3DLadderThroughDown')]:
        m = deepcopy(next(r for r in base if r['id']==existing))
        assert component_map(resolver.resolve(ref))['Sprite']['state']==m['referenceState']
        m.update(id='CMU3DArch'+ref,label=ref,sourcePrototypes=[ref],referencePrototype=ref)
        models.append(m)
    ref = 'CMUZLevelLadderThroughDown1'
    owner = component_map(resolver.resolve(ref))
    assert owner['CMUZLevelLadder']['canMoveDown'] and not owner['CMUZLevelLadder']['canMoveUp']
    models.append(ladder(batch,art,ref,owner['Sprite']['state'],owner['Sprite']['sprite'],False,True,'0, 0'))
    refs = sorted(ref for ref in resolver.prototypes if ref.startswith('CMUHunterShipPlacedCMUYautjaStructureYautjaMachinesLadder'))
    assert len(refs)==6
    for ref in refs:
        owner = component_map(resolver.resolve(ref))
        sprite = owner['Sprite']
        assert sprite['noRot'] and sprite['enableOverrideDir'] and sprite['overrideDir']=='South'
        state, = sprite['layers']
        assert set(state)=={'state'}
        z = owner['CMUZLevelLadder']
        models.append(ladder(batch,art,ref,state['state'],sprite['sprite'],z['canMoveUp'],z['canMoveDown'],sprite['offset'],True))
    batch.write(models)


if __name__=='__main__':
    main()
