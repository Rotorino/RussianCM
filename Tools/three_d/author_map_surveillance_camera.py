"""Build sweeping and viewer-controlled camera heads from their native RSI frames."""
import argparse
import math

import numpy as np

import build_models as bm
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE/'cmu_map_surveillance_camera.yml'
RSI = '_RMC14/Structures/Wallmounts/camera.rsi'
PREFIX = 'CMU3DMapShipCamera'
NAMES = ('South','North','East','West','SouthEast','SouthWest','NorthEast','NorthWest')
ANGLES = (0,180,90,-90,45,-45,135,-135)


def camera_frame(pool,image,prefix,angle,sweep):
    pixels = np.asarray(image)
    opaque = pixels[:,:,3] > 0
    y,x = np.indices(opaque.shape)
    points = np.column_stack(((x[opaque]+.5-16)/32,(16-y[opaque]-.5)/32))
    centre = points.mean(axis=0)
    # In the sweep the same spindle serves every pose. The stationary diagonal
    # prints are offset into the corners of their RSI cells.
    hinge = np.array([0,2/32]) if sweep else centre
    foot = hinge if sweep else points[np.argmin(((points-hinge)**2).sum(axis=1))]
    assert np.min(np.max(np.abs(points-foot),axis=1)) < .0395
    heading = centre - hinge if sweep else np.array([math.sin(angle),-math.cos(angle)])
    axial = ((x+.5-16)*heading[0]+(16-y-.5)*heading[1])/32
    nose = axial >= np.quantile(axial[opaque],.73)
    field = np.where(nose,1,np.where(pixels[:,:,0]<40,2,3))
    parts = cable_relief(pool,prefix,pixels,field,[('Lens hood',.156),('Housing flange',.147),('Upper shell',.174)])
    verify_top_projection(pool,parts,pixels,prefix)
    for p in parts:
        p['min'][2] += 2.04
        p['max'][2] += 2.04

    normal = np.array([math.sin(angle),-math.cos(angle)])
    rear = .75 if prefix.startswith(('FixedNorthEast','FixedNorthWest')) else .4
    plate = foot-normal*(np.dot(foot,normal)+rear)
    def block(label,centre,width,length,z0,z1,color):
        cx,cy = centre
        return part(label,[cx-width/2,cy-length/2,z0],[cx+width/2,cy+length/2,z1],color,yaw=math.degrees(angle))
    length = np.dot(foot-plate,normal)
    parts.extend([block('Mount plate',plate+normal*.012,.14,.024,1.92,2.075,'#404447'),
                  block('Support arm',(plate+foot)/2,.055,length,1.953,1.997,'#535B61'),
                  block('Pan spindle',foot,.079,.079,1.994,2.052,'#41464A')])
    return dict(parts=parts)


def cameras(pool):
    source=Sources()
    for state,family,count in [('camera','Sweep',4),('camera1','Fixed',8)]:
        ids=[PREFIX+family+d for d in NAMES[:count]]
        for direction,uid in enumerate(ids):
            source.frame(RSI,state,direction)
            meta=next(s for s in source.metadata[RSI]['states'] if s['name']==state)
            delays=meta.get('delays',[[1]]*count)[direction]
            frames=[camera_frame(pool,source.frame(RSI,state,direction,i),family+NAMES[direction]+str(i),
                                 math.radians(ANGLES[direction]),count==4) for i in range(len(delays))]
            yield dict(type='cmu3DModel',id=uid,label='Ship camera '+family+' '+NAMES[direction],status='draft',
                       # CMU14 - share the rotating camera only with matching cycle, RSI and visual states.
                       # CMU14 prior: sourcePrototypes=['RMCSurveillanceCameraAlmayer'] if count==4 and direction==0 else [],
                       sourcePrototypes=['RMCSurveillanceCameraAlmayer', 'CMUSurveillanceCameraBush',
                                         'CMUSurveillanceCameraColonyCMBWallmount',
                                         'CMUSurveillanceCameraColonyWEYUWallmount'] if count==4 and direction==0 else [],
                       referencePrototype='RMCSurveillanceCameraAlmayer',referenceRsi=RSI,referenceState=state,
                       sourceDirections=count,referenceDirection=direction,directionalModels=ids,
                       sourceSpriteRotates=True,sourceSpriteOffset='0,0',useEntityRotation=True,
                       yawOffset=-ANGLES[direction],parts=frames[0]['parts'],spriteStates={state:dict(frames=frames,delays=delays)},
                       description='Source camera head on a swivel arm. See SOURCES_MAP_SHIP_CAMERAS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('ShipCameras',41340,41459,check)
    models=list(cameras(pool))
    pool.finish()
    export_batch(MODEL,'author_map_surveillance_camera.py',models,check)
