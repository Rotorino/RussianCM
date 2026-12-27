# CMU14
"""Dropped uniforms, coats, shoes and accessories in their empty, single-icon state."""
from copy import deepcopy
from hashlib import sha256

import yaml
from PIL import Image

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part, serialize

WORLD_FILE = 'cmu_map_colony_garments.yml'
PREFIX = 'CMU3DColonyGarment'
# Every path is the resolved, unequipped Sprite resource of its owner.
GARMENTS = {'AU14CWPSUniform': ('CMU14/Clothing/CWPS/uniform.rsi', 'uniform'),
 'AU14CivilianJacketKhakiPufferVest': ('CMU14/Clothing/Civilian/Jacket/kahkipuffervest.rsi', 'coat'),
 'AU14HeadCommandoBeanie': ('CMU14/Clothing/LACN/HelmetsHats/lacncommandobeanie.rsi', 'hat'),
 'AU14JumpsuitVeteranPMCCorporate': ('_RMC14/Objects/Clothing/Uniforms/PMC/corporate.rsi', 'uniform'),
 'AU14JumpsuitVeteranPMCCorporateLead': ('_RMC14/Objects/Clothing/Uniforms/PMC/corporate_lead.rsi', 'uniform'),
 'AU14MaskGasRMC': ('CMU14/Clothing/RMC/mask/gasmask.rsi', 'mask'),
 'CMCoatMessTech': ('_RMC14/Objects/Clothing/OuterClothing/Coats/chef.rsi', 'coat'),
 'CMJumpsuitAverageJoe': ('_RMC14/Objects/Clothing/Uniforms/Synthetic/joe.rsi', 'uniform'),
 'CMJumpsuitFishingColonist': ('_RMC14/Objects/Clothing/Uniforms/Survivor/shepfisher.rsi', 'uniform'),
 'CMUCoatTrenchBlue': ('CMU14/Clothing/CM13/CMUCoatTrenchBlue.rsi', 'coat'),
 'CMUCoatTrenchWhite': ('CMU14/Clothing/CM13/CMUCoatTrenchWhite.rsi', 'coat'),
 'CMUGlovesLasalleSecurity': ('CMU14/Clothing/Lasalle/CMUGlovesLasalleSecurity.rsi', 'gloves'),
 'CMUHoodBioLasalle': ('CMU14/Clothing/Lasalle/CMUHoodBioLasalle.rsi', 'hat'),
 'CMUJumpsuitLasalle': ('CMU14/Clothing/Lasalle/CMUJumpsuitLasalle.rsi', 'uniform'),
 'CMUJumpsuitLasalleGrey': ('CMU14/Clothing/Lasalle/CMUJumpsuitLasalleGrey.rsi', 'uniform'),
 'CMUJumpsuitLasalleYellow': ('CMU14/Clothing/Lasalle/CMUJumpsuitLasalleYellow.rsi', 'uniform'),
 'CMUMaskGasLasalle': ('CMU14/Clothing/Lasalle/CMUMaskGasLasalle.rsi', 'mask'),
 'CMUShoesSterile': ('CMU14/Clothing/CM13/CMUShoesSterile.rsi', 'shoes'),
 'ClothingMaskGasSwat': ('Clothing/Mask/swat.rsi', 'mask'),
 'RMCBrownWEYACoat': ('_RMC14/Objects/Clothing/OuterClothing/Coats/ChancesClaim/brown_iconcoat.rsi', 'coat'),
 'RMCCoatBureauTrenchCoatBeige': ('_RMC14/Objects/Clothing/OuterClothing/Coats/Bureau/trench_beige.rsi', 'coat'),
 'RMCCoatCorrespondent': ('_RMC14/Objects/Clothing/OuterClothing/Coats/Correspondent/brown.rsi', 'coat'),
 'RMCCoatExpensiveFur': ('_RMC14/Objects/Clothing/OuterClothing/Coats/FurCoat/fur_coat.rsi', 'coat'),
 'RMCCoatExpensiveFurAlt': ('_RMC14/Objects/Clothing/OuterClothing/Coats/FurCoat/fur_coat_alt.rsi', 'coat'),
 'RMCCoatSanitation': ('_RMC14/Objects/Clothing/OuterClothing/Coats/sanitation.rsi', 'coat'),
 'RMCCorporateDutyJacket': ('_RMC14/Objects/Clothing/OuterClothing/Coats/Corporate/corporate_duty_jacket.rsi', 'coat'),
 'RMCHeadCapTSEPA': ('_RMC14/Objects/Clothing/Head/TSE/tsepa_cap.rsi', 'hat'),
 'RMCHeadCowboyHatLight': ('_RMC14/Objects/Clothing/Head/Hats/cowboy/light_cowboy.rsi', 'hat'),
 'RMCJumpsuitBlackPantsUniform': ('_RMC14/Objects/Clothing/Uniforms/Liaison/black_pants_uniform.rsi', 'uniform'),
 'RMCJumpsuitBlackTailored': ('_RMC14/Objects/Clothing/Uniforms/Liaison/black_tailored.rsi', 'uniform'),
 'RMCJumpsuitCivilianBlue': ('_RMC14/Objects/Clothing/Uniforms/Civilian/blue_utility.rsi', 'uniform'),
 'RMCJumpsuitFreelancerGreenPants': ('_RMC14/Objects/Clothing/Uniforms/Freelancer/whiteshirt_greenpants.rsi', 'uniform'),
 'RMCJumpsuitGreySuitPants': ('_RMC14/Objects/Clothing/Uniforms/Liaison/detective_grey.rsi', 'uniform'),
 'RMCJumpsuitKutjevoDrysuit': ('_RMC14/Objects/Clothing/Uniforms/Survivor/kutjevo_drysuit.rsi', 'uniform'),
 'RMCJumpsuitKutjevoJumper': ('_RMC14/Objects/Clothing/Uniforms/Survivor/kutjevo_jumper.rsi', 'uniform'),
 'RMCJumpsuitLiaisonBlackSuitskirt': ('_RMC14/Objects/Clothing/Uniforms/Liaison/corporate_black_suitskirt.rsi',
                                      'uniform'),
 'RMCJumpsuitLiaisonCargoShorts': ('_RMC14/Objects/Clothing/Uniforms/Liaison/cargo_shorts.rsi', 'uniform'),
 'RMCJumpsuitLiaisonDisco': ('_RMC14/Objects/Clothing/Uniforms/Liaison/disco_uniform.rsi', 'uniform'),
 'RMCJumpsuitMPCorporate': ('_RMC14/Objects/Clothing/Uniforms/MP/standard/corporate.rsi', 'uniform'),
 'RMCJumpsuitSanitation': ('_RMC14/Objects/Clothing/Uniforms/Civilian/sanitation.rsi', 'uniform'),
 'RMCJumpsuitSteward': ('_RMC14/Objects/Clothing/Uniforms/Civilian/steward.rsi', 'uniform'),
 'RMCJumpsuitVeteranPMCHybrisa': ('_RMC14/Objects/Clothing/Uniforms/PMC/hybrisa.rsi', 'uniform'),
 'RMCJumpsuitVeteranPMCHybrisaLead': ('_RMC14/Objects/Clothing/Uniforms/PMC/hybrisa_lead.rsi', 'uniform'),
 'RMCJumpsuitWeyamart': ('_RMC14/Objects/Clothing/Uniforms/Civilian/weyamart.rsi', 'uniform'),
 'RMCShoesBrown': ('_RMC14/Objects/Clothing/Shoes/Sneakers/brown.rsi', 'shoes'),
 'RMCShoesFancyLeather': ('_RMC14/Objects/Clothing/Shoes/fancy_leather.rsi', 'shoes'),
 'RMCShoesWeYaStompers': ('_RMC14/Objects/Clothing/Shoes/Misc/stompers.rsi', 'shoes'),
 'RMCShoesWhite': ('_RMC14/Objects/Clothing/Shoes/Sneakers/white.rsi', 'shoes'),
 'RMCSuitBioWeYa': ('_RMC14/Objects/Clothing/OuterClothing/Misc/biosuit_weya.rsi', 'coat'),
 'RMCWEYARainCoat': ('_RMC14/Objects/Clothing/OuterClothing/Coats/ChancesClaim/yellow_raincoat.rsi', 'coat')}


