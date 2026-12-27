"""Build the open and closed crate shell, recessed well, lid and clasps from their RSIs."""
import argparse

import build_models as bm
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_storage_crates.yml'
REFS = {
    'Construction': ['RMCCrateConstruction', 'RMCCrateEmptySandbags', 'RMCCrateFlashlights',
                     'RMCCrateFoldingBarricades', 'RMCCrateGlassSheets', 'RMCCrateInflatableBarriers',
                     'RMCCratePacmanParts', 'RMCCrateSandbagsConstructionKit', 'RMCCrateWoodenPlanks'],
    'Science': ['RMCCrateScience', 'CMUCrateBiosuitMedical'],
    'Hydro': ['RMCCrateHydro', 'AU14CrateHydroSeeds', 'AU14CrateHydroponics', 'AU14CrateHydroponicsEquipment'],
    'Plastic': ['RMCCratePlastic', 'AU14CrateBoxMeat', 'AU14CrateBoxPizza', 'AU14Cratealcoholicdrinks',
                'RMCCrateFoodDonuts', 'RMCCrateFoodMRE', 'RMCCrateFoodPizza'],
}
# The shell extends just past the collision box, as it does at both sides.
NEAR, FAR = -.4375, .3275
DEPTH = (FAR - NEAR) / 7


def crate(pool, family, refs, *, end_tabs=False, source_name=None):
    source = Sources()
    rsi = f'_RMC14/Structures/Storage/Crates/{source_name or family.lower()}.rsi'
    base = source.frame(rsi, 'base')
    left, back_row, right, floor = base.getbbox()
    if end_tabs:
        # Retain the standard crate projection origin. The final row is
        # two shoes protruding toward the viewer from the foot of the wall.
        floor -= 1
    front_row = back_row + 7
    rim = (floor - front_row) / 16
    wall_color = '#%02X%02X%02X' % base.getpixel((left+2, front_row+1))[:3]
    chassis = []

    def face(target, label, art, rect, depth, thickness):
        # Project a vertical face at fixed depth into its original art rows.
        x0,t,x1,b = rect
        shift = (depth - NEAR) / DEPTH
        low, high = (floor-b-shift)/16, (floor-t-shift)/16
        surface = pool.crop(family + label.replace(' ',''), art, rect)
        target.append(part(label, [(x0-16)/32,depth,low], [(x1-16)/32,depth+thickness,high],
                           '#FFFFFF', surface=surface, surfaceAxis='XZ'))

    def deck(target, label, art, rect, z, bottom):
        x0,t,x1,b = rect
        south = NEAR+(floor-b-16*z)*DEPTH
        north = NEAR+(floor-t-16*z)*DEPTH
        surface = pool.crop(family + label.replace(' ',''), art, rect)
        target.append(part(label, [(x0-16)/32,south,bottom], [(x1-16)/32,north,z],
                           '#FFFFFF', surface=surface, surfaceAxis='XY'))

    pan = part('Floor pan', [(left+1-16)/32,NEAR+.012,0],[(right-1-16)/32,FAR-.01,.035],wall_color)
    # Paint the front separately so the texture on the horizontal lip does
    # not stretch down the outside wall.
    deck(chassis,'Front lip',base,(left,front_row-1,right,front_row),rim,rim-.002)
    face(chassis,'Front wall',base,(left,front_row,right,floor),NEAR,.012)
    if end_tabs:
        for i,(a,_,b,_) in enumerate(alpha_rectangles(base.crop((0,floor,base.width,floor+1)))):
            surface = pool.crop(family+'Foot'+str(i),base,(a,floor,b,floor+1))
            chassis.append(part('Foot '+str(i),[(a-16)/32,-.499,0],[(b-16)/32,NEAR,.003],
                                '#FFFFFF',surface=surface,surfaceAxis='XY'))
    deck(chassis,'Back lip',base,(left,back_row,right,back_row+1),rim,rim-.002)
    face(chassis,'Interior back',base,(left+1,back_row+1,right-1,front_row-1),FAR-.01,.01)
    chassis.append(part('Rear panel',[(left-16)/32,FAR-.008,.025],[(right-16)/32,FAR,rim-.002],wall_color))
    for label,x in (('Left side',left),('Right side',right-1)):
        deck(chassis,label,base,(x,back_row+1,x+1,front_row-1),rim,0)

    states = {}
    for state in ('closed','open'):
        parts = [dict(pan, label='Exposed well floor' if state == 'open' else 'Floor pan'), *chassis]
        art = source.frame(rsi,state)
        l,t,r,b = art.getbbox()
        if state == 'closed':
            if end_tabs:
                for i,(a,_,end,_) in enumerate(alpha_rectangles(art.crop((0,t,art.width,t+1)))):
                    height = (floor-t-8)/16
                    deck(parts,'Rear tab '+str(i),art,(a,t,end,t+1),height,height-.025)
                t += 1
            z = (floor-t-7)/16
            deck(parts,'Lid top',art,(l,t,r,t+7),z,z-.025)
            # The latches are cut out of the apron silhouette in the last row.
            start = t+7
            depth = NEAR-.012
            for i,(a,c,d,e) in enumerate(alpha_rectangles(art.crop((l,start,r,b)))):
                face(parts,'Lid apron '+str(i),art,(l+a,start+c,l+d,start+e),depth,.012)
        else:
            for i,rect in enumerate(alpha_rectangles(art)):
                face(parts,'Raised lid '+str(i),art,rect,FAR,.023)
        states[state] = dict(frames=[dict(parts=parts)],delays=[1])
    return dict(type='cmu3DModel',id='CMU3DMapStorageCrate'+family,label=family+' crate',
                status='draft',sourcePrototypes=refs,referencePrototype=refs[0],referenceRsi=rsi,
                referenceState='closed',sourceDirections=1,sourceSpriteOffset='0,0',
                parts=states['closed']['frames'][0]['parts'],spriteStates=states,
                description='Separate crate well, lid and clasps. See SOURCES_MAP_STORAGE_CRATES.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('StorageCrates',44250,44399,check)
    entries = [crate(pool,family,refs) for family,refs in REFS.items()]
    pool.finish()
    export_batch(MODEL,'author_map_storage_crates.py',entries,check)
