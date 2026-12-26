"""Reuse the ship camera head and stock sweep clock at the Mohawk mounting pivots."""
from collections import defaultdict
from copy import deepcopy
import json
import math

import yaml

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_map_surveillance_camera import MODEL, PREFIX, RSI


def narrow_bracket(source):
    """Keep the painted housing and hinge in place on the aircraft's narrow mounting arm."""
    groups = deepcopy(source['spriteStates'])
    for state in groups.values():
        for frame in state['frames']:
            for part in frame['parts']:
                if part['label'] not in ('Mount plate','Support arm'):
                    continue
                low,high = list(bm.vector(part['min'])),list(bm.vector(part['max']))
                center = (low[0]+high[0])/2
                width = 2.5/32 if part['label']=='Mount plate' else 1/32
                low[0],high[0] = center-width/2,center+width/2
                if part['label']=='Support arm':
                    # Seat the strap beside the spindle axis. Both ends remain inside
                    # the existing plate and spindle. The housing does not move.
                    angle = math.radians(part.get('yaw',0))
                    for axis,shift in enumerate((math.cos(angle)/64,math.sin(angle)/64)):
                        low[axis] += shift
                        high[axis] += shift
                for key,values in (('min',low),('max',high)):
                    part[key] = ', '.join(f'{v:.8f}'.rstrip('0').rstrip('.') for v in values)
    return dict(parts=groups[source['referenceState']]['frames'][0]['parts'],spriteStates=groups)


def main():
    batch = SurfaceBatch('mohawk_cameras','MohawkCameras','CMU3DMohawkCameraArt')
    catalog = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    groups = defaultdict(list)
    for row in catalog['prototypes']:
        if 'CMUMohawkCamera' not in row['ancestors']:
            continue
        sprite = row['sprite']
        assert sprite['sprite']==RSI and sprite['layers']==[
            dict(map=['enum.SurveillanceCameraVisualsKey.Layer'],state='camera',cycle=True)]
        offset = tuple(float(v) or 0 for v in sprite['offset'].split(','))
        groups[offset].append(row['id'])
    source_models = [m for m in yaml.load(MODEL.read_bytes(),Loader=yaml.CSafeLoader)
                     if m['type']=='cmu3DModel']
    assert len(source_models)==12 and sum(map(len,groups.values()))==16
    models = []
    for (dx,dy),owners in sorted(groups.items()):
        suffix = {(0,.5):'MohawkHalf',(0,1):'MohawkFull'}[dx,dy]
        def pose(uid):
            return uid.replace('Sweep','Sweep'+suffix).replace('Fixed','Fixed'+suffix)
        offset = f'{dx:g}, {dy:g}'
        for source in source_models:
            assert source['id'].startswith(PREFIX)
            models.append({**source,**narrow_bracket(source),'id':pose(source['id']),'referencePrototype':min(owners),
                'sourcePrototypes':sorted(owners) if source['sourcePrototypes'] else [],
                'directionalModels':[pose(key) for key in source['directionalModels']],
                # All forty mount tiles have their hull one tile behind. The
                # source head is painted over the wall. The reused swivel has
                # a 0.4-tile mounting arm terminating on the cabin-side face.
                'groundOffset':'0, 0.1','sourceSpriteOffset':offset,'rotateGroundOffset':True,
                'description':'Stock sweeping and viewer-controlled heads at the saved pivot. The inferred one-pixel-wide arm connects the spindle to a 2.5-pixel-wide hull plate.'})
    batch.credit(RSI,json.loads((bm.resource_file(RSI)/'meta.json').read_bytes()))
    batch.write(models)
    print(len(models),'camera poses')


if __name__=='__main__':
    main()
