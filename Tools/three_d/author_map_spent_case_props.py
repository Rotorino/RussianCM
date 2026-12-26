"""Recover individual prop silhouettes from the scattered brass RSI states."""
import argparse
import math

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE/'cmu_map_spent_case_props.yml'
RSI = '_RMC14/Objects/Misc/spent_casing.rsi'


def shapes(pixels):
    """The first sheet separates all four painted footprints with transparent pixels."""
    points = set(map(tuple,np.argwhere(pixels[:,:,3]>0)))
    result = set()
    while points:
        component = {points.pop()}
        queue = list(component)
        while queue:
            y,x = queue.pop()
            for other in ((y+1,x),(y-1,x),(y,x+1),(y,x-1)):
                if other in points:
                    points.remove(other)
                    component.add(other)
                    queue.append(other)
        top,left = np.min(list(component),axis=0)
        result.add(frozenset((y-top,x-left) for y,x in component))
    return result


def unpack(pixels,templates,count):
    # Two sheets contain touching cases. Match whole painted motifs across those joins.
    points = set(map(tuple,np.argwhere(pixels[:,:,3]>0)))
    candidates = []
    for mask in templates:
        for y in range(32-max(y for y,x in mask)):
            for x in range(32-max(x for y,x in mask)):
                placed = frozenset((y+dy,x+dx) for dy,dx in mask)
                if placed <= points:
                    candidates.append(placed)
    owners = {p:[tile for tile in candidates if p in tile] for p in points}

    def cover(remaining,chosen):
        if not remaining:
            return chosen if len(chosen)==count else None
        if len(chosen)==count:
            return None
        point = min(remaining,key=lambda p:(len(owners[p]),p))
        for tile in owners[point]:
            if found := cover(remaining-tile,[*chosen,tile]):
                return found
        return None

    found = cover(points,[])
    assert found and set.union(*(set(tile) for tile in found)) == points
    return sorted(found,key=lambda tile:min(tile))


def tube(tile,pixels,index):
    # Prototype size is expressed only by the sprite. Infer the circular section from its width.
    coords = np.array(sorted(tile))
    xy = np.column_stack((coords[:,1]+.5-16,16-coords[:,0]-.5)) / 32
    center = xy.mean(axis=0)
    _,axes = np.linalg.eigh(np.cov(xy.T))
    axis = axes[:,-1]
    along = (xy-center)@axis
    # The score line one pixel in from the case head distinguishes it from the open end.
    brightness = pixels[coords[:,0],coords[:,1],:3].sum(axis=1)
    if np.mean(along[brightness==brightness.min()])>0:
        axis = -axis
    side = np.array([-axis[1],axis[0]])
    along,across = (xy-center)@axis,(xy-center)@side
    length = np.ptp(along)+1/32
    diameter = np.ptp(across)+(.7071 if abs(axis[0]*axis[1])>.25 else 1)/32
    radius = diameter/2
    angle = math.degrees(math.atan2(axis[1],axis[0]))
    palette = pixels[coords[:,0],coords[:,1],:3]
    palette = palette[np.argsort(brightness)]
    parts = []

    def cylinder(label,along_pos,side_pos,z,length,r,color):
        x,y = center+along_pos*axis+side_pos*side
        parts.append(dict(label=f'Case {index} {label}',shape='CylinderX',yaw=round(angle,6),
                          min=[x-length/2,y-r,z-r],max=[x+length/2,y+r,z+r],
                          color='#%02X%02X%02X'%tuple(color)))

    # Eight longitudinal members touch around the circumference and leave the mouth open.
    wall_radius = radius*.30
    ring = radius-wall_radius
    for i in range(8):
        a = i*math.pi/4
        z = ring*math.sin(a)
        color = palette[round((len(palette)-1)*(.5+.45*math.sin(a)))]
        cylinder('brass wall '+str(i+1),0,ring*math.cos(a),radius+z,length,wall_radius,color)
    cylinder('closed head',-length/2+.004,0,radius,.008,radius,palette[-1])
    return parts


