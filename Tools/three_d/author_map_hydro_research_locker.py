"""Build the hydro research locker's three stock door and lock appearances."""
import argparse

import build_models as bm
from author_map_engineering_locker import locker
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

RSI = '_RMC14/Structures/Storage/Lockers/medical_white.rsi'
MODEL = bm.WORLD_SOURCE / 'cmu_map_hydro_research_locker.yml'


def research_locker(pool):
    model = locker(pool, RSI)
    # The medical-white case is shallower than the engineering cabinet. The
    # back follows the existing medical model, with the front behind the lip
    # of the two Kutjevo installations. Keep the swinging leaf full width.
    def fitted_depth(y, leaf):
        if leaf:
            return y + .443 * (1 - .72)
        return y * (.72 if y < 0 else .29 / .45)

    def fit_part(part):
        result = part.copy()
        for key in ('min', 'max'):
            x, y, z = part[key]
            result[key] = [x, fitted_depth(y, part['label'] == 'Open door'), z]
        return result

    for state in model['spriteStates'].values():
        frame = state['frames'][0]
        frame['parts'] = [fit_part(part) for part in frame['parts']]
    model.update(id='CMU3DMapHydroResearchLocker', label='Hydroponics research locker',
                 sourcePrototypes=['CMLockerHydroResearch'], referencePrototype='CMLockerHydroResearch',
                 referenceRsi=RSI, parts=model['spriteStates']['locked']['frames'][0]['parts'],
                 description='See SOURCES_MAP_HYDRO_RESEARCH_LOCKER.md.')
    return model


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('HydroResearchLocker', 48820, 48859, check)
    model = research_locker(pool)
    pool.finish()
    export_batch(MODEL, 'author_map_hydro_research_locker.py', [model], check)
