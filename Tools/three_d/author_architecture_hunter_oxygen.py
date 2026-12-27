"""Form the stock Hunter oxygen canisters beneath the router and beside the platform trim."""
from copy import deepcopy
import json

from author_architecture_hunter_beds import panels

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def main():
    sites = json.loads((GENERATED/'architecture-hunter-oxygen-bays.json').read_bytes())['placements']
    refs = {r['prototype'] for r in sites}
    inventory = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites = {p['id']:p['sprite'] for p in inventory['prototypes'] if p['id'] in refs}
    batch = SurfaceBatch('hunter_oxygen', 'HunterOxygen', 'CMU3DHunterOxygenArt')
    models = []
    art = Sources()
    y,x = np.indices((32,32))
    for ref in sorted(refs):
        sprite = sprites[ref]
        assert sprite['layers'] == [{'state':'blue'}] and sprite['overrideDir'] == 'South'
        rsi = sprite['sprite']
        image = np.asarray(art.frame(rsi, 'blue'))
        offset = sprite.get('offset', '0,0')
        dx,dy = [round(float(v)*32)/32 for v in offset.split(',')]
        assert (dx,dy) in ((0,0),(-1/32,.25))
        barrel = (y >= 12) & (y < 28)
        outside = (x < 10) | (x >= 22)
        ring = barrel & ((y == 16) | (y == 20) | (y == 24))
        zones = [('upper handle', y < 6, .083), ('collar', (y >= 6) & (y < 12), .147),
                 ('barrel rim', barrel & outside & ~ring, .15),
                 ('barrel', barrel & ~outside & ~ring, .208),
                 ('band', ring, .217), ('base', y >= 28, .162)]
        parts = []
        for label, mask, radius in zones:
            region = image.copy()
            region[~mask] = 0
            for l,t,r,b,crop in opaque_rects(Image.fromarray(region)):
                # The source leaves one blank row beneath the curved foot.
                # Extend the bottom edge alone to the deck.
                low = 0 if b == 31 else (32-b)/32
                high = (32-t)/32
                parts.append(box(label, ((l-16)/32,-radius,low), ((r-16)/32,radius,high),
                                 '#FFFFFF', surface=batch.surface(crop), surfaceAxis='XZ'))
        assert len(parts) <= 128
        models.append(dict(type='cmu3DModel', id='CMU3DHunterOxygen'+('Offset' if dx else 'Bay'),
                           label='Hunter oxygen canister', status='draft', sourcePrototypes=[ref],
                           referencePrototype=ref, referenceRsi=rsi, referenceState='blue', referenceDirection=0,
                           sourceDirections=1, sourcePinnedFacing=True, sourceSpriteOffset=offset,
                           groundOffset=f'{dx},{dy}', parts=parts,
                           spriteStates={'blue':dict(delays=[1],frames=[dict(parts=parts)])},
                           description='Saved stationary canister with a single pinned blue layer. '
                           'The barrel radius, raised bands and foot extension through the blank bottom row are inferred.'))
        batch.credit(rsi, art.metadata[rsi])
    assert len(models) == 2
    port = 'CMUHunterShipPlacedGasPortMapConnectorNorth'
    sprite, = (p['sprite'] for p in inventory['prototypes'] if p['id'] == port)
    layer = sprite['layers'][1]
    assert sprite['overrideDir'] == 'North' and layer['state'] == 'map_connector'
    rsi = sprite['sprite']
    image = art.frame(rsi, 'map_connector', 1)
    top = 1/64
    pieces = panels(image, y < 6, 0, top, 'neck', batch, layer['color'])
    pieces += panels(image, y >= 6, 0, top, 'socket', batch, layer['color'])
    batch.credit(rsi, art.metadata[rsi])
    models.append(dict(type='cmu3DModel',id='CMU3DHunterOxygenPort',label='Hunter canister floor port',
                       status='draft',sourcePrototypes=[port],referencePrototype=port,referenceRsi=rsi,
                       referenceState='map_connector',referenceDirection=1,sourceDirections=4,sourcePinnedFacing=True,
                       referenceTint=layer['color'],sourceSpriteOffset='0,0',groundOffset='0,0',parts=pieces,
                       spriteStates={'map_connector':dict(delays=[1],frames=[dict(parts=pieces)])},
                       description='Covered gas line with the exposed north-facing tinted connector. Half-pixel relief is inferred.'))
    raised = deepcopy(next(m for m in models if m['id']=='CMU3DHunterOxygenOffset'))
    raised.update(id=raised['id']+'RaisedDeck',sourcePrototypes=[],
                  description='Saved offset canister bearing on a visible port. Only the bottom of the foot is shortened by half a pixel.')
    for part in raised['parts']:
        a,b,z = part['min'].split(',')
        if float(z)==0:
            part['min'] = f'{a},{b}, {top}'
    models.append(raised)
    batch.write(models)


if __name__ == '__main__':
    main()
