"""Empty surgical tray and refusal of unknown storage layers."""
import unittest

from author_map_tray import BASE, MODEL, RSI
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class TrayTest(unittest.TestCase):
    def test_empty_layers(self):
        model, = load_yaml(MODEL.read_bytes())
        layers = [dict(state=BASE), dict(state='surgical_tray_cover', map=['cover']),
                  dict(state='surgical_tray_empty', map=['empty'])]
        source = dict(Sprite=dict(sprite=RSI, layers=layers, noRot=False), Storage={},
                      CMStorageVisualizer=dict(type='CMStorageVisualizer', storageClosed='empty', storageOpen='cover'))
        self.assertEqual(saved_pose(model, source, dict(Transform={}), normalize_tint), (BASE, None))
        for component in ('ContainerContainer', 'Storage', 'Appearance', 'Sprite'):
            self.assertIsNone(saved_pose(model, source, {component: {}}, normalize_tint)[0])
        self.assertEqual(set(model['spriteStates']), {s['state'] for s in layers})
        self.assertTrue({'Side lip', 'Well', 'Back lip', 'Front lip'} <= {p['label'] for p in model['parts']})
