"""Lay the existing light replacer assembly on its back under translucent foam."""
import argparse

import build_models as bm
from inventory import load_yaml
from map_fixture_batch import export_batch
from placement import vector


def resting_model():
    path = bm.WORLD_SOURCE / 'garrison_tools_cloud.yml'
    source = next(m for m in load_yaml(path.read_bytes()) if m['id'] == 'CMU3DEmptyLightReplacerCloud')
    parts = []
    # The bottom row of the dropped RSI ends 13 pixels below its pivot.
    for part in source['parts']:
        low, high = vector(part['min']), vector(part['max'])
        x, y, z = [(a + b) / 2 for a, b in zip(low, high)]
        w, h, d = [(b - a) / 2 for a, b in zip(low, high)]
        center = x, z - 13 / 32, -y
        half = w, d, h
        pose = dict(part)
        assert not part.get('surface') and not part.get('pitch')
        if part.get('shape', 'Box') == 'CylinderZ':
            assert not part.get('yaw')
            half = d, w, h
            pose.update(shape='CylinderX', yaw=90)
        else:
            assert part.get('shape', 'Box') == 'Box'
            pose['pitch'] = -pose.pop('yaw', 0)
        pose['min'] = [c - a for c, a in zip(center, half)]
        pose['max'] = [c + a for c, a in zip(center, half)]
        parts.append(pose)
    floor = min(bm.part_bounds(p)[0][2] for p in parts)
    for part in parts:
        for side in ('min', 'max'):
            part[side][2] -= floor
            part[side] = [round(v, 8) for v in part[side]]
        if not part.get('pitch'):
            part.pop('pitch', None)
    return dict(type='cmu3DModel', id=source['id'] + 'Resting', label='Light replacer resting on its back',
                sourcePrototypes=[], status='draft', referencePrototype=source['referencePrototype'],
                referenceRsi=source['referenceRsi'], referenceState=source['referenceState'],
                sourceDirections=1, placement='surface', parts=parts,
                description='Rigid pose of the existing 26-part tool for floor contents enclosed in foam. See SOURCES_TOOLS_CLOUD.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    export_batch(bm.WORLD_SOURCE / 'cmu_map_light_replacer_pose.yml', 'author_map_light_replacer_pose.py',
                 [resting_model()], parser.parse_args().check)
