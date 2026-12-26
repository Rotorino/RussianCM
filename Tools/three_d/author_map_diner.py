"""Pizza, snack packets and their discarded wrappers."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_diner.yml'
PREFIX = 'CMU3DMapDiner'
OWNERS = {
    'FoodPacketChocolateTrash': ('Objects/Consumable/Food/snacks.rsi', ('chocolatebar-trash',)),
    'FoodPacketEnergyTrash': ('Objects/Consumable/Food/snacks.rsi', ('energybar-trash',)),
    'FoodPacketMRETrash': ('Objects/Consumable/Food/snacks.rsi', ('mre-wrapper',)),
    'FoodPacketPopcornTrash': ('Objects/Consumable/Food/snacks.rsi', ('popcorn-trash',)),
    'FoodPacketRaisinsTrash': ('Objects/Consumable/Food/snacks.rsi', ('raisins-trash',)),
    'FoodPacketSemkiTrash': ('Objects/Consumable/Food/snacks.rsi', ('semki-trash',)),
    'FoodPacketSusTrash': ('Objects/Consumable/Food/snacks.rsi', ('susjerky-trash',)),
    'FoodPacketSyndiTrash': ('Objects/Consumable/Food/snacks.rsi', ('syndicakes-trash',)),
    'FoodPizzaMargherita': ('Objects/Consumable/Food/Baked/pizza.rsi', ('margherita',)),
    'FoodPizzaMargheritaSlice': ('Objects/Consumable/Food/Baked/pizza.rsi', ('margherita-slice',)),
    'FoodPizzaMeat': ('Objects/Consumable/Food/Baked/pizza.rsi', ('meat',)),
    'FoodPizzaMeatSlice': ('Objects/Consumable/Food/Baked/pizza.rsi', ('meat-slice',)),
    'FoodPizzaMoldySlice': ('Objects/Consumable/Food/Baked/pizza.rsi', ('moldy-slice',)),
    'FoodPizzaMushroom': ('Objects/Consumable/Food/Baked/pizza.rsi', ('mushroom',)),
    'FoodPizzaPineapple': ('Objects/Consumable/Food/Baked/pizza.rsi', ('pineapple',)),
    'FoodPizzaPineappleSlice': ('Objects/Consumable/Food/Baked/pizza.rsi', ('pineapple-slice',)),
    'FoodPizzaVegetableSlice': ('Objects/Consumable/Food/Baked/pizza.rsi', ('vegetable-slice',)),
    'FoodSnackChips': ('Objects/Consumable/Food/snacks.rsi', ('chips',)),
    'FoodSnackChocolateBar': ('Objects/Consumable/Food/snacks.rsi', ('chocolatebar-open',)),
    'FoodSnackRaisins': ('Objects/Consumable/Food/snacks.rsi', ('raisins',)),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    if owner.startswith('FoodPizza'):
        if owner.endswith('Slice'):
            # The wide end lies along the top row of the source wedge.
            return np.select([y<18, x+y<28, y>22], [1,2,3],4), [
                ('Crust',0,.093), ('Heel',0,.076), ('Tip',0,.043), ('Filling',0,.061)]
        radius = ((x-15.5)/13)**2+((y-21)/5.5)**2
        return np.select([radius>.8,radius>.55], [1,2],3), [
            ('Crust',0,.073), ('Raised rim',0,.092), ('Topping',0,.062)]
    if state=='chips':
        return np.select([(y<10)|(y>=22),(x<=10)|(x>=20),(x<=12)|(x>=18)], [1,2,3],4), [
            ('Crimped seam',0,.035), ('Fold',0,.065), ('Shoulder',0,.098), ('Pouch',0,.13)]
    if state=='raisins':
        return np.where(y<10,1,2), [('Folded top',0,.072), ('Carton',0,.085)]
    if state=='chocolatebar-open':
        return np.select([y-x<-3, y-x<3, y-x>16], [1,2,3],4), [
            ('Chocolate',0,.056), ('Unfolded foil',0,.073), ('End seam',0,.027), ('Sleeve',0,.062)]
    if state=='popcorn-trash':
        return np.select([x>22,y<14,x<10], [1,2,3],4), [
            ('Loose kernels',0,.025), ('Rim',0,.072), ('Fold',0,.054), ('Carton',0,.096)]
    if state in ('raisins-trash','semki-trash'):
        return np.select([y<11,y>21,x<13], [1,2,3],4), [
            ('Torn top',0,.027), ('Lower seam',0,.022), ('Side fold',0,.048), ('Flattened pack',0,.038)]
    # Diagonal creases on the torn foil and bar wrappers.
    return np.select([x+y<27,x+y>36,x-y>3,x-y<-4], [1,2,3,4],5), [
        ('Torn flap',0,.019), ('Trailing corner',0,.023), ('Foil edge',0,.029),
        ('Folded end',0,.031), ('Crease',0,.042)]


def geometry(pool, owner, state, frame, image):
    field, levels = sections(owner,state)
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
    pool = FixtureSurfaces('Diner',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for owner,(rsi,states) in OWNERS.items():
        poses = {}
        for state in states:
            src.frame(rsi,state)
            delays = next(s for s in src.metadata[rsi]['states'] if s['name']==state).get('delays',[[1]])[0]
            frames = [dict(parts=geometry(pool,owner,state,i,src.frame(rsi,state,frame=i))) for i in range(len(delays))]
            poses[state] = dict(frames=frames,delays=delays)
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner,label=owner,status='draft',sourcePrototypes=[owner],
            referencePrototype=owner,referenceRsi=rsi,referenceState=states[0],sourceDirections=1,
            sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
            parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
            description='See SOURCES_MAP_DINER.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_diner.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
