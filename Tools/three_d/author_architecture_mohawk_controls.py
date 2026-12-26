"""Mount the fixed Mohawk hatch and ramp controls on the cabin-side bulkhead."""
import json
from collections import defaultdict

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


# Wall normal in the entity's local frame, expressed as a yaw from north.
# The sideways ladder control keeps its five-pixel displacement along the wall.
MOUNTS = {(-1, 0): (90, 0), (1, 0): (-90, 0), (.15625, -.5): (180, .15625), (0, 1): (0, 0)}
HEIGHT = 1.55


def main():
    catalog = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    groups = defaultdict(list)
    for row in catalog['prototypes']:
        if 'CMUMohawkControl' not in row['ancestors']:
            continue
        sprite = row.get('sprite') or {}
        layers = sprite.get('layers', [])
        if len(layers) != 1 or layers[0].get('state') not in ('doorctrl', 'ramp_control'):
            continue
        state = layers[0]['state']
        assert layers == [{'state': state}]
        offset = tuple(float(v) for v in sprite['offset'].split(','))
        if offset == (0, .5):
            continue  # Lower deck, with a retractable ramp behind it.
        groups[sprite['sprite'], state, offset].append(row['id'])
    art = Sources()
    batch = SurfaceBatch('mohawk_controls', 'MohawkControls', 'CMU3DMohawkControlFace')
    models = []
    for (rsi, state, offset), owners in sorted(groups.items()):
        yaw, tangent = MOUNTS[offset]
        count = 4 if state == 'doorctrl' else 1
        prefix = 'CMU3DSwitch' + min(owners)
        ids = [prefix + suffix for suffix in ('South', 'North', 'East', 'West')[:count]]
        for d, name in enumerate(ids):
            image = art.frame(rsi, state, d)
            meta = next(s for s in art.metadata[rsi]['states'] if s['name']==state)
            assert meta.get('directions', 1)==count and not meta.get('delays')
            parts = []
            for left, top, right, bottom, patch in opaque_rects(image):
                x0, x1 = (left-16)/32, (right-16)/32
                z0, z1 = HEIGHT+(16-bottom)/32, HEIGHT+(16-top)/32
                parts.append(box('Switch enclosure', (x0,.445,z0), (x1,.5,z1), '#48484B'))
                parts.append(box('Switch face', (x0,.44,z0), (x1,.445,z1), '#FFFFFF',
                                 surface=batch.surface(patch), surfaceAxis='XZ'))
            model = dict(type='cmu3DModel', id=name, label='Mohawk '+state.replace('_',' '),
                         status='draft', sourcePrototypes=sorted(owners) if d==0 else [],
                         referencePrototype=min(owners), referenceRsi=rsi, referenceState=state,
                         sourceDirections=count, sourceSpriteOffset=f'{offset[0]:g}, {offset[1]:g}',
                         sourceSpriteRotates=True, useEntityRotation=True, yawOffset=yaw,
                         groundOffset=f'{tangent:g}, 0', rotateGroundOffset=True, parts=parts,
                         spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                         description='Stock switch face mounted on the cabin side of the bulkhead. Case depth and mounting height are inferred.')
            if count==4:
                model.update(referenceDirection=d, directionalModels=ids)
            models.append(model)
        batch.credit(rsi, art.metadata[rsi])
    assert sum(map(len, groups.values()))==16
    batch.write(models)
    print(len(models), 'poses for 16 fixed control prototypes')


if __name__=='__main__':
    main()
