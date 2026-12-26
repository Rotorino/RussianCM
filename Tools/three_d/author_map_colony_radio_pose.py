"""Lay each existing colony radio frame face up for stacked dropped radios."""
import argparse
from copy import deepcopy

import build_models as bm
from inventory import load_yaml
from map_fixture_batch import export_batch
from placement import vector


def resting_parts(parts):
    # Map the lowest painted row (27 of 32) to the original sprite pivot.
    # The back of the housing, at +Y, becomes the supporting face.
    back = max(vector(p['max'])[1] for p in parts)
    result = []
    for original in parts:
        part = dict(original)
        x0, y0, z0 = vector(part['min'])
        x1, y1, z1 = vector(part['max'])
        assert not part.get('yaw') and not part.get('pitch')
        part['min'] = [x0, z0 - 12 / 32, back - y1]
        part['max'] = [x1, z1 - 12 / 32, back - y0]
        if part.get('shape') == 'CylinderZ':
            # CylinderX is turned into the long Y axis with a quarter turn.
            cx, cy = (x0+x1)/2, (z0+z1)/2 - 12/32
            dx, dy = (x1-x0)/2, (z1-z0)/2
            part['min'][:2] = [cx-dy, cy-dx]
            part['max'][:2] = [cx+dy, cy+dx]
            part.update(shape='CylinderX', yaw=90)
        else:
            assert part.get('shape', 'Box') == 'Box'
        if part.get('surface'):
            assert part['surfaceAxis'] == 'XZ'
            part['surfaceAxis'] = 'XY'
        result.append(part)
    return result


def resting_model():
    path = bm.WORLD_SOURCE / 'garrison_hand_tools_cloud.yml'
    source = next(m for m in load_yaml(path.read_bytes()) if m['id'] == 'CMU3DHandRMCRadioHandheldColonyOffCloud')
    model = deepcopy(source)
    model.update(id=source['id']+'Resting', label='Colony shortwave radio resting on its back',
                 description='Face-up pose of the colony radio assembly. See SOURCES_HAND_TOOLS_CLOUD.md.',
                 sourcePrototypes=[], parts=resting_parts(source['parts']))
    for frame in model['spriteStates']['walkietalkie']['frames']:
        frame['parts'] = resting_parts(frame['parts'])
    return model


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    export_batch(bm.WORLD_SOURCE / 'cmu_map_colony_radio_pose.yml', 'author_map_colony_radio_pose.py',
                 [resting_model()], parser.parse_args().check)
