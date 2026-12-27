"""Build the offset Hunter lower-deck girders in their stock draw order."""
from copy import deepcopy
import re

from PIL import Image

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from hunter_deck_order import compare, order_models
from inventory import Resolver, component_map, load_prototypes


def main():
    batch = SurfaceBatch('hunter_support_lattice','HunterSupportLattice','CMU3DHunterLatticeSkin')
    resolver = Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    maps = list((bm.ROOT/'Content.CMU/Resources/Maps/CMU14/Ships/HunterShip').glob('*.yml'))
    refs = {ref.decode() for p in maps for ref in re.findall(
        rb'(?m)^- proto: (CMUHunterShipPlacedObjStructurePropInvulnCatwalkSupportSupportLattice\w+)\s*$',
        p.read_bytes())}
    sources = Sources()
    models = []
    for ref in sorted(refs):
        sprite = component_map(resolver.resolve(ref))['Sprite']
        rsi = sprite['sprite']
        layer, = sprite['layers']
        assert sprite['noRot'] and sprite['enableOverrideDir'] and sprite['overrideDir']=='South'
        assert layer == {'state':'support_lattice','color':'#6b675e'}
        frame = sources.frame(rsi,layer['state'],0)
        parts = [box('girder',(l/32-.5,.5-b/32,2.40),(r/32-.5,.5-t/32,2.52),
                     layer['color'],surface=batch.surface(crop),surfaceAxis='XY')
                 for l,t,r,b,crop in opaque_rects(frame)]
        offset = sprite.get('offset','0, 0')
        models.append(dict(type='cmu3DModel',id='CMU3DHunterLattice'+ref.split('South')[-1],label='Hunter support lattice',
            status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=rsi,referenceState=layer['state'],
            referenceDirection=0,sourceDirections=4,sourcePinnedFacing=True,sourceSpriteOffset=offset,groundOffset=offset,
            referenceTint=layer['color'],parts=parts,description='Original tinted girder artwork at its fixed map offset. Overhead height and beam thickness are inferred.'))
        batch.credit(rsi,sources.metadata[rsi])
    textures = {uid:Image.open(bm.resource_file(row['texture'])).convert('RGBA') for uid,row in batch.entries.items()}
    models = order_models(models,resolver,textures,batch.surface,map_paths=maps)
    _,counts,_ = compare(models,resolver,textures,map_paths=maps)
    assert not (counts['incorrect centered'] or counts['incorrect offset']),counts
    for model in models:
        model['spriteStates'] = {'support_lattice':dict(frames=[dict(parts=deepcopy(model['parts']))],delays=[1])}
    batch.write(models)
    print(counts)


if __name__=='__main__':
    main()
