"""Bind access variants to the verified open/closed geometry of visually identical door prototypes."""
from collections import defaultdict
from copy import deepcopy
import re
import json
import yaml

import build_models as bm
from inventory import Resolver, component_map, load_prototypes, ResolutionError

ROOT = bm.ROOT
OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_door_variants.yml'
NOTE = ROOT / 'Content.CMU/Resources/Models/CMU14/Garrison/SOURCES_COLONY_DOOR_VARIANTS.md'
# Access policy, spawn contents and examination text can differ between exact
# art bindings. Door hardware, layer transforms, coloring and animation must agree.
VISUAL_COMPONENTS = ('Sprite', 'Fixtures', 'Door', 'Airlock', 'DoorBolt', 'Appearance', 'GenericVisualizer',
                     'ApcPowerReceiver', 'IconSmooth', 'AnimationPlayer', 'WiresVisuals', 'AirlockVisuals',
                     'DoorVisuals', 'Weldable', 'WiresPanel', 'PointLight', 'RMCPodDoor')


def main():
    kinds, _, _ = load_prototypes(ROOT, include_art=False)
    resolver = Resolver(kinds['entity'])
    placed = set()
    for path in (ROOT / 'Content.CMU/Resources/Maps').rglob('*.yml'):
        placed.update(v.decode().strip().strip('"\'') for v in re.findall(rb'(?m)^- proto:[ \t]*([^\r\n]*)',path.read_bytes()))
    world, by_ref = {}, {}
    for path in sorted(bm.WORLD_SOURCE.glob('*.yml')):
        if path == OUTPUT:
            continue
        text = path.read_text(encoding='utf-8-sig')
        if 'type: cmu3DModel' not in text:
            continue
        for model in yaml.load(text,Loader=yaml.CSafeLoader):
            if model['type'] != 'cmu3DModel':
                continue
            world[model['id']] = model
            for ref in model.get('sourcePrototypes',[]):
                by_ref[ref] = model['id']
    def signature(entity):
        c = component_map(entity)
        return json.dumps([c.get(name) for name in VISUAL_COMPONENTS],sort_keys=True)

    groups = defaultdict(list)
    same_visuals = defaultdict(list)
    for ref, owner in by_ref.items():
        model = world[owner]
        if (ref in kinds['entity'] and model.get('alternateDoorModel') and not model.get('directionalModels')
                and not model.get('windowMountTargets') and not model.get('doorSpriteStates')):
            same_visuals[signature(resolver.resolve(ref))].append(ref)
    for ref in sorted(placed - by_ref.keys()):
        if ref not in kinds['entity']:
            continue
        try:
            candidate = resolver.resolve(ref)
        except ResolutionError:
            continue
        c = component_map(candidate)
        if 'Door' not in c:
            continue
        matching = signature(candidate)
        for ancestor in [*candidate['_ancestors'], *same_visuals.get(matching, [])]:
            owner = by_ref.get(ancestor)
            if not owner:
                continue
            model = world[owner]
            # Native conditional adapters use their own explicit prototype contracts.
            if not model.get('alternateDoorModel') or model.get('directionalModels') or model.get('windowMountTargets'):
                continue
            opposite = world[model['alternateDoorModel']]
            if opposite.get('alternateDoorModel') != owner or 'doorSpriteStates' in model:
                continue
            if matching == signature(resolver.resolve(ancestor)):
                groups[owner].append(ref)
                break
    models, notes = [], []
    for owner, refs in sorted(groups.items()):
        model = world[owner]
        opposite = world[model['alternateDoorModel']]
        a, b = 'CMU3DDoorVariants' + owner, 'CMU3DDoorVariants' + owner + 'Alternate'
        for src, uid, alt, exact in ((model,a,b,refs),(opposite,b,a,[])):
            # Source RSI and reference states come from the reviewed pair. Preserve
            # its casing, placement and both reciprocal state transitions verbatim.
            clone = deepcopy(src)
            clone.update(id=uid,alternateDoorModel=alt,sourcePrototypes=exact,
                         referencePrototype=src.get('referencePrototype') or next(iter(src.get('sourcePrototypes',[])),refs[0]))
            models.append(clone)
        notes.append(f"- `{owner}` / `{opposite['id']}` — {', '.join(refs)}.")
    if not models:
        raise ValueError('No exact door pair matches were found')
    OUTPUT.write_text(yaml.safe_dump(models,sort_keys=False,width=110),encoding='utf-8')
    for model in bm.load_models(OUTPUT):
        assert bm.glb_bytes(model)[:4] == b'glTF'
    NOTE.write_text('# Exact door access variants\n\nThe following saved prototypes match a mapped door in '
                    'sprite layers, appearance, door state, animation settings, fixtures and visual hardware. '
                    'Each assembly uses the complete existing pair of stable poses. State transitions follow the '
                    'original door presentation. Source geometry, textures and attribution are inherited from '
                    'the named assemblies.\n\n' + '\n'.join(notes)+'\n',encoding='utf-8')
    print(f'{len(groups)} stable pose pairs cover {sum(map(len,groups.values()))} more exact door prototypes.')


if __name__ == '__main__':
    main()
