"""Mount the existing Hunter control artwork between the saved lower-deck terminals."""
import json

import yaml

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_ship_hulls import box


def main():
    report=json.loads((GENERATED/'architecture-hunter-lower-overwatch.json').read_bytes())
    context=report['placements'][0]
    assert context['padDepths']==[.522] and context['padSamples']==128
    height=report['centerElevation']
    backing=.375
    supports=[box('hull pad',(-.25,backing,height-1/32),(.25,.522,height+7/32),'#353239')]
    for peer in context['peers']:
        # Recess each tab slightly inside its source pixel. This keeps the
        # returns clear of adjacent faces at the four-decimal saved offsets.
        for depth,pixels in peer['terminalFacePixelIndices'].items():
            for index in pixels:
                y,x=divmod(index,32)
                supports.append(box('terminal edge return',((x-16)/32+.001,backing,height+(15-y)/32+.001),
                                    ((x-15)/32-.001,float(depth),height+(16-y)/32-.001),'#353239'))
    original=bm.WORLD_SOURCE/'colony_architecture_hunter_reactor_desk.yml'
    reactor,=(m for _,group in bm.model_files(original) for m in group if m['type']=='cmu3DModel')
    stock=reactor['spriteStates']['overwatch']
    frames=[]
    for source in stock['frames']:
        parts=list(supports)
        for part in source['parts']:
            if 'surface' not in part:
                continue
            l,b,_=scene.finite_vector(part['min'],3)
            r,t,_=scene.finite_vector(part['max'],3)
            front=.285 if part['label']=='key panel' else .305
            parts.append(box(part['label'],(l,front,height+b),(r,backing,height+t),'#FFFFFF',
                             surface=part['surface'],surfaceAxis='XZ'))
        frames.append(dict(parts=parts))
    ref='CMUHunterShipPlacedCMUYautjaStructureYautjaMachinesOverwatchSouthOffset0x27'
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprite=next(p['sprite'] for p in catalog['prototypes'] if p['id']==ref)
    assert sprite['sprite']==reactor['referenceRsi'] and sprite['layers']==[{'state':'overwatch'}]
    model=dict(type='cmu3DModel',id='CMU3DHunterLowerOverwatch',label='Hunter hull control console',
               status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=sprite['sprite'],
               referenceState='overwatch',referenceDirection=0,sourceDirections=1,sourcePinnedFacing=True,
               sourceSpriteOffset=sprite['offset'],groundOffset='0,0',parts=frames[0]['parts'],
               spriteStates={'overwatch':dict(delays=stock['delays'],frames=frames)},
               description='Mounted to the measured hull face with two stepped returns against the flanking terminals. Elevation, case depth and pad dimensions are inferred.')
    output=bm.WORLD_SOURCE/'colony_architecture_hunter_lower_overwatch.yml'
    output.write_text(yaml.safe_dump([model],sort_keys=False,width=110),encoding='utf-8')


if __name__=='__main__':
    main()
