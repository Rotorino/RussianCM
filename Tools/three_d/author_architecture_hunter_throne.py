"""Build the two pinned sections of the Hunter throne at their shared saved pivot."""
from PIL import Image

from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


RSI = 'CMU14/Yautja/Structures/32x32_hunter_props.rsi'
BASE = 'CMUHunterShipPlacedCMChairNonFoldBoneThroneSouthOffset16x8'
CROWN = 'CMUHunterShipPlacedCMChairNonFoldBoneThroneTopSouthOffset16x40'
# The two adjacent hunter_tile_2 overlays have the same finished deck elevation.
DECK = .048


def main():
    batch = SurfaceBatch('hunter_throne', 'HunterThrone', 'CMU3DHunterThroneSkin')
    art = Sources()
    rows = []
    for owner, state, offset, upper in [(BASE,'bone_throne','0.5,0.25',False),
                                         (CROWN,'bone_throne_top','0.5,1.25',True)]:
        frame = art.frame(RSI,state)
        if upper:
            regions = [('spined crest',(0,0,32,32),.06,.18)]
        else:
            regions = [('back',(0,0,32,7),.06,.18),
                       ('left arm',(0,7,12,25),-.22,.18),
                       ('carved spine',(12,7,21,17),.06,.18),
                       ('seat',(12,17,21,25),-.22,.18),
                       ('right arm',(21,7,32,25),-.22,.18),
                       ('plinth',(0,25,32,32),-.20,.17)]
        parts = []
        projected = Image.new('RGBA',frame.size)
        for label, (x,y,r,b), front, rear in regions:
            for l,t,right,bottom,crop in opaque_rects(frame.crop((x,y,r,b))):
                projected.paste(crop,(x+l,y+t))
                top = 64 if upper else 32
                parts.append(box(label, ((x+l-16)/32,front,DECK+(top-y-bottom)/32),
                                 ((x+right-16)/32,rear,DECK+(top-y-t)/32),'#FFFFFF',
                                 surface=batch.surface(crop),surfaceAxis='XZ'))
        assert projected.tobytes()==frame.tobytes()
        rows.append(dict(type='cmu3DModel', id='CMU3DHunterThrone'+('Crown' if upper else 'Seat'),
                         label='Hunter bone throne '+('crown' if upper else 'seat'), status='draft',
                         sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=RSI,
                         referenceState=state, referenceDirection=0, sourceDirections=1,
                         sourcePinnedFacing=True, sourceSpriteOffset=offset, groundOffset='0.5,0.25',
                         parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                         description='Two stock profiles share a pivot. The crown rises one tile above the base. Arm, seat, plinth and spine depths are inferred.'))
    batch.credit(RSI,art.metadata[RSI])
    batch.write(rows)


if __name__=='__main__':
    main()