def cut(kind, u, v):
    """Return the garment feature and inferred height in thousandths of a tile."""
    x = abs(2*u-1)
    if kind == 'shoes':
        if v < .34:
            return 'Heel counter', 142
        return ('Instep', 121) if v < .64 else ('Toe box', 82)
    if kind == 'mask':
        if v > .61 and x < .42:
            return 'Filter', 152
        return ('Visor', 121) if x < .69 and v > .19 else ('Strap', 44)
    if kind == 'hat':
        if v > .66 or x > .74:
            return 'Brim', 46
        return ('Band', 94) if v > .51 else ('Crown', 132)
    if kind == 'gloves':
        return ('Cuff', 52) if v < .29 else ('Palm', 41) if v < .64 else ('Fingers', 29)
    coat = kind == 'coat'
    if v < .26 and x < .46:
        return 'Collar', 105 if coat else 78
    if x > .54:
        return 'Sleeve', 61 if coat else 42
    if v > .78:
        return 'Hem', 66 if coat else 49
    if x < .20:
        return 'Placket', 95 if coat else 68
    return 'Fold', 83 if coat else 59


def geometry(image, kind, texture):
    l, t, r, b = image.getbbox()
    regions = Image.new('RGBA', image.size)
    features = {}
    for y in range(t, b):
        for x in range(l, r):
            rgba = image.getpixel((x,y))
            if not rgba[3]:
                continue
            label, height = cut(kind, (x+.5-l)/(r-l), (y+.5-t)/(b-t))
            features[height] = label
            # Keep translucent lenses separate from opaque fabric.
            if rgba[3] != 255:
                yield part('Lens', [(x-16)/32,(15-y)/32,0], [(x-15)/32,(16-y)/32,height/1000],
                           '#'+bytes(rgba).hex().upper(), singleSided=True)
            else:
                regions.putpixel((x,y), (height,0,0,255))
    for x, y, end, bottom, swatch in runs(regions):
        height = swatch[0]
        sample = image.crop((x, y, end, bottom))
        assert sample.getchannel('A').getextrema() == (255,255)
        color = '#'+bytes(sample.getpixel((0,0))[:3]).hex().upper()
        finish = {}
        if len(sample.getcolors(1024)) != 1:
            color = '#FFFFFF'
            finish = dict(surface=texture(sample), surfaceAxis='XY')
        yield part(f'{features[height]} {x}.{y}', [(x-16)/32,(16-bottom)/32,0],
                   [(end-16)/32,(16-y)/32,height/1000], color, **finish)


