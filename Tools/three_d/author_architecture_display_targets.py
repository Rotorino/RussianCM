"""Build the placed upright target cutouts around the opaque pixels of their original faces."""
from pathlib import Path
import json

import numpy as np
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_ship_hulls import box
from build_models import ROOT
from author_colony_platforms import opaque_rects


def main():
    batch = SurfaceBatch('display_targets','DisplayTargets','CMU3DTargetPrint')
    art = Sources()
    data = json.loads((ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    models = []
    for proto in data['prototypes']:
        ref = proto['id']
        if not ('RMCTargetHuman' in [ref,*proto['ancestors']] or ref=='TargetStrange'):
            continue
        sprite = proto['sprite']
        assert sprite['noRot'] and not sprite.get('offset')
        rsi,state = sprite['sprite'],sprite['state']
        frame = art.frame(rsi,state)
        assert next(s for s in art.metadata[rsi]['states'] if s['name']==state)=={'name':state}
        assert set(np.asarray(frame)[:,:,3].ravel()) <= {0,255}
        bottom = frame.getbbox()[3]
        parts = []
        for l,t,r,b,patch in opaque_rects(frame):
            color = '#%02X%02X%02X' % tuple(np.median(np.asarray(patch)[:,:,:3].reshape(-1,3),axis=0).astype(int))
            lo, hi = (l-16)/32, (r-16)/32
            z0,z1 = (bottom-b)/20,(bottom-t)/20
            parts.append(box('Cutout backing',(lo,-.02,z0),(hi,.02,z1),color))
        l,t,r,b = frame.getbbox()
        parts.append(box('Printed face',((l-16)/32,-.022,0),((r-16)/32,-.02,(b-t)/20),
                         '#FFFFFF',surface=batch.surface(frame.crop((l,t,r,b))),surfaceAxis='XZ'))
        models.append(dict(type='cmu3DModel',id='CMU3DDisplay'+ref,label=ref,status='draft',
            sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=rsi,referenceState=state,sourceDirections=1,
            parts=parts,description='Original printed silhouette on a thin upright backing. The source remains upright at every saved rotation. Height and thickness are inferred.'))
        batch.credit(rsi,art.metadata[rsi])
    assert len(models)==7
    batch.write(models)


if __name__=='__main__':
    main()
