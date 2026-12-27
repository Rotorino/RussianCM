"""Author occupied cabin fittings at the preserved Mohawk seat and rider pivots."""
from collections import defaultdict
import json
from PIL import Image

import build_models as bm
import scene
from architecture_surface_batch import SurfaceBatch
from author_architecture_mohawk_seats import CLEAR_OWNERS, DIRECTIONS, RSI, seat_parts
from author_redux_coverage import Sources
from map_fixture_batch import RSI_YAW_OFFSET


def main():
    catalog = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    sprites = {}
    for row in catalog['prototypes']:
        spr = row.get('sprite') or {}
        if spr.get('sprite')==RSI:
            sprites[row['id']] = spr['layers'][0]['state'],tuple(scene.finite_vector(spr['offset']))
    groups = defaultdict(list)
    for p,(state,source) in sprites.items():
        if p not in CLEAR_OWNERS:
            groups[state,source].append(p)
    assert sum(map(len,groups.values()))==34
    art = Sources()
    batch = SurfaceBatch('mohawk_cabin_seats','MohawkCabinSeats','CMU3DCabinSeatArt')
    # The companion seat batch already carries every painted patch these
    # passenger poses need, including the occupied restraint.
    painted = {}
    for _,rows in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_mohawk_seats.yml'):
        for row in rows:
            if row['type']=='cmu3DSurface':
                texture = bm.ROOT/'Content.CMU/Resources'/row['texture'].lstrip('/')
                with Image.open(texture) as image:
                    painted[image.size,image.convert('RGBA').tobytes()] = row['id']
    def surface(patch):
        return painted[patch.size,patch.tobytes()]
    models = []
    for (state,(sx,sy)),owners in sorted(groups.items()):
        names = ['CMU3DMohawkCabinSeat'+min(owners)+f if art.frame(RSI,state,i).getbbox() else ''
                 for i,f in enumerate(DIRECTIONS)]
        for i,name in enumerate(names):
            if not name:
                continue
            states = {}
            for s in (state,'passenger_chair_buckled') if state=='passenger_chair' else (state,):
                parts = seat_parts(art.frame(RSI,s,i),i,surface)
                # The shared outer rail passes behind the neighbor's back when
                # one pedestal is mounted on a raised deck plate.
                if (sx,sy)==(-.25,0) and i in (0,1):
                    for part in parts:
                        left,near,bottom = bm.vector(part['min'])
                        right,far,top = bm.vector(part['max'])
                        if part['label']!='Seat pan and rails':
                            continue
                        if i==0 and left>=7/32:
                            part['min'] = f'{left}, 0.142, {bottom}'
                        if i==1 and right<=-.25:
                            part['max'] = f'{right}, -0.142, {top}'
                # The two repeated pilot fittings have a forward left return,
                # below the open edge of the source's seat back. Keep it joined
                # to the pan and out of the diagonally adjacent hull tile.
                if (sx,sy)==(-.25,.5) and i==0:
                    for part in parts:
                        left,_,bottom = bm.vector(part['min'])
                        right,_,top = bm.vector(part['max'])
                        if part['label']=='Seat back' and right<=-.25:
                            part['min'] = f'{left}, -0.06, {bottom}'
                            part['max'] = f'{right}, -0.003, {top}'
                states[s] = dict(frames=[dict(parts=parts)],delays=[1])
            models.append(dict(type='cmu3DModel',id=name,label='Mohawk cabin seat '+DIRECTIONS[i],
                status='draft',sourcePrototypes=sorted(owners) if name==next(n for n in names if n) else [],
                referencePrototype=min(owners),referenceRsi=RSI,referenceState=state,referenceDirection=i,
                sourceDirections=4,directionalModels=names,useEntityRotation=True,yawOffset=RSI_YAW_OFFSET[i],
                sourceSpriteRotates=True,sourceSpriteOffset=f'{sx:g}, {sy:g}',groundOffset=f'{sx:g}, {sy:g}',
                rotateGroundOffset=True,spriteStates=states,parts=states[state]['frames'][0]['parts'],
                description='Seat and rider retain the source pivot. The cabin hull is recessed around occupied seat assemblies. The stock strap selects the restraint artwork.'))
    batch.credit(RSI,art.metadata[RSI])
    batch.write(models)
    print(len(models),'cabin poses',sum(map(len,groups.values())),'remaining seat owners')


if __name__=='__main__':
    main()
