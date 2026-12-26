# CMU14 - saved fixture artwork and contact validation.
"""Dropped medals, tags, armbands and tie with the original ruby glint."""
import argparse
from PIL import Image

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_honors.yml'
PREFIX = 'CMU3DMapHeadwear'
CLOTHING = {
    'RMCBravoArmband': ('_RMC14/Objects/Clothing/Accessory/Armbands/bravo_armband.rsi', 'icon'),
    'RMCHydroArmband': ('_RMC14/Objects/Clothing/Accessory/Armbands/hydro_armband.rsi', 'icon'),
    'RMCInformationDogtagProp': ('_RMC14/Objects/CMIDs/infotags.rsi', 'dogtag_1'),
    'RMCMedalBronze': ('_RMC14/Objects/Medals/bronze.rsi', 'icon'),
    'RMCMedalGold': ('_RMC14/Objects/Medals/gold.rsi', 'icon'),
    'RMCMedalGoldExceptionalHeroism': ('_RMC14/Objects/Medals/gold.rsi', 'icon_co'),
    'RMCMedalPrismatic': ('_RMC14/Objects/Medals/prismatic.rsi', 'icon'),
    'RMCMedalRuby': ('_RMC14/Objects/Medals/ruby.rsi', 'icon'),
    'RMCTieRed': ('_RMC14/Objects/Clothing/Accessory/Ties/red.rsi', 'icon'),
}


def pose(source, art, state, owner):
    first = source.frame(art, state)
    entry = next(v for v in source.metadata[art]['states'] if v['name'] == state)
    delays = entry.get('delays', [[1]])[0]
    images = [first] + [source.frame(art, state, frame=i) for i in range(1, len(delays))]
    # Partition by the entire color sequence. A glint changes only the ink,
    # so its successive frames retain identical contact points and mass.
    template = first
    if len(images) > 1:
        template = Image.new('RGBA', first.size)
        palette = {}
        for y in range(first.height):
            for x in range(first.width):
                colors = tuple(im.getpixel((x, y)) for im in images)
                assert len({c[3] for c in colors}) == 1
                if colors[0][3]:
                    index = palette.setdefault(colors, len(palette))
                    template.putpixel((x,y), (index%256, index//256, 0, 255))
    cells = runs(template)
    frames = [dict(parts=list(geometry(image, owner, cells))) for image in images]
    return dict(frames=frames, delays=delays)


def geometry(image, owner, cells):
    x0,y0,x1,y1 = image.getbbox()
    for l,t,r,b,_ in cells:
        color = image.getpixel((l,t))
        u = (l+r-2*x0)/(2*(x1-x0))
        v = (t+b-2*y0)/(2*(y1-y0))
        edge = abs(u-.5) > .32
        if owner.startswith('RMCMedal'):
            ring = .30 if owner.endswith('ExceptionalHeroism') else .44
            if v < ring:
                label, height = 'Ribbon', .019
            elif v < ring + .08:
                label, height = 'Suspension ring', .026
            elif edge or v > .89:
                label, height = 'Medal rim', .043
            else:
                label, height = 'Enamel', .036
        elif owner.endswith('Armband'):
            label, height = ('Fold', .028) if edge else ('Band', .042)
        elif owner == 'RMCTieRed':
            label, height = ('Knot', .047) if v < .22 else ('Blade', .019)
        else:
            label, height = ('Chain', .014) if v < .64 else ('Tag', .024)

        yield part(f'{label} {l}.{t}', [(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,height], '#%02X%02X%02X%02X'%color,
                   **({'singleSided':True} if color[3]<255 else {}))


def models():
    source=Sources()
    for owner,(art,state) in CLOTHING.items():
        sequence = pose(source, art, state, owner)
        parts = sequence['frames'][0]['parts']
        yield dict(type='cmu3DModel',id=PREFIX+owner,status='draft',label=owner,
                   referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=art,
                   referenceState=state,sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                   useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates={state:sequence},
                   description='See SOURCES_MAP_HONORS.md for the source item.')


def author(check):
    export_batch(MODEL,'author_map_honors.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
