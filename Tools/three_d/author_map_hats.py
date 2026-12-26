# CMU14 - saved fixture artwork and contact validation.
"""Dropped headwear, including the original reversed bills and stowed straps."""
import argparse
import numpy as np
from PIL import Image
import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_hats.yml'
PREFIX = 'CMU3DMapHeadwear'
# Source, construction and the presence of a separate fold layer.
HATS = {
    'CMHeadBandAlpha': ('_RMC14/Objects/Clothing/Head/Hats/headband/alpha.rsi', 'band', False),
    'CMHeadBandGray': ('_RMC14/Objects/Clothing/Head/Hats/headband/gray.rsi', 'band', False),
    'CMHeadBandRed': ('_RMC14/Objects/Clothing/Head/Hats/headband/red.rsi', 'band', False),
    'CMHeadBandTan': ('_RMC14/Objects/Clothing/Head/Hats/headband/tan.rsi', 'band', False),
    'CMHeadBeretRed': ('_RMC14/Objects/Clothing/Head/Hats/beret_red.rsi', 'beret', False),
    'CMHeadCapMP': ('_RMC14/Objects/Clothing/Head/Hats/mp_cap.rsi', 'cap', False),
    'CMHeadCapOfficer': ('_RMC14/Objects/Clothing/Head/Hats/cap_officer/jungle.rsi', 'cap', True),
    'CMHeadCapSurgBlue': ('_RMC14/Objects/Clothing/Head/Hats/SurgicalCap/blue.rsi', 'scrub', False),
    'CMHeadCapSurgGreen': ('_RMC14/Objects/Clothing/Head/Hats/SurgicalCap/green.rsi', 'scrub', False),
    'ClothingHeadHatBowlerHat': ('Clothing/Head/Hats/bowler_hat.rsi', 'felt', False),
    'ClothingHeadHatCardborg': ('Clothing/Head/Hats/cardborg_h.rsi', 'carton', False),
    'ClothingHeadHatChef': ('Clothing/Head/Hats/chefhat.rsi', 'chef', False),
    'ClothingHeadHatFedoraBrown': ('Clothing/Head/Hats/brownfedora.rsi', 'felt', False),
    'ClothingHeadHatFedoraGrey': ('Clothing/Head/Hats/greyfedora.rsi', 'felt', False),
    'ClothingHeadHatFez': ('Clothing/Head/Hats/fez.rsi', 'fez', False),
    'ClothingHeadHatTophat': ('Clothing/Head/Hats/tophat.rsi', 'cylinder', False),
    'ClothingHeadNurseHat': ('Clothing/Head/Hats/nursehat.rsi', 'nurse', False),
    'RMCBoonie': ('_RMC14/Objects/Clothing/Head/Hats/boonie/jungle.rsi', 'boonie', True),
    'RMCBoonieTan': ('_RMC14/Objects/Clothing/Head/Hats/boonie_tan/jungle.rsi', 'boonie', True),
    'RMCHeadBeretAgentIvan': ('_RMC14/Objects/Clothing/Head/Hats/beret_ivan.rsi', 'beret', False),
    'RMCHeadBeretGeneral': ('_RMC14/Objects/Clothing/Head/Hats/beret_general.rsi', 'beret', False),
    'RMCHeadBeretSquad': ('_RMC14/Objects/Clothing/Head/Hats/SquadBeret/base.rsi', 'beret', False),
    'RMCHeadCapBureau': ('_RMC14/Objects/Clothing/Head/Hats/bureau_cap.rsi', 'cap', False),
    'RMCHeadCapCorrespondent': ('_RMC14/Objects/Clothing/Head/Hats/correspondent_cap.rsi', 'cap', False),
    'RMCHeadCapFedoraGrey': ('_RMC14/Objects/Clothing/Head/Hats/Fedora/grey.rsi', 'felt', False),
    'RMCHeadCapFedoraTan': ('_RMC14/Objects/Clothing/Head/Hats/Fedora/tan.rsi', 'felt', False),
    'RMCHeadCapFerret': ('_RMC14/Objects/Clothing/Head/Hats/ferret_cap.rsi', 'cap', True),
    'RMCHeadCapFlippable': ('_RMC14/Objects/Clothing/Head/Hats/cap/jungle.rsi', 'cap', True),
    'RMCHeadCapTruckerBlue': ('_RMC14/Objects/Clothing/Head/Hats/blue_trucker_cap.rsi', 'cap', True),
    'RMCHeadCowboyHatDark': ('_RMC14/Objects/Clothing/Head/Hats/cowboy/dark_cowboy.rsi', 'felt', False),
    'RMCHeadMilitiaBucket': ('_RMC14/Objects/Clothing/Head/Hats/bucket.rsi', 'boonie', False),
    'RMCHeadWeYaPilotCap': ('_RMC14/Objects/Clothing/Head/Hats/weya_pilot_cap.rsi', 'cap', False),
}


