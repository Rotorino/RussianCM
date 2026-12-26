"""Empty dropper, and the shared counter clearance."""
import unittest

from author_map_counterpeers import GLASS, MODEL
from inventory import load_yaml
from scene import normalize_tint
from sheet_pile_placement import clear_grinder_trays
from sprite_states import saved_pose


class CounterPeersTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library={m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def test_dropper_empty_only(self):
        model=self.library['CMU3DMapShipGlassDropper']
        sprite=dict(sprite=GLASS,layers=[dict(state='dropper'),
                    dict(state='dropper1',map=['enum.SolutionContainerLayers.Fill'],visible=False)])
        defaults=dict(Sprite=sprite,Solution=dict(id='injector',solution=dict(maxVol=15)),
                      SolutionContainerVisuals=dict(maxFillLevels=1,fillBaseName='dropper'))
        self.assertEqual(saved_pose(model,defaults,{},normalize_tint),('dropper',None))
        self.assertIsNone(saved_pose(model,defaults,{'Solution':{}},normalize_tint)[0])
        sprite['layers'][1]['visible']=True
        self.assertIsNone(saved_pose(model,defaults,{},normalize_tint)[0])

    def test_counter_clearance(self):
        for parent,support,yaw,dy,expected in [(1,7,0,.17687,.125),(2,7,0,.17687,0),
                (1,8,0,.17687,0),(1,7,1.57,.17687,0),(1,7,0,.28,0),(1,None,0,.17687,0)]:
            grinder=dict(id=1,modelId='CMU3DMapShipGrinderLarge',position=[0,0,0],matchKind='exact',
                         renderOffset=[0,0,.862],support={'entity':7})
            pipette=dict(id=2,modelId='CMU3DMapShipGlassDropper',position=[.003965,-dy,0],matchKind='exact',
                         yaw=yaw,support={'entity':support} if support else None)
            records={1:dict(components=dict(Transform=dict(parent=1))),
                     2:dict(components=dict(Transform=dict(parent=parent)))}
            clear_grinder_trays([grinder,pipette],records)
            self.assertEqual(grinder['renderOffset'],[0,expected,.862])
            self.assertEqual(grinder['position'],[0,0,0])
            self.assertNotIn('renderOffset',pipette)
