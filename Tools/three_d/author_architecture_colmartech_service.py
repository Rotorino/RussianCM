"""Display cabinets with the medical and requisitions cycles and the corporate wardrobe."""
from copy import deepcopy
import json

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_colmartech_clothing import CabinetArt,RSI
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from author_ship_hulls import box

FAMILIES={
    'attachments':('Attachments',['base','off','vend','deny']),
    'marine_medical':('Medical',['normal','off','eject','deny']),
    'corp_wardrobe':('Wardrobe',['base']),
    'requisitions_wall/ammo':('CargoAmmo',['base','off','vend']),
    'requisitions_wall/attachments':('CargoAttachments',['base','off','vend','deny']),
    'requisitions_wall/guns':('CargoGuns',['base','off','vend']),
}
FITTED={'Medical':('CMMedilinkSupplyPort',.17),'Wardrobe':('RMCCarpetBeige1',.014)}
PREFIX='CMU3DShipColMarTech'


def profile(family):
    y,x=np.indices((32,32))
    if family=='Medical':
        return [('Marquee',y<8,-.34,.34),('Grille',y<12,-.295,.34),
                ('Frame',(x<=5)|(x>=25)|(y==18)|(y==19)|(y==27),-.35,.34),
                ('Selectors',y<=17,-.32,.34),('Plinth',y>=28,-.315,.34),
                ('Handle',x>=22,-.335,.34),('Hatch',y>=20,-.24,.34)]
    if family=='Wardrobe':
        return [('Cornice',y<=6,-.36,.34),('Stiles',(x<3)|(x>=29),-.35,.34),
                ('Foot',y>=29,-.34,.34),('Hanger rail',y==13,-.315,.34),
                ('Folded apparel',y<=12,-.242,.34),('Coats',y<26,-.22,.34),
                ('Toe space',y>=26,-.136,.34)]
    if family=='Attachments':
        return [('Upper casing',y<10,-.34,.34),('Stiles',(x<5)|(x>27),-.36,.34),
                ('Display rails',(y==10)|(y==24)|(y==26)|(y>=30),-.335,.34),
                ('Return',y>=27,-.12,.34),('Selectors',x>=24,-.32,.34),
                ('Display stock',(y>=13)&(y<=22),-.22,.34)]
    return [('Overhead housing',y<9,-.33,.34),('Inset fascia',y<13,-.26,.34),
            ('Left controls',x<7,-.342,.34),('Side rails',(x==7)|(x==31),-.35,.34),
            ('Foot',y>=28,-.34,.34),('Upper shelf',(y==18)|(y==19),-.32,.34),
            ('Upper well',y<18,-.212,.34),('Delivery well',y>=20,-.183,.34)]


def main():
    rows=json.loads((GENERATED/'architecture-colmartech-inventory.json').read_bytes())['placements']
    art=Sources()
    pool=CabinetArt('colmartech_service','ArchitectureColMarTechService','CMU3DServiceCabinetArt')
    models=[]
    for key,(family,cycles) in FAMILIES.items():
        rsi=RSI.replace('clothing.rsi',key+'.rsi')
        refs=sorted({r['prototype'] for r in rows if r['sprite']==rsi})
        assert refs
        casing=art.frame(rsi,'off') if 'off' in cycles else None
        states={}
        for state in cycles:
            art.frame(rsi,state)
            meta=next(s for s in art.metadata[rsi]['states'] if s['name']==state)
            delays=meta.get('delays',[[1]])[0]
            frames=[]
            for i in range(len(delays)):
                image=art.frame(rsi,state,0,i)
                if casing is not None:
                    image=Image.alpha_composite(casing,image)
                parts=assembly(pool,image,family,state,0,profiles=profile(family),pixels_per_tile=19)
                frames.append(dict(parts=[box(p['label'],p['min'],p['max'],p['color'],
                    **{k:p[k] for k in ('surface','surfaceAxis') if k in p}) for p in parts]))
            states[state]=dict(delays=delays,frames=frames)
        model=dict(type='cmu3DModel',id=PREFIX+family,label='ColMarTech '+family+' cabinet',
                   status='draft',referencePrototype=refs[0],sourcePrototypes=refs,referenceRsi=rsi,
                   referenceState=cycles[0],sourceDirections=1,sourceSpriteOffset='0,0',
                   useEntityRotation=True,sourceSpriteRotates=True,parts=states[cycles[0]]['frames'][0]['parts'],
                   spriteStates=states,description='Depth, side finishes and recesses are inferred. Visible panels follow the stock layers and frame delays at 19 vertical pixels per tile.')
        models.append(model)
        if family in FITTED:
            host,height=FITTED[family]
            fitted=deepcopy(model)
            fitted.update(id=PREFIX+family+'RaisedDeck',sourcePrototypes=[])
            fitted['description']+=f' The base sits on {host} at {height} tiles.'
            for pose in fitted['spriteStates'].values():
                for frame in pose['frames']:
                    for p in frame['parts']:
                        for field in ('min','max'):
                            a,b,z=p[field].split(',')
                            if family=='Wardrobe':
                                a=f'{float(a)*.96:.6f}'
                            p[field]=f'{a},{b}, {float(z)+height:.6f}'
            if family=='Wardrobe':
                fitted['description']+=' The .96 width clears the Hybrisa wall trim above the carpet.'
            models.append(fitted)
            if family=='Medical':
                inset=deepcopy(fitted)
                inset['id']=PREFIX+family+'Inset'
                inset['description']+=' The off-center bay leaves .35 tiles to the left and .25 to the rear. Inferred rear feet reach the clear deck behind the socket.'
                for pose in inset['spriteStates'].values():
                    for frame in pose['frames']:
                        for p in frame['parts']:
                            for field in ('min','max'):
                                a,b,z=map(float,p[field].split(','))
                                p[field]=f'{a*.92:.6f}, {min(b,.245):.6f}, {z:.6f}'
                        for x in (-.265,.265):
                            frame['parts'].append(box('rear bearing',(x-.04,.11,0),(x+.04,.23,.17),'#34373B'))
                models.append(inset)
        pool.credit(rsi,art.metadata[rsi])
    pool.write(models)


if __name__=='__main__':
    main()
