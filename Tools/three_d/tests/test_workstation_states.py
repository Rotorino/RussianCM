import math
import unittest
from copy import deepcopy

import build_models as bm
from cryo_window_placement import URANIUM, apply
from inventory import load_yaml
from placement import vector
from scene import normalize_tint
from sprite_states import saved_pose
from workstation_states import BINDINGS, LAYER_MAPS, RSI


class WorkstationTest(unittest.TestCase):
    def test_power_and_cover_require_stock_layers(self):
        models = load_yaml((bm.WORLD_SOURCE / 'cmu_map_workstations.yml').read_bytes())
        self.assertEqual(len(models), 120)
        self.assertEqual({p for m in models for p in m['sourcePrototypes']}, set(BINDINGS))
        for model in models:
            owner = model['referencePrototype']
            screen, keys = BINDINGS[owner]
            states = ('computer', 'generic_keyboard', screen, keys, 'generic_panel_open')
            layers = [dict(state=s, map=[name]) for s, name in zip(states, LAYER_MAPS, strict=True)]
            lit = dict(visible=True, shader='unshaded')
            dark = dict(visible=True) if owner == 'ComputerSalvageExpedition' else dict(visible=True, shader='shaded')
            power = dict(computerLayerScreen={True:lit, False:dict(visible=False)}, computerLayerKeys={True:lit, False:dark})
            defaults = dict(Sprite=dict(sprite=RSI, layers=layers), WiresPanel={}, WiresVisuals={},
                            GenericVisualizer=dict(visuals={'enum.ComputerVisuals.Powered':power}))
            self.assertEqual(saved_pose(model, defaults, {}, normalize_tint), (screen, None))
            for saved in (dict(WiresPanel=dict(open=True)), dict(ApcPowerReceiver={}),
                          dict(Appearance=dict(data=dict(power=False)))):
                self.assertIsNone(saved_pose(model, defaults, saved, normalize_tint)[0])
            for i in range(5):
                altered = deepcopy(layers)
                altered[i]['state'] = 'modified'
                self.assertIsNone(saved_pose(model, defaults, dict(Sprite=dict(layers=altered)), normalize_tint)[0])

    def test_shared_window_uses_local_depth_and_same_parent(self):
        sheet = bm.WORLD_SOURCE / 'colony_architecture_edge_windows.yml'
        glass = next(m for m in load_yaml(sheet.read_bytes()) if m['id'] == URANIUM)
        desk = dict(id=749, modelId='CMU3DMapWorkstationRdcompSouth', matchKind='exact', position=[.5,.5,0], yaw=0)
        for degrees in (-90, 90, 180):
            window = dict(id=748, modelId=URANIUM, matchKind='exact', position=desk['position'], yaw=math.radians(degrees))
            records = {uid:dict(components=dict(Transform=dict(parent=uid))) for uid in (748,749)}
            variants = {}
            apply([window,desk], {URANIUM:glass}, records, variants)
            self.assertNotIn('geometryKey', window)
            records[749]['components']['Transform']['parent'] = 748
            apply([window,desk], {URANIUM:glass}, records, variants)
            if degrees == 180:
                self.assertNotIn('geometryKey', window)
                continue
            for p, q in zip(glass['parts'], variants[window['geometryKey']], strict=True):
                for bound in ('min','max'):
                    self.assertEqual(vector(p[bound])[::2], tuple(q[bound][::2]))
                self.assertGreaterEqual(q['min'][1], -.5)
                self.assertLess(q['min'][1], q['max'][1])
                self.assertLessEqual(q['max'][1], -14/32-.002)
