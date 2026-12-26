"""Build the one-tile Navalis wood support with its original brown lattice texture."""
from copy import deepcopy
import json
from pathlib import Path

from PIL import Image
import yaml

import build_models as bm
from inventory import component_map, load_yaml

OWNER = 'AU14NavalisSupportBeamBrown1Tile'
MODEL = 'CMU3DField' + OWNER
BASIS = 'AU14NavalisSupportBeamAqua1Tile'
RSI = 'CMU14/Structures/navalis_support_beam.rsi'
STATE = 'support_beam_brown'
SURFACE = 'CMU3DNavalisBrownSupportArt'
SLOT = 31755


def build(root: Path, prototypes: Path, destination: Path):
    resources = root / 'Content.CMU/Resources'
    definitions = load_yaml((resources / 'Prototypes/CMU14/ZLevels/Building/supports.yml').read_bytes())
    definition = next(row for row in definitions if row.get('id') == OWNER)
    sprite = component_map(definition)['Sprite']
    assert sprite['noRot'] and sprite['sprite'] == RSI and sprite['state'] == STATE
    assert tuple(map(float, sprite['scale'].split(','))) == (.5, .5)
    art = resources / 'Textures' / RSI
    meta = json.loads((art / 'meta.json').read_bytes())
    assert meta['size'] == dict(x=64, y=64) and dict(name=STATE) in meta['states']
    raw = (art / (STATE + '.png')).read_bytes()
    with Image.open(art / (STATE + '.png')) as image, Image.open(art / 'support_beam_aqua.png') as basis:
        assert image.size == basis.size == (64, 64)
        assert image.convert('RGBA').getchannel('A').tobytes() == basis.convert('RGBA').getchannel('A').tobytes()
    rows = load_yaml((prototypes / 'colony_architecture_structural_frames.yml').read_bytes())
    existing = next(row for row in rows if row.get('sourcePrototypes') == [BASIS])
    assert existing['referenceRsi'] == RSI and existing['referenceState'] == 'support_beam_aqua'
    parts = deepcopy(existing['parts'])
    assert len(parts) == 4 and {p['surfaceAxis'] for p in parts} == {'XZ', 'YZ'}
    for part in parts:
        part['surface'] = SURFACE
    model = dict(type='cmu3DModel', id=MODEL, status='draft', label='Wooden support beam',
                 sourcePrototypes=[OWNER], referencePrototype=OWNER, referenceRsi=RSI,
                 referenceState=STATE, useEntityRotation=False, parts=parts,
                 description='Original wood lattice on the matching one-tile Navalis frame. Height and panel thickness are inferred.')
    target = destination / 'Content.CMU/Resources'
    texture = 'Textures/CMU14/ThreeD/NavalisWood/' + SURFACE + '.png'
    surface = dict(type='cmu3DSurface', id=SURFACE, atlasIndex=SLOT, texture='/' + texture)
    folder = (target / texture).parent
    folder.mkdir(parents=True, exist_ok=True)
    (target / texture).write_bytes(raw)
    (folder / 'LICENSE.txt').write_text(meta['license'] + '\n' + meta['copyright'] +
        '\nOriginal support_beam_brown sprite from ' + RSI + ' on a four-sided frame.\n', encoding='utf-8')
    path = target / 'ThreeD/Prototypes/World/colony_architecture_navalis_wood.yml'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump([model, surface], sort_keys=False, width=110), encoding='utf-8')


if __name__ == '__main__':
    build(bm.ROOT, bm.WORLD_SOURCE, bm.ROOT)
