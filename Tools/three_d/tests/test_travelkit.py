# CMU14 - saved fixture artwork and contact validation.
"""Dropped item geometry and stock source palette."""
import unittest
import numpy as np
from author_map_travelkit import CLOTHING, MODEL, Sources
from inventory import load_yaml
from placement import vector


class TravelKitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries=load_yaml(MODEL.read_bytes())

    def test_top_and_seams(self):
        self.assertEqual(set(CLOTHING),{m['referencePrototype']for m in self.entries})
        self.assertEqual(len(self.entries),len(CLOTHING))
        src=Sources()
        for m in self.entries:
            image=np.asarray(src.frame(m['referenceRsi'],m['referenceState'])).copy()
            image[image[:,:,3]==0]=0
            actual=np.zeros_like(image)
            top=np.zeros((32,32))
            self.assertLessEqual(len(m['parts']),128)
            self.assertEqual(m['parts'],m['spriteStates'][m['referenceState']]['frames'][0]['parts'])
            for part in m['parts']:
                x,y,z=vector(part['min'])
                u,v,w=vector(part['max'])
                span=np.s_[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)]
                self.assertTrue(np.all(top[span]==0),m['id'])
                self.assertGreaterEqual(z,0)
                self.assertGreater(w,z)
                top[span]=w
                actual[span]=list(bytes.fromhex(part['color'][1:].ljust(8,'F')))
            np.testing.assert_array_equal(image,actual)



            self.assertEqual(m['sourcePrototypes'],[m['referencePrototype']])
            self.assertTrue(m['useEntityRotation'])
            self.assertFalse(any('surface' in p for p in m['parts']))

    def test_station_rack_stacks_after_removal(self):
        from headwear_placement import apply
        import build_models as bm
        models={m['id']:m for m in self.entries}
        for file in ('cmu_map_station_furniture.yml','garrison_interiors.yml'):
            m=load_yaml((bm.WORLD_SOURCE/file).read_bytes())[0]
            models[m['id']]=m
        camera='CMU3DMapTravelKitTravelCamera'
        parcel='CMU3DMapTravelKitParcelWrap'
        rack='CMU3DMapStationRack'
        paper='CMU3DPaperSheet'
        for ids in [[rack]+[paper]*n+[camera] for n in range(4)]+[[rack,parcel],[rack,parcel,parcel]]:
            entries=[dict(id=i,prototype=name,modelId=name,position=[0,0,0],matchKind='exact',yaw=0)
                     for i,name in enumerate(ids)]
            records={e['id']:dict(prototype=e['prototype'],components=dict(Transform=dict(parent=9))) for e in entries}
            apply(entries,models,{},records,{name:dict(Sprite={}) for name in ids})
            solids=[]
            for item in entries:
                offset=np.array(item.get('renderOffset',[0,0,0]))
                blocks=[(np.array(vector(p['min']))+offset,np.array(vector(p['max']))+offset)
                        for p in models[item['modelId']]['parts']]
                for l,h in blocks:
                    for a,b in solids:
                        self.assertFalse(np.all(np.minimum(b,h)-np.maximum(a,l)>.00001),(ids,l,h,a,b))
                solids.extend(blocks)
