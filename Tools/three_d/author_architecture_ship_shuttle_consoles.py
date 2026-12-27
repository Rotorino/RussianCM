"""The shuttle camera and navigation stations share the stock adjacent bay dimensions."""
from collections import defaultdict
import json

from architecture_colmartech_inventory import survey
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box

REFS={'CMComputerDropshipCamerasAlamo','CMComputerDropshipNavigationThirdParty','CMComputerDropshipNavigation','CMComputerDropshipNavigationOldThirdParty','CMComputerDropshipNavigationERTThirdParty'}


def parts(image,batch):
    # Match the upper / horizontal / lower print split on the existing Owl bay.
    result=[box('pedestal',(-.45,-.25,0),(.45,.32,.5325),'#41362F'),
            box('housing',(-.5,-.33,.5325),(.5,.33,.72),'#8A7E76')]
    for name,start,end,axis in [('instrument',0,14,'XZ'),('keys',14,26,'XY'),('grille',26,32,'XZ')]:
        for l,t,r,b,patch in opaque_rects(image.crop((0,start,32,end))):
            x0,x1=(l-16)/32,(r-16)/32
            if name=='instrument':
                low=(x0,.158,.72+(14-b)/32)
                high=(x1,.34,.72+(14-t)/32)
            elif name=='keys':
                low=(x0,.158-.498*b/12,.72)
                high=(x1,.158-.498*t/12,.728)
            else:
                low=(x0,-.352,.72-b/32)
                high=(x1,-.33,.72-t/32)
            result.append(box(name,low,high,'#FFFFFF',surface=batch.surface(patch),surfaceAxis=axis))
    return result


def main():
    survey('.rsi',17,'architecture-ship-shuttle-consoles.json',REFS)
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    grouped=defaultdict(set)
    for p in catalog['prototypes']:
        if p['id'] in REFS:
            s=p['sprite']
            assert not s.get('noRot') and not s.get('offset')
            grouped[s['sprite'],s['state']].add(p['id'])
    assert len(grouped)==4
    art=Sources()
    batch=SurfaceBatch('ship_shuttle_consoles','ShuttleConsoleBays','CMU3DShipShuttleArt')
    models=[]
    for (src,state),refs in sorted(grouped.items()):
        frame=art.frame(src,state)
        assert next(v for v in art.metadata[src]['states'] if v['name']==state).get('delays') is None
        body=parts(frame,batch)
        batch.credit(src,art.metadata[src])
        models.append(dict(type='cmu3DModel',id='CMU3DShipShuttle'+state.title(),label='Shuttle '+state,
              status='draft',referencePrototype=min(refs),sourcePrototypes=sorted(refs),referenceRsi=src,referenceState=state,
              sourceDirections=1,sourceSpriteOffset='0,0',useEntityRotation=True,sourceSpriteRotates=True,
              parts=body,spriteStates={state:dict(frames=[dict(parts=body)],delays=[1])},
              description='Stock shuttle art over the shared station pedestal. Inferred .72 deck and 1.1575 maximum height match the adjacent Owl bay.'))
    batch.write(models)


if __name__=='__main__':
    main()
