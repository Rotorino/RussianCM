"""Cabinets, bench and tabletop machines in the last Hunter equipment rooms."""
from copy import deepcopy
import json

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box

STATES={'autolathe':['autolathe_o','autolathe','autolathe_r'],
        'table2-idle':['table2-idle','table2-active'],'grinder':['grinder'],
        'mw':['mwo','mw','mwb','mwbloody0','mwbloodyo'],
        'dinnerware':['dinnerware-vend','dinnerware-deny','dinnerware'],
        'nutri':['nutri','nutri_deny'],'seeds':['seeds'],
        'dispenser':['dispenser'],'mixer0':['mixer0']}
RSI='CMU14/HunterShip/obj/structures/machinery/yautja_machines.rsi'


def machine_frame(art,base,state,i,batch):
    image=art.frame(RSI,state,frame=i)
    if state.startswith('dinnerware-'):
        image=Image.alpha_composite(art.frame(RSI,base),image)
    pixels=np.array(image)
    y,x=np.indices((32,32))
    scale=.90
    step=.041
    lift=0
    rim=.235
    if base=='mw':
        scale=.64
        step=.64/32
        lift=.012
        rim=.146
        zones=[('hood',y<9,.133),('keys',x>21,.15),('door',y<23,.138),('base',y<32,.153)]
    elif base=='table2-idle':
        step=.049
        zones=[('display',y<14,.078),('end blocks',(x<9)|(x>=23),.305),
               ('bed',y<25,.255),('supports',y<32,.209)]
    elif base=='grinder':
        zones=[('hopper',y<11,.285),('roller',y<17,.222),('motor',x>=17,.27),
               ('chute',y<26,.19),('foot',y<32,.258)]
    elif base in ('seeds','nutri'):
        scale=.78
        zones=[('header',y<10,.235),('selection strip',y<17,.256),
               ('bay',y<25,.198),('sill',y<32,.243)]
    elif base=='autolathe':
        zones=[('housing',y<10,.248),('controls',x>=20,.278),
               ('bin',y<25,.22),('foot',y<32,.264)]
    else:
        step=.048
        zones=[('head',y<7,.236),('controls',y<15,.252),('well',y<25,.189),('foot',y<32,.247)]
    bottom=image.getbbox()[3]
    parts=[]
    if lift:
        parts.append(box('foot',(-.15,-.105,0),(.15,.105,lift),'#332C29'))
    for label,mask,front in zones:
        zone=pixels.copy()
        zone[~mask]=0
        pixels[mask]=0
        for l,t,r,b,crop in opaque_rects(Image.fromarray(zone)):
            left,right=(l-16)*scale/32,(r-16)*scale/32
            lo,hi=lift+(bottom-b)*step,lift+(bottom-t)*step
            part=box(label,(left,-front,lo),(right,rim,hi),'#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ')
            if state in ('mwo','mwbloodyo','autolathe_o','dinnerware-vend','dinnerware-deny',
                         'seeds','nutri','nutri_deny','mixer0','dispenser'):
                part['unshaded']=True
            parts.append(part)
    assert len(parts)<=128
    return dict(parts=parts)


def main():
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    rows=json.loads((GENERATED/'architecture-hunter-appliances.json').read_bytes())['placements']
    art=Sources()
    batch=SurfaceBatch('hunter_appliances','HunterAppliances','CMU3DHunterApplianceArt')
    models=[]
    for ref in sorted({r['prototype'] for r in rows}):
        s=sprites[ref]
        base=s['layers'][0]['state']
        if base not in STATES:
            continue
        assert s['overrideDir']=='South' and s['sprite']==RSI
        art.frame(RSI,base)
        meta={v['name']:v for v in art.metadata[RSI]['states']}
        poses={}
        for name in STATES[base]:
            delays=meta[name].get('delays',[[1]])[0]
            poses[name]=dict(delays=delays,frames=[machine_frame(art,base,name,i,batch) for i in range(len(delays))])
        initial=STATES[base][0]
        offset=s.get('offset','0,0')
        dx,dy=[round(float(n)*32)/32 for n in offset.split(',')]
        if base=='mw':
            dy=.2125
        model=dict(type='cmu3DModel',id='CMU3DHunterAppliance'+ref.removeprefix('CMUHunterShipPlaced'),
                   label='Hunter '+base,status='draft',sourcePrototypes=[ref],referencePrototype=ref,
                   referenceRsi=RSI,referenceState=initial,referenceDirection=0,sourceDirections=1,
                   sourcePinnedFacing=True,sourceSpriteOffset=offset,groundOffset=f'{dx},{dy}',
                   placement='surface' if base=='mw' else 'floor',parts=poses[initial]['frames'][0]['parts'],
                   spriteStates=poses,description='Saved machine face and native clock. Case depth, recesses, foot elevation and counter scale are inferred from the neighboring rails and grating.')
        models.append(model)
        if base in ('grinder','autolathe'):
            raised=deepcopy(model)
            raised.update(id=model['id']+'RaisedDeck',sourcePrototypes=[])
            for pose in raised['spriteStates'].values():
                for f in pose['frames']:
                    for p in f['parts']:
                        for key in ('min','max'):
                            x,y,z=map(float,p[key].split(','))
                            p[key]=f'{x},{y},{z+(.05 if base=="grinder" else .054):.7f}'
            models.append(raised)
    assert len(models)==11
    batch.credit(RSI,art.metadata[RSI])
    batch.write(models)


if __name__=='__main__':
    main()
