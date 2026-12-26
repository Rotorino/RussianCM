"""Three-bay AI cabinets and their separate communications relay."""
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

BASE='_RMC14/Structures/Machines/AIStuff/'
RELAY='AU14CommsArrayShipGovfor'
UNITS={'RMCAICore':'CMU3DShipAresCabinet','AU14AICoreApolloGOVFOR':'CMU3DShipApolloCabinet',
       RELAY:'CMU3DShipCommsArray'}


def core(image,batch):
    assert image.getchannel('A').getextrema()==(255,255)
    parts=[]
    for label,l,t,r,b,near in [('Crown',0,0,96,5,-.268),('Left stile',0,5,5,56,-.287),
            ('Left vents',5,5,32,26,-.243),('Left lattice',5,26,32,56,-.266),
            ('Bridge',32,5,64,9,-.298),('Left column',32,9,35,56,-.322),
            ('Right column',61,9,64,56,-.322),('Status',35,9,61,28,-.284),
            ('Lower grille',35,28,61,56,-.302),('Right vents',64,5,91,26,-.243),
            ('Right lattice',64,26,91,56,-.266),('Right stile',91,5,96,56,-.287),
            ('Skirt',0,56,96,60,-.31),('Plinth',0,60,96,64,-.347)]:
        parts.append(box(label,((l-48)/32,near,(64-b)/32),((r-48)/32,.5,(64-t)/32),
                         '#FFFFFF',surface=batch.surface(image.crop((l,t,r,b))),surfaceAxis='XZ'))
    return parts


def relay(image,batch):
    parts=[]
    for label,t,b,near,far in [('Dome',0,8,-.284,.28),('Lens',8,16,-.331,.33),
            ('Flange',16,19,-.366,.36),('Vent',19,28,-.34,.34),('Base',28,32,-.399,.399)]:
        for x,y,x1,y1,crop in opaque_rects(image.crop((0,t,32,b))):
            parts.append(box(label,((x-16)/40,near,(32-t-y1)/24),((x1-16)/40,far,(32-t-y)/24),
                             '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ'))
    return parts


def main():
    art=Sources()
    batch=SurfaceBatch('ship_cores','ShipCores','CMU3DShipCoreArt')
    models=[]
    for ref,name in UNITS.items():
        array=ref==RELAY
        src=BASE+('telecommunication' if array else 'aicore')+'.rsi'
        base='relay_off' if array else 'hydra-off'
        art.frame(src,base)
        batch.credit(src,art.metadata[src])
        states={}
        for state in (base,'relay_broken' if array else 'hydra'):
            meta=next(e for e in art.metadata[src]['states'] if e['name']==state)
            delays=meta.get('delays',[[1]])[0]
            frames=[dict(parts=(relay if array else core)(art.frame(src,state,0,i),batch))
                    for i in range(len(delays))]
            states[state]=dict(delays=delays,frames=frames)
        note=('Relay base follows the .8 fixture footprint. Inferred .798 depth tapering towards the dome.'
              if array else 'Three full-width bays at source scale. Inferred .847 deep plinth and recessed side vents. Stock power controls the entire opaque display.')
        models.append(dict(type='cmu3DModel',id=name,label=name[9:],status='draft',description=note,
            sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=src,referenceState=base,
            sourceDirections=1,sourceSpriteRotates=ref!='AU14AICoreApolloGOVFOR',useEntityRotation=False,
            sourceSpriteOffset='0,0',parts=states[base]['frames'][0]['parts'],spriteStates=states,placement='floor'))
    batch.write(models)


if __name__=='__main__':
    main()
