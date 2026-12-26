import math
import unittest

import build_models as bm
import inventory
from scene import normalize_tint, resolve_direction
from ship_camera_states import LAYER, RSI, select
from sprite_states import resolve_scene_pose, timeline


class ShipCameraTests(unittest.TestCase):
    def test_all_colony_frames_contact_the_saved_backing(self):
        from layout import connected_parts
        from ship_camera_states import mount_contact,reverse_camera_depth
        sources=('cmu_map_colony_cameras.yml','garrison_containment_walls.yml','colony_architecture_windows.yml')
        models={m['id']:m for name in sources for m in inventory.load_yaml((bm.WORLD_SOURCE/name).read_bytes())}
        for direction,backing,mask,expected in (
                ('North','CMU3DColonyGlazingBunker',8,-.00625),
                ('North','CMU3DColonyGlazingHangar',12,.06575),
                ('East','CMU3DContainmentEast',None,-.27625)):
            camera=models['CMU3DMapColonyCamera'+direction]
            support=models[backing]['parts']
            if mask is not None:
                support=connected_parts(support,mask)
            for angle in (0,.37):
                facing=angle+(math.pi/2 if direction=='East' else math.pi)
                normal=math.sin(facing),-math.cos(facing)
                distance=1-((9 if direction=='East' else 13)/32+.5-.522)
                delta=[n*distance for n in normal]
                for state in camera['spriteStates'].values():
                    for frame in state['frames']:
                        plate=reverse_camera_depth(frame['parts'],camera['referenceDirection'])
                        travel=mount_contact(plate,angle,support,angle,delta,facing)
                        self.assertAlmostEqual(travel,expected,places=5)
                        after=[d-travel*n for d,n in zip(delta,normal)]
                        self.assertAlmostEqual(mount_contact(plate,angle,support,angle,after,facing),0,places=5)

    def test_each_state_selects_its_native_direction_count(self):
        records = inventory.load_yaml((bm.WORLD_SOURCE/'cmu_map_surveillance_camera.yml').read_bytes())
        library = {m['id']:m for m in records}
        defaults = {'Sprite':{'sprite':RSI,'layers':[{'state':'camera','map':LAYER,'cycle':True}]},
                    'SurveillanceCameraVisuals':{'sprites':{'Active':'camera','Disabled':'camera','InUse':'camera1'}}}
        for state, directions in [('camera',4),('camera1',8)]:
            touched = set()
            saved = {'Sprite':{'layers':[{'state':state,'map':LAYER,'cycle':True}]}}
            for n in range(directions):
                e = dict(id=1,matchKind='exact',yaw=n*math.tau/directions)
                e['modelId'] = select(e,defaults,{'components':saved},library)
                self.assertTrue(resolve_direction(e,library))
                model = library[e['modelId']]
                self.assertTrue(resolve_scene_pose(e,model,defaults,saved,normalize_tint))
                self.assertEqual(e['spriteState'],state)
                self.assertEqual(model['sourceDirections'],directions)
                if state == 'camera':
                    steps = timeline(model, state)
                    self.assertEqual([s['frame'] for s in steps], [f'camera:{n}' for n in (0,1,2,3,4,3,2,1,0)])
                    self.assertAlmostEqual(steps[-1]['time'], 6.4)
                touched.add(model['referenceDirection'])
            self.assertEqual(len(touched),directions)
        self.assertIsNone(select({'matchKind':'exact'},defaults,{'components':{'Appearance':{'data':{'other':1}}}},library))
