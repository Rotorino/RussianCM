"""Stock powered light cases in the four relief shuttle cabins."""
import json
import yaml
import build_models as bm
from architecture_staged_batch import DRAFTS
from architecture_hunter_gallery_inventory import GENERATED


def main():
    inventory=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p['sprite'] for p in inventory['prototypes']}
    result=[]
    for file,name,original,ref,label in [
            ('garrison_environment','CMU3DWallTubeLight','RMCLightFixtureOffset','RMCLightFixtureRedOffset','Tube'),
            ('garrison_small_lights','CMU3DSmallRedWallLight','RMCLightFixtureSmallRedAlwaysPoweredOffset','RMCLightFixtureSmallRedOffset','Bulb')]:
        stock=next(m for _,group in bm.model_files(bm.WORLD_SOURCE/(file+'.yml')) for m in group if m['id']==name)
        assert sprites[original]==sprites[ref],(sprites[original],sprites[ref])
        stock.update(id='CMU3DReliefRed'+label,label='Relief shuttle '+label,referencePrototype=ref,
                     sourcePrototypes=[ref],description='Stock light case in the relief cabin. Five owner-driven poses. Bulb uses the inherited red tint. Tube face follows its untinted source and leaves emission to the light owner. Mount depth inferred against the adjacent hull.')
        # The source points into a solid neighboring hull. Reflect the
        # depth across the cabin face, preserving the original vertical rail.
        for k in ('fitInsideWall','backWallMountTargets'):
            stock.pop(k,None)
        for pose in stock['poweredLightStates'].values():
            for part in pose['parts']:
                lo,hi=[list(map(float,part[k].split(','))) for k in ('min','max')]
                lo[1],hi[1]=-1.001-hi[1],-1.001-lo[1]
                part['min'],part['max']=[','.join(f'{v:.7f}' for v in p) for p in (lo,hi)]
        stock['parts']=stock['poweredLightStates'][stock['referenceState']]['parts']
        result.append(stock)
    (DRAFTS/'colony_architecture_ship_red_lights.yml').write_text(yaml.safe_dump(result,sort_keys=False,width=110),encoding='utf-8')


if __name__=='__main__':
    main()
