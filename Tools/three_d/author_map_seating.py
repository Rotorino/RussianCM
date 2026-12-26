"""CMU14: source-sampled restraint seats, pilot chairs and colony furniture."""
import argparse

import build_models as bm
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.SOURCE / 'World/cmu_map_seating.yml'
FOLDER = '_RMC14/Structures/Furniture/'
SEATS = (
    ('vehicle_seats', 'base', 'restraint', ['CMSeatPassenger']),
    ('vehicle_seats', 'vehicle_seat', 'restraint', ['RMCSeatWhite']),
    ('hotseat', 'base', 'restraint', ['RMCSeatDark']),
    ('vehicle_seats', 'pilot_chair', 'pilot', ['CMSeatPilot', 'RMCSeatDriver']),
    ('vehicle_seats', 'chair', 'hunter', ['RMCSeatHunter']),
    ('chairs', 'comfychair_alien', 'hunter', ['RMCChairComfyAlien']),
    ('chairs', 'chair_alt', 'folding', ['CMChairAlt']),
    ('chairs', 'wooden_chair_wings', 'wood', ['CMChairWoodWings']),
    ('chairs', 'comfychair_beige', 'office', ['CMChairComfyBeige']),
    ('chairs', 'comfychair_orange', 'office', ['CMChairComfyOrange']),
    ('chairs', 'comfychair_delta', 'office', ['CMChairComfyDelta']),
    ('chairs', 'ai_interface_chair', 'office', ['AU14ChairComfyAIMUTHUR']),
)


def geometry(image, style):
    x0, top, x1, bottom = image.getbbox()
    width = (x1-x0)/32
    w = width/2
    parts = []

    def tone(x, y):
        r, g, b, alpha = image.getpixel((x, y))
        if not alpha:
            # The wood back has an open center. Sample the nearest opaque
            # pixel on the same source row without filling the physical opening.
            options = [u for u in range(x0, x1) if image.getpixel((u, y))[3]]
            if not options:
                raise ValueError(f'No source color in row {y}')
            return tone(min(options, key=lambda u: abs(u-x)), y)
        return f'#{r:02X}{g:02X}{b:02X}'

    def add(label, lo, hi, sample, shape='Box'):
        parts.append(part(label, lo, hi, tone(*sample), shape))

    seat = (16, 22)
    frame = (x0+1, 23)
    facing = (16, 13)
    side = (x0+2, 19)
    height = (bottom-top)/32 * 1.35
    seat_z = .43
    if style == 'folding':
        for x in (-w, w-.045):
            for reverse in (False, True):
                add('Crossed folding leg', [x, -.24, 0], [x+.045, .24, seat_z], frame,
                    'SlantedYReverse' if reverse else 'SlantedY')
            add('Back frame rail', [x, .18, seat_z], [x+.045, .23, height], frame)
        add('Hinged fabric seat', [-w+.02, -.24, seat_z], [w-.02, .22, seat_z+.07], seat)
        add('Upper back frame', [-w, .18, height-.04], [w, .23, height], frame)
        add('Back strap', [-w+.03, .175, height-.28], [w-.03, .225, height-.12], facing)
    elif style == 'wood':
        for x in (-w, w-.07):
            add('Front leg', [x, -.23, 0], [x+.07, -.16, seat_z], frame)
            add('Rear stile', [x, .17, 0], [x+.07, .24, height], frame)
        add('Wood seat', [-w, -.24, seat_z], [w, .24, seat_z+.09], seat)
        add('Crest rail', [-w, .17, height-.14], [w, .24, height], (16, 6))
        add('Lower back rail', [-w, .17, height-.39], [w, .24, height-.33], facing)
    else:
        if style == 'office':
            add('Swivel base', [-w*.65, -.17, 0], [w*.65, .17, .07], frame, 'CylinderZ')
            add('Swivel column', [-.05, -.05, .07], [.05, .05, seat_z], frame, 'CylinderZ')
        else:
            add('Mounting plate', [-w, -.29, 0], [w, .28, .07], frame)
            add('Seat plinth', [-w*.83, -.24, .07], [w*.83, .24, seat_z], frame)
        add('Seat pan', [-w, -.29, seat_z], [w, .26, seat_z+.065], frame)
        add('Seat pad', [-w*.86, -.27, seat_z+.065], [w*.86, .21, seat_z+.145], seat)
        back_top = height * (.77 if style == 'restraint' else .91)
        add('Back shell', [-w*.87, .155, seat_z+.07], [w*.87, .29, back_top], side)
        for row, y in enumerate((17, 14, 10)):
            z = seat_z+.145 + (back_top-seat_z-.145)*row/3
            z1 = seat_z+.145 + (back_top-seat_z-.145)*(row+1)/3
            add('Padded back section', [-w*.73, .12, z], [w*.73, .17, z1-.009], (16,y))
        if style == 'restraint':
            for x in (-w, w-.047):
                add('Brace pivot housing', [x, -.09, seat_z], [x+.047, .28, seat_z+.24], frame)
                add('Rear brace riser', [x, .21, seat_z+.23], [x+.047, .27, height-.18], frame)
                add('Overhead brace elbow', [x, .08, height-.18], [x+.047, .27, height], frame,'SlantedY')
                add('Overhead brace arm', [x, -.23, height-.05], [x+.047, .11, height], frame)
            add('Overhead crossbar', [-w, -.23, height-.05], [w, -.18, height], frame)
        if style in ('pilot','hunter'):
            for x in (-w, w-.07):
                add('Side bolster', [x, -.24, seat_z+.05], [x+.07, .19, seat_z+.25], side)
                add('Upper side support', [x, .18, back_top-.12], [x+.07, .28, height], frame)
            if style == 'pilot':
                for x, sample in ((-w+.018,(8,21)), (w-.055,(23,21))):
                    add('Arm console', [x, -.17, seat_z+.25], [x+.04, -.09, seat_z+.275], sample)
    return parts


