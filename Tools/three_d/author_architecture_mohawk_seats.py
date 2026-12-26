"""Author the four stock-facing Mohawk seat and restraint profiles."""
from collections import defaultdict
import json
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from build_models import ROOT
from map_fixture_batch import RSI_YAW_OFFSET

RSI = 'CMU14/Dropships/Mohawk/obj/structures/machinery/omaha/seats.rsi'
DIRECTIONS = ('South','North','East','West')

# Every placement of these stock prototypes clears the surrounding cabin meshes.
# Other prototypes include seats painted over solid hulls, including Navy Omaha
# seats 145 and 171, or share a binding between clear and obstructed placements.
CLEAR_OWNERS = {
    'CMUMohawkMidwayNavyOmahaPassenger78043b1378','CMUMohawkMidwayNavyOmahaPassengerbae5a3aea5',
    'CMUMohawkMidwayNavyOmahaPassengerbb55cf175e','CMUMohawkMidwayNavyOmahaPassengerbd78b670eb',
    'CMUMohawkMidwayNavyOmahaPilot00f0878681','CMUMohawkMidwayOmahaPassenger78043b1378',
    'CMUMohawkMidwayOmahaPassengerbae5a3aea5','CMUMohawkMidwayOmahaPassengerbb55cf175e',
    'CMUMohawkMidwayOmahaPassengerbd78b670eb','CMUMohawkMidwayOmahaPilot00f0878681',
    'CMUMohawkOmahaNavyOmahaPilot38b358d7ef','CMUMohawkOmahaNavyOmahaPilot9e5b91c0ba',
    'CMUMohawkOmahaOmahaCommander5f182aff80','CMUMohawkOmahaOmahaCommanderaa7ac8be36',
    'CMUMohawkOmahaOmahaPilot38b358d7ef','CMUMohawkOmahaOmahaPilot9e5b91c0ba',
}


def seat_parts(image, direction, surface):
    # The lower housing carries the pan. The headrest and restraint frame
    # stand over the back of the pan; the side profiles already show that displacement.
    rear = ((.08,.20),(-.20,-.08),(-.18,.18),(-.18,.18))[direction]
    bands = [('Restraint frame',0,12,*rear),('Seat back',12,18,*rear),
             ('Seat pan and rails',18,25,-.21,.21),('Floor mounting',25,32,-.17,.17)]
    foot = image.getbbox()[3]
    pieces = []
    for label,start,end,near,far in bands:
        for left,top,right,bottom,patch in opaque_rects(image.crop((0,start,32,end))):
            z0,z1 = (foot-start-bottom)/32,(foot-start-top)/32
            # Side-by-side rails share one identical stock pixel column. Retain its
            # full width on both seats and put the two edge strips at different depths.
            sections = [(left,right,near,far)]
            if direction < 2:
                middle = (near+far)/2
                sections = [(left,min(right,8),near,middle-.003),
                            (max(left,8),min(right,23),near,far),
                            (max(left,23),right,middle+.003,far)]
            for l,r,y0,y1 in sections:
                if l >= r:
                    continue
                crop = patch.crop((l-left,0,r-left,patch.height))
                pieces.append(box(label,(l/32-.5,y0,z0),(r/32-.5,y1,z1),'#FFFFFF',
                                  surface=surface(crop),surfaceAxis='XZ'))
    return pieces


def main():
    batch = SurfaceBatch('mohawk_seats','MohawkSeats','CMU3DMohawkSeatPaint')
    inv = json.loads((ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    groups = defaultdict(list)
    for p in inv['prototypes']:
        sprite = p.get('sprite') or {}
        if sprite.get('sprite') != RSI:
            continue
        layer, = sprite['layers']
        assert layer['map']==['enum.MohawkVisuals.Layer']
        offset = tuple(float(v) or 0 for v in sprite['offset'].split(','))
        groups[layer['state'],offset].append(p['id'])
    assert sum(map(len,groups.values()))==50
    art,models = Sources(),[]
    for (state,(dx,dy)),owners in sorted(groups.items()):
        clear = sorted(CLEAR_OWNERS.intersection(owners))
        if not clear:
            continue
        states = (state,'passenger_chair_buckled') if state=='passenger_chair' else (state,)
        offset = f'{dx:g}, {dy:g}'
        prefix = 'CMU3DMohawkSeat'+min(owners)
        names = [prefix+name if art.frame(RSI,state,i).getbbox() else '' for i,name in enumerate(DIRECTIONS)]
        for i,name in enumerate(names):
            if not name:
                continue
            poses = {s:dict(frames=[dict(parts=seat_parts(art.frame(RSI,s,i),i,batch.surface))],delays=[1]) for s in states}
            models.append(dict(type='cmu3DModel',id=name,label='Mohawk cabin seat '+DIRECTIONS[i],
                status='draft',sourcePrototypes=clear if name==next(n for n in names if n) else [],
                referencePrototype=min(owners),referenceRsi=RSI,referenceState=state,referenceDirection=i,
                sourceDirections=4,directionalModels=names,useEntityRotation=True,yawOffset=RSI_YAW_OFFSET[i],
                sourceSpriteRotates=True,sourceSpriteOffset=offset,groundOffset=offset,rotateGroundOffset=True,
                spriteStates=poses,parts=poses[state]['frames'][0]['parts'],
                description='Stock seat pan, back and restraint profile. Frame and pan depths are inferred.'))
    batch.credit(RSI,art.metadata[RSI])
    batch.write(models)
    print(len(models),'seat poses',len(CLEAR_OWNERS),'clear source owners')


if __name__=='__main__':
    main()
