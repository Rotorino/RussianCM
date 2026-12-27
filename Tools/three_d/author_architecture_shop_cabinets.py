"""Build placed AU14 shop cabinets from their actual sprite layers and fixture depth."""
from collections import defaultdict
import json

import numpy as np
from PIL import Image
import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources, serialize


class CabinetSurfaces(SurfaceBatch):
    @property
    def textures(self):
        return self.folder

    def crop(self, label, image, rect):
        return self.surface(image.crop(rect))


def cabinet_parts(pool, shell, light, state, *, recessed_upper_back=False, inset_rear_corners=False):
    image = Image.alpha_composite(shell,light) if light else shell
    y,x = np.indices((32,32))
    regions = [('Foot',y>=28,-.345),('Cabinet edges',(x<7)|(x>24),-.32),
               ('Header',y<7,-.33),('Display recess',y<20,-.285),
               ('Retrieval controls',y<25,-.335),('Pickup compartment',y>=25,-.29)]
    lit = np.asarray(light)[:,:,3]>0 if light else None
    profiles = [(label+suffix,mask & sub,near,.35) for label,mask,near in regions
                for suffix,sub in ([(' display',lit),('',~lit)] if light else [('',True)])]
    if recessed_upper_back:
        # The saved wall-mounted defibrillators project .277 tiles into the room at height 1.
        # Retain the fixture-sized foot and front art while recessing the upper housing.
        top = y < image.getbbox()[3] - 24
        profiles = [(label, mask & band, front, rear)
                    for label, mask, front, back in profiles
                    for band, rear in ((top,.22),(~top,back))]
    if inset_rear_corners:
        edge = (x < 2) | (x >= 30)
        profiles = [(label, mask & band, front, rear)
                    for label, mask, front, back in profiles
                    for band, rear in ((edge, .28), (~edge, back))]
    parts = assembly(pool,image,'Cabinet',state,0,profiles=profiles,pixels_per_tile=24)
    for part in parts:
        if part['label'].endswith(' display face'):
            part['unshaded'] = True
    return parts


def main():
    batch = CabinetSurfaces('shop_cabinets','ShopCabinets','CMU3DShopPaint')
    inventory = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    groups = defaultdict(list)
    for proto in inventory['prototypes']:
        if (proto['id'] in batch.bound or not {'AU14ShopkeeperVendorBase','AU14CashVendorBase'}.intersection(proto['ancestors'])):
            continue
        sprite = proto['sprite']
        layers = sprite['layers']
        assert all(set(layer)<= {'state','shader'} for layer in layers)
        assert len(layers)==1 or layers[1]=={'state':'normal-unshaded','shader':'unshaded'}
        groups[sprite['sprite'],tuple(layer['state'] for layer in layers)].append(proto['id'])
    art,models = Sources(),[]
    for (rsi,states),refs in sorted(groups.items()):
        shell = art.frame(rsi,states[0])
        poses = {}
        for state in states:
            meta = next(s for s in art.metadata[rsi]['states'] if s['name']==state)
            assert meta.get('directions',1)==1
            delays = meta.get('delays',[[1]])[0]
            recessed = bool({'AU14CashVendorMedicalSurgery','AU14CashVendorLawEnforcement'}.intersection(refs))
            inset = bool({'AU14ShopkeeperVendor','CMUCashVendorCircuits'}.intersection(refs))
            frames = [dict(parts=cabinet_parts(batch,shell,art.frame(rsi,state,frame=f) if state!=states[0] else None,
                                               state,recessed_upper_back=recessed,inset_rear_corners=inset))
                      for f in range(len(delays))]
            poses[state] = dict(frames=frames,delays=delays)
        ref = sorted(refs)[0]
        models.append(dict(type='cmu3DModel',id='CMU3DShopCabinet'+ref,status='draft',label=ref,
            sourcePrototypes=sorted(refs),referencePrototype=ref,referenceRsi=rsi,referenceState=states[-1],
            sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
            parts=poses[states[-1]]['frames'][0]['parts'],spriteStates=poses,
            description='Original cabinet and display layers. Front recesses and height are inferred. Depth follows the stock machine fixture.'))
        batch.credit(rsi,art.metadata[rsi])
    batch.write(serialize(models))
    print(len(models),'distinct cabinets',sum(map(len,groups.values())),'source prototypes')


if __name__=='__main__':
    main()
