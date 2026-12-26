import unittest

from author_map_streetfleet import ART,FACES,PREFIX,STATES,Sources,models
from street_fleet_states import COUNTS,assemble,frame_parts


class StreetFleetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib={m['id']:m for m in models()}

    def test_exact_and_complete(self):
        self.assertEqual(len(self.lib),4*sum(COUNTS.values()))
        for name,state in STATES.items():
            for i,face in enumerate(FACES):
                root=PREFIX+name+face+'00'
                e=dict(prototype='AU14PropVehicle'+name,modelId=root,matchKind='exact',
                       spriteState=state,sourceDirection=i)
                variants={}
                assemble([e],self.lib,variants)
                self.assertEqual(variants[e['geometryKey']],frame_parts(self.lib,root,name,0))
                partial=dict(self.lib)
                partial.pop(root[:-2]+'01')
                assemble([e],partial,{})
                self.assertIsNone(e['modelId'])

    def test_directional_paint_and_timing(self):
        src=Sources()
        for name,state in STATES.items():
            timing=[.1,.1] if name in ('WhiteVan','MaintenanceVan') else [1]
            for i,face in enumerate(FACES):
                root=PREFIX+name+face+'00'
                for section in range(COUNTS[name]):
                    pose=self.lib[root[:-2]+f'{section:02}']['spriteStates'][state]
                    self.assertEqual(pose['delays'],timing)
                    self.assertTrue(all(0<len(f['parts'])<=128 for f in pose['frames']))
                for j in range(len(timing)):
                    source=src.frame(ART,state,i,j)
                    bottom=source.getbbox()[3]
                    pixels={}
                    for part in frame_parts(self.lib,root,name,j):
                        x,near,z=part['min']
                        r,far,h=part['max']
                        if near>0:
                            continue
                        if name=='MaintenanceVan' and z<.379:
                            self.assertGreater(near,-.36)
                        for px in range(round(x*32)+16,round(r*32)+16):
                            for py in range(bottom-round(h*32),bottom-round(z*32)):
                                self.assertNotIn((px,py),pixels)
                                pixels[px,py]=bytes.fromhex(part['color'][1:])
                    self.assertEqual(pixels,{(x,y):bytes(source.getpixel((x,y))) for x in range(64)
                                             for y in range(64) if source.getpixel((x,y))[3]})
