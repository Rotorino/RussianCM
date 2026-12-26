"""Station meals, bowls, condiments and counted egg cartons."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_stationfood.yml'
PREFIX = 'CMU3DMapStationFood'
OWNERS = {
    'EggBoxBroken': ('Objects/Consumable/Food/egg.rsi', ('box-closed', 'box-open', 'box1', 'box2', 'box3', 'box4', 'box5', 'box6', 'box7', 'box8', 'box9', 'box10', 'box11', 'box12')),
    'FoodBowlBigTrash': ('Objects/Consumable/Food/bowl.rsi', ('bowl-trash',)),
    'FoodBreadBun': ('Objects/Consumable/Food/burger.rsi', ('bun',)),
    'FoodBurgerBacon': ('Objects/Consumable/Food/burger.rsi', ('bacon',)),
    'FoodBurgerCarp': ('Objects/Consumable/Food/burger.rsi', ('fish',)),
    'FoodBurgerFive': ('Objects/Consumable/Food/burger.rsi', ('fivealarm',)),
    'FoodBurgerMcguffin': ('Objects/Consumable/Food/burger.rsi', ('mcguffin',)),
    'FoodBurgerMcrib': ('Objects/Consumable/Food/burger.rsi', ('mcrib',)),
    'FoodBurgerSuper': ('Objects/Consumable/Food/burger.rsi', ('superbite',)),
    'FoodEgg': ('Objects/Consumable/Food/egg.rsi', ('icon',)),
    'FoodKebabSkewer': ('Objects/Consumable/Food/skewer.rsi', ('skewer',)),
    'FoodMealCornInButter': ('Objects/Consumable/Food/meals.rsi', ('corn-in-butter',)),
    'FoodMealCubancarp': ('Objects/Consumable/Food/meals.rsi', ('cubancarp',)),
    'FoodMealEnchiladas': ('Objects/Consumable/Food/meals.rsi', ('enchiladas',)),
    'FoodMealFriesCarrot': ('Objects/Consumable/Food/meals.rsi', ('fries-carrot',)),
    'FoodMealFriesCheesy': ('Objects/Consumable/Food/meals.rsi', ('fries-cheesy',)),
    'FoodMeatBaconCooked': ('Objects/Consumable/Food/meat.rsi', ('bacon-cooked',)),
    'FoodMeatBearCutletCooked': ('Objects/Consumable/Food/meat.rsi', ('cutlet-cooked', 'cutlet-alpha')),
    'FoodNoodlesBoiled': ('Objects/Consumable/Food/noodles.rsi', ('boiled',)),
    'FoodNoodlesMeatball': ('Objects/Consumable/Food/noodles.rsi', ('meatball',)),
    'FoodSaladCaesar': ('Objects/Consumable/Food/bowl.rsi', ('bowl', 'caesar')),
    'FoodShakerPepper': ('Objects/Consumable/Food/condiments.rsi', ('shaker-pepper',)),
    'FoodShakerSalt': ('Objects/Consumable/Food/condiments.rsi', ('shaker-salt',)),
    'FoodSoupMiso': ('Objects/Consumable/Food/bowl.rsi', ('bowl2', 'miso')),
    'FoodSoupStew': ('Objects/Consumable/Food/bowl.rsi', ('bowl', 'stew')),
    'FoodSoupTomato': ('Objects/Consumable/Food/bowl.rsi', ('bowl', 'tomato')),
}
BOX = 'EggBoxBroken'


def printed_layers(owner, state):
    states = OWNERS[owner][1]
    if owner!=BOX:
        return states
    if state in ('box-closed','box-open'):
        return (state,)
    return states[1:states.index(state)+1]


def composite(owner, state, read):
    layers = printed_layers(owner,state)
    image = read(layers[0]).copy()
    for layer in layers[1:]:
        overlay = read(layer)
        if layer=='cutlet-alpha':
            # Robust Color.Brown modulates the grayscale meat in linear RGB.
            from PIL import Image
            rgba = np.array(overlay)
            def linear(c):
                return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
            value = linear(rgba[:,:,:3]/255)*linear(np.array([165,42,42])/255)
            rgba[:,:,:3] = np.rint(255*np.where(value<=.0031308,12.92*value,1.055*value**(1/2.4)-.055))
            overlay = Image.fromarray(rgba)
        image.alpha_composite(overlay)
    return image


def sections(owner,state,image):
    y,x = np.indices((32,32))
    left,top,right,bottom = image.getbbox()
    u = (x+.5-(left+right)/2)/((right-left)/2)
    v = (y+.5-(top+bottom)/2)/((bottom-top)/2)
    r = u*u+v*v
    if owner==BOX:
        if state=='box-closed':
            return np.select([y<20,y>=26,(x<5)|(x>=26)],[1,2,3],4), [
                ('Hinge',0,.112),('Lock tabs',0,.132),('End fold',0,.141),('Lid',0,.164)]
        filled = int(state[3:]) if state.startswith('box') and state[3:].isdigit() else 0
        egg = np.zeros_like(x,dtype=bool)
        for i in range(1,filled+1):
            egg |= np.asarray(image.info['eggMasks'][i-1])
        return np.select([egg,y<18,y<20,y>=26],[1,2,3,4],5), [
            ('Shell',0,.166),('Raised lid',0,.208),('Hinge',0,.107),('Fold',0,.096),('Carton',0,.073)]
    if owner=='FoodKebabSkewer':
        return np.where(x<6,1,2), [('Grip',0,.052),('Skewer',0,.028)]
    if owner=='FoodEgg':
        return np.select([r<.24,r<.58,r<.86],[1,2,3],4), [
            ('Crown',0,.206),('Shell',0,.18),('Shoulder',0,.135),('Edge',0,.087)]
    if owner.startswith(('FoodSoup','FoodSalad','FoodBowl')):
        fill = .094 if owner=='FoodBowlBigTrash' else .224 if owner=='FoodSaladCaesar' else .16
        return np.select([r>.94,r>.64,(owner=='FoodSoupMiso')&(x<5)],[1,2,3],4), [
            ('Bowl wall',0,.164),('Lip',0,.193),('Handle',0,.128),('Interior',0,fill)]
    if owner.startswith('FoodMeat'):
        return np.select([r>.78,r>.42],[1,2],3), [
            ('Crisped edge',0,.031),('Cut edge',0,.053),('Center',0,.072)]
    if owner.startswith('FoodMealFries'):
        return np.select([v>.36,(x+2*y)%7<3,r>.65],[1,2,3],4), [
            ('Tray',0,.071),('Fries',0,.147),('Outer fries',0,.086),('Topping',0,.119)]
    if owner.startswith('FoodNoodles'):
        return np.select([r>.82,r>.43],[1,2],3), [
            ('Dish edge',0,.092),('Pasta',0,.126),('Topping',0,.16)]
    return np.select([r>.8,r>.48,r>.2],[1,2,3],4), [
        ('Plate edge',0,.039),('Garnish',0,.066),('Serving',0,.109),('Center',0,.142)]


def upright(owner):
    return owner.startswith(('FoodShaker','FoodBurger','FoodBread'))


def geometry(pool,owner,state,frame,image):
    if owner.startswith(('FoodBurger','FoodBread')):
        left,top,right,bottom = image.getbbox()
        y,x = np.indices((32,32))
        # Group adjacent slices at equal radii. The top crust narrows
        # towards the crown and the filling sits proud of both bun halves.
        half = (right-left)/2
        dx = (x+.5-left-half)/half
        v = (y+.5-top)/(bottom-top)
        radius = np.select([v<.16,v<.39,v>.80],[.74,.89,.84],1.)
        thickness = np.sqrt(np.maximum(.025,radius**2-dx**2))
        section = np.where(np.asarray(image)[:,:,3],np.ceil(5*thickness).astype(int),0)
        result = []
        for i,(rect,level) in enumerate(rectangles(section)):
            l,t,r,b = rect
            depth = level*half/160
            face = pool.crop(owner+'P'+str(i),image,rect)
            result.append(part('Bun' if t<top+.39*(bottom-top) or b>=bottom else 'Filling',
                               [(l-16)/32,-depth,(bottom-b)/32],[(r-16)/32,depth,(bottom-t)/32],
                               '#FFFFFF',surface=face,surfaceAxis='XZ'))
        return result
    if upright(owner):
        from author_map_drinkstock import vessel
        return vessel(pool,image,owner,0)
    field,levels = sections(owner,state,image)

    alpha = np.asarray(image)[:,:,3].astype(int)
    image.putalpha(255)
    parts = []
    for i,(rect,code) in enumerate(rectangles(np.where(alpha,field*256+alpha,0))):
        index,opacity = divmod(code,256)
        label,low,high = levels[index-1]
        l,t,r,b = rect
        surface = pool.crop(owner+state.replace('-','').replace('_','')+'F'+str(frame)+'P'+str(i),image,rect)
        parts.append(part(label,[(l-16)/32,(16-b)/32,low],[(r-16)/32,(16-t)/32,high],
                          '#FFFFFF' if opacity==255 else f'#FFFFFF{opacity:02X}',
                          surface=surface,surfaceAxis='XY',**({'singleSided':True} if opacity<255 else {})))
    return parts


def author(check):
    pool = FixtureSurfaces('StationFood',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for owner,(rsi,states) in OWNERS.items():
        poses = {}
        for state in (states if owner==BOX else states[:1]):
            image = composite(owner,state,lambda name:src.frame(rsi,name))
            if owner==BOX:
                image.info['eggMasks'] = [np.asarray(src.frame(rsi,n))[:,:,3]>0 for n in states[2:]]
            parts = geometry(pool,owner,state,0,image)
            poses[state] = dict(frames=[dict(parts=parts)],delays=[1])
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner,label=owner,status='draft',sourcePrototypes=[owner],
            referencePrototype=owner,referenceRsi=rsi,referenceState=states[0],sourceDirections=1,
            sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
            parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
            description='See SOURCES_MAP_STATIONFOOD.md.'))
    pool.finish()
    export_batch(MODEL,'author_map_stationfood.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
