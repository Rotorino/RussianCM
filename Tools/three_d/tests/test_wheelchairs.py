"""Wheelchair views, assembly completeness and nonstock visual fallback."""
import unittest
import numpy as np

from author_map_wheelchairs import ART, IDS, MODEL, OWNER, Sources
from inventory import load_yaml
from layout import vector
from wheelchair_placement import assemble


class WheelchairTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library={m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def resolve(self,i,extra=None,library=None):
        item=dict(prototype=OWNER,matchKind='exact',id=1,modelId=IDS[i])
        sprite=dict(type='Sprite',sprite=ART,noRot=True,drawdepth='Objects',layers=[dict(state='wheelchair')])
        variants={}
        assemble([item],library or self.library,variants,{1:dict(components={'Transform':{},**(extra or {})})},
                 {OWNER:dict(Sprite=sprite)})
        return item,variants

    def test_stock_views(self):
        for i in range(4):
            item,variants=self.resolve(i)
            parts=variants[item['geometryKey']]
            image=Sources().frame(ART,'wheelchair',i)
            base=image.getbbox()[3]
            expected=np.array(image)
            expected[expected[:,:,3]==0]=0
            actual=np.zeros_like(expected)
            self.assertEqual(min(vector(p['min'])[2] for p in parts),0)
            for p in parts:
                x,_,z=vector(p['min'])
                a,_,b=vector(p['max'])
                actual[base-round(b*32):base-round(z*32),16+round(x*32):16+round(a*32)]=list(bytes.fromhex(p['color'][1:]))
            np.testing.assert_array_equal(actual,expected)

    def test_missing_section(self):
        for i,uid in enumerate(IDS):
            library=self.library.copy()
            del library[uid+'1']
            item,variants=self.resolve(i,library=library)
            self.assertIsNone(item['modelId'])
            self.assertFalse(variants)

    def test_overrides(self):
        for component in ('Sprite','Strap','Appearance','ContainerContainer'):
            item,variants=self.resolve(0,{component:{}})
            self.assertIsNone(item['modelId'])
            self.assertFalse(variants)
