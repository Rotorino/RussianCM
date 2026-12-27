"""Colony compact vehicle art and physical support tests."""
import math
import unittest

from author_map_mono_supron import MODEL, OWNER, PREFIX, VEHICLES, RSI
from inventory import load_yaml
from placement import vector
from scene import normalize_tint
from sheet_pile_placement import align_compact_cars, apply
from sprite_states import saved_pose


class MonoSupronTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def test_source_poses(self):
        self.assertEqual(len(self.models),32)
        for suffix,state in VEHICLES.items():
            m = self.models[PREFIX+suffix]
            self.assertEqual(m['sourcePrototypes'],[OWNER+suffix])
            raised = suffix.endswith('Offset')
            sprite = dict(sprite=RSI,state=state,offset='0.5,0.8' if raised else '0.5, 0.5')
            self.assertEqual(saved_pose(m,dict(Sprite=sprite),{},normalize_tint),(state,None))
            self.assertEqual(vector(m['groundOffset']),(.5,.3 if raised else 0))
            self.assertTrue(m['rotateGroundOffset'])
            self.assertEqual(sum(p['label']=='Tire' for p in m['parts']),0 if 'shell' in state else 4)
            self.assertLessEqual(len(m['parts']),128)

    def test_compact_lane_is_local_to_grid(self):
        car = dict(id=1,matchKind='exact',modelId=PREFIX+'Purple',position=[-.5,0,0],renderOffset=[.5,0,0],yaw=0)
        legacy = dict(id=2,matchKind='exact',modelId='CMU3DRMCPropVehicleMonoSupronBlack',
                      position=[-.5,-1,0],renderOffset=[.5,.25,0],yaw=0)
        records = {i:dict(components=dict(Transform=dict(parent=i))) for i in (1,2)}
        align_compact_cars([car,legacy],self.models,records)
        self.assertEqual(car['renderOffset'],[.5,0,0])
        records[2]['components']['Transform']['parent'] = 1
        align_compact_cars([car,legacy],self.models,records)
        self.assertEqual(car['renderOffset'],[.5,.25,0])
        self.assertEqual(car['position'],[-.5,0,0])

    def test_workshop_stool_preserves_occupied_transform(self):
        car = dict(id=1,matchKind='exact',modelId=PREFIX+'LightBlueDestroyed',position=[-.5,0,0],
                   renderOffset=[.5,0,0],yaw=0)
        stool = dict(id=2,matchKind='exact',modelId='CMU3DStool',position=[-.65,-.18,0],yaw=0)
        records = {i:dict(components=dict(Transform=dict(parent=1)))for i in (1,2)}
        models = {**self.models,'CMU3DStool':dict(parts=[dict(max=[.3,.3,.6])])}
        records[2]['componentTypes'] = ['Transform','Strap']
        align_compact_cars([car,stool],models,records)
        self.assertNotIn('renderOffset',stool)
        records[2]['componentTypes'] = ['Transform']
        align_compact_cars([car,stool],models,records)
        self.assertAlmostEqual(stool['renderOffset'][1],-.584)
        self.assertEqual(stool['position'],[-.65,-.18,0])

    def test_far_edge_of_two_tile_car(self):
        # The left clamp is two floor cells from the car's corrected center.
        name = PREFIX+'RedOffset'
        floor = 'CMU3DPlatformStrataThree'
        lib = {name:self.models[name],floor:dict(parts=[dict(label='clamp',min=[-.46,-.527,0],max=[-.38,-.33,.4])])}
        items = [dict(id=1,modelId=name,prototype=OWNER+'RedOffset',position=[-133.5,-104.5,0],
                      renderOffset=[.5,.55,0],yaw=0,matchKind='exact'),
                 dict(id=2,modelId=floor,prototype='RMCPlatformStrataThree',position=[-134.5,-103.5,0],
                      yaw=math.pi/2,matchKind='exact')]
        records = {e['id']:dict(prototype=e['prototype'],components=dict(Transform=dict(parent=1)))for e in items}
        apply(items,lib,{},records,{e['prototype']:dict(Sprite={}) for e in items})
        self.assertAlmostEqual(items[0]['renderOffset'][2],.4-.1875+.002)
        self.assertEqual(items[0]['support']['entity'],2)
