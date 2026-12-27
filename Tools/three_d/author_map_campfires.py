"""Build the brazier and the visible burning poses of both placed fire fixtures."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_campfires.yml'


def campfire(pool, image):
    pixels = np.asarray(image)
    row, col = np.indices(pixels.shape[:2])
    wood = ((col - 15.5) / 7.5)**2 + ((row - 17) / 4.5)**2 <= 1
    field = np.ones(wood.shape, int)
    field[(abs(row - 17) >= 6) | (abs(col - 15.5) >= 8)] = 2
    field[wood] = 3
    field[wood & (abs(row - col - 1) <= 2)] = 4
    parts = cable_relief(pool, 'Campfire', pixels, field,
                         [('Stone ring', .14), ('Stone crowns', .17),
                          ('Lower firewood', .177), ('Upper firewood', .232)])
    verify_top_projection(pool, parts, pixels, 'campfire')
    return parts


def brazier(pool, image):
    pixels = np.asarray(image)
    y, x = np.indices(pixels.shape[:2])
    solid = pixels[:, :, 3] > 0
    inset = solid.copy()
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        inset &= np.roll(solid, (dy, dx), axis=(0, 1))
    wood = np.isin(pixels[:, :, 0], (42, 77, 97))
    field = np.ones(solid.shape, int)
    field[solid & ~inset] = 2
    field[wood] = 3
    field[wood & (abs(x - y + 2) <= 2)] = 4
    parts = cable_relief(pool, 'Brazier', pixels, field,
                         [('Octagonal fire bowl', .083), ('Folded rim', .137),
                          ('Lower charred log', .162), ('Upper crossed log', .215)])
    verify_top_projection(pool, parts, pixels, 'brazier')
    return parts


def flames(pool, name, base, lit, foot):
    # The burning RSI repeats the base artwork. Only changed visible texels
    # belong to the flame. Each band rises from the log bed towards its tip.
    art = np.asarray(lit)
    selected = (art[:, :, 3] == 255) & np.any(art != np.asarray(base), axis=2)
    parts = []
    for row in np.flatnonzero(selected.any(axis=1)):
        x = 0
        while x < 32:
            if not selected[row, x]:
                x += 1
                continue
            end = x + 1
            while end < 32 and selected[row, end]:
                end += 1
            top = foot + (20 - int(row)) / 32
            rect = (x, int(row), end, int(row) + 1)
            color = '#FFFFFF'
            surface = None
            if np.all(art[row, x:end] == art[row, x]):
                color = '#%02X%02X%02X' % tuple(art[row, x, :3])
            else:
                surface = pool.crop(f'{name}Row{row}X{x}', lit, rect)
            low = .085 if row >= 15 else top - 1.05 / 32
            parts.append(box('Flame', rect, low, top, color, surface))
            x = end
    return parts


def models(pool):
    source = Sources()
    for state, proto in (('brazier', 'RMCBrazier'), ('campfire', 'RMCCampfire')):
        rsi = f'_RMC14/Structures/{state}.rsi'
        base = source.frame(rsi, state)
        is_brazier = state == 'brazier'
        body = brazier(pool, base) if is_brazier else campfire(pool, base)
        delays = next(s for s in source.metadata[rsi]['states'] if s['name'] == 'burning')['delays'][0]
        frames = []
        for i in range(len(delays)):
            lit = source.frame(rsi, 'burning', frame=i)
            fire = flames(pool, f'{state.title()}Flame{i}', base, lit, .217 if is_brazier else .235)
            verify_top_projection(pool, body + fire, np.asarray(Image.alpha_composite(base, lit)),
                                  f'{state} burning frame {i}')
            frames.append(dict(parts=body + fire))
        poses = {'burning':dict(frames=frames, delays=delays)}
        poses[state] = dict(frames=[dict(parts=body)], delays=[1])
        default = state if is_brazier else 'burning'
        yield dict(type='cmu3DModel', id='CMU3DMapBrazier' if is_brazier else 'CMU3DMapBurningCampfire',
                   label='Brazier' if is_brazier else 'Campfire, burning', status='draft',
                   sourcePrototypes=[proto] if is_brazier else [], referencePrototype=proto,
                   referenceRsi=rsi, referenceState=default, sourceDirections=1, sourceSpriteOffset='0,0',
                   parts=poses[default]['frames'][0]['parts'], spriteStates=poses,
                   description='Source fire poses and log bed. See SOURCES_MAP_CAMPFIRES.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('Campfires', 43900, 44249, check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_campfires.py', entries, check)
