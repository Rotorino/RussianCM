"""Rebuild the blue Banerjee hull tubes from the four stock RSI directions."""
import argparse
from copy import deepcopy

import build_models as bm
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, RSI_YAW_OFFSET

MODEL = bm.WORLD_SOURCE / 'colony_architecture_blue_tubes.yml'
ART = '_RMC14/Structures/Wallmounts/Lighting/light_tube.rsi'
OWNER = 'RMCLighttubeBlueWall'
FACES = ('South', 'North', 'East', 'West')
IDS = ['CMU3DBlueHullTube' + face for face in FACES]


def geometry(image, direction):
    # The solid three rows belong to the tube. The two outer translucent
    # rows are the sprite halo, so they do not become physical strips.
    for row in range(3):
        def pixel(col):
            return image.getpixel(((col, 31-row), (col, row), (31-row, col), (row, col))[direction])

        start = 0
        while start < 32:
            rgba = pixel(start)
            end = start + 1
            while end < 32 and pixel(end) == rgba:
                end += 1
            if rgba[3] == 255:
                a, b = (start-16)/32, (end-16)/32
                inner, outer = (15-row)/32, (16-row)/32
                x0, y0, x1, y1 = ((a, -outer, b, -inner), (a, inner, b, outer),
                                  (inner, -b, outer, -a), (-outer, -b, -inner, -a))[direction]
                glass = rgba[2] > rgba[0]
                thickness = (.022, .035, .023)[row] if glass else .047
                label = ('Blue tube' if glass else 'Steel socket') + f' {row}-{start}'
                yield part(label, [x0, y0, 2.45-thickness], [x1, y1, 2.45+thickness],
                           '#%02X%02X%02X' % rgba[:3])
            start = end


def models():
    source = Sources()
    for index, mid in enumerate(IDS):
        empty = source.frame(ART, 'btube-empty', index)
        lit = empty.copy()
        lit.alpha_composite(source.frame(ART, 'btube1', index))
        poses = {}
        for state, paint in [('btube-empty', empty), ('btube1', lit)]:
            parts = list(geometry(paint, index))
            poses[state] = dict(frames=[dict(parts=parts)], delays=[1])
        yield dict(type='cmu3DModel', id=mid, status='draft', label='Blue hull light ' + FACES[index],
                   sourcePrototypes=[OWNER] if index == 0 else [], referencePrototype=OWNER,
                   referenceRsi=ART, referenceState='btube1', sourceDirections=4, referenceDirection=index,
                   sourceSpriteOffset='0,0', useEntityRotation=True, directionalModels=IDS,
                   yawOffset=RSI_YAW_OFFSET[index], spriteStates=poses, placement='floor',
                   parts=deepcopy(poses['btube1']['frames'][0]['parts']),
                   description='Blue wall light. Mount height and glass depth inferred. See SOURCES_BLUE_TUBES.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    export_batch(MODEL, 'author_architecture_blue_tubes.py', list(models()), parser.parse_args().check)
