"""CMU14: generate exposed gas pipes from each source lane, shape and direction."""
import argparse
from itertools import groupby
from statistics import median
import numpy as np
from PIL import Image

import build_models as bm
from map_fixture_batch import RSI_YAW_OFFSET, export_batch
from author_redux_coverage import Sources, part
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.SOURCE / 'World/cmu_map_gas_pipes.yml'
KINDS = {'Half': 1, 'Straight': 2, 'Bend': 2, 'TJunction': 3, 'Fourway': 4}
DIRECTIONS = ('South', 'North', 'East', 'West')


def edge_center(image, side):
    coords = {'north': lambda i: (i, 0), 'south': lambda i: (i, 31),
              'west': lambda i: (0, i), 'east': lambda i: (31, i)}
    opaque = [i for i in range(32) if image.getpixel(coords[side](i))[3]]
    if opaque:
        assert opaque[-1] - opaque[0] == 4
        return (opaque[0] + opaque[-1] + 1) / 2
    return None


def pipe_parts(image, kind):
    left, top, right, bottom = image.getbbox()
    ports = {side: axis for side in ('north', 'south', 'west', 'east')
             if (axis := edge_center(image, side)) is not None}
    assert len(ports) == KINDS[kind]
    x = ports.get('north', ports.get('south', (left+right)/2))
    y = ports.get('east', ports.get('west', (top+bottom)/2))
    radius = 2.5
    # Derive the neutral metal tone from opaque source paint. Live tints
    # remain owned by PipeColorVisuals and the existing fallback adapter.
    gray = round(median(pixel[0] for pixel in image.get_flattened_data() if pixel[3] == 255))
    metal = '#%02X%02X%02X' % (gray, gray, gray)
    parts = []

    def solid(label, x0, y0, x1, y1, shape):
        parts.append(part(label, [(x0-16)/32, (16-y1)/32, 0],
                          [(x1-16)/32, (16-y0)/32, 5/32], metal, shape))

    if 'north' in ports or 'south' in ports:
        start = top if 'north' in ports or kind == 'Half' else y
        end = bottom if 'south' in ports or kind == 'Half' else y
        solid('Longitudinal barrel', x-radius, start, x+radius, end, 'CylinderY')
    if 'west' in ports or 'east' in ports:
        start = left if 'west' in ports or kind == 'Half' else x
        end = right if 'east' in ports or kind == 'Half' else x
        solid('Transverse barrel', start, y-radius, end, y+radius, 'CylinderX')
    if kind in ('Bend', 'TJunction', 'Fourway'):
        solid('Cast junction', x-radius, y-radius, x+radius, y+radius, 'Ellipsoid')
    return parts


def finish(pool,image,bodies,name,lift=0):
    """Project the RSI's paint onto bands that follow the crowns of the pipe solids."""
    pixels=np.asarray(image)
    y,x=np.indices((32,32))
    x,y=(x+.5-16)/32,(16-y-.5)/32
    height=np.full(x.shape,-np.inf)
    for body in bodies:
        low,high=np.array(body['min']),np.array(body['max'])
        cx,cy,cz=(low+high)/2
        rx,ry,rz=(high-low)/2
        dx,dy=(x-cx)/rx,(y-cy)/ry
        shape=body['shape']
        radial=dy**2 if shape=='CylinderX' else dx**2 if shape=='CylinderY' else dx**2+dy**2
        inside=(abs(dx)<=1)&(abs(dy)<=1)&(radial<=1)
        height[inside]=np.maximum(height[inside],cz+rz*np.sqrt(1-radial[inside]))
    opaque=pixels[:,:,3]>0
    # Source corners can extend a fraction of a pixel beyond the cast junction.
    # Carry those painted corners down to the pipe centerline.
    height[opaque & ~np.isfinite(height)]=2.5/32
    bands=np.zeros(x.shape,int)
    bands[opaque]=np.ceil(height[opaque]*256).astype(int)
    # Clip the last pixel of an open barrel at its unpainted bore. The opaque
    # collar of a connected neighbor can then close the notch exactly as in the RSI.
    clipped=[]
    for body in bodies:
        lo,hi=np.array(body['min']),np.array(body['max'])
        center=(lo+hi)/2
        if body['shape']=='Ellipsoid':
            while np.any((((x-center[0])/((hi[0]-lo[0])/2))**2+
                          ((y-center[1])/((hi[1]-lo[1])/2))**2 <= 1) & ~opaque):
                lo[:2]+=.25/32
                hi[:2]-=.25/32
            clipped.append(dict(body,min=lo.tolist(),max=hi.tolist()))
            continue
        axis=0 if body['shape']=='CylinderX' else 1
        along,across=(x,y) if axis==0 else (y,x)
        footprint=(abs(across-center[1-axis])<=(hi[1-axis]-lo[1-axis])/2)&(along>=lo[axis])&(along<=hi[axis])
        damaged=np.unique(along[footprint & ~opaque])
        if not len(damaged):
            clipped.append(body)
            continue
        for intact,positions in groupby(np.unique(along[footprint]),lambda p:p not in damaged):
            positions=list(positions)
            if intact:
                low,high=lo.copy(),hi.copy()
                low[axis]=max(low[axis],positions[0]-.5/32)
                high[axis]=min(high[axis],positions[-1]+.5/32)
                clipped.append(dict(body,min=low.tolist(),max=high.tolist()))
            else:
                for row,col in np.argwhere(footprint & opaque & np.isin(along,positions)):
                    cx,cy=x[row,col],y[row,col]
                    clipped.append(part('Cast rim', [cx-.5/32,cy-.5/32,0],
                                        [cx+.5/32,cy+.5/32,height[row,col]],body['color']))
    bodies[:]=clipped
    for band in np.unique(bands[opaque]):
        selected=opaque & (bands==band)
        ink=Image.fromarray(np.where(selected[:,:,None],pixels,0).astype(np.uint8))
        l,t,r,b=rect=ink.getbbox()
        surface=pool.crop(name+'Band'+str(band),ink,rect)
        z=float(band)/256+.0002
        bodies.append(part('Source pipe finish',[(l-16)/32,(16-b)/32,z-.0042],
                           [(r-16)/32,(16-t)/32,z],'#FFFFFF',surface=surface,surfaceAxis='XY'))
    if lift:
        for body in bodies:
            for bound in ('min','max'):
                body[bound][2]+=lift
    return bodies


