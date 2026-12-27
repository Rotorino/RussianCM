"""Place the existing drone skull relief alongside the Hunter throne at the saved pivot."""
from copy import deepcopy
import json
import yaml

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED


def main():
    proof = json.loads((GENERATED / 'architecture-hunter-throne-skull-fit.json').read_bytes())
    assert all(row['hullContacts'] == row['pixels'] and not any(t['projectedPixels'] for t in row['throne'])
               for row in proof['checks'])
    gallery = json.loads((GENERATED / 'architecture-hunter-gallery-inventory.json').read_bytes())['mounts']
    target, = [r for r in gallery if (r['uid'], r['path']) == (proof['uid'], proof['path'])]
    donor = next(r for r in gallery if r['prototype'] == proof['donorPrototype'])
    assert donor['state'] == target['state'] and donor['source'] == target['source']
    source = bm.WORLD_SOURCE / 'colony_architecture_hunter_gallery_trophies.yml'
    model, = [deepcopy(m) for _, group in bm.model_files(source) for m in group
              if m.get('referencePrototype') == donor['prototype']]
    delta = (target['offset'][1] - target['wallRowHint']) - (donor['offset'][1] - donor['wallRowHint'])
    for part in model['parts']:
        for key in ('min', 'max'):
            x, y, z = map(float, part[key].split(','))
            part[key] = f'{x:g}, {y:g}, {z + delta:.7f}'.rstrip('0').rstrip('.')
    state = target['state']
    model['spriteStates'][state]['frames'][0]['parts'] = model['parts']
    ref = target['prototype']
    model.update(id='CMU3DGallery'+ref, sourcePrototypes=[ref], referencePrototype=ref,
                 sourceSpriteOffset='0,0', groundOffset='0,1',
                 description='Existing gallery drone skull placed low on the hull beside the throne. Elevation and relief depth are inferred.')
    path = bm.WORLD_SOURCE / 'colony_architecture_hunter_throne_skull.yml'
    path.write_text(yaml.safe_dump([model], sort_keys=False, width=110), encoding='utf-8')


if __name__ == '__main__':
    main()