def build():
    src = Sources()
    root = bm.ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/ColonyGarments'
    root.mkdir(parents=True, exist_ok=True)
    surfaces = {}

    def texture(sample):
        key = 'CMU3DGarmentPanel'+sha256(bytes(sample.size)+sample.tobytes()).hexdigest()[:20]
        if key not in surfaces:
            sample.save(root/(key+'.png'))
            surfaces[key] = dict(type='cmu3DSurface', id=key, atlasIndex=53868+len(surfaces),
                                 texture=f'/Textures/CMU14/ThreeD/ColonyGarments/{key}.png')
        return key

    models = []
    for owner, (art, kind) in GARMENTS.items():
        image = src.frame(art, 'icon')
        state = next(x for x in src.metadata[art]['states'] if x['name']=='icon')
        assert image.size == (32,32) and state == {'name':'icon'}
        pieces = list(geometry(image, kind, texture))
        assert 0 < len(pieces) <= 128, (owner,len(pieces))
        models.append(dict(type='cmu3DModel', id=PREFIX+owner, label=owner+' dropped', status='draft',
                           sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=art,
                           referenceState='icon', sourceDirections=1, sourceSpriteRotates=True,
                           sourceSpriteOffset='0,0', useEntityRotation=True, placement='surface',
                           parts=pieces, spriteStates={'icon':dict(frames=[dict(parts=deepcopy(pieces))],delays=[1])},
                           description='Original dropped icon on stepped fabric panels. Fold heights inferred.'))
    credit = [f"{k}: {m['license']}. {m['copyright']}" for k,m in sorted(src.metadata.items())]
    (root/'LICENSE.txt').write_text('\n'.join(credit)+'\n', encoding='utf8')
    (bm.WORLD_SOURCE/WORLD_FILE).write_text(
        yaml.safe_dump(serialize(models)+list(surfaces.values()), sort_keys=False, width=110), encoding='utf8')


if __name__ == '__main__':
    build()
