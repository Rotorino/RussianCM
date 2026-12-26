"""Build both hypersleep chamber facings using the stock cryostorage appearance states."""
import json

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_medical_pairs import make_parts
from author_redux_coverage import Sources


def main():
    report = json.loads((GENERATED/'architecture-hunter-medical-assemblies.json').read_bytes())
    art = Sources()
    batch = SurfaceBatch('hunter_hypersleep','HunterHypersleep','CMU3DHunterHypersleepArt')
    models = []
    for ref, appearance in report['appearances'].items():
        layer = appearance['layers'][0]
        if layer['layer'].get('map') != ['enum.HyperSleepChamberLayers.Base']:
            continue
        assert len(appearance['layers']) == 1
        direction = layer['direction']
        src = layer['rsi']
        frames = {}
        timings = {}
        for state in ('body_scanner_open','body_scanner_closed'):
            art.frame(src,state,direction)
            meta = next(s for s in art.metadata[src]['states'] if s['name'] == state)
            assert meta['directions'] == 4
            timings[state] = meta.get('delays',[[1]]*4)[direction]
            frames[state] = [art.frame(src,state,direction,i) for i in range(len(timings[state]))]
        common = np.logical_and.reduce([np.asarray(f)[:,:,3]>0 for clip in frames.values() for f in clip])
        poses = {}
        for state, clip in frames.items():
            geometry = [dict(parts=make_parts(f, common, console=False, scanner=True, west=direction==3,
                             state=state, shifted=False, batch=batch, freestanding=True)) for f in clip]
            poses[state] = dict(delays=timings[state],frames=geometry)
        state = layer['layer']['state']
        model = dict(type='cmu3DModel',id='CMU3DHunterHypersleep'+appearance['sprite']['overrideDir'],
                     status='draft',label='Hunter hypersleep chamber',sourcePrototypes=[ref],referencePrototype=ref,
                     referenceRsi=src,referenceState=state,referenceDirection=direction,sourceDirections=4,
                     sourcePinnedFacing=True,sourceSpriteOffset='0,0',groundOffset='0,0',spriteStates=poses,
                     parts=poses[state]['frames'][0]['parts'],description='Freestanding saved hypersleep chamber. The hood follows the stock occupancy layer. Case depth, recess and hood height are inferred.')
        models.append(model)
        batch.credit(src,art.metadata[src])
    assert len(models)==2
    batch.write(models)


if __name__=='__main__':
    main()