def verify_silhouette(pixels,parts):
    # A horizontal cylinder projects to its full axial rectangle from overhead.
    y,x = np.indices((32,32))
    x,y = (x+.5-16)/32,(16-y-.5)/32
    actual = np.zeros((32,32),bool)
    for part in parts:
        low,high = np.array(part['min']),np.array(part['max'])
        cx,cy,_ = (high+low)/2
        length,width,_ = (high-low)/2
        angle = math.radians(part['yaw'])
        c,s = math.cos(angle),math.sin(angle)
        actual |= (abs((x-cx)*c+(y-cy)*s)<=length+1e-8) & (abs(-(x-cx)*s+(y-cy)*c)<=width+1e-8)
    assert np.array_equal(actual,pixels[:,:,3]>0)


def brass_finish(pool,number,pixels,bodies):
    # Follow the upper envelope of the hollow tubes, including overlaps. Five samples
    # per source pixel keep the center sample and clip the finish at the curved edges.
    scale = 5
    size = 32*scale
    y,x = np.indices((size,size))
    x,y = (x+.5)/size-.5,.5-(y+.5)/size
    height = np.full(x.shape,-np.inf)
    for part in bodies:
        low,high = np.array(part['min']),np.array(part['max'])
        cx,cy,cz = (low+high)/2
        length,radius,_ = (high-low)/2
        angle = math.radians(part['yaw'])
        c,s = math.cos(angle),math.sin(angle)
        along = (x-cx)*c+(y-cy)*s
        across = -(x-cx)*s+(y-cy)*c
        inside = (abs(along)<=length+1e-8) & (abs(across)<=radius+1e-8)
        crown = cz+np.sqrt(np.maximum(0,radius**2-across**2))
        height[inside] = np.maximum(height[inside],crown[inside])
    paint = pixels.repeat(scale,axis=0).repeat(scale,axis=1)
    visible = np.isfinite(height) & (paint[:,:,3]>0)
    assert np.array_equal(visible[scale//2::scale,scale//2::scale],pixels[:,:,3]>0)
    # Each quarter-pixel band intersects the shell below it. The slight lift
    # keeps a source highlight visible at the exact crest of a cylinder.
    step = 1/128
    bands = np.zeros(height.shape,int)
    bands[visible] = np.ceil(height[visible]/step).astype(int)
    for band in np.unique(bands[visible]):
        mask = visible & (bands==band)
        layer = Image.fromarray(np.where(mask[:,:,None],paint,0).astype(np.uint8))
        left,top,right,bottom = rect = layer.getbbox()
        surface = pool.crop(f'Case{number}Band{band}',layer,rect)
        z = float(band)*step+.00015
        yield dict(label=f'Brass finish band {band}',surface=surface,surfaceAxis='XY',color='#FFFFFF',
                   min=[left/size-.5,.5-bottom/size,z-step-.0002],
                   max=[right/size-.5,.5-top/size,z])


def models(pool):
    sources = Sources()
    first = np.asarray(sources.frame(RSI,'cartridge_1'))
    templates = shapes(first)
    assert len(templates)==4
    for number in (1,2,3,5,6,7,8,9,10,11):
        state = f'cartridge_{number}'
        pixels = np.asarray(sources.frame(RSI,state))
        single = number==11
        tiles = unpack(pixels,shapes(pixels) if single else templates,1 if single else 10)
        parts = [part for i,tile in enumerate(tiles,1) for part in tube(tile,pixels,i)]
        verify_silhouette(pixels,parts)
        parts += list(brass_finish(pool,number,pixels,parts))
        ref = 'RMCBasePropCasing'+str(number)
        yield dict(type='cmu3DModel',id='CMU3DMapSpentCaseProp'+str(number),label='Spent casing' if single else 'Scattered spent casings',
                   status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=RSI,
                   referenceState=state,sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,
                   useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                   description='Empty brass prop casings. See SOURCES_MAP_SPENT_CASE_PROPS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('SpentCase',42620,42949,check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_spent_case_props.py',entries,check)
