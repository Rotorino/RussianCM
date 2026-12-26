"""Build the six animated sections of each three-bay Hunter trophy rack."""
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box

RSI = 'CMU14/Yautja/Structures/32x32_hunter_props.rsi'
PREFIX = 'CMUHunterShipPlacedCMUYautjaStructureN32x32HunterPropsPredTrophyVendor'
SECTIONS = ('bottom_left','center','bottom_right','top_left','top_center','top_right')


def section_parts(batch, image, section, deck_top=0):
    upper = section.startswith('top_')
    side = section.split('_')[-1]
    # The upper sections are saved on the wall tile directly north of the cabinet.
    # In the shared front elevation the two horizontal joins are the lintel and shelf lip.
    bands = ([(0,12,'lintel',.00),(12,32,'recessed panel',.30)] if upper else
             [(0,16,'recessed panel',.30),(16,22,'display shelf',-.32),(22,32,'base cabinet',-.19)])
    if deck_top:
        # Shorten the lowest two painted rows into a recessed toe. The remainder
        # of the cabinet and its upper join keep the original coordinates.
        bands = [(t,min(30,b),label,front) for t,b,label,front in bands if t<30]+[(30,32,'recessed toe',-.19)]
    def elevation(height):
        if deck_top and height<2/32:
            return deck_top+height*(1-deck_top*16)
        return height
    columns = [(0,32,False)]
    if side=='left':
        columns = [(0,7,True),(7,32,False)]
    elif side=='right':
        columns = [(0,25,False),(25,32,True)]
    parts = []
    for l,r,post in columns:
        for t,b,label,front in bands:
            for x,y,right,bottom,crop in opaque_rects(image.crop((l,t,r,b))):
                floor = 64 if upper else 32
                parts.append(box('bay upright' if post else label,
                                 ((l+x-16)/32,-.32 if post else front,elevation((floor-t-bottom)/32)),
                                 ((l+right-16)/32,.5,elevation((floor-t-y)/32)),'#FFFFFF',
                                 surface=batch.surface(crop),surfaceAxis='XZ'))
    return parts


def main():
    art = Sources()
    batch = SurfaceBatch('hunter_trophy_racks','HunterTrophyRacks','CMU3DHunterTrophyRackSkin')
    models = []
    for section in SECTIONS:
        suffix = section.title().replace('_','')
        owner = PREFIX+suffix+'South'
        state = 'pred_trophy_vendor_'+section
        frames = [dict(parts=section_parts(batch,art.frame(RSI,state,0,i),section)) for i in range(5)]
        definition, = (s for s in art.metadata[RSI]['states'] if s['name']==state)
        delays, = definition['delays']
        assert len(delays)==len(frames)
        models.append(dict(type='cmu3DModel',id='CMU3DHunterTrophyRack'+suffix,label='Hunter trophy rack '+section.replace('_',' '),
                           status='draft',referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=RSI,
                           referenceState=state,referenceDirection=0,sourceDirections=1,sourcePinnedFacing=True,
                           sourceSpriteOffset='0,0',groundOffset='0,-1' if section.startswith('top') else '0,0',
                           parts=frames[0]['parts'],spriteStates={state:dict(frames=frames,delays=delays)},
                           description='A section of a three-bay display rack against the south face of the saved Hunter hull. Bay setback, shelf projection and post depth are inferred.'))
        if section in ('bottom_left','bottom_right'):
            fitted=[dict(parts=section_parts(batch,art.frame(RSI,state,0,i),section,.049)) for i in range(5)]
            models.append({**models[-1], 'id':models[-1]['id']+'RaisedDeck',
                           'sourcePrototypes':[], 'parts':fitted[0]['parts'],
                           'spriteStates':{state:dict(frames=fitted,delays=delays)},
                           'description':'The lowest two stock-painted cabinet rows are fitted to the raised Hunter deck at 0.049 tiles. The upper seam, frame timing and wall contact retain their original positions.'})
    batch.credit(RSI,art.metadata[RSI])
    batch.write(models)


if __name__=='__main__':
    main()
