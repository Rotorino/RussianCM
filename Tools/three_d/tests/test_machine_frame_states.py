import unittest

import build_models as bm
from inventory import component_map, load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class MachineFrameStatesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames = {model['referencePrototype']:model for model in
                      load_yaml((bm.WORLD_SOURCE/'cmu_map_machine_frames.yml').read_bytes())}

    def test_numeric_state_and_cardinal_snapping(self):
        model = self.frames['RMCComputerFrameUnfinished']
        defaults = {'Sprite':{'state':0, 'sprite':model['referenceRsi'], 'snapCardinals':True}}
        self.assertEqual(saved_pose(model, defaults, {}, normalize_tint), ('0',None))
        self.assertIsNone(saved_pose(model, defaults, {'Sprite':{'snapCardinals':False}}, normalize_tint)[0])

    def test_saved_standard_frame_runs_the_construction_node_appearance(self):
        path = bm.ROOT/'Resources/Prototypes/Entities/Structures/Machines/Computers/frame.yml'
        defaults = component_map(next(p for p in load_yaml(path.read_bytes()) if p['id'] == 'ComputerFrame'))
        defaults['Construction'] = {'graph':'Computer','node':'frameUnsecured'}
        model = self.frames['ComputerFrame']
        for i, node in enumerate(('frameUnsecured','boardUnsecured','missingWires','monitorMissing','monitorUnsecured')):
            self.assertEqual(saved_pose(model, defaults, {'Construction':{'node':node}}, normalize_tint),
                             (str(i),None))
        self.assertIsNone(saved_pose(model, defaults, {'Construction':{'graph':'foreign'}}, normalize_tint)[0])
