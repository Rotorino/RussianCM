"""Fit the existing physical drink can to original short and tall colony can artwork."""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

import yaml
import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces
from placement import vector

MODEL=bm.WORLD_SOURCE/'cmu_map_drink_cans.yml'
BASE=bm.WORLD_SOURCE/'garrison_shield_drinks.yml'


def cans(pool):
    specs=yaml.safe_load(Path(__file__).with_name('map_drink_can_sources.yml').read_bytes())
    template=next(m for m in yaml.safe_load(BASE.read_bytes()) if m['id']=='CMU3DBeerLiteCan')
    groups=defaultdict(list)
    for uid,rsi in specs.items():
        groups[rsi].append(uid)
    sources=Sources()
    for rsi,refs in groups.items():
        im=sources.frame(rsi,'icon')
        left,top,right,bottom=im.getbbox()
        assert (left,right,bottom-top) in ((11,20,16),(11,20,21))
        split=top+4
        rects={'left label':(left,split,left+3,bottom),'central label':(left+3,split,left+6,bottom),
               'right label':(left+6,split,right,bottom),
               'inset original lid and scored opening':(left,top,right,split)}
        rear=Counter(p[:3] for p in im.crop((left,split,right,bottom-2)).get_flattened_data() if p[3])
        ink='#%02X%02X%02X' % rear.most_common(1)[0][0]
        delta=(bottom-top-16)/32
        rebuilt=im.copy()
        rebuilt.paste((0,0,0,0),im.getbbox())
        model=deepcopy(template)
        for piece in model['parts']:
            label=piece['label']
            low,high=list(vector(piece['min'])),list(vector(piece['max']))
            if label in rects:
                rect=rects[label]
                piece['surface']=pool.crop(refs[0]+label.split()[0].capitalize(),im,rect)
                rebuilt.paste(im.crop(rect),rect[:2])
            if label=='round amber can body':
                piece.update(label='Drawn aluminum body',color=ink)
                high[2]+=delta
            elif label.endswith(' label'):
                high[2]+=delta
            elif label!='folded lower can rim':
                low[2]+=delta
                high[2]+=delta
            piece.update(min=low,max=high)
        assert rebuilt.tobytes()==im.tobytes()
        model.update(id='CMU3DMap'+refs[0],label=refs[0],sourcePrototypes=refs,referencePrototype=refs[0],
                     referenceRsi=rsi,spriteStates={'icon':dict(frames=[dict(parts=model['parts'])],delays=[1])},
                     description='Source-print can with faceted label, recessed lid and rolled rim. See SOURCES_MAP_DRINK_CANS.md.')
        yield model


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('DrinkCans',39100,39299,check)
    entries=list(cans(pool))
    pool.finish()
    # CMU14 - keep existing crops and ownership for the shelf models.
    from author_map_canstock import apply_stock_geometry
    apply_stock_geometry(entries)
    export_batch(MODEL,'author_map_drink_cans.py',entries,check)
