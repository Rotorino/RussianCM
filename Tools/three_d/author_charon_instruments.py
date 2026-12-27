# CMU14
"""Three-legged survey instruments on Charon's Crucible."""
from copy import deepcopy
from hashlib import sha256
from itertools import groupby

import yaml

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part, serialize
from map_fixture_batch import RSI_YAW_OFFSET

ART = 'CMU14/Structures/CM13/ice_colony_props.rsi'
WORLD_FILE = 'cmu_map_charon_instruments.yml'
FACES = ('South', 'North', 'East', 'West')


def geometry(pic, surveying, direction, texture):
    # The camera head turns while the leg spread remains fixed in the source.
    # Treat the two superposed left struts as separate front and rear legs.
    for l, t, r, b, rgba in runs(pic.crop((0, 0, 32, 16))):
        center = (l+r)/2
        core = 15 <= center <= 18
        if (surveying and t >= 11) or (t >= 13 and core):
            label, front, back = 'Column', -.046875, .046875
        elif not surveying and b <= 5:
            label, front, back = 'Aerial', -.016, .016
        elif not core and (l < 13 or r > 20):
            label, front, back = 'Optics' if surveying else 'Side bracket', -.073, .073
        else:
            label = 'Survey camera' if surveying else 'Instrument case'
            front, back = (-.103 if max(rgba[:3]) >= 110 else -.092), .092
        # The east handle meets the case diagonally. Extend a quarter pixel
        # behind the edge to provide two joints without covering another pixel center.
        if not surveying and direction == 2 and l == 19 and 8 <= t < 10:
            l -= .25
        yield part(label, [(l-16.5)/32, front, (31-b)/32],
                   [(r-16.5)/32, back, (31-t)/32], '#'+bytes(rgba[:3]).hex().upper())

    # Fit the opaque strips of the common folding stand. Every step shoulders
    # the next, with a narrow split below the hub and three separate feet.
    for y in range(16, 31):
        for opaque, columns in groupby(range(32), key=lambda x: pic.getpixel((x, y))[3] == 255):
            if not opaque:
                continue
            xs = list(columns)
            left, right = xs[0], xs[-1]+1
            strip = pic.crop((left, y, right, y+1))
            if len(strip.getcolors()) == 1:
                color = '#'+bytes(strip.getpixel((0, 0))[:3]).hex().upper()
                finish = {}
            else:
                color = '#FFFFFF'
                finish = dict(surface=texture(strip), surfaceAxis='XZ')
            if y <= 20:
                beams = [('Hinge', -.07, .07)]
            elif right <= 16:
                spread = .045 + (y-21)*.016
                beams = [('Near leg', -spread-.033, -spread+.033),
                         ('Rear leg', spread-.033, spread+.033)]
            else:
                beams = [('Side leg', -.042, .042)]
            for label, front, back in beams:
                yield part(label, [(left-16.5)/32, front, (30-y)/32],
                           [(right-16.5)/32, back, (31-y)/32], color, **finish)


def build():
    src = Sources()
    root = bm.ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/CharonInstruments'
    root.mkdir(parents=True, exist_ok=True)
    surfaces = {}

    def texture(strip):
        key = 'CMU3DInstrumentStand' + sha256(strip.tobytes()).hexdigest()[:20]
        if key not in surfaces:
            strip.save(root/(key+'.png'))
            surfaces[key] = dict(type='cmu3DSurface', id=key, atlasIndex=53850+len(surfaces),
                                 texture=f'/Textures/CMU14/ThreeD/CharonInstruments/{key}.png')
        return key

    models = []
    for kind in ('Surveying', 'Measuring'):
        owner = 'CMUProp'+kind+'Device'
        state = kind.lower()+'_device'
        names = ['CMU3DCharon'+kind+face for face in FACES]
        for direction, name in enumerate(names):
            pic = src.frame(ART, state, direction)
            parts = list(geometry(pic, kind == 'Surveying', direction, texture))
            assert len(parts) <= 128 and pic.getbbox()[3] == 31
            poses = {state: dict(frames=[dict(parts=deepcopy(parts))], delays=[1])}
            models.append(dict(type='cmu3DModel', id=name, label=kind+' device '+FACES[direction],
                               status='draft', sourcePrototypes=[owner] if direction == 0 else [],
                               referencePrototype=owner, referenceRsi=ART, referenceState=state,
                               sourceDirections=4, referenceDirection=direction, directionalModels=names,
                               sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                               yawOffset=RSI_YAW_OFFSET[direction], placement='floor',
                               description='Saved tripod elevation. Housing depth and rear leg spread inferred.',
                               parts=parts, spriteStates=poses))
    meta = src.metadata[ART]
    (root/'LICENSE.txt').write_text(f"{ART}: {meta['license']}. {meta['copyright']}\n", encoding='utf8')
    entries = serialize(models)+list(surfaces.values())
    (bm.WORLD_SOURCE/WORLD_FILE).write_text(yaml.safe_dump(entries, sort_keys=False, width=110), encoding='utf8')


if __name__ == '__main__':
    build()
