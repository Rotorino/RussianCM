"""Unlabelled seed packets with original stock art."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_seedpacks.yml'
OWNERS = {
    'AppleSeeds': 'Objects/Specific/Hydroponics/apple.rsi',
    'CannabisSeeds': 'Objects/Specific/Hydroponics/cannabis.rsi',
    'CarrotSeeds': 'Objects/Specific/Hydroponics/carrot.rsi',
    'FlyAmanitaSeeds': 'Objects/Specific/Hydroponics/fly_amanita.rsi',
    'GoldenAppleSeeds': 'Objects/Specific/Hydroponics/golden_apple.rsi',
    'LingzhiSeeds': 'Objects/Specific/Hydroponics/lingzhi.rsi',
    'OrangeSeeds': 'Objects/Specific/Hydroponics/orange.rsi',
    'PotatoSeeds': 'Objects/Specific/Hydroponics/potato.rsi',
    'SoybeanSeeds': 'Objects/Specific/Hydroponics/soybeans.rsi',
    'SugarcaneSeeds': 'Objects/Specific/Hydroponics/sugarcane.rsi',
    'SunflowerSeeds': '_RMC14/Objects/Kitchen/Plants/sunflower.rsi',
    'TomatoSeeds': 'Objects/Specific/Hydroponics/tomato.rsi',
    'WheatSeeds': 'Objects/Specific/Hydroponics/wheat.rsi',
}


def sections(image):
    y,x = np.indices((32,32))
    l,t,r,b = image.getbbox()
    if r-l == 32:
        # The mushroom packets have a broad diamond silhouette.
        radius = abs(x-15.5)+2*abs(y-15.5)
        return np.select([radius>=14,radius>=11,radius>=8],[1,2,3],4), [
            ('Crimp',.012),('Fold',.018),('Shoulder',.024),('Pouch',.03)]
    return np.select([y<t+2,y==t+2,y>=b-2,(x<=l+1)|(x>=r-2)],[1,2,3,4],5), [
        ('Folded lip',.022),('Seam',.025),('Base fold',.018),('Side gusset',.021),('Pouch',.032)]


def author(check):
    src = Sources()
    pool = FixtureSurfaces('SeedPacks', 36864, 53247, check, reuse_crops=True)
    entries = []
    for owner, rsi in OWNERS.items():
        state = 'seed'
        image = src.frame(rsi, state)
        pixels = np.asarray(image)
        field, levels = sections(image)
        parts = []
        for i, (rect, region) in enumerate(rectangles(np.where(pixels[:, :, 3], field, 0))):
            name, height = levels[region-1]
            face = pool.crop(owner + 'Facet' + str(i), image, rect)
            parts.append(box(name, rect, 0, height, '#FFFFFF', face))
        verify_top_projection(pool, parts, pixels, state)
        entries.append(dict(type='cmu3DModel', id='CMU3DMapSeedPack'+owner, label=owner, status='draft',
                            sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=rsi,
                            referenceState=state, sourceDirections=1, sourceSpriteOffset='0,0',
                            sourceSpriteRotates=True, useEntityRotation=True, placement='surface', parts=parts,
                            spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                            description='See SOURCES_MAP_SEEDPACKS.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_seedpacks.py', entries, check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