def models(pool):
    sources = Sources()
    for i, layer in enumerate(('', 'Alt1', 'Alt2')):
        resource = 'Structures/Piping/Atmospherics/pipe' + ('', '_alt1', '_alt2')[i] + '.rsi'
        for kind in KINDS:
            uid = 'GasPipe' + kind + layer
            refs = [uid, 'CMU' + uid]
            if not layer:
                refs.append('RMC' + uid)
                if kind == 'Fourway':
                    refs.extend(['CMUPipeRiserUp','CMUPipeRiserDown'])
            state = 'pipe' + kind
            ids = ['CMU3DMap' + uid + d for d in DIRECTIONS]
            for index, direction in enumerate(DIRECTIONS):
                image=sources.frame(resource,state,index)
                parts=finish(pool,image,pipe_parts(image,kind),uid+direction)
                yield dict(type='cmu3DModel', id=ids[index], label=f'{uid} ({direction})',
                           status='draft', sourcePrototypes=refs if index == 0 else [],
                           description='Neutral exposed pipe. See SOURCES_MAP_GAS_PIPES.md.',
                           referenceRsi=resource, referenceState=state, referenceDirection=index, yawOffset=RSI_YAW_OFFSET[index],
                           directionalModels=ids, sourceDirections=4, sourceSpriteRotates=True,
                           sourceSpriteOffset=[0, 0], parts=parts,
                           spriteStates={state: dict(frames=[dict(parts=parts)], delays=[1])})
        for index,direction in enumerate(DIRECTIONS):
            image=sources.frame(resource,'pipeConnector',index)
            l,t,r,b=image.getbbox()
            shape='CylinderY' if index in (0,1) else 'CylinderX'
            barrel=part('Connection sleeve',[(l-16)/32,(16-b)/32,0],[(r-16)/32,(16-t)/32,5/32],
                        '#868686',shape)
            suffix=str(i)+direction
            parts=finish(pool,image,[barrel],'Sleeve'+suffix,.003)
            yield dict(type='cmu3DModel',id='CMU3DMapGasSleeve'+suffix,label='Gas pipe connection sleeve',
                       status='draft',sourcePrototypes=[],referenceRsi=resource,referenceState='pipeConnector',
                       referenceDirection=index,sourceDirections=4,parts=parts,
                       description='Connection layer of the exposed pipe. See SOURCES_MAP_GAS_PIPES.md.')
    resource='Structures/Piping/Atmospherics/manifold.rsi'
    ids=['CMU3DMapGasPipeManifold'+d for d in DIRECTIONS]
    refs=['GasPipeManifold','CMUGasPipeManifold','CMUGasPipeManifoldAlt1','CMUGasPipeManifoldAlt2']
    for index,direction in enumerate(DIRECTIONS):
        image=sources.frame(resource,'pipeManifold',index)
        l,t,r,b=image.getbbox()
        y,x=np.indices((32,32))
        across=x if b-t>r-l else y
        low,high=(l,r) if b-t>r-l else (t,b)
        group=np.where((across>=low+3)&(across<high-3),2,1)
        parts=cable_relief(pool,'Manifold'+direction,np.asarray(image),group,
                           [('Socket bank',.153),('Distribution header',.205)])
        verify_top_projection(pool,parts,np.asarray(image),'Manifold'+direction)
        yield dict(type='cmu3DModel',id=ids[index],label='Gas pipe manifold '+direction,
                   status='draft',sourcePrototypes=refs if index==0 else [],referenceRsi=resource,
                   referenceState='pipeManifold',referenceDirection=index,yawOffset=RSI_YAW_OFFSET[index],
                   directionalModels=ids,sourceDirections=4,sourceSpriteRotates=True,
                   sourceSpriteOffset=[0,0],parts=parts,spriteStates={'pipeManifold':dict(frames=[dict(parts=parts)],delays=[1])},
                   description='Six-port distribution header. See SOURCES_MAP_GAS_PIPES.md.')
        for lane,state in enumerate(('pipeConnector','pipeConnector_alt1','pipeConnector_alt2')):
            image=sources.frame(resource,state,index)
            l,t,r,b=image.getbbox()
            barrel=part('Manifold branch',[(l-16)/32,(16-b)/32,0],[(r-16)/32,(16-t)/32,5/32],
                        '#868686','CylinderY' if b-t>r-l else 'CylinderX')
            suffix=str(lane)+direction
            parts=finish(pool,image,[barrel],'ManifoldBranch'+suffix)
            yield dict(type='cmu3DModel',id='CMU3DMapGasManifoldSleeve'+suffix,label='Manifold branch '+suffix,
                       status='draft',sourcePrototypes=[],referenceRsi=resource,referenceState=state,
                       referenceDirection=index,sourceDirections=4,parts=parts,
                       description='Connected manifold branch. See SOURCES_MAP_GAS_PIPES.md.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    pool=FixtureSurfaces('GasPipes',43250,43799,args.check)
    entries=list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_gas_pipes.py', entries, args.check)


if __name__ == '__main__':
    main()
