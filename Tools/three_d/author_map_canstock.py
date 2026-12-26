# CMU14 - colony drink stock.
"""Station drink stock with intact brand artwork and rolled rims."""
from pathlib import Path

from PIL import Image
import yaml

import build_models as bm
from author_redux_coverage import Sources, part
from inventory import load_yaml

MODEL = bm.WORLD_SOURCE / 'cmu_map_drink_cans.yml'
ART = bm.WORLD_SOURCE / 'cmu_map_drinkcans_surfaces.yml'
SOURCES = yaml.safe_load(Path(__file__).with_name('map_drink_can_sources.yml').read_bytes())
PREFIX = 'CMU3DMap'


def geometry(owner, image, surfaces):
    l,t,r,b = image.getbbox()
    assert (l,r)==(11,20)
    root = 'CMU3DMapDrinkCans'+('CMDrinkCanBobdaClassicDiet' if owner=='CMDrinkCanBobdaDiet' else owner)
    parts = []
    def tone(x,y):
        return '#%02X%02X%02X' % image.getpixel((x,y))[:3]

    # The central label sits slightly forward of the side returns.
    for name,rect,radius in [('Left',(l,t+4,l+3,b),.105),('Central',(l+3,t+4,r-3,b),.124),
                             ('Right',(r-3,t+4,r,b),.105),('Inset',(l,t,r,t+4),.118)]:
        surface = root+name
        with Image.open(bm.resource_file(surfaces[surface]['texture'])) as art:
            assert art.convert('RGBA').tobytes() == image.crop(rect).tobytes()
        x,y,u,v = rect
        for sign in (-1,1):
            front,back = sorted((sign*radius,sign*(radius-.001)))
            parts.append(part(name+' print',[(x-16)/32,front,(b-v)/32],[(u-16)/32,back,(b-y)/32],
                              '#FFFFFF',surface=surface,surfaceAxis='XZ'))
    # Rim, shoulder, and foot widths follow the occupied columns of the
    # original sprite. The paper-thin prints leave the chamfers exposed.
    for y0,y1,width,radius,label in [(t,t+1,5,.074,'Lid'),(t+1,t+2,7,.099,'Rolled lip'),
                                     (t+2,t+4,9,.117,'Shoulder'),(t+4,b-2,9,.123,'Body'),
                                     (b-2,b-1,7,.103,'Lower rim'),(b-1,b,5,.074,'Foot')]:
        for x in range(15-width//2,16+width//2):
            depth = min(radius,(.123,.123,.104,.1,.075)[abs(15-x)])
            parts.append(part(label,[(x-16)/32,-depth,(b-y1)/32],[(x-15)/32,depth,(b-y0)/32],
                              tone(x,(y0+y1-1)//2)))
    return parts



def apply_stock_geometry(entries):
    """Keep the existing owner of each label, including the shared Diet variants."""
    src = Sources()
    surfaces = {m['id']:m for m in load_yaml(ART.read_bytes())}
    assert {p for m in entries for p in m['sourcePrototypes']} == SOURCES.keys()
    for model in entries:
        owner = model['referencePrototype']
        rsi = model['referenceRsi']
        assert model['id'] == PREFIX + owner
        assert all(SOURCES[p] == rsi for p in model['sourcePrototypes'])
        parts = geometry(owner,src.frame(rsi,'icon'),surfaces)
        model['parts'] = parts
        model['spriteStates']['icon']['frames'][0]['parts'] = parts
        model['description'] = 'See SOURCES_MAP_CANSTOCK.md for original art and visualizer ownership.'
