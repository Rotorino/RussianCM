import math
import unittest
from collections import defaultdict

import build_models as bm
from intercom_states import LAYER_KEYS,STATES,offset_mount,resolve
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import scene_variants


class IntercomStatesTest(unittest.TestCase):
    def test_indicators_compose_over_the_current_display(self):
        model,=load_yaml((bm.WORLD_SOURCE/'cmu_map_intercoms.yml').read_bytes())
        for mask in range(8):
            layers=[{'state':'intercom-p'}]+[
                dict(state=state,map=[key],shader='unshaded',visible=bool(mask&(1<<i)))
                for i,(key,state) in enumerate(zip(LAYER_KEYS,STATES))]
            sprite=dict(sprite=model['referenceRsi'],layers=layers)
            e=dict(modelId=model['id'],matchKind='exact')
            self.assertTrue(resolve(e,model,{'Sprite':sprite},{'components':{}},normalize_tint))
            variants={}
            scene_variants([e],{model['id']:model},variants)
            lights=[p['label'] for p in variants[e['geometryKey']] if p.get('unshaded')]
            self.assertEqual(lights,[state for i,state in enumerate(STATES) if mask&(1<<i)])
            layers[2]['shader']='other'
            self.assertFalse(resolve(e,model,{'Sprite':sprite},{'components':{}},normalize_tint))

    def test_rotated_offset_preserves_position_along_the_panel(self):
        class Transforms:
            def resolve(self,uid):
                return 0,0,math.pi/2,0
        grid=1
        walls=defaultdict(list,{(grid,1,0):['walls']})
        yaw,pos,kind=offset_mount((-.5,.5),(.875,-.0625),math.pi/2,(grid,0,0,math.pi/2),Transforms(),walls)
        self.assertEqual(kind,'intercom on offset wall face')
        self.assertAlmostEqual(math.cos(yaw),1)
        self.assertAlmostEqual(pos[0],.0625)
        self.assertAlmostEqual(pos[1],1)
