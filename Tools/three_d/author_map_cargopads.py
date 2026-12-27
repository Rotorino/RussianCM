"""Grid-connected buying and selling pallets on the inherited catwalk mesh."""
import argparse

from PIL import Image

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_cargopads.yml'
ART = 'Structures/cargo_pallets.rsi'
MESH = 'Structures/catwalk.rsi'
PREFIX = 'CMU3DMapCargoPad'
DIRS = (0,2,1,3)
BOXES = ((16,16,32,32),(16,0,32,16),(0,0,16,16),(0,16,16,32))


def panels(image,box,base,top):
    region = image.crop(box)
    region.putalpha(region.getchannel('A').point(lambda a: 255 if a>=128 else 0))
    for x,y,r,b,c in runs(region,*box[:2]):
        yield part(f'Slat {x}.{y}',[(x-16)/32,(16-b)/32,base],[(r-16)/32,(16-y)/32,top],
                   '#%02X%02X%02X'%c[:3])


def models():
    src = Sources()
    def entry(name,owner,art,state,image,q,d,bind=False):
        return dict(type='cmu3DModel',id=PREFIX+name,status='draft',label='Cargo pallet '+name,
                    sourcePrototypes=[owner] if bind else [],referencePrototype=owner,referenceRsi=art,
                    referenceState=state,referenceDirection=d,sourceDirections=4 if art==ART else 1,
                    placement='floor',useEntityRotation=False,
                    parts=list(panels(image,BOXES[q],0 if art==MESH else .005,.005 if art==MESH else .018)),
                    description='See SOURCES_MAP_CARGOPADS.md.')
    mesh = src.frame(MESH,'catwalk_preview')
    for turn in range(4):
        for q in range(4):
            yield entry(f'Mesh{turn}Q{q}','BaseCargoPallet',MESH,'catwalk_preview',mesh,q,0)
        mesh = mesh.transpose(Image.Transpose.ROTATE_90)
    for mode in ('Buy','Sell'):
        for fill in range(8):
            state = f'cargo_pallet_{mode.lower()}_{fill}'
            for q,d in enumerate(DIRS):
                image = src.frame(ART,state,d)
                assert image.getbbox()==BOXES[q]
                yield entry(f'{mode}{fill}Q{q}','CargoPallet'+mode,ART,state,image,q,d,not fill and not q)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_cargopads.py',list(models()),parser.parse_args().check)
