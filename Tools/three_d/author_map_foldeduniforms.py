# CMU14 - saved fixture artwork and contact validation.
"""Ground views of plain uniforms with their webbing slots empty."""
import argparse

import build_models as bm
from author_map_deputyids import relief
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_foldeduniforms.yml'
PREFIX = 'CMU3DMapFoldedUniform'
UNIFORMS = {
    'AU14CMBUniform':'CMU14/Clothing/CMB/cmbmarshal.rsi',
    'AU14USCMOperationsUniform':'CMU14/Clothing/uscmoperationsuniform.rsi',
    'CMJumpsuitLiaisonBlue':'_RMC14/Objects/Clothing/Uniforms/Liaison/corporate_blue.rsi',
    'CMJumpsuitLiaisonIvy':'_RMC14/Objects/Clothing/Uniforms/Liaison/corporate_ivy.rsi',
    'CMJumpsuitSPPCiv2':'_RMC14/Objects/Clothing/Uniforms/SPP/civ2.rsi',
    'CMJumpsuitTShirtGray':'_RMC14/Objects/Clothing/Uniforms/T-shirt/gray.rsi',
    'CMJumpsuitTShirtRed':'_RMC14/Objects/Clothing/Uniforms/T-shirt/red.rsi',
    'CMJumpsuitTShirtWhite':'_RMC14/Objects/Clothing/Uniforms/T-shirt/white.rsi',
    'CMScrubsBlue':'_RMC14/Objects/Clothing/Uniforms/Scrubs/blue.rsi',
    'ClothingUniformJumpskirtJanimaidmini':'Clothing/Uniforms/Jumpskirts/Service/janimaidmini.rsi',
    'ClothingUniformJumpsuitClown':'Clothing/Uniforms/Jumpsuits/Service/clown.rsi',
    'ClothingUniformJumpsuitJanitor':'Clothing/Uniforms/Jumpsuits/Service/janitor.rsi',
    'ClothingUniformJumpsuitMedicalDoctor':'Clothing/Uniforms/Jumpsuits/Medical/medical.rsi',
    'RMCJumpsuitBlueWorkwearChancesGoon':'_RMC14/Objects/Clothing/Uniforms/Civilian/blue_workwear.rsi',
    'RMCJumpsuitCOUniform':'_RMC14/Objects/Clothing/Uniforms/Command/CO/jumpsuit.rsi',
    'RMCJumpsuitCivilianFrontier':'_RMC14/Objects/Clothing/Uniforms/Survivor/frontier.rsi',
    'RMCJumpsuitCivilianRed':'_RMC14/Objects/Clothing/Uniforms/Civilian/red_utility.rsi',
    'RMCJumpsuitCorrespondent':'_RMC14/Objects/Clothing/Uniforms/Correspondent/white.rsi',
    'RMCJumpsuitCorrespondentBlack':'_RMC14/Objects/Clothing/Uniforms/Correspondent/black.rsi',
    'RMCJumpsuitCorrespondentOrange':'_RMC14/Objects/Clothing/Uniforms/Correspondent/orange.rsi',
    'RMCJumpsuitCorrespondentRed':'_RMC14/Objects/Clothing/Uniforms/Correspondent/red.rsi',
    'RMCJumpsuitLiaisonExpensiveSuit':'_RMC14/Objects/Clothing/Uniforms/Liaison/expensive_suit.rsi',
    'RMCJumpsuitLiaisonPilot':'_RMC14/Objects/Clothing/Uniforms/Liaison/pilot.rsi',
    'RMCJumpsuitMercenaryMiner':'_RMC14/Objects/Clothing/Uniforms/Mercenary/miner.rsi',
    'RMCJumpsuitOrange':'_RMC14/Objects/Clothing/Uniforms/orange.rsi',
    'RMCJumpsuitPizza':'_RMC14/Objects/Clothing/Uniforms/pizza.rsi',
    'RMCJumpsuitRedShorts':'_RMC14/Objects/Clothing/Uniforms/Survivor/varadero_shorts.rsi',
    'RMCJumpsuitTSEPA':'_RMC14/Objects/Clothing/Uniforms/TSE/TSEPA/standard.rsi',
    'RMCJumpsuitVeteranPMCCorporateLead':'_RMC14/Objects/Clothing/Uniforms/PMC/corporate_lead.rsi',
    'RMCMarineUniformDressEnlisted':'_RMC14/Objects/Clothing/Uniforms/DressBlues/enlisted.rsi',
    'RMCMarshalCMBUniform':'_RMC14/Objects/Clothing/Uniforms/CMB/cmb_marshal_uniform.rsi',
    'RMCScrubsPrisonMedsec':'_RMC14/Objects/Clothing/Uniforms/MP/prisoner/medsec.rsi',
    'RMCSwatLeaderCMBUniform':'_RMC14/Objects/Clothing/Uniforms/CMB/cmb_swatleader_uniform.rsi',
}


def geometry(image):
    # Keep every folded edge and seam from the dropped sprite. For the
    # densest stitching, partition into nested solid rectangles.
    regions = list(runs(image))
    if len(regions)<=128:
        blocks = [(*rect,0) for rect in regions]
    else:
        blocks = relief(image)
    palette = sorted({c for *_,c,_ in blocks}, key=lambda c:(sum(c[:3]),c))
    for l,t,r,b,c,level in blocks:
        under = any(layer>level and left<r and right>l and start<b and end>t
                    for left,start,right,end,_,layer in blocks)
        bottom = round(.046 + level*.001,6) if level else 0
        top = round(.047 + level*.001,6) if under else round(.0643 + .0007*palette.index(c)/len(palette),6)
        label = 'Collar' if t<13 else 'Hem' if t>=20 else 'Fold'
        yield part(f'{label} {l}.{t}.{level}',[(l-16)/32,(16-b)/32,bottom],
                   [(r-16)/32,(16-t)/32,top],'#%02X%02X%02X%02X'%c,
                   **({'singleSided':True} if c[3]!=255 else {}))


def models():
    source=Sources()
    for owner,art in UNIFORMS.items():
        parts=list(geometry(source.frame(art,'icon')))
        yield dict(type='cmu3DModel',id=PREFIX+owner,status='draft',label=owner,
                   referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=art,
                   referenceState='icon',sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                   useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates={'icon':dict(frames=[dict(parts=parts)],delays=[1])},
                   description='See SOURCES_MAP_FOLDEDUNIFORMS.md for the unadorned clothing.')


def author(check):
    export_batch(MODEL,'author_map_foldeduniforms.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
