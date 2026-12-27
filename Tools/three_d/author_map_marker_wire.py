"""CMU14: build the freestanding Shiva marker posts and suspended wire."""
import argparse
import math

import build_models as bm
from map_fixture_batch import RSI_YAW_OFFSET, export_batch
from author_redux_coverage import Sources, part

MODEL = bm.SOURCE / 'World/cmu_map_marker_wire.yml'
RSI = '_RMC14/Structures/shiva_props.rsi'
STATE = 'small_wire'
NAMES = ['CMU3DMapMarkerWire' + direction for direction in ('South', 'North', 'East', 'West')]


def color(image, pixel):
    r, g, b, alpha = image.getpixel(pixel)
    assert alpha == 255
    return f'#{r:02X}{g:02X}{b:02X}'


def span(start, end, color_value):
    delta = [b-a for a, b in zip(start, end)]
    length = math.hypot(*delta)
    center = [(a+b)/2 for a, b in zip(start, end)]
    half = [length/2, .45/32, .45/32]
    return part('Suspended wire', [a-b for a, b in zip(center, half)],
                [a+b for a, b in zip(center, half)], color_value, 'CylinderX',
                yaw=math.degrees(math.atan2(delta[1], delta[0])),
                pitch=math.degrees(math.asin(delta[2]/length)))


def model(index):
    image = Sources().frame(RSI, STATE, index)
    # Both cylindrical posts have two yellow reflective bands below their caps.
    # Use the brighter pixel as a landmark in each original directional frame.
    bands = [(x, y) for y in range(32) for x in range(32)
             if image.getpixel((x, y)) == (246, 214, 113, 255)]
    assert len(bands) == 2
    parts, anchors = [], []
    for n, (x, y) in enumerate(bands):
        cx, cy = (x+.5-16)/32, (16-(y+6.5))/32
        for label, lo, hi, sample in [('Foot', 0, 2, (x-1, y+6)),
                                      ('Shaft', 2, 6, (x+1, y+1)),
                                      ('Lower reflector', 6, 7, (x, y)),
                                      ('Upper reflector', 7, 8, (x, y-1)),
                                      ('Cap', 8, 9, (x, y-2))]:
            parts.append(part(f'Post {n+1} {label}', [cx-1.5/32, cy-1.5/32, lo/32],
                              [cx+1.5/32, cy+1.5/32, hi/32], color(image, sample), 'CylinderZ'))
        anchors.append((cx, cy))
    (x0, y0), (x1, y1) = anchors
    points = [[x0+(x1-x0)*t, y0+(y1-y0)*t, z/32]
              for t, z in ((0, 5.5), (.16, 4.5), (.84, 4.5), (1, 5.5))]
    cable_tint = color(image, (bands[0][0]-1, bands[0][1]-1))
    for start, end in zip(points, points[1:]):
        parts.append(span(start, end, cable_tint))
    return dict(type='cmu3DModel', id=NAMES[index], label='Shiva ground wire ' + NAMES[index].split('Wire')[1],
                status='draft', sourcePrototypes=['RMCPropGroundWire'] if index == 0 else [],
                description='Source-colored low marker posts and sagging wire. See SOURCES_MAP_MARKER_WIRE.md.',
                referenceRsi=RSI, referenceState=STATE, sourceDirections=4, referenceDirection=index, yawOffset=RSI_YAW_OFFSET[index],
                directionalModels=NAMES, sourceSpriteOffset=[0, 0], sourceSpriteRotates=True,
                spriteStates={STATE: dict(frames=[dict(parts=parts)], delays=[1])}, parts=parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    export_batch(MODEL, 'author_map_marker_wire.py', (model(i) for i in range(4)), args.check)


if __name__ == '__main__':
    main()
