"""Build the saved Hunter prison-table assemblies from their fixed source facings."""
from copy import deepcopy
import re

from PIL import Image

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes


def furniture(frame, tint, batch):
    parts, supports = [], []
    projected = Image.new('RGBA', frame.size)

    def board(name, rect, low, high, supported=False):
        x, y, right, bottom = rect
        for i, (l, t, r, b, crop) in enumerate(opaque_rects(frame.crop(rect))):
            label = f'{name} {i}'
            parts.append(box(label, ((x+l-16)/32, (16-y-b)/32, low), ((x+r-16)/32, (16-y-t)/32, high),
                             tint, surface=batch.surface(crop), surfaceAxis='XY'))
            projected.paste(crop, (x+l, y+t))
            if supported:
                supports.append(label)

    l, t, r, b = frame.getbbox()
    # Exposed southern ends have a five-row apron and two painted rows of feet.
    # Joined ends continue to the adjacent tile and carry the deck out to row 31.
    closed_end = b == 30
    end = 24 if closed_end else b
    for i, x in enumerate([l+1,r-5]):
        for j, y in enumerate([t+2,end-5]):
            board(f'leg {i} {j}', (x,y,x+3,y+3), 0, .77)
        board(f'side panel {i}', (x,t+3,x+2,end-3), .25, .77)
    board('worktop', (l,t,r,end), .77, .86, True)
    if closed_end:
        board('apron', (l,24,r,28), .65, .77)
        board('front feet', (l,28,r,b), 0, .65)
    assert frame.tobytes() == projected.tobytes() and supports
    return parts, supports


def main():
    batch = SurfaceBatch('hunter_tables', 'HunterPrisonTables', 'CMU3DHunterTableArt')
    resolver = Resolver(load_prototypes(bm.ROOT, include_art=False)[0]['entity'])
    maps = (bm.ROOT/'Content.CMU/Resources/Maps/CMU14/Ships/HunterShip').glob('*.yml')
    prefix = 'CMUHunterShipPlacedTableReinforced'
    refs = {r.decode() for p in maps for r in re.findall(rb'(?m)^- proto: ('+prefix.encode()+rb'\w+)\s*$',p.read_bytes())}
    facings = ('South','North','East','West','SouthEast','SouthWest','NorthEast','NorthWest')
    sources, models = Sources(), []
    for ref in sorted(refs):
        components = component_map(resolver.resolve(ref))
        sprite = components['Sprite']
        layer, = sprite['layers']
        state, tint, rsi = layer['state'], layer['color'], sprite['sprite']
        assert sprite['noRot'] and sprite['enableOverrideDir'] and 'PlaceableSurface' in components
        sources.frame(rsi,state)
        meta = sources.metadata[rsi]
        pose = next(s for s in meta['states'] if s['name']==state)
        directions = pose.get('directions',1)
        direction = facings.index(sprite['overrideDir']) if directions>1 else 0
        assert direction < directions and 'delays' not in pose
        parts, supports = furniture(sources.frame(rsi,state,direction), tint, batch)
        models.append(dict(type='cmu3DModel',id='CMU3DHunterTable'+ref.removeprefix(prefix),
            label='Hunter reinforced table',status='draft',sourcePrototypes=[ref],referencePrototype=ref,
            referenceRsi=rsi,referenceState=state,referenceTint=tint,referenceDirection=direction,
            sourceDirections=directions,sourcePinnedFacing=True,sourceSpriteOffset='0, 0',parts=parts,
            supportSurfaces=supports,spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
            description='Original fixed-facing table surface, apron and feet. Worktop height, side panels and concealed leg positions are inferred.'))
        batch.credit(rsi,meta)
    batch.write(models)


if __name__=='__main__':
    main()
