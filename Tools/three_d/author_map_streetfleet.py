# CMU14
"""64-pixel civilian box vans."""
import argparse
from copy import deepcopy
import numpy as np
from PIL import Image

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, RSI_YAW_OFFSET

ART='CMU14/Structures/vehicles/boxvvanwhite.rsi'
PREFIX='CMU3DMapStreetFleet'
MODEL=bm.WORLD_SOURCE/'cmu_map_streetfleet.yml'
FACES=('South','North','East','West')
STATES={'BlueVan':'box_van_bluegrey_damage_5',
        'MaintenanceVan':'box_van_maintenanceblue_damage_5','PizzaVan':'box_van_pizza','WhiteVan':'box_van_white'}


def profile(name,direction,image):
    y,x=np.indices((64,64))
    left,top,right,bottom=image.getbbox()
    # South and north show opposite ends. The blue and white vans use
    # a different handedness in their east/west frames.
    mirrored=direction in (1,2) if name in ('BlueVan','WhiteVan') else direction in (1,3)
    x=right-1-x if mirrored else x-left
    # The service van has inset running gear. Its arch clears the toolbox
    # hinge at 0.36008 tiles on LV624 without changing the painted profile.
    tire,arch,sill=(.342,.356,.35) if name=='MaintenanceVan' else (.414,.437,.403)
    return [('Tires',y>=bottom-7,tire,.221),('Wheel arches',y>=bottom-12,arch,0),
            ('Sill',y>=bottom-15,sill,0),('Windshield',(x<7)&(y<top+17),.318,0),
            ('Cab glass',(x<18)&(y<top+21),.361,0),('Cab',x<19,.417,0),
            ('Roof',y<top+4,.36,0),('Cargo panel',y<bottom-15,.408,0)]


def geometry(image,name,direction):
    pixels=np.asarray(image)
    visible=pixels[:,:,3]>0
    assert image.size==(64,64) and np.all(pixels[visible,3]==255)
    bottom=image.getbbox()[3]
    for label,region,depth,inside in profile(name,direction,image):
        used=visible & region
        visible &= ~used
        face=np.zeros_like(pixels)
        face[used]=pixels[used]
        for x,y,r,b,c in runs(Image.fromarray(face)):
            low=-.01 if b==bottom else (bottom-b)/32
            for side,(front,rear) in enumerate(((-depth,-inside),(inside,depth)) if inside else ((-depth,depth),)):
                yield part(f'{label} {x}.{y}.{side}',[(x-16)/32,front,low],
                           [(r-16)/32,rear,(bottom-y)/32],'#'+bytes(c).hex().upper())
    assert not visible.any()


def models():
    source=Sources()
    for name,state in STATES.items():
        owner='AU14PropVehicle'+name
        source.frame(ART,state)
        meta=next(i for i in source.metadata[ART]['states'] if i['name']==state)
        assert meta['directions']==4
        timing=meta.get('delays',[[1]]*4)
        poses=[[list(geometry(source.frame(ART,state,i,j),name,i)) for j in range(len(timing[i]))] for i in range(4)]
        count=max((len(p)+127)//128 for frames in poses for p in frames)
        for section in range(count):
            ids=[f'{PREFIX}{name}{face}{section:02}' for face in FACES]
            for i,uid in enumerate(ids):
                frames=[dict(parts=p[len(p)*section//count:len(p)*(section+1)//count]) for p in poses[i]]
                yield dict(type='cmu3DModel',id=uid,label=name+' '+FACES[i]+' '+str(section),status='draft',
                           sourcePrototypes=[owner] if not section and not i else [],referencePrototype=owner,
                           referenceRsi=ART,referenceState=state,referenceDirection=i,sourceDirections=4,
                           sourceSpriteOffset='0.5,0.5',directionalModels=ids,yawOffset=RSI_YAW_OFFSET[i],
                           parts=deepcopy(frames[0]['parts']),spriteStates={state:dict(frames=frames,delays=list(timing[i]))},
                           description='See SOURCES_MAP_STREETFLEET.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_streetfleet.py',list(models()),parser.parse_args().check)
