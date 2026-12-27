"""Original loose hand tools with shaped cross sections and source finish."""
import argparse
import numpy as np
from PIL import Image
import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from author_map_fixture_bindings import extend_existing
from inventory import load_yaml
from map_fixture_surfaces import FixtureSurfaces

MODEL=bm.WORLD_SOURCE/'cmu_map_workshop_tools.yml'
SPECS=(('CMCrowbarRed','crowbar','red-icon'),
       ('CMHandLabeler','hand_labeler','hand_labeler'))


def sections(kind, pixels):
    y,x=np.indices(pixels.shape[:2])
    red,green,blue=pixels[:,:,:3].astype(int).transpose(2,0,1)
    if kind=='crowbar':
        painted=red>green*2
        labels=np.where(painted,np.where(red>=150,2,1),
                        np.where(y>=19,3,np.where(y<6,4,5)))
        dims={1:('Painted shaft flat',.006,.052),2:('Forged shaft ridge',0,.071),
              3:('Flattened pry toe',0,.027),4:('Curved heel',.03,.098),5:('Hook return',.018,.064)}
    else:
        labels=np.where(y<12,1,np.where(y==12,2,np.where((y>=17)&(y<=20)&(red==56),4,
                       np.where((y>=14)&(y<=16)&(x>=12)&(x<19),5,3))))
        dims={1:('Label tape tongue',.039,.045),2:('Feed roller',.012,.082),
              3:('Molded printer case',0,.105),4:('Recessed keypad',.003,.096),
              5:('Display and key strip',.003,.102)}
    return np.where(pixels[:,:,3]>0,labels,0),dims


def models(pool):
    sources=Sources()
    for uid,kind,state in SPECS:
        rsi='_RMC14/Objects/Tools/'+kind+'.rsi'
        image=sources.frame(rsi,state)
        pixels=np.asarray(image)
        field,dims=sections(kind,pixels)
        parts=[]; rebuilt=np.zeros_like(pixels)
        for key,(name,low,high) in dims.items():
            mask=field==key
            assert mask.any()
            # Sample a real side color from the middle luminance of this section.
            colors=pixels[mask,:3]
            tone=colors[np.argsort(colors.sum(axis=1))[len(colors)//2]]
            tint='#%02X%02X%02X' % tuple(tone)
            for rect,_ in rectangles(mask):
                parts.append(box(name,rect,low,high-.001,tint))
            layer=np.zeros_like(pixels);layer[mask]=pixels[mask];rebuilt[mask]=layer[mask]
            patch=Image.fromarray(layer);rect=patch.getbbox()
            ink=pool.crop(uid+'Section'+str(key),patch,rect)
            parts.append(box(name+' finish',rect,high-.001,high,'#FFFFFF',ink))
        assert np.array_equal(rebuilt[pixels[:,:,3]>0],pixels[pixels[:,:,3]>0])
        assert np.array_equal(rebuilt[:,:,3],pixels[:,:,3])
        yield dict(type='cmu3DModel',id='CMU3DMap'+uid,label=uid,status='draft',sourcePrototypes=[uid],
                   referenceRsi=rsi,referenceState=state,sourceDirections=1,sourceSpriteRotates=True,
                   sourceSpriteOffset='0,0',useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                   description='Sectioned tool body and exact original finish. See SOURCES_MAP_WORKSHOP_TOOLS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('WorkshopTools',39300,39399,check)
    entries=list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_workshop_tools.py',entries,check)

    tool_defs = bm.ROOT / 'Content.CMU/Resources/Prototypes/CMU14/Entities/Weapons/Civilian/Melee/tools.yml'
    shovel = next(m for m in load_yaml(tool_defs.read_text(encoding='utf8')) if m.get('id')=='AU14ToolShovel')
    assert shovel['parent']=='RMCShovel'
    assert {c['type'] for c in shovel['components']} == {'MeleeWeapon','MeleeDamageMultiplier','Tag'}
    assert set(shovel) == {'id','type','parent','suffix','components'}
    extend_existing(bm.WORLD_SOURCE/'garrison_hand_tools_cloud.yml','CMU3DHandRMCShovelCloud',
                    ['RMCShovel'],['AU14ToolShovel'],check)
