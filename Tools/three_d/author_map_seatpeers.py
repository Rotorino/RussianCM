# CMU14 - furniture source review.
"""Station chairs and folding hinges."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_cash_cutlery import rectangles
from author_map_seating import geometry
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_seatpeers.yml'
CHAIR = 'Structures/Furniture/chairs.rsi'
FOLD = 'Structures/Furniture/folding_chair.rsi'
PREFIX = 'CMU3DMapStationFixture'
SEATS = {'ChairWood':(CHAIR,'wooden','wood'), 'ChairPilotSeat':(CHAIR,'shuttle','pilot'),
         'ChairOfficeDark':(CHAIR,'office-dark','office'), 'ChairFolding':(FOLD,'folding','folding')}


def runs(image, rect):
    a = np.asarray(image)
    colors = np.where(a[:,:,3]==255,a.copy().view('<u4')[:,:,0],0)
    l,t,r,b = rect
    field = np.zeros_like(colors)
    field[t:b,l:r] = colors[t:b,l:r]
    for box,_ in rectangles(field):
        yield box, '#%02X%02X%02X' % tuple(a[box[1],box[0],:3])


def upholstery(image, style):
    parts = geometry(image,style)
    if style=='pilot':
        # Mount the plinth on two outer skids. The stock exposed LV cable
        # runs under it, offset from the centerline by 3/16 of a tile.
        plate = next(p for p in parts if p['label']=='Mounting plate')
        plate['min'][2] = .066
        for x in (plate['min'][0],plate['max'][0]-.055):
            parts.append(part('Mounting skid',[x,-.29,0],[x+.055,.28,.066],plate['color']))
    if style=='wood':
        # The wooden seat projects beyond the front legs. Keep its full
        # depth so the wide spider toy can rest clear of the rear stiles.
        for piece in parts:
            if piece['label']=='Wood seat':
                piece['min'][1] = -.29
    # Preserve the source weave and seams on the seat and backrest.
    strips = {'Wood seat':(10,17,21,22),'Hinged fabric seat':(9,17,22,22),
              'Crest rail':(9,1,22,4),'Back strap':(8,7,23,11),'Seat pad':(10,19,22,23)}
    back = iter(((10,15,22,18),(10,12,22,15),(10,9,22,12)))
    for panel in parts[:]:
        name = panel['label']
        rect = next(back) if name=='Padded back section' else strips.get(name)
        if not rect:
            continue
        l,t,r,b = rect
        for (x,y,u,v),ink in runs(image,rect):
            lo,hi = panel['min'][:],panel['max'][:]
            axis = 1 if name in ('Wood seat','Hinged fabric seat','Seat pad') else 2
            dx,dy = (hi[0]-lo[0])/(r-l),(hi[axis]-lo[axis])/(b-t)
            lo[0],hi[0] = lo[0]+(x-l)*dx,lo[0]+(u-l)*dx
            lo[axis],hi[axis] = hi[axis]-(v-t)*dy,hi[axis]-(y-t)*dy
            if axis==1:
                lo[2],hi[2] = hi[2],hi[2]+.001
            else:
                lo[1],hi[1] = lo[1]-.001,lo[1]
            parts.append(part(name+' finish',lo,hi,ink))
    return parts


def packed(image):
    parts = []
    for (l,t,r,b),ink in runs(image,(0,0,32,32)):
        height = .068 if t<20 or b>29 else .109
        parts.append(part('Folded rails' if height<.1 else 'Folded cushion',
                          [(l-16)/32,(16-b)/32,0],[(r-16)/32,(16-t)/32,height],ink))
    return parts


def author(check):
    src = Sources()
    entries = []
    def add(owner,rsi,state,parts,directions=4,**extra):
        folded = extra.get('folded',False)
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner+('Packed' if folded else ''),status='draft',
                            label=state,referencePrototype=owner,referenceRsi=rsi,referenceState=state,
                            sourcePrototypes=[] if folded else [owner],parts=parts,sourceDirections=directions,
                            description='See SOURCES_MAP_SEATPEERS.md.',**extra))
    for owner,(rsi,state,style) in SEATS.items():
        parts = upholstery(src.frame(rsi,state),style)
        extra = {}
        if rsi==FOLD:
            extra = dict(folded=False,alternateFoldModel=PREFIX+owner+'Packed')
            add(owner,rsi,'folding_folded',packed(src.frame(rsi,'folding_folded')),1,folded=True,
                alternateFoldModel=PREFIX+owner,placement='surface')
        add(owner,rsi,state,parts,**extra)
    export_batch(MODEL,'author_map_seatpeers.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
