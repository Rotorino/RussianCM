"""CMU14: turn the opaque axial profiles of ground beacons into round fittings."""
import argparse

import build_models as bm
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_ground_beacons.yml'
SPECS = (
    ('RMCLightStickBlueSmall', '_RMC14', 'lightstick_blue_variant1'),
    ('CMULightStickWhiteSmall', 'CMU14', 'lightstick_white_variant1'),
    ('CMULightStickWhite', 'CMU14', 'lightstick_spoke1'),
)


def color(pixel):
    return '#%02X%02X%02X' % pixel[:3]


def axial_parts(image):
    # Ignore the translucent halo. Merge successive rows with the same machined
    # profile and sampled colors, preserving narrow lens bands and foot collars.
    runs = []
    for y in range(image.height):
        xs = [x for x in range(image.width) if image.getpixel((x, y))[3] == 255]
        if not xs:
            continue
        left, right = xs[0], xs[-1]+1
        assert xs == list(range(left, right))
        center = (left+right-1)//2
        key = left, right, color(image.getpixel((left,y))), color(image.getpixel((center,y)))
        if runs and runs[-1][2] == key and runs[-1][1] == y:
            runs[-1][1] += 1
        else:
            runs.append([y, y+1, key])
    bottom = runs[-1][1]
    cy = (16-bottom+.5)/32
    parts = []
    for start, end, (left, right, metal, core) in runs:
        x0, x1 = (left-16)/32, (right-16)/32
        r = (x1-x0)/2
        z0, z1 = (bottom-end)/32, (bottom-start)/32
        parts.append(part('Turned beacon section', [x0,cy-r,z0], [x1,cy+r,z1], metal, 'CylinderZ'))
        if metal != core:
            cx = (x0+x1)/2
            parts.append(part('Front lens or metal highlight', [cx-.45/32,cy-r-.001,z0],
                              [cx+.45/32,cy-r+.005,z1], core))
    return parts


def models():
    source = Sources()
    for uid, root, state in SPECS:
        rsi = root + '/Objects/Misc/Lights/lightstick.rsi'
        parts = axial_parts(source.frame(rsi,state))
        yield dict(type='cmu3DModel', id='CMU3DMap'+uid, label=uid,
                   status='draft',sourcePrototypes=[uid],referenceRsi=rsi,referenceState=state,
                   sourceDirections=1,sourceSpriteOffset=[0,0],parts=parts,
                   spriteStates={state: dict(frames=[dict(parts=parts)],delays=[1])},
                   description='Turned ground beacon with source-colored shaft and lens. See SOURCES_MAP_GROUND_BEACONS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    export_batch(MODEL, 'author_map_ground_beacons.py', models(), parser.parse_args().check)
