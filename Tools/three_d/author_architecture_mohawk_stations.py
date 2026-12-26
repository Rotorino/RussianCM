"""Midway and Omaha cabin consoles with their independent painted backing layers."""
from collections import defaultdict
import json
import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def pieces(image,state,batch,backing):
    pixels=np.array(image)
    y,x=np.indices((96,64))
    dummy=state.endswith('_dummy')
    front=state=='gunnery'
    west=state.startswith('overwatch')
    bottom=84 if front else 87 if west else 92
    if front:
        zones=[('control bank',y>=55,-.33,.29),('instrument rail',(x<17)|(x>=47),-.27,.29),
               ('screen',y<37,-.16,.29),('switch panel',y<96,-.22,.29)]
    elif dummy:
        zones=[('backing',y<96,.045,.16)]
    else:
        # The Walls-depth sprite is a second saved entity. Restrict its shared
        # pixels to a rear volume and leave room in front for the SmallObjects face.
        shared=np.asarray(backing)[:,:,3]>0
        zones=[('base finish',shared,-.05,.045),('terminal',y<34,-.072,.15),
               ('column',y<96,-.042,.15)]
    parts=[]
    for label,mask,near,far in zones:
        region=pixels.copy()
        region[~mask]=0
        pixels[mask]=0
        for row in range(0,96,32):
            for col in (0,32):
                crop=Image.fromarray(region[row:row+32,col:col+32])
                for l,t,r,b,patch in opaque_rects(crop):
                    z0,z1=((bottom-row-v)*(.03125 if front else .027 if west else .0215) for v in (b,t))
                    if front:
                        lo=((col+l-32)/32,near,z0)
                        hi=((col+r-32)/32,far,z1)
                    else:
                        # Mirror the section depth for the opposite cabin side.
                        x0,x1=(near,far) if west else (-min(far,.125),-near)
                        lo=(x0,(32-col-r)/32,z0)
                        hi=(x1,(32-col-l)/32,z1)
                    parts.append(box(label,lo,hi,'#FFFFFF',surface=batch.surface(patch),
                                     surfaceAxis='XZ' if front else 'YZ'))
    assert len(parts)<=128 and min(float(v['min'].split(',')[2]) for v in parts)==0,(state,len(parts))
    return parts


def main():
    rows=json.loads((GENERATED/'architecture-mohawk-assemblies.json').read_bytes())['placements']
    cat=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in cat['prototypes']}
    grouped=defaultdict(set)
    art=Sources()
    for r in rows:
        if not r['sprite'].endswith('modules.rsi'):
            continue
        s=sprites[r['prototype']]
        layer,=s['layers']
        state=layer['state']
        if state=='omaha_map':
            continue
        assert not s.get('noRot') and r['world'][2]==0
        background=None
        if state in ('overwatch_module','armory_module-full'):
            dummy,=[sprites[v['prototype']] for v in r['neighbors'] if v['delta']==[0,0] and
                    (sprites.get(v['prototype']) or {}).get('layers',[{}])[0].get('state','').endswith('_module_dummy')]
            assert dummy['offset']==s['offset'] and dummy['drawdepth']=='Walls'
            background=dummy['sprite'],dummy['layers'][0]['state']
        grouped[s['sprite'],state,s['offset'],background].add(r['prototype'])
    batch=SurfaceBatch('mohawk_stations','MohawkStations','CMU3DMohawkStationArt')
    models=[]
    for (src,state,offset,background),refs in sorted(grouped.items()):
        backing=art.frame(*background) if background else None
        art.frame(src,state)
        meta=next(v for v in art.metadata[src]['states'] if v['name']==state)
        delays=meta.get('delays',[[1]])[0]
        assert meta.get('directions',1)==1
        frames=[dict(parts=pieces(art.frame(src,state,0,i),state,batch,backing)) for i in range(len(delays))]
        pivot='0,0' if state=='gunnery' else offset
        prefix=src.split('/')[-2].title().replace('_','')
        name='CMU3DMohawkStation'+prefix+state.title().replace('_','').replace('-','')
        models.append(dict(type='cmu3DModel',id=name,label='Mohawk '+state.replace('_',' '),status='draft',
              sourcePrototypes=sorted(refs),referencePrototype=min(refs),referenceRsi=src,
              referenceState=state,referenceDirection=0,sourceDirections=1,sourceSpriteRotates=True,
              sourceSpriteOffset=offset,groundOffset=pivot,rotateGroundOffset=True,useEntityRotation=True,
              parts=frames[0]['parts'],spriteStates={state:dict(frames=frames,delays=delays)},
              description='Cabin console. Screen recess, depth, and profile height are inferred. Omaha port case stops at hull x=-3 and uses .0215 tiles per pixel below the camera. Starboard uses .027. Midway front console uses its saved cell with half-tile vertical sprite registration. Shared backing pixels remain on the original dummy owner.'))
        batch.credit(src,art.metadata[src])
    # Navy Midway and Omaha use one foreground RSI over separate backing
    # palettes. Merge only when the complete projected geometry is identical.
    shared={}
    for model in models:
        existing=shared.setdefault(model['id'],model)
        if existing is model:
            continue
        assert model['spriteStates']==existing['spriteStates'] and model['referenceRsi']==existing['referenceRsi']
        existing['sourcePrototypes']=sorted(set(existing['sourcePrototypes']+model['sourcePrototypes']))
    models=list(shared.values())
    assert sum(len(m['sourcePrototypes']) for m in models)==14
    batch.write(models)


if __name__=='__main__':
    main()
