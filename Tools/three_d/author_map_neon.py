"""Overhead neon housings, animated stock faces and open bracket gaps."""
import argparse
import numpy as np

import build_models as bm
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_neon.yml'
RSI = '_RMC14/Structures/overhead_neon_signs.rsi'
FACES = {
    'Mechanics': ('mechanicopen_on2', 'mechanicopen2', '-0.25,0.5'),
    'Misc': ('misc_on', 'misc_off', '0.25,0.5'),
    'MiscVert': ('miscvert_on', 'miscvert_off', '0.75,0.5'),
    'MiscVert3': ('miscvert3_on', 'miscvert3_off', '0.25,0.5'),
    'MiscVert4': ('miscvert4_on', 'miscvert4_off', '0.25,0.5'),
    'MiscVert5': ('miscvert5_on', 'miscvert5_off', '0.25,0.5'),
    'MiscVert6': ('miscvert6_on', 'miscvert6_off', '0.75,0.5'),
    'MiscVert7': ('miscvert7_on', 'miscvert7_off', '0.25,0.5'),
    'NightCasino': ('nightgoldcasinoopen_on', 'nightgoldcasinoopen', '0.25,0.5'),
    'Open': ('open_on', 'open', '0.25,0.5'),
    'WeYaMart': ('weyamartsign2', 'weyamartsign2_off', '-0.07,0.75'),
    'WeYaMartOffset': ('weyamartsign2', 'weyamartsign2_off', '-0.07,0.45'),
}


def shape(pool, name, image, offset, top, index):
    x, y = map(float, offset.split(','))
    height = 2.74 + (y-.75 if name.startswith('WeYaMart') else 0)

    def segment(label, rect, front, back, color, **kwargs):
        l,t,r,b = rect
        return part(label, [x+(l-32)/32, front, height+(top-b)/32],
                    [x+(r-32)/32, back, height+(top-t)/32], color, **kwargs)

    parts = []
    pixels = np.asarray(image)
    assert set(np.unique(pixels[:,:,3])) == {0, 255}
    for rect in alpha_rectangles(image):
        l,t,r,b = rect
        color = '#%02X%02X%02X' % tuple(np.median(pixels[t:b,l:r,:3], axis=(0,1)).astype(int))
        rear = .025 if r-l <= 2 or b-t <= 2 else .055
        parts.append(segment('Metal housing', rect, -.04, rear, color))
    bounds = image.getbbox()
    face = pool.crop(name+'Frame'+str(index), image, bounds)
    parts.append(segment('Animated face', bounds, -.042, -.04, '#FFFFFF', surface=face, surfaceAxis='XZ'))
    # Keep both prints registered to the same cutouts in the open framework.
    parts.append(segment('Reverse face', bounds, .055, .057, '#FFFFFF', surface=face,
                         surfaceAxis='XZ'))
    return parts


def author(check):
    src = Sources()
    pool = FixtureSurfaces('Neon', 36864, 53247, check, reuse_crops=True)
    entries = []
    for name, (state, _, offset) in FACES.items():
        owner = 'RMCOverheadSignNeon'+name
        top = src.frame(RSI, state).getbbox()[1]
        timing = next(v for v in src.metadata[RSI]['states'] if v['name'] == state)['delays'][0]
        frames = [dict(parts=shape(pool, name, src.frame(RSI, state, frame=i), offset, top, i))
                  for i in range(len(timing))]
        entries.append(dict(type='cmu3DModel', id='CMU3DMapNeon'+name, label='Overhead neon '+name,
                            status='draft', sourcePrototypes=[owner], referencePrototype=owner,
                            referenceRsi=RSI, referenceState=state, sourceDirections=1, sourceSpriteOffset=offset,
                            parts=frames[0]['parts'], spriteStates={state:dict(frames=frames, delays=timing)},
                            description='See SOURCES_MAP_NEON.md for the frame sequence and inferred mounting.'))
    pool.finish()
    export_batch(MODEL, 'author_map_neon.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
