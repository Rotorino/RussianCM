"""Reconstruct the dropped desert patrol cap, neck-flap cap and boonie hat."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, FIXTURE_OUTPUT
from planet_placed_glb_check import placed_meshes

MODEL = bm.WORLD_SOURCE / 'cmu_map_desert_headgear.yml'
HATS = [('AU14DesertPatrolCap','cap','Desert patrol cap'),
        ('AU14DesertFlapCap','flapcap','Desert patrol cap with neck flap'),
        ('AU14DesertBoonieHat','booniehat','Desert boonie hat')]


def panels(image, style):
    pixels = np.asarray(image)
    y,x = np.indices((32,32))
    boonie = style == 'booniehat'
    center_y = 11.6 if boonie else 12.8
    radius = ((x-15.8)/4.1)**2 + ((y-center_y)/2.75)**2
    region = np.select([radius < .25, radius < .65, radius < 1], [4,3,2], default=1)
    sections = {1: ('Brim' if boonie else 'Bill and lower edge', 0, .027),
                2: ('Crown band', .016, .070), 3: ('Crown panels', .057, .108),
                4: ('Crown top', .094, .142), 5: ('Neck flap', 0, .038)}
    if style == 'flapcap':
        region[y >= 16] = 5
    groups = np.zeros((32,32), int)
    palette = {}
    for row,col in zip(*np.where(pixels[:,:,3] != 0)):
        key = (region[row,col], '#%02X%02X%02X' % tuple(pixels[row,col,:3]))
        groups[row,col] = palette.setdefault(key, len(palette)+1)
    keys = {value:key for key,value in palette.items()}
    for (left,top,right,bottom),group in rectangles(groups):
        tier,color = keys[group]
        label,lo,hi = sections[tier]
        yield part(label, [(left-16)/32,(16-bottom)/32,lo], [(right-16)/32,(16-top)/32,hi], color)


def models(source):
    for proto,style,label in HATS:
        rsi = 'CMU14/Clothing/DesertHats/'+style+'.rsi'
        parts = list(panels(source.frame(rsi,'icon'),style))
        yield dict(type='cmu3DModel', id='CMU3DMap'+proto, label=label, status='draft', sourcePrototypes=[proto],
                   referencePrototype=proto, referenceRsi=rsi, referenceState='icon', sourceDirections=1,
                   sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True, placement='surface',
                   parts=parts, spriteStates={'icon':dict(frames=[dict(parts=parts)],delays=[1])},
                   description='Dropped desert headgear. See SOURCES_MAP_DESERT_HEADGEAR.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    source = Sources()
    entries = list(models(source))
    export_batch(MODEL,'author_map_desert_headgear.py',entries,parser.parse_args().check)
    y,x = np.indices((32,32))
    probes = np.c_[(x.ravel()-15.5)/32,(y.ravel()-15.5)/32]
    for entry in entries:
        roots, trace = placed_meshes(FIXTURE_OUTPUT/(entry['id']+'.glb'),standalone=True)
        rgba = trace(roots[None],probes,highest=True,srgb_factors=True)[1].reshape(32,32,4)
        stock = np.asarray(source.frame(entry['referenceRsi'],'icon'))
        assert np.array_equal(rgba,stock)
        print(entry['referencePrototype'], int((stock[:,:,3]>0).sum()), 'painted pixels matched.')
