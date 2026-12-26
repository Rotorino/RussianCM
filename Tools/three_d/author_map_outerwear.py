"""Dropped outerwear, including open coats and lit jackets. Equipped poses stay with the clothing visualizer."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection


MODEL = bm.WORLD_SOURCE / 'cmu_map_outerwear.yml'
SPRITES = {
    'CMArmorM3Medium': '_RMC14/Objects/Clothing/OuterClothing/Armor/m3/standard/padded/jungle.rsi',
    'CMArmorRiotOld': '_RMC14/Objects/Clothing/OuterClothing/Armor/old_riot.rsi',
    'CMCoatCOBomber': '_RMC14/Objects/Clothing/OuterClothing/Coats/CO/bomber.rsi',
    'CMCoatDressBluesEnlisted': '_RMC14/Objects/Clothing/OuterClothing/Coats/DressBlues/enlisted.rsi',
    'CMUtilityVestSynth': '_RMC14/Objects/Clothing/OuterClothing/Synthetic/synth_utility.rsi',
    'ClothingOuterApronChef': 'Clothing/OuterClothing/Misc/apronchef.rsi',
    'ClothingOuterBioScientist': 'Clothing/OuterClothing/Bio/scientist.rsi',
    'ClothingOuterCoatBomber': 'Clothing/OuterClothing/Coats/bomber.rsi',
    'ClothingOuterHardsuitLuxury': 'Clothing/OuterClothing/Hardsuits/luxury.rsi',
    'ClothingOuterHardsuitSalvage': 'Clothing/OuterClothing/Hardsuits/salvage.rsi',
    'ClothingOuterHospitalGown': 'Clothing/OuterClothing/Misc/hospitalgown.rsi',
    'ClothingOuterStraightjacket': 'Clothing/OuterClothing/Misc/straight_jacket.rsi',
    'RMCArmorCBRNAdvanced': '_RMC14/Objects/Clothing/OuterClothing/cbrn.rsi',
    'RMCArmorDetective': '_RMC14/Objects/Clothing/OuterClothing/Armor/detective_armor.rsi',
    'RMCArmorM4RLight': '_RMC14/Objects/Clothing/OuterClothing/CMB/cmb_light_armor.rsi',
    'RMCArmorM4RMarshallMedium': '_RMC14/Objects/Clothing/OuterClothing/CMB/cmb_sheriff_armor.rsi',
    'RMCArmorRiotCivilian': '_RMC14/Objects/Clothing/OuterClothing/Armor/riot.rsi',
    'RMCArmorTMCC': '_RMC14/Objects/Clothing/OuterClothing/Misc/TMCC.rsi',
    'RMCArmourM4TSEPA': '_RMC14/Objects/Clothing/OuterClothing/TSE/TSEPA/standard.rsi',
    'RMCChefApron': '_RMC14/Objects/Clothing/OuterClothing/Labcoats/medicalapron.rsi',
    'RMCCoatBomberGrey': '_RMC14/Objects/Clothing/OuterClothing/Coats/bomber_grey.rsi',
    'RMCCoatBureauMarshal': '_RMC14/Objects/Clothing/OuterClothing/Coats/Bureau/marshal.rsi',
    'RMCCoatBureauTrenchCoatGrey': '_RMC14/Objects/Clothing/OuterClothing/Coats/Bureau/trench_grey.rsi',
    'RMCCoatCorrespondentBlue': '_RMC14/Objects/Clothing/OuterClothing/Coats/Correspondent/blue.rsi',
    'RMCCoatMilitia': '_RMC14/Objects/Clothing/OuterClothing/Militia/rebel.rsi',
    'RMCCoatMilitiaVest': '_RMC14/Objects/Clothing/OuterClothing/Militia/vest.rsi',
    'RMCCoatPaP': '_RMC14/Objects/Clothing/OuterClothing/SPP/pap.rsi',
    'RMCCoatSnowSurvivorCMBDeputy': '_RMC14/Objects/Clothing/OuterClothing/Coats/Snowsuits/cmb.rsi',
    'RMCCoatTSEPA': '_RMC14/Objects/Clothing/OuterClothing/TSE/TSEPA/jacket.rsi',
    'RMCCoatTSEPAFormal': '_RMC14/Objects/Clothing/OuterClothing/TSE/TSEPA/formal_jacket.rsi',
    'RMCCoatTSEPAHighVis': '_RMC14/Objects/Clothing/OuterClothing/TSE/TSEPA/highvis_jacket.rsi',
    'RMCCoatTSEPAHighVisVest': '_RMC14/Objects/Clothing/OuterClothing/TSE/TSEPA/highvis_vest.rsi',
    'RMCCoatWeYaPilot': '_RMC14/Objects/Clothing/OuterClothing/Coats/weya_pilot.rsi',
    'RMCDailyGrindApron': '_RMC14/Objects/Clothing/OuterClothing/Labcoats/apron_daily_grind.rsi',
    'RMCHydroApron': 'Clothing/OuterClothing/Misc/apronbotanist.rsi',
    'RMCJacketCorporateBlack': '_RMC14/Objects/Clothing/OuterClothing/Coats/Corporate/corporate_black_jacket.rsi',
    'RMCJacketWindbreakerGrey': '_RMC14/Objects/Clothing/OuterClothing/Coats/Windbreakers/windbreaker_grey.rsi',
    'RMCLabcoat': '_RMC14/Objects/Clothing/OuterClothing/Labcoats/labcoat.rsi',
    'RMCLabcoatCMO': '_RMC14/Objects/Clothing/OuterClothing/Labcoats/cmolabcoat.rsi',
    'RMCLabcoatScienceOpened': '_RMC14/Objects/Clothing/OuterClothing/Labcoats/sciencecoat.rsi',
    'RMCMedicalApron': '_RMC14/Objects/Clothing/OuterClothing/Labcoats/medicalapron.rsi',
    'RMCSuitBioGeneral': '_RMC14/Objects/Clothing/OuterClothing/Misc/biosuit.rsi',
}
LIGHT = '_RMC14/Objects/Clothing/OuterClothing/Armor/armor_overlays.rsi'
LAMP = ('CMArmorM3Medium', 'RMCArmorCBRNAdvanced', 'RMCArmorM4RLight', 'RMCArmorM4RMarshallMedium', 'RMCArmorTMCC', 'RMCArmourM4TSEPA')
FOLDS = {'RMCJacketWindbreakerGrey': 'jacket-icon', 'RMCLabcoat': 'icon-open', 'RMCLabcoatCMO': 'icon-open', 'RMCLabcoatScienceOpened': 'icon-open'}


def relief(proto, state):
    y,x = np.indices((32,32))
    if proto in LAMP or 'Armor' in proto or 'Hardsuit' in proto:
        return np.select([(x>=20)&(y<13),y<11,(x<11)|(x>20),y>=22,(x>=13)&(x<=18)&(y<18)],
                         [1,2,3,4,5],6), [
            ('Lamp mount' if proto in LAMP else 'Shoulder trim',.052),('Collar',.041),('Side straps',.021),
            ('Waistband',.034),('Chest panel',.073),('Shell',.06)]
    if 'Apron' in proto or 'Gown' in proto:
        return np.select([y<12,(x<12)|(x>19),y>=21,y>=16],[1,2,3,4],5), [
            ('Neck loop',.007),('Ties',.006),('Hem',.012),('Lower folds',.016),('Bib',.02)]
    if 'Vest' in proto:
        return np.select([y<13,(x<12)|(x>19),abs(x-16)<=1,y>=20],[1,2,3,4],5), [
            ('Shoulder straps',.012),('Side panels',.021),('Closure',.018),('Belt',.032),('Front pockets',.041)]
    opened = proto in FOLDS and state == FOLDS[proto]
    return np.select([y<11,(x<11)|(x>20),y>21,abs(x-16)<=1,y<15],[1,2,3,4,5],6), [
        ('Collar',.034),('Sleeves',.022),('Hem',.014),
        ('Lining',.009) if opened else ('Button strip',.031),('Lapels',.038),('Torso',.028)]


def models(pool):
    source = Sources()
    for owner, rsi in SPRITES.items():
        default = FOLDS[owner] if owner == 'RMCLabcoatScienceOpened' else 'icon'
        base = source.frame(rsi, 'icon')
        if owner in LAMP:
            base = Image.alpha_composite(base, source.frame(LIGHT, 'lamp-off'))
        poses = {}
        states = ('icon',FOLDS[owner]) if owner in FOLDS else ('icon','lamp-on') if owner in LAMP else ('icon',)
        for state in states:
            if owner in FOLDS:
                base = source.frame(rsi,state)
            delays = [1]
            if state == 'lamp-on':
                delays = next(e for e in source.metadata[LIGHT]['states'] if e['name'] == state)['delays'][0]
            frames = []
            for i in range(len(delays)):
                image = Image.alpha_composite(base, source.frame(LIGHT, state, 0, i)) if state == 'lamp-on' else base
                name = owner + ('Lit' + (str(i) if i else '') if state == 'lamp-on' else '')
                if owner in FOLDS and state != 'icon':
                    name += 'Open'
                parts = cable_relief(pool, name, np.array(image), *relief(owner,state))
                verify_top_projection(pool, parts, np.asarray(image), owner + state)
                frames.append(dict(parts=parts))
            poses[state] = dict(frames=frames, delays=delays)
        yield dict(type='cmu3DModel', id='CMU3DMapOuterwear' + owner, label=owner + ' dropped', status='draft',
                   sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=rsi, referenceState=default,
                   sourceDirections=1, sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                   placement='surface', parts=poses[default]['frames'][0]['parts'], spriteStates=poses,
                   description='Dropped clothing. See SOURCES_MAP_OUTERWEAR.md.')


def author(check):
    pool = FixtureSurfaces('Outerwear', 36864, 53247, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_outerwear.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
