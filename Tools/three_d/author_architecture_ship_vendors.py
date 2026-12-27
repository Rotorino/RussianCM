"""Rebuild shop cabinet variants with the actual non-cash vendor lighting."""
from architecture_staged_batch import StagedBatch
from author_architecture_shop_cabinets import CabinetSurfaces,cabinet_parts
from author_redux_coverage import Sources,serialize

FOLDER='_RMC14/Structures/Machines/VendingMachines/'
UNITS={'CMVendorChess':('CMU3DShopCabinetShipChess','chessomat',False),
       'CMVendorCircuits':('CMU3DShopCabinetShipCircuits','robotics',True)}


class Batch(StagedBatch):
    textures=CabinetSurfaces.textures
    crop=CabinetSurfaces.crop


def main():
    batch=Batch('ship_vendors','ShipVendorCabinets','CMU3DShipVendorArt')
    art=Sources()
    models=[]
    for ref,(name,file,lit) in UNITS.items():
        src=FOLDER+file+'.rsi'
        shell=art.frame(src,'off')
        batch.credit(src,art.metadata[src])
        poses={}
        for state in ('off','normal-unshaded'):
            meta=next(s for s in art.metadata[src]['states'] if s['name']==state)
            delays=meta.get('delays',[[1]])[0]
            frames=[]
            for i in range(len(delays)):
                light=art.frame(src,state,0,i) if state!='off' else None
                parts=cabinet_parts(batch,shell,light,state,inset_rear_corners=lit)
                if not lit:
                    for part in parts:
                        part.pop('unshaded',None)
                        # The Sorokyne platform projects to y=.32 on both saves.
                        if part['min'][2]<.401:
                            part['max'][1]=min(part['max'][1],.315)
                frames.append(dict(parts=parts))
            poses[state]=dict(delays=delays,frames=frames)
        models.append(dict(type='cmu3DModel',id=name,status='draft',label=ref,
            # CMU14 - science and robotics stock differ only in access and products.
            # CMU14 prior: sourcePrototypes=[ref],
            sourcePrototypes=([ref, 'CMVendorScience', 'CMVendorRobotics'] if ref == 'CMVendorCircuits' else [ref]),
            referencePrototype=ref,referenceRsi=src,referenceState='normal-unshaded',
            sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
            parts=poses['normal-unshaded']['frames'][0]['parts'],spriteStates=poses,
            description='Stock display animation and shading. Inferred .695 deep cabinet with a .05 recessed screen.'
                + (' Rear corners inset .07.' if lit else ' Lower rear inset .035 for platform trim. Both layers receive scene lighting.')))
    batch.write(serialize(models))


if __name__=='__main__':
    main()
