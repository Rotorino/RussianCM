# CMU14 - saved fixture artwork and contact validation.
"""Three dropped CMStorageVisualizer poses for each standard service pouch."""
import argparse
from copy import deepcopy
from PIL import Image

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_servicepouches.yml'
ROOT = '_RMC14/Objects/Clothing/Pouches/'
PROFILES = {
    'injectors': ('RMCPouchAutoinjector', 'RMCPouchAutoinjectorFill'),
    'cassette': ('RMCPouchCassette',),
    'chemist': ('RMCPouchChem', 'RMCPouchChemFill'),
    'construction': ('RMCPouchConstruction', 'RMCPouchConstructionFillLowGrade'),
    'document': ('RMCPouchDocumentSmall',),
    'electronics': ('RMCPouchElectronics',),
    'firstaid': ('RMCPouchFirstAidPills', 'RMCPouchFirstAidSplintsGauzeOintment'),
    'frt_med': ('RMCPouchFirstResponder',),
    'fueltank': ('RMCPouchFuelTank',),
    'large_drop': ('RMCPouchGeneralLarge',),
    'medium_drop': ('RMCPouchGeneralMedium',),
    'medical': ('RMCPouchMedical',),
    'medkit': ('RMCPouchMedkitFill',),
    'radio': ('RMCPouchRadio',),
    'survivalpouch_brown': ('RMCPouchSurvival',),
    'syringe': ('RMCPouchSyringe', 'RMCPouchSyringeFill'),
    'tools': ('RMCPouchTools',),
    'vial': ('RMCPouchVial',),
}


def geometry(image, flap, state):
    left,top,right,bottom = image.getbbox()
    for l,t,r,b,c in runs(image):
        edge = min(l-left,right-r,t-top,bottom-b)
        # A turned seam under the rim leaves the broad stuffed panel flat.
        sole = .004 if edge <= 1 else 0
        depth = .074 if edge == 0 else .086
        cover = flap is not None and flap.crop((l,t,r,b)).getbbox() is not None
        if cover:
            depth += .025 if state=='closed' else .016
        label = 'Flap' if cover else 'Pocket'
        yield part(f'{label} {l}.{t}',[(l-16)/32,(16-b)/32,sole],
                   [(r-16)/32,(16-t)/32,depth],'#%02X%02X%02X' % c[:3])


def author(check):
    source = Sources()
    models = []
    for style,owners in PROFILES.items():
        art = ROOT+style+'.rsi'
        base = source.frame(art,'icon')
        poses = {}
        for key in ('icon','open','closed'):
            flap = None if key=='icon' else source.frame(art,key)
            frame = base if flap is None else Image.alpha_composite(base,flap)
            poses[key]=dict(frames=[dict(parts=list(geometry(frame,flap,key)))],delays=[1])
        models.append(dict(type='cmu3DModel',id='CMU3DMapCarryBagPouch'+style.title().replace('_',''),
            label=style.replace('_',' ')+' pouch',status='draft',sourcePrototypes=list(owners),
            referencePrototype=owners[0],referenceRsi=art,referenceState='icon',sourceDirections=1,
            sourceSpriteRotates=True,useEntityRotation=True,sourceSpriteOffset='0,0',placement='surface',
            spriteStates=poses,parts=deepcopy(poses['icon']['frames'][0]['parts']),
            description='See SOURCES_MAP_SERVICEPOUCHES.md for fill and flap ownership.'))
    export_batch(MODEL,'author_map_servicepouches.py',models,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
