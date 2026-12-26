"""Fit the stock animated crew display to the right-hand shuttle table."""
from copy import deepcopy
import json

import numpy as np

from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_shuttle_desks import surface_parts
from author_redux_coverage import Sources
from author_ship_hulls import box
from map_fixture_batch import RSI_YAW_OFFSET
from measure_architecture_hunter_terminal_feet import common_rectangle


def main():
    controls = json.loads((GENERATED/'architecture-hunter-shuttle-control-animation-feet.json').read_bytes())
    saved_pad, = {tuple(row['pad']) for row in controls['placements'] if row['uid'] == 85}
    art = Sources()
    batch = SurfaceBatch('hunter_shuttle_health', 'HunterShuttleHealth', 'CMU3DHunterHealthArt')
    art.frame(SOURCE, 'crew')
    metadata = art.metadata[SOURCE]
    delays = next(state for state in metadata['states'] if state['name'] == 'crew')['delays']
    ids = ['CMU3DHunterShuttleHealth'+direction for direction in ('South','North','East','West')]
    ref = 'CMUYautjaHunterShuttleHealthMonitor'
    models = []
    for direction, model_id in enumerate(ids):
        images = [art.frame(SOURCE, 'crew', direction, i) for i in range(len(delays[direction]))]
        alpha = np.asarray(images[0])[:,:,3]
        assert set(np.unique(alpha)) == {0,255} and all(np.array_equal(np.asarray(f)[:,:,3],alpha) for f in images)
        l,t,r,b = saved_pad if direction == 0 else common_rectangle(alpha > 0)
        foot = box('monitor foot', ((l-16)/32,(16-b)/32,0), ((r-16)/32,(16-t)/32,2/32), '#28272B')
        frames = []
        for image in images:
            parts = [foot.copy()]
            for label,rect,height in [('display housing',(0,0,32,13),8/32), ('lower controls',(0,13,32,32),4/32)]:
                parts.extend(surface_parts(image,rect,2/32,height-1/128,label,batch))
                face = surface_parts(image,rect,height-1/128,height,label+' face',batch)
                for part in face:
                    part['unshaded'] = True
                parts.extend(face)
            frames.append(dict(parts=parts))
        models.append(dict(type='cmu3DModel',id=model_id,status='draft',label='Hunter shuttle health monitor',
            referencePrototype=ref,sourcePrototypes=[ref] if direction==0 else [],referenceRsi=SOURCE,referenceState='crew',
            sourceDirections=4,referenceDirection=direction,directionalModels=ids,useEntityRotation=True,sourceSpriteRotates=True,
            sourceSpriteOffset='-0.25,0',groundOffset='-0.25,0',yawOffset=RSI_YAW_OFFSET[direction],placement='surface',
            parts=deepcopy(frames[0]['parts']),spriteStates={'crew':dict(frames=frames,delays=delays[direction])},
            description='Saved South foot measured on the right table. Foot thickness, case, control heights and face thickness are inferred. The highest visible stock layer supplies the unshaded paint.'))
    batch.credit(SOURCE,metadata)
    batch.write(models)


if __name__ == '__main__':
    main()
