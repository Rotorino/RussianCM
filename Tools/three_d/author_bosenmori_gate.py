"""The three Bosenmori BlastDoor entities replace every layer with the same bunker gate."""
from copy import deepcopy
import json
from PIL import Image

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_architecture_layered_airlocks import leaf_part


def main():
    batch = SurfaceBatch('bosenmori_gate','BosenmoriGateArt','CMU3DBosenmoriGateSkin')
    rsi = '_RMC14/Structures/Walls/bunker.rsi'
    folder = bm.resource_file(rsi)
    meta = json.loads((folder/'meta.json').read_bytes())
    assert {'name':'gate_west'} in meta['states']
    batch.credit(rsi,meta)
    frame = Image.open(folder/'gate_west.png').convert('RGBA')
    parts = [leaf_part(batch,'gate_west',frame,frame.getbbox(),(0,0,32,32))]
    batch.write([dict(type='cmu3DModel',id='CMU3DBosenmoriBlastGateWest',label='Bosenmori bunker gate',
        status='draft',referencePrototype='BlastDoor',sourcePrototypes=[],referenceRsi=rsi,referenceState='gate_west',
        referenceDirection=0,sourceDirections=1,useEntityRotation=True,sourceSpriteRotates=True,sourceSpriteOffset='0, 0',
        spriteStates={'gate_west':dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},parts=parts,
        description='Saved Bosenmori bunker-gate sprite replacement. Leaf height, depth and reverse view are inferred.')])


if __name__ == '__main__':
    main()
