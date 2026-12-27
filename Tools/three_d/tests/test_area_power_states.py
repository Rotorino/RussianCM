import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from area_power_states import LAYERS, RSI, resolve


class AreaPowerStatesTests(unittest.TestCase):
    def test_render_order_and_local_offset_are_independent(self):
        defaults = {'Sprite':{'sprite':RSI,'layers':LAYERS}}
        model = {'id':'CMU3DMapAreaPowerNorth'}
        def pose(saved):
            instance = {'matchKind':'exact','prototype':'CMApcNoPower','yaw':math.pi}
            result = resolve(instance,model,defaults,{'components':saved})
            return result,instance
        result,north = pose({'SpriteSetRenderOrder':{'offset':'-0.5,-1.5'}})
        self.assertTrue(result)
        self.assertAlmostEqual(north['apcSpriteOffset'][0],.5)
        self.assertAlmostEqual(north['apcSpriteOffset'][1],1.5)
        self.assertNotIn('apcSpriteOffset',pose({'SpriteSetRenderOrder':{'renderOrder':7}})[1])
        self.assertFalse(pose({'Appearance':{'data':{'changed':True}}})[0])
