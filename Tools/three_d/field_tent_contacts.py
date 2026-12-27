"""Fit the stock edge of a deployed tent to the adjacent placed furnishings."""
import math

from field_tents import ROOT
from layout import vector

FURNISHINGS = {
    'CMU3DSteelTable','CMU3DMapCMTableWooden','CMU3DFancyWoodTable','CMU3DPoorWoodTable',
    'CMU3DPrisonTable','CMU3DBlackDesk','CMU3DMapStationBed','CMU3DShopCabinetAU14ShopkeeperVendor',
    'CMU3DStrataHandrail','CMU3DDirectionalReinforcedWindow','CMU3DLightVines','CMU3DHeavyVines',
    'CMU3DMapHandwearCMHandsLatex',
}


def fit_parts(item,library,variants,limits):
    # Compress only the border strip of a unit cell. This leaves all central
    # supports and shared edges between multiple adjacent tables untouched.
    yaw=item.get('renderYaw',item['yaw'])
    quarter=round(yaw*2/math.pi)
    if abs(yaw-quarter*math.pi/2)>.0001:
        return
    old=item.get('geometryKey',item['modelId'])
    key=old+':tent:'+str(quarter%4)+':'+','.join(map(str,limits))
    if key not in variants:
        fitted=[]
        for part in variants.get(old,library[item['modelId']]['parts']):
            low,high=list(vector(part['min'])),list(vector(part['max']))
            for axis in (0,1):
                turn=(quarter+axis)%4
                positive=limits[turn]
                negative=limits[(turn+2)%4]
                for point in (low,high):
                    v=point[axis]
                    if v>.40 and positive:
                        point[axis]=.40+(v-.40)*(1-positive*10)
                    elif v<-.40 and negative:
                        point[axis]=-.40+(v+.40)*(1-negative*10)
            fitted.append({**part,'min':low,'max':high})
        variants[key]=fitted
    item['geometryKey']=key


def shower_parts(item,library,variants):
    # Preserve the wall contact. The vertical pipe sits behind the rail,
    # whose inner edge is .090 tile out from the side of the tent.
    old=item.get('geometryKey',item['modelId'])
    key=old+':tentMount'
    if key not in variants:
        fitted=[]
        for part in variants.get(old,library[item['modelId']]['parts']):
            low,high=list(vector(part['min'])),list(vector(part['max']))
            for point in (low,high):
                point[1]+=min(.016,max(0,-point[1]-.501)*.16)
            fitted.append({**part,'min':low,'max':high})
        variants[key]=fitted
    item['geometryKey']=key


def fit_tent_sites(instances,records,library,variants):
    tents=[i for i in instances if (i.get('modelId') or '').startswith(ROOT) and i.get('geometryKey')]
    if not tents:
        return
    # CMU14 - grid decals and generated children have no saved transform.
    def parent(item):
        return records.get(item['id'], {}).get('components', {}).get('Transform', {}).get('parent')
    def offset(item,dx=0,dy=0,dz=0):
        item['renderOffset']=[a+b for a,b in zip(item.get('renderOffset',(0,0,0)),(dx,dy,dz))]
    for tent in tents:
        grid = parent(tent)
        if grid is None:
            continue
        style=tent['modelId'][len(ROOT):]
        right=1.5 if style=='Big' else 2.5 if style.startswith('Extended') else .5
        deck=set()
        glasses=set()
        desk=False
        for item in instances:
            model=item.get('modelId') or ''
            if item.get('matchKind')!='exact' or parent(item)!=grid:
                continue
            x,y,z=(a-b for a,b in zip(item['position'],tent['position']))
            if abs(x)>3 or abs(y)>3 or z:
                continue
            if model=='CMU3DWallShower' and right==.5 and abs(x-1)<.001 and -1.001<y<.001 and abs(item['yaw']-math.pi/2)<.001:
                # The east RSI occupies the west half of the shower's tile.
                item['renderYaw']=math.pi/2
                offset(item,dx=-1)
                shower_parts(item,library,variants)
            elif model=='CMU3DPrisonCatwalk' and style=='Big' and -1<=x<=1 and -2<=y<=0:
                deck.add((x,y))
            elif model=='CMU3DMapEngineeringStockCMUInflatableWallFolded1' and style=='Big' and abs(x)<1.18 and .28<y<.32:
                offset(item,dy=-.008)
            elif model=='CMU3DCMBeakerLargeMedicalSmallCloud' and style=='Extended' and abs(y-.5)<.001 and abs(x-1)<.2:
                glasses.add(round(x,3))
            elif model in FURNISHINGS:
                if model in ('CMU3DLightVines','CMU3DHeavyVines'):
                    if -2.001<y<.001 and abs(x+2)<.001:
                        fit_parts(item,library,variants,(.010 if model.endswith('LightVines') else .034,0,0,0))
                    continue
                if not (-1.001<x<right and -2.001<y<.001):
                    continue
                desk|=model=='CMU3DBlackDesk' and abs(x-1)+abs(y)<.001
                east=.004 if abs(x-right+.5)<.001 else 0
                west=.004 if abs(x+1)<.001 else 0
                north=.011 if abs(y)<.001 else 0
                south=.015 if abs(y+2)<.001 and model=='CMU3DDirectionalReinforcedWindow' else 0
                if east or west or north or south:
                    fit_parts(item,library,variants,(east,north,west,south))
        # The catwalk grid has open cells. Require support under both
        # rear corners, alongside the west rail and at the entrance.
        if {(-1,0),(1,0),(-1,-1),(-1,-2),(0,-2)}<=deck:
            offset(tent,dz=.0355)
        if desk and glasses=={.875,1.125}:
            # Two glasses straddle the rear curtain above the work surface.
            # Gather the cloth above them, keeping both vessels and desk fixed.
            old=tent['geometryKey']
            key=old+':gathered'
            fitted=[]
            for part in variants[old]:
                low,high=list(vector(part['min'])),list(vector(part['max']))
                if low[1]>=.489 and low[0]<1.4 and high[0]>.6 and high[2]<=2:
                    for point in (low,high):
                        point[2]=1.30+.35*point[2]
                    part={**part,'min':low,'max':high}
                fitted.append(part)
            variants[key]=fitted
            tent['geometryKey']=key
