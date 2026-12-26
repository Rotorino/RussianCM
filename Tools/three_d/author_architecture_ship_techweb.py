"""Reuse both original mapping tower faces and fit their undersides to the saved deck."""
from copy import deepcopy

import yaml
import build_models as bm


def main():
    stock=next(m for _,group in bm.model_files(bm.WORLD_SOURCE/'garrison_console_variants.yml')
               for m in group if m['id']=='CMU3DTelecomMappingConsole')
    models=[]
    for suffix in ('','Grate','AIWall'):
        m=deepcopy(stock)
        m.update(id='CMU3DShipTechweb'+suffix,referencePrototype='RMCTechTreeConsole',
                 sourcePrototypes=['RMCTechTreeConsole'] if not suffix else [])
        for frame in m['spriteStates']['techweb']['frames']:
            for p in frame['parts']:
                for field in ('min','max'):
                    x,y,z=map(float,p[field].split(','))
                    if suffix=='Grate':
                        z+=.035
                    elif suffix=='AIWall':
                        y=min(0,y)
                    p[field]=f'{x:.7f}, {y:.7f}, {z:.7f}'
        m['parts']=m['spriteStates']['techweb']['frames'][0]['parts']
        m['description']+=' Recessed wall bay depth is inferred. The freestanding version on a grate rests on the .035 frame.'
        models.append(m)
    (bm.WORLD_SOURCE/'colony_architecture_ship_techweb.yml').write_text(
        yaml.safe_dump(models,sort_keys=False,width=110),encoding='utf-8')


if __name__=='__main__':
    main()
