"""Compare the textured operator faces and emitted light with all saved Hunter telecom frames."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes


def main(directory):
    survey = json.loads((GENERATED/'architecture-hunter-telecom-survey.json').read_bytes())
    source = bm.WORLD_SOURCE/'colony_architecture_hunter_telecom.yml'
    models = {m['referencePrototype']: m for _, entries in bm.model_files(source)
              for m in entries if m['type'] == 'cmu3DModel'}
    y, x = np.indices((32, 32))
    rays = np.c_[(x.ravel()-15.5)/32, (31.5-y.ravel())*.038]
    art = Sources()
    checks, hashes = [], {}

    def verify(path, uid, state, frame, **pose):
        hashes[path.name] = sha256(path.read_bytes()).hexdigest()
        nodes, trace = placed_meshes(path, standalone=uid is None, **pose)
        image = np.array(art.frame(model['referenceRsi'], state, frame=frame)).reshape(-1, 4)
        mask = image[:, 3] > 0
        _, observed = trace(nodes[uid], rays, front=True, highest=True)
        assert np.array_equal(observed[:, 3], image[:, 3]), (path, state, frame)
        assert np.array_equal(observed[mask], image[mask]), (path, state, frame)
        _, lit = trace(nodes[uid], rays, front=True, highest=True, unlit_only=True)
        assert np.array_equal(lit[:, 3] > 0, mask & (state == 'comm_server'))
        checks.append(dict(file=path.name, uid=uid, state=state, frame=frame, painted=int(mask.sum()),
                           unshaded=int((lit[:, 3] > 0).sum())))

    for target in survey['placements']:
        model = models[target['prototype']]
        for layer in target['layers']:
            state = layer['source']['state']
            delays = layer['delays']
            assert model['spriteStates'][state]['delays'] == delays
            for i, delay in enumerate(delays):
                pose = dict(scene_name=state) if len(delays) == 1 else dict(
                    animation=state, seconds=sum(delays[:i])+delay/2)
                verify(directory/(model['id']+'.glb'), None, state, i, **pose)
        for mode in ('region', 'whole'):
            verify(directory/f'telecom-fitted-{mode}.glb', target['uid'], model['referenceState'], 0)
    assert len(checks) == 21
    (GENERATED/'architecture-hunter-telecom-layers.json').write_text(
        json.dumps(dict(checks=checks, exports=hashes), indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    main(parser.parse_args().directory)
