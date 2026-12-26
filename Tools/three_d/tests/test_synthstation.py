"""Synthetic maintenance station status and charge."""
import unittest

from author_map_synthstation import CHARGE, MODEL, RSI, STATUS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class SynthStationTest(unittest.TestCase):
    def test_initial_and_animated_layers(self):
        model, = load_yaml(MODEL.read_bytes())
        body = 'enum.RMCSyntheticMaintenanceStationLayers.Base'
        light = 'enum.RMCSyntheticMaintenanceStationLayers.Charge'
        rules = {
            'enum.RMCSyntheticMaintenanceStationVisuals.Status': {body: dict(Off=dict(state='borgcharger2'))},
            'enum.RMCSyntheticMaintenanceStationVisuals.Charge': {light: dict(Full=dict(state='statn_c100'))},
        }
        source = dict(Sprite=dict(sprite=RSI, noRot=True,
                                  layers=[dict(state='borgcharger0', map=[body]),
                                          dict(state='statn_c100', shader='unshaded', map=[light])]),
                      RMCSyntheticMaintenanceStation=dict(type='RMCSyntheticMaintenanceStation'),
                      ApcPowerReceiver=dict(needsPower=True), GenericVisualizer=dict(visuals=rules))
        self.assertEqual(saved_pose(model, source, {}, normalize_tint), ('borgcharger2', None))
        for changed in ('RMCSyntheticMaintenanceStation', 'ApcPowerReceiver', 'ContainerContainer', 'Appearance'):
            self.assertIsNone(saved_pose(model, source, {changed: {}}, normalize_tint)[0])
        poses = model['spriteStates']
        self.assertEqual(set(poses), set(STATUS + CHARGE))
        self.assertEqual(poses['borgcharger1']['delays'], [1]*4)
        self.assertEqual(poses['borgcharger2']['delays'], [2]*2)
        self.assertEqual(poses['statn_c0']['delays'], [5]*2)
        for pose in poses.values():
            for frame in pose['frames']:
                self.assertEqual(frame['parts'][-1]['label'], 'Charge indicator')
                self.assertTrue(frame['parts'][-1]['unshaded'])
