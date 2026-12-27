import unittest

import build_models as bm
import inventory
from scene import normalize_tint
from sprite_states import saved_pose


class ColMarTechVendorTests(unittest.TestCase):
    def test_stock_and_shutter_layers(self):
        models = inventory.load_yaml((bm.WORLD_SOURCE/'cmu_map_colmartech_vendors.yml').read_bytes())
        for model in models:
            base = {'state':'off','map':['enum.VendingMachineVisualLayers.Base']}
            display = {'map':['enum.VendingMachineVisualLayers.BaseUnshaded','rmc_flick_animation']}
            sprite = {'sprite':model['referenceRsi']}
            for state in model['spriteStates']:
                if model['id'] == 'CMU3DMapCashPreparedMeals':
                    layers = [{'state':'base'}]
                else:
                    layers = [base,{**display,'state':'base' if state=='off' else state,'visible':state!='off'}]
                selected, reason = saved_pose(model,{'Sprite':{**sprite,'layers':layers}},{},normalize_tint)
                self.assertEqual(selected,state,reason)
            for override in ([base,{**display,'state':'broken'}], [base,{**display,'state':'base'},{'state':'panel'}]):
                selected, _ = saved_pose(model,{'Sprite':{**sprite,'layers':override}},{},normalize_tint)
                self.assertIsNone(selected)
