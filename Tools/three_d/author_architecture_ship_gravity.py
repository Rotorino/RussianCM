"""The Bush generator, including the independently animated unshaded core."""
from architecture_staged_batch import StagedBatch
from author_redux_coverage import Sources
from author_ship_hulls import box
from author_colony_platforms import opaque_rects

CASE='Structures/Machines/gravity_generator.rsi'
CORE='Structures/Machines/gravity_generator_core.rsi'
REF='CMUShipGravityGenerator'
NAME='CMU3DBushGravityGenerator'
SILL=.035


def housing(batch,im):
    parts=[]
    for l,t,r,b,patch in opaque_rects(im):
        wing=r<=33 or l>=63
        if wing:
            label,near,far=('Side bearing',-.78,.67) if t>=70 else ('Column',-.48,.41) if t>=54 else ('Coil',-.62,.59)
        else:
            label,near,far=('Center foot',-.74,.74) if t>=74 else ('Field head',-.31,.32) if t<42 else ('Spindle',-.54,.55)
        # Recess the bottom housings above the crossing. Keep the printed
        # front and rear feet on opposite sides of the existing service run.
        if b>86:
            far=-.26 if wing else -.53
        parts.append(box(label,((l-48)/32,near,SILL+(96-b)/34),((r-48)/32,far,SILL+(96-t)/34),
                         '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XZ'))
        if b==96:
            top=SILL+(10 if wing else 16)/34
            parts.append(box('Rear foot',((l-48)/32,.26,SILL),((r-48)/32,.64,top),'#35363E'))
    assert len(parts)<=124
    return parts


def core(batch,im):
    pieces=[]
    for l,t,r,b in [(0,0,32,10),(0,10,10,22),(22,10,32,22),(0,22,32,32)]:
        patch=im.crop((l,t,r,b))
        if not patch.getbbox():
            continue
        pieces.append(box('Field glow',((l-16)/32,-.575,SILL+(64-b)/34),((r-16)/32,-.565,SILL+(64-t)/34),
                          '#FFFFFF',unshaded=True,surface=batch.surface(patch),surfaceAxis='XZ'))
    assert im.crop((10,10,22,22)).getbbox() is None
    return pieces


def main():
    batch=StagedBatch('ship_gravity','BushGravity','CMU3DBushGravityArt')
    art=Sources()
    on=housing(batch,art.frame(CASE,'on'))
    off=housing(batch,art.frame(CASE,'off'))
    frames=[dict(parts=on+core(batch,art.frame(CORE,'activated',0,i))) for i in range(4)]
    delays=next(s for s in art.metadata[CORE]['states'] if s['name']=='activated')['delays'][0]
    assert len(delays)==len(frames)
    for src in (CASE,CORE):
        batch.credit(src,art.metadata[src])
    batch.write([dict(type='cmu3DModel',id=NAME,label='Bush gravity generator',status='draft',
        sourcePrototypes=[REF],referencePrototype=REF,referenceRsi=CASE,referenceState='on',
        sourceDirections=1,sourceSpriteOffset='0,0',parts=frames[0]['parts'],
        spriteStates={'on':dict(delays=delays,frames=frames),'off':dict(delays=[1],frames=[dict(parts=off)])},
        description='Stock three-tile housing, bearings and luminous core on the .035 catwalk. Depth inferred from the three-tile footprint, .63 to 1.48 tiles by segment. The split front and rear feet straddle the cable and crossing sleeves. Vertical scale 34 pixels per tile under the ceiling.')])


if __name__=='__main__':
    main()
