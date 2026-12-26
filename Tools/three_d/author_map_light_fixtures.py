"""Author CMU landing-zone and blue wall lights from their source RSI states."""
import argparse
import json

import yaml

import build_models as bm
from map_fixture_batch import RSI_YAW_OFFSET, export_batch
from author_redux_coverage import Sources, part

WORLD = bm.SOURCE / 'World'
MODEL = WORLD / 'cmu_map_light_fixtures.yml'
LANDING = '_RMC14/Objects/Misc/Lights/landinglight.rsi'
DIRECTIONS = ('South', 'North', 'East', 'West')


def color(image, x, y):
    r, g, b, alpha = image.getpixel((x, y))
    assert alpha == 255
    return f'#{r:02X}{g:02X}{b:02X}'


def footprint(label, rect, low, high, tint):
    left, top, right, bottom = rect
    return part(label, [(left-16)/32, (16-bottom)/32, low],
                [(right-16)/32, (16-top)/32, high], tint)


def strip(image):
    x, y, right, bottom = image.getbbox()
    horizontal = right - x == 32
    assert sorted((right-x, bottom-y)) == [5, 32]
    rail = footprint('Recessed casing', (x, y, right, bottom), 0, .025, color(image, x, y))
    parts = [rail]
    for i in range(4):
        rect = ((x+i*8, y+1, x+(i+1)*8, bottom-1) if horizontal else
                (x+1, y+i*8, right-1, y+(i+1)*8))
        tint = color(image, *rect[:2])
        assert image.crop(rect).getcolors() == [(24, image.getpixel(rect[:2]))]
        parts.append(footprint(f'Inset lens {i+1}', rect, .025, .04, tint))
    return parts


def spoke(image):
    # The seven-pixel bolted foot is the ground contact in the south elevation.
    cx, cy = .5/32, -10.5/32

    def cylinder(label, diameter, start, end, sample):
        radius = diameter / 64
        return part(label, [cx-radius, cy-radius, start/32], [cx+radius, cy+radius, end/32],
                    color(image, *sample), 'CylinderZ')

    parts = [cylinder('Base plate', 7, 0, 1, (16, 28)),
             cylinder('Foot casting', 6, 1, 3, (16, 26)),
             cylinder('Pole socket', 4, 3, 5, (16, 24)),
             cylinder('Beacon sleeve', 3, 5, 23, (15, 10)),
             part('Forward lens', [cx-.5/32, cy-1.52/32, 6/32],
                  [cx+.5/32, cy-1.35/32, 23/32], color(image, 16, 10))]
    for row in (5, 4, 3, 2):
        parts.append(cylinder(f'Beacon crown band {6-row}', 3, 28-row, 29-row, (16, row)))
    return parts


def landing_models():
    sources = Sources()
    meta = json.loads((bm.resource_file(LANDING) / 'meta.json').read_text())
    strip_ids = ['CMU3DMapLandingStrip' + name for name in DIRECTIONS]
    for direction, uid in enumerate([*strip_ids, 'CMU3DMapLandingSpoke']):
        standing = direction == 4
        reference = 'lz_spoke_light' if standing else 'landingstripe'
        states = {}
        for entry in meta['states']:
            name = entry['name']
            if not name.startswith(reference):
                continue
            index = 0 if standing else direction
            delays = entry.get('delays', [[1]] * entry.get('directions', 1))[index]
            frames = []
            for n in range(len(delays)):
                image = sources.frame(LANDING, name, index, n)
                frames.append(dict(parts=spoke(image) if standing else strip(image)))
            states[name] = dict(frames=frames, delays=delays)
        refs = ['LandingZoneLightStanding'] if standing else (
            ['LandingZoneLight' + n for n in ('One', 'Two', 'Three', 'Four')] if direction == 0 else [])
        model = dict(type='cmu3DModel', id=uid, status='draft',
                     label='Standing landing beacon' if standing else f'Landing strip ({DIRECTIONS[direction]})',
                     sourcePrototypes=refs, referenceRsi=LANDING, referenceState=reference,
                     sourceSpriteOffset=[0, 0], sourceSpriteRotates=True,
                     sourceDirections=1 if standing else 4, spriteStates=states,
                     parts=states[reference]['frames'][0]['parts'],
                     description='Source-frame landing lights. See SOURCES_MAP_LIGHT_FIXTURES.md.')
        if not standing:
            model.update(referenceDirection=direction, directionalModels=strip_ids, yawOffset=RSI_YAW_OFFSET[direction])
        yield model


def blue_tube():
    entries = yaml.load((WORLD / 'garrison_environment.yml').read_text(encoding='utf-8'), Loader=yaml.CSafeLoader)
    model = next(entry for entry in entries if entry['id'] == 'CMU3DWallTubeLight')
    model.update(id='CMU3DMapBlueSingleTube', label='Blue single wall tube', referenceState='btube1',
                 sourcePrototypes=['RMCLightFixtureBlue' + suffix for suffix in
                                   ('', 'Offset', 'AlwaysPowered', 'AlwaysPoweredOffset')],
                 description='Blue single-tube fixture with five powered states. See SOURCES_MAP_LIGHT_FIXTURES.md.')
    states = {'b' + key: value for key, value in model['poweredLightStates'].items()}
    image = Sources().frame(model['referenceRsi'], 'btube1')
    samples = {'Tube 1 glass body': (16, 36), 'Tube 1 glass front': (16, 38),
               'Tube 1 glass highlight': (16, 37)}
    for piece in states['btube1']['parts']:
        if piece['label'] in samples:
            piece['color'] = color(image, *samples[piece['label']])
    model.update(poweredLightStates=states, parts=states['btube1']['parts'])
    return model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    export_batch(MODEL, 'author_map_light_fixtures.py', [*landing_models(), blue_tube()], args.check)


if __name__ == '__main__':
    main()
