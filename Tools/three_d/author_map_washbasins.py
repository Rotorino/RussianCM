"""Small washbasins. The south view fixes the lip footprint and the stem supplies the pedestal palette."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_washbasins.yml'
PREFIX = 'CMU3DMapWashbasin'
RSI = 'Structures/Furniture/sink.rsi'
WALLS = ['RMCWallHybrisa','CMWallSolaris','CMWallWood','CMWallReinforcedAlmayer','RMCWallStrataReinforced']


def dye(rgb):
    return '#%02X%02X%02X' % tuple(rgb[:3])


def box(label, rect, z, top, color):
    x,y,r,b = rect
    return part(label,[(x-16)/32,(16-b)/32,z],[(r-16)/32,(16-y)/32,top],dye(color))


def assembly(source, stem):
    image = np.asarray(source.frame(RSI, 'sink_stem' if stem else 'sink'))
    colors, codes = np.unique(image.reshape(-1,4), axis=0, return_inverse=True)
    y,x = np.indices((32,32))
    # The drain buffer occupies the cavity under the faucet, above the ceramic floor.
    wet = np.asarray(source.frame(RSI,'sink-fill-1'))[:,:,3]>0
    field = np.select([(x==15)&(y<=4), (y==1)&((x==13)|(x==17)), wet, y<3, y>7],
                      [1,2,3,4,5],6)
    levels = [('Tap',1.013,1.154),('Handle',1.013,1.095),('Bowl',.883,.912),
              ('Splash ledge',.883,1.013),('Apron',.904,.986),('Lip',.883,1.006)]
    parts = []
    values = np.where((image[:,:,3]>0)&(y<10),field*256+codes.reshape(32,32),0)
    for rect,v in rectangles(values):
        tier,color = divmod(int(v),256)
        label,low,high = levels[tier-1]
        # A projecting spout has air beneath its tip.
        if tier==1:
            low=1.112
        parts.append(box(label,rect,low,high,colors[color]))
    parts.extend([
        box('Mixer column',(15,0,16,3),.883,1.112,image[1,14]),
        box('Tap outlet',(15,4,16,5),1.076,1.112,image[4,15]),
        box('Bowl under spout',(15,3,16,5),.883,.912,image[5,15]),
        box('Hot valve',(13,1,14,2),.883,1.013,image[2,13]),
        box('Cold valve',(17,1,18,2),.883,1.013,image[2,17]),
    ])
    if stem:
        # The stem is a vertical projection in the RSI. Reconstruct it beneath the bowl.
        parts.extend([
            box('Collar',(13,2,18,7),.798,.883,image[10,15]),
            box('Pedestal',(14,3,17,6),.075,.798,image[11,15]),
            box('Foot',(13,2,18,7),0,.075,image[13,15]),
        ])
    else:
        parts.append(box('Mounting shoe',(11,1,20,7),.836,.883,image[6,14]))
    return parts


def liquid(source):
    pixels = np.asarray(source.frame(RSI,'sink-fill-1'))
    return [box('Drain buffer',rect,.912,.963,(level,)*3)
            for rect,level in rectangles(pixels[:,:,0].astype(int))]


def author(check):
    src = Sources()
    entries = []
    for suffix,refs,state in [('Stem',['Sink','SinkEmpty'],'sink_stem'),
                              ('Wall',['SinkStemless','SinkStemlessWater'],'sink'),
                              ('Fill',[],'sink-fill-1')]:
        entry = dict(type='cmu3DModel',id=PREFIX+suffix,label='Washbasin '+suffix,status='draft',
                     referencePrototype=(refs or ['Sink'])[0],sourcePrototypes=[r for r in refs if r!='SinkStemless'],
                     referenceRsi=RSI,referenceState=state,sourceDirections=4,
                     parts=assembly(src,suffix=='Stem') if refs else liquid(src),
                     description='See SOURCES_MAP_WASHBASINS.md for the basin and drain-buffer artwork.')
        if refs:
            entry['backWallMountTargets'] = WALLS
        entries.append(entry)
    export_batch(MODEL,'author_map_washbasins.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
