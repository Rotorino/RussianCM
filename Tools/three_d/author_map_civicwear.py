# CMU14 - saved fixture artwork and contact validation.
"""Dropped hats, aprons, folded hoods and face coverings."""
from author_map_hats import geometry as hat
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_civicwear.yml'
PREFIX = 'CMU3DMapHeadwear'
CLOTHING = {
    'AU14CivilianBaristaApron': ('CMU14/Clothing/Civilian/Jacket/cuppajoesapron.rsi', 'apron'),
    'AU14LACNCommandoBeanie': ('CMU14/Clothing/LACN/HelmetsHats/lacncommandobeanie.rsi', 'knit'),
    'CMHeadCapSPPBeret': ('_RMC14/Objects/Clothing/Head/SPP/beret.rsi', 'beret'),
    'CMHeadCapSPPPeakedPolice': ('_RMC14/Objects/Clothing/Head/SPP/peaked_police.rsi', 'cap'),
    'CMMaskSterile': ('_RMC14/Objects/Clothing/Mask/sterile.rsi', 'strap'),
    'ClothingEyesBlindfold': ('Clothing/Eyes/Misc/blindfold.rsi', 'strap'),
    'ClothingEyesGlassesMeson': ('Clothing/Eyes/Glasses/meson.rsi', 'glasses'),
    'ClothingHeadHatHoodBioScientist': ('Clothing/Head/Hoods/Bio/scientist.rsi', 'hood'),
    'ClothingMaskMuzzle': ('Clothing/Mask/muzzle.rsi', 'strap'),
    'RMCHeadBeanie': ('_RMC14/Objects/Clothing/Head/Beanies/beanie.rsi', 'knit'),
    'RMCHeadCapTSEPAPeaked': ('_RMC14/Objects/Clothing/Head/TSE/tsepa_cap_peaked.rsi', 'cap'),
    'RMCHeadCapTSEPAPeakedGold': ('_RMC14/Objects/Clothing/Head/TSE/tsepa_cap_peaked_rank_3.rsi', 'cap'),
    'RMCHeadCapTSEPAPeakedGoldSilver': ('_RMC14/Objects/Clothing/Head/TSE/tsepa_cap_peaked_rank_2.rsi', 'cap'),
    'RMCHeadRoyalBeanie': ('_RMC14/Objects/Clothing/Head/Beanies/beanie.rsi', 'knit'),
    'RMCHeadRoyalBeret': ('_RMC14/Objects/Clothing/Head/Royal/beret.rsi', 'beret'),
    'RMCHeadRoyalTurban': ('_RMC14/Objects/Clothing/Head/Royal/turban.rsi', 'knit'),
    'RMCHoodBioGeneral': ('_RMC14/Objects/Clothing/Head/Helmets/biohelmet.rsi', 'hood'),
    'RMCHoodBioWeYa': ('_RMC14/Objects/Clothing/Head/Helmets/biohelmet_weya.rsi', 'hood'),
}


def geometry(image, kind):
    if kind in ('cap','beret'):
        yield from hat(image,kind,False)
        return
    x0,y0,x1,y1 = image.getbbox()
    for l,t,r,b,color in runs(image):
        u = (l+r-2*x0)/(2*(x1-x0))
        v = (t+b-2*y0)/(2*(y1-y0))
        edge = abs(u-.5) > .32
        if kind == 'apron':
            label, height = ('Tie',.018) if edge else ('Bib',.056) if v<.6 else ('Hem',.04)
        elif kind == 'knit':
            label, height = ('Band',.053) if v>.69 else ('Knit',.082) if edge or v<.18 else ('Crown',.122)
        elif kind == 'hood':
            label, height = ('Collar',.058) if v>.7 else ('Fold',.085) if edge else ('Hood',.14)
        elif kind == 'glasses':
            label, height = ('Arm',.024) if edge else ('Bridge',.04) if abs(u-.5)<.09 else ('Lens',.048)
        else:
            label, height = ('Strap',.017) if edge else ('Lining',.036) if v>.77 else ('Centre',.054)
        yield part(f'{label} {l}.{t}', [(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,height], '#%02X%02X%02X%02X'%color)


def models():
    source=Sources()
    for owner,(art,kind) in CLOTHING.items():
        parts=list(geometry(source.frame(art,'icon'),kind))
        yield dict(type='cmu3DModel',id=PREFIX+owner,status='draft',label=owner,
                   referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=art,
                   referenceState='icon',sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                   useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates={'icon':dict(frames=[dict(parts=parts)],delays=[1])},
                   description='See SOURCES_MAP_CIVICWEAR.md for the dropped clothing.')


def author(check):
    export_batch(MODEL,'author_map_civicwear.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
