"""Build the empty paper tray and its stocked ItemMapper appearance."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources, part
from author_cash_cutlery import rectangles
from map_fixture_batch import export_batch, FIXTURE_OUTPUT
from planet_placed_glb_check import placed_meshes

RSI = '_RMC14/Objects/Misc/paper.rsi'
MODEL = bm.WORLD_SOURCE / 'cmu_map_paper_trays.yml'
EMPTY, FILLED = 'paper_bin0', 'paper_bin1'


def solids(image, zones, bottom, heights):
    rgba = np.asarray(image)
    field = np.zeros(zones.shape, int)
    palette = {}
    for y, x in zip(*np.where(zones > 0)):
        label, high = heights[zones[y, x]]
        key = (label, high, '#%02X%02X%02X' % tuple(rgba[y, x, :3]))
        field[y, x] = palette.setdefault(key, len(palette) + 1)
    by_index = {index: key for key, index in palette.items()}
    for (left, top, right, end), index in rectangles(field):
        label, high, color = by_index[index]
        yield part(label, [(left-16)/32, (16-end)/32, bottom],
                   [(right-16)/32, (16-top)/32, high], color)


def model(empty, filled):
    mask = np.asarray(empty)[:, :, 3] > 0
    y, x = np.indices(mask.shape)
    zones = mask.astype(int)
    zones[mask & ((x < 12) | (x > 19) | (y < 14))] = 2
    zones[mask & (y >= 24)] = 3
    zones[mask & (y >= 26)] = 4
    base = list(solids(empty, zones, 0, {1: ('Tray well', .028), 2: ('Side and rear rails', .110),
                                         3: ('Front rim', .084), 4: ('Front lip', .055)}))
    changed = np.any(np.asarray(filled) != np.asarray(empty), axis=2)
    assert not np.any(changed & ((zones != 1) | (x < 12) | (x > 19) | (y < 15) | (y > 23)))
    paper = changed.astype(int)
    paper[changed & (y > 21)] = 2
    stack = list(solids(filled, paper, .028, {1: ('Paper stack', .062), 2: ('Sheet edges', .058)}))
    return dict(type='cmu3DModel', id='CMU3DPaperBin', label='Desktop paper tray', status='draft',
                sourcePrototypes=['CMPaperBin', 'CMPaperBin5', 'CMPaperBin10', 'CMPaperBin20', 'CMPaperBin30'],
                referencePrototype='CMPaperBin', referenceRsi=RSI, referenceState=EMPTY, sourceDirections=1,
                placement='surface', sourceSpriteOffset='0,0', useEntityRotation=False, parts=base,
                spriteStates={state: dict(frames=[dict(parts=parts)], delays=[1])
                              for state, parts in ((EMPTY, base), (FILLED, base + stack))},
                description='Source-sized paper tray and stock contents. See SOURCES_MAP_PAPER_TRAYS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    source = Sources()
    empty = source.frame(RSI, EMPTY)
    overlay = source.frame(RSI, FILLED)
    filled = Image.alpha_composite(empty, overlay)
    assert filled.tobytes() == overlay.tobytes()
    entry = model(empty, filled)
    export_batch(MODEL, 'author_map_paper_trays.py', [entry], parser.parse_args().check)
    y, x = np.indices((32, 32))
    probes = np.c_[(x.ravel()-15.5)/32, (y.ravel()-15.5)/32]
    for state, frame in ((EMPTY, empty), (FILLED, filled)):
        nodes, trace = placed_meshes(FIXTURE_OUTPUT / (entry['id']+'.glb'), standalone=True, scene_name=state)
        actual = trace(nodes[None], probes, highest=True, srgb_factors=True)[1].reshape(32,32,4)
        assert np.array_equal(actual, np.asarray(frame)), state
    print('Verified 216 painted pixels and the transparent silhouette in each tray state.')
