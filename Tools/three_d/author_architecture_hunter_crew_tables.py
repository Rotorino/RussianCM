"""Build the joined side housing between the two saved north-facing crew monitors."""
from copy import deepcopy
import json

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_beds import panels
from author_architecture_hunter_table_terminals import bounds
from author_redux_coverage import Sources


def main():
    survey = json.loads((GENERATED/'architecture-hunter-crew-monitors.json').read_bytes())
    stock = sorted((r for r in survey['placements'] if r['context']=='Reinforced end table in painted-center cell'),
                   key=lambda r:r['spriteOffset'][0])
    left,right = stock
    shift = round((right['spriteOffset'][0]-left['spriteOffset'][0])*32)
    assert left['position']==right['position'] and shift==24
    art = Sources()
    batch = SurfaceBatch('hunter_crew_tables','HunterCrewTables','CMU3DHunterCrewTableArt')
    models = []
    y,x = np.indices((32,32))
    for row in stock:
        sprite = row['stockSprite']
        src = sprite['sprite']
        state = sprite['layers'][0]['state']
        assert state=='crew' and sprite['overrideDir']=='North'
        art.frame(src,state,1)
        meta = next(v for v in art.metadata[src]['states'] if v['name']==state)
        frames = []
        other_x = x+shift if row is right else x-shift
        for i in range(len(meta['delays'][1])):
            image = art.frame(src,state,1,i)
            alpha = np.asarray(image)[:,:,3]>0
            shared = alpha&(other_x>=0)&(other_x<32)&alpha[y,np.clip(other_x,0,31)]
            assert shared.sum()==62
            # Both source paintings include the same middle side housing. The
            # left unit owns its body; the right unit's cover meets that body.
            back = (x>=6)&(x<26)&(y<18)&~shared
            base = (x>=6)&(x<26)&~back&~shared
            foot = (10,13,22,20)
            assert alpha[13:20,10:22].all()
            parts = [bounds('monitor foot',foot,0,.045,'#292729')]
            regions = [(back,.045,.38,'rear display case'),(base,.045,.30,'control case'),
                       (~(back|base|shared),.045,.21,'side housing')]
            regions.append((shared,.18,.21,'shared cover') if row is right else (shared,.045,.18,'shared housing'))
            for mask,low,high,label in regions:
                parts += panels(image,mask,low,high,label,batch,'#FFFFFF',sides='#383436')
            for part in parts:
                if part.get('surface'):
                    part['unshaded'] = True
            frames.append(dict(parts=parts))
        ref = row['prototype']
        offset = sprite['offset']
        ident = 'CMU3DHunterCrewTable'+('Right' if row is right else 'Left')
        model = dict(type='cmu3DModel',id=ident,label='Hunter crew monitor',status='draft',
            sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=src,referenceState=state,referenceDirection=1,
            sourceDirections=4,sourcePinnedFacing=True,sourceSpriteOffset=offset,
            groundOffset=','.join(str(round(v*32)/32) for v in row['spriteOffset']),placement='surface',
            parts=frames[0]['parts'],spriteStates={state:dict(frames=frames,delays=meta['delays'][1])},
            description='Saved crew monitor with one joined side housing across the table seam. The enclosed case depth, foot and lid thickness are inferred.')
        models.append(model)
        shaded = deepcopy(model)
        shaded.update(id=ident+'Shaded',sourcePrototypes=[])
        for frame in shaded['spriteStates'][state]['frames']:
            for part in frame['parts']:
                part.pop('unshaded',None)
        models.append(shaded)
        batch.credit(src,art.metadata[src])
    batch.write(models)


if __name__=='__main__':
    main()
