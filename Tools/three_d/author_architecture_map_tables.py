"""Build the brown prison worktables and steel counters from their stock smoothing quadrants."""
import argparse

import numpy as np
from PIL import Image

from architecture_surface_batch import SurfaceBatch
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources
from author_ship_hulls import box
from author_skyblue_carpet import QUADRANTS, RECTS


SPECS = (
    ('RMCTablePrisonBrown','_RMC14/Structures/Furniture/Tables/prison.rsi','#8B7B5B'),
    ('TableCounterMetal','Structures/Furniture/Tables/countermetal.rsi','#FFFFFF'),
)


STOCK_TABLES = {
    'Table': 'generic', 'TableCarpet': 'carpet', 'TableFancyBlack': 'Fancy/black',
    'TableFancyPink': 'Fancy/pink', 'TableFancyWhite': 'Fancy/white', 'TableGlass': 'glass',
    'TableWood': 'wood', 'TableCounterWood': 'counterwood',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',action='store_true')
    stock = parser.parse_args().stock
    sources, models = Sources(), []
    specs = SPECS
    if stock:
        batch = SurfaceBatch('stock_tables','StockWorktables','CMU3DStockTableArt')
        specs = [(ref,'Structures/Furniture/Tables/'+file+'.rsi','#FFFFFF') for ref,file in STOCK_TABLES.items()]
    else:
        batch = SurfaceBatch('map_tables','PrisonAndCounterTables','CMU3DArchTableArt')
    for ref,rsi,tint in specs:
        slots, supports = [], {}
        isolated = Image.new('RGBA',(32,32))
        for state in range(8):
            for direction,rect in enumerate(RECTS):
                image = sources.frame(rsi,f'state_{state}',direction)
                crop = image.crop(rect)
                if state==0:
                    isolated.paste(crop,rect[:2])
                # Equal-looking quarters can have different support coordinates.
                uid = batch.surface(crop,role=f'quadrant-{direction}-')
                slots.append(uid)
                mask = np.zeros((32,32),dtype=bool)
                l,t,r,b = rect
                mask[t:b,l:r] = np.asarray(crop)[:,:,3]>=128
                if direction in (0,3) and not state & (4 if direction==0 else 1):
                    mask[24:] = False  # The projected south apron and legs sit below the tabletop.
                bounds = [f'{(x0-16)/32},{(16-y1)/32},{(x1-16)/32},{(16-y0)/32}'
                          for (x0,y0,x1,y1),_ in rectangles(mask)]
                if uid in supports:
                    assert supports[uid]==bounds
                supports[uid] = bounds
        parts = [box(name+' top',(l,b,.85),(r,t,.86),tint,surface=slots[d],surfaceAxis='XY')
                 for name,l,b,r,t,d in QUADRANTS]
        def surface_box(label,lo,hi,rect,axis):
            parts.append(box(label,lo,hi,tint,surface=batch.surface(isolated.crop(rect)),surfaceAxis=axis))
        if ref=='RMCTablePrisonBrown':
            surface_box('prison table apron',(-.405,-.25,.68),(.405,.40,.85),(3,24,28,28),'XZ')
            for x in (-.427,.327):
                for y in (-.31,.29):
                    surface_box('steel leg',(x,y,0),(x+.09,y+.09,.68),(2,28,6,30),'XZ')
            for x in (-.399,.355):
                surface_box('reinforced side panel',(x,-.25,.24),(x+.04,.38,.68),(3,24,28,28),'YZ')
        elif stock and ref != 'TableCounterWood':
            surface_box('front apron',(-.38,-.24,.67),(.38,.35,.85),(3,22,29,25),'XZ')
            if ref.startswith('TableFancy'):
                surface_box('hanging tablecloth',(-.40,-.27,.54),(.40,.36,.84),(2,23,30,29),'XZ')
            for x in (-.405,.31):
                for y in (-.26,.28):
                    surface_box('table leg',(x,y,0),(x+.095,y+.095,.67),(3,25,6,30),'XZ')
        else:
            surface_box('counter cabinet',(-.341,-.27,.055),(.341,.32,.85),(6,25,26,31),'XZ')
            surface_box('recessed plinth',(-.306,-.23,0),(.306,.28,.055),(7,29,25,31),'XZ')
        models.append(dict(type='cmu3DModel',id='CMU3DArch'+ref,label=ref,status='draft',
            sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=rsi,referenceState='full',
            referenceTint=tint,bakedSpriteTint=tint,cornerSurfaces=slots,cornerSupportRects=supports,parts=parts,
            description='Original painted corner states over a source-finished base. The worktop is 0.86 tile high; apron depth and concealed structure are inferred.'))
        batch.credit(rsi,sources.metadata[rsi])
    batch.write(models)


if __name__=='__main__':
    main()
