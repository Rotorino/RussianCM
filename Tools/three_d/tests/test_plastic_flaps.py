"""Strip opacity is carried once, including on the airtight opaque prototype."""
import math
import unittest

import numpy as np
from PIL import Image

import build_models as bm
from author_map_plastic_flaps import IDS, MODEL, OWNERS, RSI, STATE, Sources
from inventory import load_yaml
from sheet_pile_placement import apply


class PlasticFlapTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = load_yaml(MODEL.read_bytes())
        surfaces = load_yaml(MODEL.with_name('cmu_map_plasticflaps_surfaces.yml').read_bytes())
        cls.textures = {s['id']:bm.ROOT/'Content.CMU/Resources'/s['texture'].lstrip('/') for s in surfaces}

    def test_all_four_views_reconstruct_color_and_opacity(self):
        source = Sources()
        self.assertEqual([m['id'] for m in self.models], IDS)
        for i,m in enumerate(self.models):
            self.assertEqual(m['sourcePrototypes'], OWNERS if i == 0 else [])
            self.assertEqual(m['directionalModels'], IDS)
            self.assertEqual(m['referenceDirection'], i)
            result = np.zeros((32,32,4),dtype=np.uint8)
            for p in m['parts']:
                x,_,z = map(float,p['min'].split(','))
                with Image.open(self.textures[p['surface']]) as tex:
                    width,height = tex.size
                    block = np.array(tex.convert('RGBA'))
                self.assertTrue(np.all(block[:,:,3]==255))
                alpha = round(bm.rgba(p['color'])[3]*255)
                self.assertEqual(p.get('singleSided',False),alpha<255)
                block[:,:,3] = alpha
                left,bottom = round(32*x)+16,32-round(32*z)
                region = result[bottom-height:bottom,left:left+width]
                self.assertFalse(region[:,:,3].any())
                region[:] = block
            expected = np.asarray(source.frame(RSI,STATE,i))
            np.testing.assert_array_equal(result[:,:,3],expected[:,:,3])
            np.testing.assert_array_equal(result[expected[:,:,3]>0],expected[expected[:,:,3]>0])

    def test_rotated_conveyor_and_adjacent_cell(self):
        belt = next(m for m in load_yaml(MODEL.with_name('garrison_utilities.yml').read_bytes())
                    if m['id']=='CMU3DConveyorBelt')
        for yaw,x,height in [(0,0,.162),(math.pi/2,0,.152),(0,1,0)]:
            specs = [(12404,OWNERS[1],self.models[0],0,0),(11549,'ConveyorBelt',belt,yaw,x)]
            items = [dict(id=u,prototype=owner,modelId=m['id'],matchKind='exact',
                          position=[-143.5+dx,-108.5,0],renderOffset=[0,0,0],yaw=angle)
                     for u,owner,m,angle,dx in specs]
            records = {e['id']:dict(prototype=e['prototype'], components={'Transform':{'parent':1}}) for e in items}
            defaults = {e['prototype']:{'Sprite':{'drawdepth':'Mobs'}} for e in items}
            apply(items, {m['id']:m for _,_,m,_,_ in specs}, {}, records, defaults)
            self.assertEqual(items[0]['renderOffset'],[0,0,height])
            self.assertEqual(items[1]['renderOffset'],[0,0,0])
