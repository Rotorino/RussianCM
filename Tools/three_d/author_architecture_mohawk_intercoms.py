"""Build Mohawk cabin intercoms from the single powered face on each aircraft skin."""
from collections import defaultdict
import json

from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from build_models import ROOT


def main():
    inventory = json.loads((ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    groups = defaultdict(list)
    for row in inventory['prototypes']:
        if 'CMUMohawkIntercom' not in row['ancestors']:
            continue
        sprite = row['sprite']
        assert sprite['layers'] == [{'state':'intercom','map':['enum.PowerDeviceVisualLayers.Powered']}]
        groups[sprite['sprite'],sprite['offset']].append(row['id'])
    batch = SurfaceBatch('mohawk_intercoms','MohawkIntercoms','CMU3DAircraftRadioFace')
    sources,models = Sources(),[]
    for (rsi,offset),owners in sorted(groups.items()):
        image = sources.frame(rsi,'intercom')
        assert image.size == (32,32)
        assert next(s for s in sources.metadata[rsi]['states'] if s['name']=='intercom').get('delays') is None
        # The stock offset selects the north or east hull tile. Seat the radio
        # on the cabin side of that tile at the height of the fixed marine intercom.
        east = offset=='0.625,0'
        assert east or offset=='0,0.875'
        parts = []
        for left,top,right,bottom,patch in opaque_rects(image):
            x0,x1 = (left-16)/32,(right-16)/32
            z0,z1 = 1.55+(16-bottom)/32,1.55+(16-top)/32
            parts.append(box('Radio enclosure',(x0,.444,z0),(x1,.5,z1),'#48484B'))
            parts.append(box('Speaker and controls',(x0,.44,z0),(x1,.444,z1),'#FFFFFF',
                             surface=batch.surface(patch),surfaceAxis='XZ'))
        model = dict(type='cmu3DModel',id='CMU3DAircraftRadio'+sorted(owners)[0],
                     label='Mohawk cabin intercom',status='draft',sourcePrototypes=sorted(owners),
                     referencePrototype=sorted(owners)[0],referenceRsi=rsi,referenceState='intercom',
                     sourceDirections=1,sourceSpriteOffset=offset,sourceSpriteRotates=True,
                     useEntityRotation=True,yawOffset=-90 if east else 0,parts=parts,
                     spriteStates={'intercom':dict(frames=[dict(parts=parts)],delays=[1])},
                     description='Powered stock radio face on the adjacent cabin bulkhead. Case depth and mounting height are inferred.')
        models.append(model)
        batch.credit(rsi,sources.metadata[rsi])
    assert len(models)==6 and sum(map(len,groups.values()))==8
    batch.write(models)


if __name__=='__main__':
    main()