def zones(image, kind, flipped):
    l,t,r,b = image.getbbox()
    y,x = np.indices((32,32))
    u,v = (x+.5-l)/(r-l), (y+.5-t)/(b-t)
    if flipped and kind=='cap':
        u = 1-u
    radius = ((u-.5)*2)**2+((v-.45)*2)**2
    if kind=='cap':
        bowl = ((u-.41)*2.35)**2+((v-.42)*1.9)**2
        return np.select([u>.79, v>.82, bowl>.76, bowl>.32], [1,2,3,4],5), [
            ('Bill',.032),('Rear strap',.052),('Band',.081),('Side panels',.123),('Crown',.151)]
    if kind=='band':
        return np.select([v>.64,v>.5],[1,2],3), [('Ties',.018),('Fold',.041),('Wrap',.058)]
    if kind=='carton':
        return np.select([v>.86,(u<.16)|(u>.84),v<.17],[1,2,3],4), [
            ('Flap',.078),('Walls',.264),('Lid fold',.277),('Lid',.285)]
    if kind in ('cylinder','fez'):
        return np.select([v>.89,v>.79,(u<.2)|(u>.8)],[1,2,3],4), [
            ('Rim',.033),('Band',.086),('Felt',.219),('Flat crown',.253 if kind=='cylinder' else .228)]
    if kind=='boonie':
        return np.select([v>.84, v>.55, radius>.54],[1,2,3],4), [
            ('Strap',.019),('Brim',.042),('Band',.09),('Crown',.135)]
    if kind=='chef':
        return np.select([v>.77,radius>.78,radius>.35],[1,2,3],4), [
            ('Headband',.092),('Pleats',.176),('Lobes',.239),('Puff',.283)]
    if kind in ('scrub','nurse'):
        return np.select([v>.77,radius>.73,radius>.34],[1,2,3],4), [
            ('Fold',.042),('Rim',.073),('Gathered edge',.116),('Crown',.144)]
    if kind=='beret':
        return np.select([v>.81,radius>.66,radius>.35],[1,2,3],4), [
            ('Headband',.039),('Hem',.062),('Fold',.086),('Sloped crown',.108)]
    return np.select([v>.73,radius>.8,radius>.44,radius<.1],[1,2,3,4],5), [
        ('Brim',.032),('Curled edge',.051),('Band',.121),('Crease',.166),('Crown',.191)]


def geometry(image, kind, flipped):
    field,levels = zones(image,kind,flipped)
    pixels = np.asarray(image)
    assert set(np.unique(pixels[:,:,3]))=={0,255}
    pieces = []
    for i,(label,height) in enumerate(levels,1):
        for l,t,r,b,c in runs(Image.fromarray(np.where((field==i)[:,:,None],pixels,0))):
            pieces.append((l,t,r,b,c,label,height))
    if len(pieces)>128:
        # Preserve every ink on finely stitched berets and pilot caps. An
        # uninterrupted same-color run takes the elevation of its center.
        pieces = [(l,t,r,b,c,*levels[field[(t+b-1)//2,(l+r-1)//2]-1]) for l,t,r,b,c in runs(image)]
    for l,t,r,b,c,label,height in pieces:
        yield part(f'{label} {l}.{t}', [(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,height], '#%02X%02X%02X'%c[:3])


def author(check):
    src = Sources()
    entries = []
    for owner,(art,kind,foldable) in HATS.items():
        base = PREFIX+owner
        for state in (('icon','icon_flipped') if foldable else ('icon',)):
            folded = state=='icon_flipped'
            extra = dict(folded=folded,alternateFoldModel=base if folded else base+'Flipped') if foldable else {}
            entries.append(dict(type='cmu3DModel',id=base+('Flipped' if folded else ''),label=owner+' '+state,
                status='draft', sourcePrototypes=[] if folded else [owner], referencePrototype=owner,
                referenceRsi=art,referenceState=state,sourceDirections=1,useEntityRotation=True,
                placement='surface',parts=list(geometry(src.frame(art,state),kind,folded)),
                description='See SOURCES_MAP_HATS.md for dropped headwear and folding layers.',**extra))
    export_batch(MODEL,'author_map_hats.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
