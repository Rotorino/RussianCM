"""CMU14: a covered binary control keeps its face while the pipe disappears."""
import unittest

from author_map_binary_pumps import MODEL, RSI
from binary_pump_states import OWNERS, compose, resolve
from gas_pipe_network import RSIS
from inventory import load_yaml
from scene import normalize_tint


class BinaryPumpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['id']: m for m in load_yaml(MODEL.read_bytes())}

    def test_exact_owners_and_directional_states(self):
        self.assertCountEqual([ref for m in self.models.values() for ref in m['sourcePrototypes']], OWNERS)
        self.assertEqual(sum(len(s['frames']) for m in self.models.values() for s in m['spriteStates'].values()), 88)
        for model in self.models.values():
            for i, uid in enumerate(model['directionalModels']):
                self.assertEqual(self.models[uid]['referenceDirection'], i)
                self.assertEqual(self.models[uid]['spriteStates'].keys(), model['spriteStates'].keys())

    def test_covered_valve_startup_and_override(self):
        model = self.models['CMU3DMapBinaryManualValveSouth']
        default = dict(GasValve={}, AtmosPipeLayers={}, Sprite=dict(sprite=RSI, visible=False,
            layers=[dict(sprite=RSIS[0], state='pipeStraight', map=['enum.PipeVisualLayers.Pipe']),
                    dict(state='pumpManualValve', map=['enum.SubfloorLayers.FirstLayer','enabled'])]))
        for saved, state in [({}, 'pumpManualValveOn'), ({'GasValve':{'open':False}}, 'pumpManualValve'),
                             ({'Sprite':{'offset':'0,1'}}, None), ({'AtmosPipeLayers':{'pipeLayer':1}}, None)]:
            e = dict(id=7, modelId=model['id'], matchKind='exact', prototype='GasValve', yaw=0)
            applied = resolve(e, model, default, dict(components=saved), None, None, self.models, normalize_tint, False)
            self.assertEqual(applied, state is not None, e)
            self.assertEqual(e.get('spriteState'), state)
            self.assertNotIn('binaryPipe', e)

    def test_near_diagonal_body_and_pipe_agree(self):
        from scene import resolve_direction
        from layout import source_cardinal_turn
        from math import pi
        for yaw in (pi/4-.01, pi/4+.01, 3*pi/4-.01, 3*pi/4+.01):
            e = dict(modelId='CMU3DMapBinaryPressureSouth', yaw=yaw)
            self.assertTrue(resolve_direction(e, self.models))
            self.assertEqual(e['sourceDirection'], (0,2,1,3)[source_cardinal_turn(yaw)])

    def test_pipe_paint_leaves_control_unchanged(self):
        e = dict(binaryTint='#FF0000', binaryPipe=['barrel','collar'])
        lib = {name:dict(parts=[dict(color='#999999')]) for name in e['binaryPipe']}
        parts, key = compose(e, [dict(color='#ABCDEF')], 'face', lib)
        self.assertEqual([p['color'] for p in parts], ['#ABCDEF','#990000','#990000'])
        self.assertIn(e['binaryTint'], key)
