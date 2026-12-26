"""Reuse the clocked four-view terminal1_old housing and register its two wall sites."""
from copy import deepcopy
import yaml

import build_models as bm
from author_architecture_ship_computers import compact

PREFIX='CMU3DShipStockTerminal'
INTEL='RMCComputerIntelGovfor'
STOCK='CMURequisitionsStockConsole'
DIRECTIONS=('South','North','East','West')


def main():
    source={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'garrison_console_variants.yml') for m in group}
    models=[]
    for family,ref in [('Intel',INTEL),('Stock',STOCK)]:
        for direction in DIRECTIONS:
            m=deepcopy(source['CMU3DFactionTerminal'+direction])
            m.update(id=PREFIX+family+direction,referencePrototype=ref,
                     sourcePrototypes=[ref] if direction=='South' else [],
                     directionalModels=[PREFIX+family+d for d in DIRECTIONS])
            mounted=deepcopy(m)
            mounted.update(id=m['id']+'Wall',sourcePrototypes=[],placement='floor',
                           directionalModels=[name+'Wall' for name in m['directionalModels']],
                           description='Source-facing housing with an inferred .862 mounting height. The service cover meets the wall panel recessed .022 tiles from the tile edge.')
            shift=.228 if family=='Intel' else -.772
            for pose in mounted['spriteStates'].values():
                for frame in pose['frames']:
                    for p in frame['parts']:
                        for field in ('min','max'):
                            x,y,z=map(float,p[field].split(','))
                            p[field]=f'{x}, {y+shift:.7f}, {z+.862:.7f}'
            mounted['parts']=mounted['spriteStates']['terminal1_old']['frames'][0]['parts']
            models.append(mounted)
            if family=='Stock':
                compact(m,.46)
                m['description']+=' Uniform .46 scale and two skids clear the Bush requisitions row.'
            models.append(m)
    (bm.WORLD_SOURCE/'colony_architecture_ship_stock_terminals.yml').write_text(
        yaml.safe_dump(models,sort_keys=False,width=110),encoding='utf-8')


if __name__=='__main__':
    main()
