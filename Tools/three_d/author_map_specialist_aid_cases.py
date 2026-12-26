"""Author the dropped burn, toxin and radiation kits from their own medical case layers."""
import argparse
import numpy as np
from PIL import Image

from author_map_first_aid_case import RSI, case_poses
from author_redux_coverage import Sources
import build_models as bm
from map_fixture_batch import FIXTURE_OUTPUT, export_batch
from map_fixture_surfaces import FixtureSurfaces
from planet_placed_glb_check import placed_meshes

MODEL = bm.WORLD_SOURCE / 'cmu_map_specialist_aid_cases.yml'
FAMILIES = [
    ('Burn', 'firefirstaid', ['CMBurnAidKitFilled']),
    ('Toxin', 'antitoxin', ['CMToxinAidKit', 'CMToxinAidKitFilled']),
    ('Radiation', 'purplefirstaid', ['RMCRadiationAidKitFilled']),
]


def author(check):
    pool = FixtureSurfaces('SpecialistAidCases', 52100, 52249, check, reuse_crops=True)
    entries = []
    for name, state, refs in FAMILIES:
        poses = case_poses(pool, state, name)
        entries.append(dict(type='cmu3DModel', id=f'CMU3DMap{name}AidCase', label=f'{name} first-aid kit',
                            status='draft', sourcePrototypes=refs, referencePrototype=refs[0],
                            referenceRsi=RSI, referenceState=state, sourceDirections=1,
                            sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                            placement='surface', parts=poses[state]['frames'][0]['parts'], spriteStates=poses,
                            description='Hinged medical case. See SOURCES_MAP_SPECIALIST_AID_CASES.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_specialist_aid_cases.py', entries, check)
    source = Sources()
    y, x = np.indices((32, 32))
    probes = np.column_stack((x.ravel() - 15.5, y.ravel() - 15.5)) / 32
    for model in entries:
        base = source.frame(RSI, model['referenceState'])
        for state in model['spriteStates']:
            expected = Image.alpha_composite(base, source.frame(RSI, state)) if state == 'kit_empty' else base
            roots, trace = placed_meshes(FIXTURE_OUTPUT / (model['id'] + '.glb'), standalone=True, scene_name=state)
            _, rgba = trace(roots[None], probes, highest=True, srgb_factors=True)
            assert np.array_equal(rgba.reshape(32, 32, 4), np.asarray(expected)), (model['id'], state)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
