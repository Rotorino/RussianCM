"""Field belts and pouches in their stock ground poses."""
import argparse

import build_models as bm
from author_map_medic_belts import ROOT, STATES, composite
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from painted_panels import painted_panels

MODEL = bm.WORLD_SOURCE / 'cmu_map_fieldbelts.yml'
PREFIX = 'CMU3DMapFieldBelt'
OWNERS = {
    'Pouch': ('RMCBeltUtilityGeneral', ROOT + 'sparepouch/'),
    'Webbing': ('CMBeltMarine', ROOT + 'marine/'),
    'Medic': ('AU14BeltMedicBagBlack', 'CMU14/Clothing/UniversalBelts/Black/medicbag.rsi'),
    'Tools': ('AU14BeltUtilityFilled', ROOT + 'utility.rsi'),
}
FABRICS = {'': 'jungle-classic.rsi', 'Snow': 'snow-urban.rsi', 'Desert': 'desert.rsi'}


def profile(style, state, x, y):
    if style in ('Webbing', 'Tools'):
        if x < 2 or x >= 30:
            return 'Strap', .035
        if 13 <= x < 19:
            return 'Buckle', .058
    if style == 'Medic' and (x < 6 or x >= 25):
        return 'Waist band', .035
    if style == 'Pouch' and (x < 7 or x >= 25):
        return 'Gusset', .062
    if y < 16 or y >= (26 if style == 'Medic' else 24):
        return 'Bound edge', .086
    if y < 20:
        return 'Foldover flap', .152 if state == 'full' else .134
    return 'Pocket', .118


def geometry(image, style, state):
    # Split at the strap ends and central fastener before fitting relief.
    # An unbroken outline otherwise turns the whole belt into one flat slab.
    seams = {'Pouch': [0, 7, 25, 32], 'Medic': [0, 6, 25, 32],
             'Webbing': [0, 2, 13, 19, 30, 32], 'Tools': [0, 2, 13, 19, 30, 32]}[style]
    folds = [14, 20, 24, 32] if style == 'Medic' else [14, 20, 23, 32] if style == 'Pouch' else [14, 20, 32]
    assert image.getbbox()[1] >= folds[0]
    if style == 'Pouch':
        # Raised stitching at the perimeter leaves the central backing pad
        # in contact with the shelf, clear of rivets and the turn-under.
        yield part('Backing pad', [-.1875, -.21875, 0], [.1875, .03125, .005], '#1B1B18')
    for l, r in zip(seams, seams[1:]):
        for t, b in zip(folds, folds[1:]):
            crop = image.crop((l, t, r, b))
            if not (bounds := crop.getbbox()):
                continue
            left, top = l+bounds[0], t+bounds[1]
            heights = {}
            for x, y, w, h, rgba, level in painted_panels(crop.crop(bounds)):
                x += left
                y += top
                if level:
                    label, base = 'Stitching and trim', heights[level-1]
                    upper = base + .00075
                else:
                    label, upper = profile(style, state, x+w/2, y+h/2)
                    base = 0
                    if style == 'Pouch' and t == 23:
                        label, base, upper = 'Turned seam', .009, .024
                    elif style == 'Pouch':
                        base = .005
                    if style == 'Pouch' and 7 <= x < 25 and t == 20:
                        label, upper = 'Pocket', .152 if state == 'full' else .134
                    if style == 'Medic' and t == 24:
                        # The folded return clears both the raised rack trim and
                        # its .077-tile higher end caps, retaining the full print.
                        label, base, upper = 'Folded return', .079, .116
                heights[level] = upper
                yield part(label, [(x-16)/32, (16-y-h)/32, base],
                           [(x+w-16)/32, (16-y)/32, upper], '#%02X%02X%02X' % rgba[:3])


def models():
    src = Sources()
    for style, (owner, path) in OWNERS.items():
        for suffix, variant in (FABRICS if path.endswith('/') else {'': ''}).items():
            rsi = path + variant
            poses = {}
            for state in STATES:
                image = composite(src, rsi, state)
                parts = list(geometry(image, style, state))
                assert len(parts) <= 128
                poses[state] = dict(frames=[dict(parts=parts)], delays=[1])
            yield dict(type='cmu3DModel', id=PREFIX+style+suffix, label='Field belt '+style+' '+suffix,
                       status='draft', sourcePrototypes=[] if suffix else [owner], referencePrototype=owner,
                       referenceRsi=rsi, referenceState='icon', sourceDirections=1, sourceSpriteOffset='0,0',
                       sourceSpriteRotates=True, useEntityRotation=True, placement='surface',
                       parts=poses['icon']['frames'][0]['parts'], spriteStates=poses,
                       description='See SOURCES_MAP_FIELDBELTS.md.')


def author(check):
    export_batch(MODEL, 'author_map_fieldbelts.py', list(models()), check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
