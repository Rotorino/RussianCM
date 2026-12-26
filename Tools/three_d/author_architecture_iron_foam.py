"""Build the five source-owned layers of RMC's iron foam wall and replay all edge masks."""
import json

import build_models as bm
import foam_wall_states as foam
from architecture_surface_batch import SurfaceBatch
from author_foam_wall import geometry, projection, serialize, source_image
from inventory import Resolver, component_map, load_prototypes


class IronCrops:
    def __init__(self, batch):
        self.batch = batch
        self.registry = {}

    def crop(self, image, rect, state):
        crop = image.crop(rect)
        uid = self.batch.surface(crop)
        self.registry[uid] = {'image': crop}
        return uid


def main():
    ref = 'RMCFoamedIronMetal'
    resolver = Resolver(load_prototypes(bm.ROOT, include_art=False)[0]['entity'])
    components = component_map(resolver.resolve(ref))
    sprite = components['Sprite']
    model = dict(type='cmu3DModel', id='CMU3DRMCFoamedIronMetal', label='Foamed iron wall', status='draft',
                 sourcePrototypes=[ref], referencePrototype=ref, referenceRsi=sprite['sprite'],
                 referenceState=foam.BASES[ref], sourceDirections=1, referenceDirection=0,
                 referenceTint=sprite['color'].upper(), bakedSpriteTint=sprite['color'].upper(), placement='floor',
                 useEntityRotation=True, groundOffset=[0,0],
                 description='Iron foam cells and four neighbor-controlled lobes use the original artwork. Heights and unseen sides are inferred.')
    states = foam.states_for(model)
    assert [layer['state'] for layer in sprite['layers']] == list(states)
    assert [layer['map'] for layer in sprite['layers']] == [[key] for key in foam.MAPS]
    assert model['referenceTint'] == foam.TINT and 'SmoothEdge' in components
    assert components['IconSmooth']['key']=='walls' and components['IconSmooth']['mode']=='NoSprite'
    batch = SurfaceBatch('iron_foam','IronFoamWall','CMU3DIronFoamSurface')
    batch.credit(foam.RSI,json.loads((bm.resource_file(foam.RSI)/'meta.json').read_bytes()))
    images = foam.validate_source(model,bm.resource_file)
    crops = IronCrops(batch)
    model['foamAppearance'] = geometry(images,crops,model['referenceState'])
    model['parts'] = foam.compose_parts(model)
    for mask in range(16):
        actual = projection(foam.compose_parts(model,mask),crops)
        assert actual.tobytes()==source_image(images,mask,states).tobytes(), mask
    batch.write([serialize(model)])
    print('16 exact iron foam projections;',len(batch.entries),'source crops')


if __name__=='__main__':
    main()
