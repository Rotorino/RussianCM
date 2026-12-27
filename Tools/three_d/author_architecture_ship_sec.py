"""Two saved equipment vendor identities using the same stock display."""
from author_architecture_ship_vendors import Batch,FOLDER
from author_architecture_shop_cabinets import cabinet_parts
from author_redux_coverage import Sources,serialize,part

SRC=FOLDER+'sec.rsi'
ID='CMU3DShipEquipmentVendor'
REFS=['CMVendorSEA','RMCVendorSecArmory']


def main():
    batch=Batch('ship_sec','ShipEquipmentVendor','CMU3DShipEquipmentArt')
    art=Sources()
    shell=art.frame(SRC,'off')
    batch.credit(SRC,art.metadata[SRC])
    poses={}
    for entry in art.metadata[SRC]['states']:
        state=entry['name']
        if state=='panel':
            continue
        delays=entry.get('delays',[[1]])[0]
        frames=[]
        for i in range(len(delays)):
            light=art.frame(SRC,state,0,i) if state.endswith('-unshaded') else None
            case=art.frame(SRC,'broken') if state=='broken' else shell
            parts=cabinet_parts(batch,case,light,state)
            frames.append(dict(parts=parts))
        poses[state]=dict(delays=delays,frames=frames)
    cover=art.frame(SRC,'panel')
    l,t,r,b=cover.getbbox()
    panel=part('Wiring panel',[(l-16)/32,-.348,(32-b)/24],[(r-16)/32,-.347,(32-t)/24],
               '#FFFFFF',surface=batch.surface(cover.crop((l,t,r,b))),surfaceAxis='XZ')
    poses['panel']=dict(delays=[1],frames=[dict(parts=[*poses['off']['frames'][0]['parts'],panel])])
    batch.write(serialize([dict(type='cmu3DModel',id=ID,status='draft',label='Equipment vendor',
        sourcePrototypes=REFS,referencePrototype=REFS[0],referenceRsi=SRC,referenceState='normal-unshaded',
        sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=False,
        parts=poses['normal-unshaded']['frames'][0]['parts'],spriteStates=poses,
        description='Stock three-layer cabinet including independent cover, status and display. Inferred .695 depth and .003 cover clearance from the foot.')]))


if __name__=='__main__':
    main()
