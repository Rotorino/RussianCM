"""Model Hunter hull windows that replace the imported pose on cardinal smoothing."""
from copy import deepcopy
import json
import re

import yaml

import build_models as bm
from author_colony_hunter_glazing import window_shape
from inventory import Resolver, component_map, load_prototypes

OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_live_glazing.yml'


def main():
    resolver = Resolver(load_prototypes(bm.ROOT, include_art=False)[0]['entity'])
    refs = set()
    for path in (bm.ROOT / 'Content.CMU/Resources/Maps').rglob('*.yml'):
        refs.update(match.decode() for match in re.findall(
            rb'(?m)^- proto: (CMUHunterShipObjStructureWindowFramedColonyReinforcedYautjaPredWindow\w+)\s*$',
            path.read_bytes()))

    models = []
    for ref in sorted(refs):
        comps = component_map(resolver.resolve(ref))
        sprite = comps['Sprite']
        prefix = comps['IconSmooth']['base']
        assert comps['IconSmooth']['mode'] == 'CardinalFlags' and prefix == 'col_rwindow'
        assert sprite['noRot'] and sprite['enableOverrideDir'] and sprite['overrideDir'] == 'South'
        assert len(sprite['layers']) == 1 and set(sprite['layers'][0]) == {'state'}
        initial = sprite['layers'][0]['state']
        folder = bm.resource_file(sprite['sprite'])
        metadata = json.loads((folder / 'meta.json').read_text(encoding='utf-8-sig'))
        states = {}
        for source in metadata['states']:
            name = source['name']
            if name != initial and not re.fullmatch(prefix + r'\d+', name):
                continue
            assert source == {'name': name}
            family, mask = re.fullmatch(r'(.+?)(\d+)', name).groups()
            parts = window_shape(folder, family, int(mask))
            states[name] = dict(frames=[dict(parts=parts)], delays=[1])
        models.append(dict(type='cmu3DModel', id='CMU3DLiveHunterWindow'+initial.removeprefix('pred_window'),
            label='Hunter ship smoothed window', status='draft', sourcePrototypes=[ref], referencePrototype=ref,
            referenceRsi=sprite['sprite'], referenceState=initial, sourceDirections=1, useEntityRotation=False,
            sourceSpriteOffset='0, 0', groundOffset='0, 0', spriteStates=states,
            parts=deepcopy(states[initial]['frames'][0]['parts']),
            description='The initial imported pose and each available cardinal state use the corresponding '
                        'source sill and glass. Height, thickness and glass opacity are inferred.'))
    OUTPUT.write_text(yaml.safe_dump(models, sort_keys=False, width=110), encoding='utf-8')
    for model in bm.load_models(OUTPUT):
        assert bm.glb_bytes(model)[:4] == b'glTF'
    note = bm.ROOT / 'Content.CMU/Resources/Models/CMU14/Garrison/SOURCES_HUNTER_LIVE_GLAZING.md'
    note.write_text('# Hunter ship smoothed glazing\n\nThe source sprite selects the live geometry by RSI state. '
                    'The imported pred_window and smoothed col_rwindow families use separate source elevations. '
                    'The RSI omits col_rwindow masks 7, 11, 13, 14 and 15. Those states retain native presentation.\n\n'
                    + sprite['sprite'] + ': ' + metadata['license'] + '. ' + metadata['copyright'] + '\n',
                    encoding='utf-8')
    print(f'{len(models)} live windows, {sum(len(m["spriteStates"]) for m in models)} source states.')


if __name__ == '__main__':
    main()
