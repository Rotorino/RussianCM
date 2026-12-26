"""Build the mapped handled mugs and two-level shot glass from their source layers."""
import argparse
import math

import build_models as bm
import solution_glass_states as sg
from author_loose_headgear import part
from author_redux_coverage import Sources
from author_solution_glasses import palette
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_drinking_vessels.yml'
STEMS = {'DrinkMug':'mug', 'DrinkMugBlack':'mug_black', 'DrinkMugBlue':'mug_blue',
         'DrinkMugDog':'mug_dog', 'DrinkMugHeart':'mug_heart', 'DrinkMugMetal':'mug_metal',
         'DrinkMugRed':'mug_red', 'DrinkShotGlass':'shotglass'}


def layer(pool, source, uid, role, state):
    image = source.frame(sg.DRINKS+STEMS[uid]+'.rsi',state)
    if uid == 'DrinkShotGlass':
        return glass_layer(pool, image, uid, role, state)
    rect = image.getbbox()
    l,t,r,b = rect
    cx = -1/32
    radius = 3.15/32
    depth = -radius-{'Base':.010,'Fill':.013,'Overlay':.016}[role]
    ink = pool.crop(uid+state.replace('-',''),image,rect)
    parts = [part(role+' source finish',((l+r-32)/64,depth,(42-t-b)/64),
                  ((r-l)/64,.0008,(b-t)/64),'#FFFFFF',surface=ink,surfaceAxis='XZ')]
    if role == 'Fill':
        top = (21-t)/32
        liquid_radius = (r-l)/64-.004
        parts.append(part('Liquid inside vessel',(cx,0,(.0625+top)/2),
                          (liquid_radius,liquid_radius,(top-.0625)/2),palette(image),'CylinderZ'))
        return parts
    wall = palette(image)
    # The upper ellipse records both near and far lips. Keep the mouth open
    # in depth; the source artwork occupies its original projected position.
    for side in range(12):
        angle = math.tau*side/12
        top = (9 + 1.4*math.sin(angle))/32
        x,y = cx+radius*math.cos(angle),radius*math.sin(angle)
        length = radius*math.tan(math.pi/12)
        parts.append(part('Vessel wall',(x,y,(top+.0625)/2),(.006,length+.001,(top-.0625)/2),
                          wall,yaw=side*30))
    for label,rad,lo,hi in [('Foot',2/32,0,1/32),('Bowl bottom',2.9/32,1/32,2/32)]:
        parts.append(part(label,(cx,0,(lo+hi)/2),(rad,rad,(hi-lo)/2),wall,'CylinderZ'))
    # Pixels x19..20 at rows 14..15 are visibly open between the lugs.
    for label,box in [('Upper lug',(18,13,21,14)),('Outer handle',(21,14,22,16)),
                      ('Lower lug',(18,16,21,17))]:
        l,t,r,b=box
        parts.append(part(label,((l+r-32)/64,0,(42-t-b)/64),((r-l)/64,.02,(b-t)/64),wall))
    return parts


def glass_layer(pool, image, uid, role, state):
    # The translucent drawing contains the transmission through both walls.
    # Distribute it over the visible glass rather than drawing that transmission
    # repeatedly through a front decal, a solid body and a rear wall.
    parts = []
    left,top,right,bottom = image.getbbox()
    for x in range(left,right):
        radial = math.sqrt(max(0,1-((x+.5-15.5)/4.5)**2))*.115
        sections = ([(top,12,'Rear lip',radial-.005,radial),
                     (max(top,12),bottom,'Glass wall',-radial,-radial+.005)] if role=='Base' else
                    [(top,bottom,'Liquid inside vessel',-radial-.002,radial)] if role=='Fill' else
                    [(top,bottom,'Front glass',-radial-.006,-radial-.004)])
        for start,end,label,near,far in sections:
            if end<=start:
                continue
            rect = (x,start,x+1,end)
            if not image.crop(rect).getbbox():
                continue
            name = uid+state.replace('-','')
            if parts:
                name += str(x)+label.replace(' ','')
            ink = pool.crop(name,image,rect)
            parts.append(part(role+' source finish',((x-15.5)/32,(near+far)/2,(42-start-end)/64),
                              (1/64,(far-near)/2,(end-start)/64),'#FFFFFF',surface=ink,surfaceAxis='XZ'))
    return parts


def models(pool):
    source = Sources()
    for uid,stem in STEMS.items():
        rsi = sg.DRINKS+stem+'.rsi'
        poses = [sg.pose('Base',rsi,'icon'),sg.pose('Fill',rsi,'fill-1',False)]
        states = [('Base','icon')]+[('Fill',f'fill-{n}') for n in range(1,sg.FILL_LEVELS[rsi]+1)]
        if rsi in sg.OVERLAID:
            poses.append(sg.pose('Overlay',rsi,'icon-front'))
            states.append(('Overlay','icon-front'))
        layers = [dict(role=role,rsi=rsi,state=state,parts=layer(pool,source,uid,role,state))
                  for role,state in states]
        model = dict(type='cmu3DModel',id='CMU3DMap'+uid,label=stem.replace('_',' '),status='draft',
                     sourcePrototypes=[uid],referencePrototype=uid,referenceRsi=rsi,referenceState='icon',
                     sourceDirections=1,useEntityRotation=True,placement='surface',
                     solutionAppearance=dict(layers=layers,defaultLayers=poses),
                     description='Open drinking vessel with source liquid layers. See SOURCES_MAP_DRINKING_VESSELS.md.')
        model['parts'] = sg.compose_parts(model)
        yield model


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('DrinkingVessels',46450,46549,check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_drinking_vessels.py',entries,check)