def trim_panel(image, top, bottom):
    # Use only the connected opaque upholstery across the source centerline.
    left, right = 16, 17
    while left > 0 and all(image.getpixel((left-1, y))[3] == 255 for y in range(top,bottom)):
        left -= 1
    while right < 32 and all(image.getpixel((right, y))[3] == 255 for y in range(top,bottom)):
        right += 1
    if right-left > 8:
        left += 2
        right -= 2
    return (left, top, right, bottom)


def upholstery(parts, img, resources, prefix):
    # Separate thin surface volumes leave the sides and feet as solid material.
    samples = {'Seat pad': (19, 24), 'Hinged fabric seat': (17, 23),
               'Wood seat': (17, 24), 'Crest rail': (5, 8), 'Back strap': (9, 12)}
    back_rows = iter(((15,18), (12,15), (8,12)))
    panels = []
    for i, piece in enumerate(parts):
        label = piece['label']
        rows = next(back_rows) if label == 'Padded back section' else samples.get(label)
        if not rows:
            continue
        lo, hi = piece['min'][:], piece['max'][:]
        axis = 'XY' if label in ('Seat pad','Hinged fabric seat','Wood seat') else 'XZ'
        if axis == 'XY':
            lo[2], hi[2] = hi[2], hi[2]+.001
        else:
            lo[1], hi[1] = lo[1]-.001, lo[1]
        uid = resources.crop(prefix+str(i), img, trim_panel(img, *rows))
        panels.append(part(label+' fabric or finish',lo,hi,'#FFFFFF',surface=uid,surfaceAxis=axis))
    return parts + panels


def models(resources):
    sources = Sources()
    for folder, state, style, refs in SEATS:
        rsi = FOLDER + folder + '.rsi'
        image = sources.frame(rsi, state)
        meta = sources.metadata[rsi]
        definition = next(s for s in meta['states'] if s['name'] == state)
        yield dict(type='cmu3DModel', id='CMU3DMap' + refs[0], label=refs[0], status='draft',
                   sourcePrototypes=refs, referenceRsi=rsi, referenceState=state,
                   sourceDirections=definition.get('directions',1),
                   description='Source-sampled seat, frame and fittings. See SOURCES_MAP_SEATING.md.',
                   parts=upholstery(geometry(image, style), image, resources, refs[0]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    resources = FixtureSurfaces('Seating', 36864, 37063, check)
    entries = list(models(resources))
    resources.finish()
    export_batch(MODEL, 'author_map_seating.py', entries, check)
