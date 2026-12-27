# CMU14 - saved fixture artwork and contact validation.
"""Dropped items with their original static artwork."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_flairpins.yml'
PREFIX = 'CMU3DMapHeadwear'
CLOTHING = {
    'ClothingNeckBronzeheart': ('Clothing/Neck/Medals/bronzeheart.rsi', 'icon'),
    'ClothingNeckGoldmedal': ('Clothing/Neck/Medals/gold.rsi', 'icon'),
    'RMCHelmetGarbFeatherBlue': ('_RMC14/Objects/Clothing/HelmetGarb/Feathers/feather_blue.rsi', 'icon'),
    'RMCHelmetGarbIoFlair': ('_RMC14/Objects/Clothing/HelmetGarb/io_flair.rsi', 'icon'),
    'RMCHelmetGarbMovieTicket': ('_RMC14/Objects/Clothing/HelmetGarb/movie_ticket.rsi', 'icon'),
    'RMCHelmetGarbPeaceFlair': ('_RMC14/Objects/Clothing/HelmetGarb/peace_flair.rsi', 'icon'),
    'RMCHelmetGarbPrescription': ('_RMC14/Objects/Clothing/HelmetGarb/prescription.rsi', 'icon'),
    'RMCHelmetGarbRosary': ('_RMC14/Objects/Clothing/HelmetGarb/rosary.rsi', 'icon'),
    'RMCHelmetGarbTerraTekFlair': ('_RMC14/Objects/Clothing/HelmetGarb/terratek_flair.rsi', 'icon'),
    'RMCHelmetGarbUNMCFlair': ('_RMC14/Objects/Clothing/HelmetGarb/unmc_flair.rsi', 'icon'),
    'RMCPatchCLF': ('_RMC14/Objects/Clothing/Accessory/Patches/CLF/clf_patch.rsi', 'icon'),
    'RMCPatchWeYa': ('_RMC14/Objects/Clothing/Accessory/Patches/WeYa/weya_patch.rsi', 'icon'),
    'RMCVisorMedicalAdvanced': ('_RMC14/Objects/Clothing/helmet_visors.rsi', 'med_adv_sight'),
}


def geometry(image, owner):
    x0,y0,x1,y1 = image.getbbox()
    for l,t,r,b,color in runs(image):
        u = (l+r-2*x0)/(2*(x1-x0))
        v = (t+b-2*y0)/(2*(y1-y0))
        edge = abs(u-.5) > .32
        if owner.startswith('ClothingNeck'):
            label, height = ('Ribbon',.016) if v<.62 else ('Medallion',.038)
        elif 'Patch' in owner:
            label, height = ('Stitch',.016) if edge or v<.09 or v>.9 else ('Patch',.024)
        elif 'Visor' in owner:
            label, height = ('Rim',.042) if edge else ('Panel',.066)
        elif 'Feather' in owner:
            label, height = ('Plume',.018) if edge else ('Shaft',.026)
        elif 'Ticket' in owner:
            label, height = ('Stub',.012) if edge else ('Paper',.014)
        elif 'Rosary' in owner:
            label, height = ('Pendant',.021) if v>.65 else ('Beads',.031)
        elif 'Prescription' in owner:
            label, height = ('Fold',.018) if edge else ('Slip',.025)
        else:
            label, height = ('Border',.019) if edge else ('Pin',.029)

        yield part(f'{label} {l}.{t}', [(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,height], '#%02X%02X%02X%02X'%color,
                   **({'singleSided':True} if color[3]<255 else {}))


def models():
    source=Sources()
    for owner,(art,state) in CLOTHING.items():
        parts=list(geometry(source.frame(art,state),owner))
        yield dict(type='cmu3DModel',id=PREFIX+owner,status='draft',label=owner,
                   referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=art,
                   referenceState=state,sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                   useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                   description='See SOURCES_MAP_FLAIRPINS.md for the source item.')


def author(check):
    export_batch(MODEL,'author_map_flairpins.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
