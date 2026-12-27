"""Bush mess rack. Use the server fill bands and original composed layers."""
from architecture_staged_batch import StagedBatch,DRAFTS
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box

OUTPUT=DRAFTS/'colony_architecture_ship_mug_rack.yml'


def parts(batch,art,src,state):
    base=art.frame(src,'mug-rack')
    result=[]
    def front(name,im,l,t,r,b,near,far):
        for x,y,x1,y1,patch in opaque_rects(im.crop((l,t,r,b))):
            result.append(box(name,((x+l-16)/32,near,(32-t-y1)/20),
                              ((x1+l-16)/32,far,(32-t-y)/20),'#FFFFFF',
                              surface=batch.surface(patch),surfaceAxis='XZ'))
    def top(name,im,low,high):
        for l,t,r,b,patch in opaque_rects(im.crop((0,0,32,13))):
            result.append(box(name,((l-16)/32,(8-b)/22,low),((r-16)/32,(8-t)/22,high),
                              '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XY'))
    top('Countertop',base,.95,1)
    for l,r in [(5,9),(23,27)]:
        front('Upright',base,l,13,r,32,-.218,.18)
    for y in (13,21):
        front('Shelf lip',base,9,y,23,y+1,-.218,.18)
        front('Recess',base,9,y+1,23,y+8,.153,.18)
    front('Toe rail',base,9,29,23,32,-.218,.18)
    if state!='mug-rack':
        cups=art.frame(src,state)
        top('Counter mugs',cups,1,1.16)
        for y in (16,24):
            front('Cup rear row',cups,9,y,23,y+5,-.178,.012)
    return result


def main():
    batch=StagedBatch('ship_mug_rack','BushMugRack','CMU3DShipMugArt')
    art=Sources()
    src='CMU14/Structures/Furniture/mug_rack.rsi'
    states={state:dict(delays=[1],frames=[dict(parts=parts(batch,art,src,state))])
            for state in ('mug-rack','mugs-3','mugs-2','mugs-1')}
    batch.credit(src,art.metadata[src])
    batch.write([dict(type='cmu3DModel',id='CMU3DShipMugRack',label='Bush mess mug rack',status='draft',
        sourcePrototypes=['CMUMugRack'],referencePrototype='CMUMugRack',referenceRsi=src,referenceState='mugs-1',
        sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
        parts=states['mugs-1']['frames'][0]['parts'],spriteStates=states,
        description='Stock rack and mug fill states. Inferred 1 tile countertop with two recessed shelves and .16 high top cups. The counter is a single saved entity.')])

if __name__=='__main__':
    main()
