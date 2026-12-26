"""Check the default two-layer cabinet without treating a stopped motor as powered."""
from pathlib import Path
import unittest

from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class ShipCoreAppearanceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        world = Path(__file__).resolve().parents[3] / 'Content.CMU/Resources/ThreeD/Prototypes/World'
        cls.cores = [row for row in load_yaml((world / 'colony_architecture_ship_cores.yml').read_bytes())
                     if row['type'] == 'cmu3DModel' and row['id'] in ('CMU3DShipAresCabinet', 'CMU3DShipApolloCabinet')]

    def test_unmodified_cabinets_use_display_layer(self):
        self.assertEqual(len(self.cores), 2)
        for core in self.cores:
            with self.subTest(model=core['id']):
                defaults = dict(Sprite=dict(sprite=core['referenceRsi'],
                    noRot=not core['sourceSpriteRotates'], offset=core['sourceSpriteOffset'],
                    layers=[dict(state='hydra-off'), dict(state='hydra', map=['enum.PowerDeviceVisualLayers.Powered'])]))
                state, reason = saved_pose(core, defaults, {'Transform': {}}, normalize_tint)
                self.assertEqual(state, 'hydra', reason)
                defaults['Sprite']['layers'].pop()
                state, reason = saved_pose(core, defaults, {}, normalize_tint)
                self.assertIsNone(state)
                self.assertTrue(reason)
