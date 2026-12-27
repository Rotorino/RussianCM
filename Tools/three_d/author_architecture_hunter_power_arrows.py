"""Project the two saved unshaded floor arrows onto their cable sockets."""
from copy import deepcopy

import numpy as np
import yaml

import build_models as bm
import scene


def models(filename):
    return [m for _,group in bm.model_files(bm.WORLD_SOURCE/filename) for m in group if m['type']=='cmu3DModel']


def main():
    lights=models('colony_architecture_hunter_lights.yml')
    power=models('colony_architecture_hunter_power_bays.yml')
    variants=[]
    for suffix,cable_suffix in [('3xNeg4','3x0'),('Neg2xNeg4','Neg3x0')]:
        arrow,=(m for m in lights if m['id'].endswith('StripesArrowNorthOffset'+suffix))
        cable,=(m for m in power if m['id']=='CMU3DHunterCableNorthOffset'+cable_suffix)
        variant=deepcopy(arrow)
        variant.update(id=arrow['id']+'OnSocket',sourcePrototypes=[],
                       description='The stock unshaded arrow follows the exposed socket top at its saved position. Surrounding stripes remain on the deck.')
        delta=np.subtract(scene.finite_vector(arrow['groundOffset']),scene.finite_vector(cable['groundOffset']))
        boxes=[(np.array(scene.finite_vector(p['min'],3)),np.array(scene.finite_vector(p['max'],3))) for p in cable['parts']]
        lifted=0
        for part in variant['parts']:
            low,high=(np.array(scene.finite_vector(part[k],3)) for k in ('min','max'))
            heights=set()
            for i,j in np.ndindex(*np.rint(32*(high-low)[:2]).astype(int)):
                xy=low[:2]+(np.array([i,j])+.5)/32+delta
                heights.add(max([0]+[h[2] for l,h in boxes if (l[:2]<=xy).all() and (xy<h[:2]).all()]))
            height,=heights
            if height:
                assert height==.044
                lifted+=1
                for k,point in (('min',low),('max',high)):
                    part[k]=f'{point[0]}, {point[1]}, {point[2]+height:.6f}'
        assert lifted==5 and 'spriteStates' not in variant
        variants.append(variant)
    (bm.WORLD_SOURCE/'colony_architecture_hunter_power_arrows.yml').write_text(
        yaml.safe_dump(variants,sort_keys=False,width=110),encoding='utf-8')


if __name__=='__main__':
    main()
