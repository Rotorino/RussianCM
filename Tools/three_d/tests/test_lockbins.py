"""Separate lock and door layers on WeYa and hydroponics storage crates."""
import unittest

from author_map_lockbins import MODEL
from crate_lid_placement import fit_medical_crates
from inventory import load_yaml
from placement import part_surface
from wooden_cabinet_states import CRATE_LAYERS, LOCK_BINS, SECURE_LAYERS, resolve_scene_pose


class LockBinsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_lock_source_and_overlay_ownership(self):
        for model in self.models.values():
            layers = [{'state':'base'},*CRATE_LAYERS[1:3],SECURE_LAYERS[2],
                      dict(CRATE_LAYERS[3],offset=LOCK_BINS[model['id']][1])]
            stock = dict(Sprite=dict(sprite=model['referenceRsi'],noRot=True,layers=layers),
                         Lock={},LockVisuals=dict(type='LockVisuals'),
                         EntityStorageVisuals=dict(stateDoorOpen='open',stateDoorClosed='closed'))
            for missing in [None,['AccessReader']]:
                for saved,state in [({},'locked'),(dict(Lock=dict(locked=False)),'unlocked'),
                                    (dict(EntityStorage=dict(open=True)),'open')]:
                    item = dict(matchKind='exact')
                    self.assertTrue(resolve_scene_pose(item,model,stock,saved,missing))
                    self.assertEqual(item['spriteState'],state)
                    frame = model['spriteStates'][state]['frames'][0]
                    self.assertEqual(bool(part_surface(frame,'Lid top')),state!='open')
                    self.assertEqual(sum(bool(p.get('unshaded')) for p in frame['parts']),int(state!='open'))
            for saved,missing in [({},['Lock']),({},['Sprite']),(dict(Sprite={}),None),
                                  (dict(Lock=dict(locked='false')),None),(dict(Weldable={}),None)]:
                self.assertFalse(resolve_scene_pose(dict(matchKind='exact'),model,stock,saved,missing))

    def test_catwalk_and_neighbor(self):
        model = self.models['RMCCrateSecureWeYa']
        records = {i:dict(components=dict(Transform=dict(parent=1))) for i in range(3)}
        for state in ('locked','unlocked','open'):
            cases = [dict(modelId=mid,id=i,position=pos,geometryKey=state,matchKind='exact')
                     for i,(mid,pos) in enumerate([(model['id'],[0,0,0]),('CMU3DPrisonCatwalk',[0,0,0]),
                                                  ('CMU3DMapRMCCrateMini',[-.6409,.15881,0])])]
            poses = {state:model['spriteStates'][state]['frames'][0]['parts']}
            fit_medical_crates(cases,{model['id']:model},poses,records)
            parts = poses[cases[0]['geometryKey']]
            self.assertAlmostEqual(min(p['min'][0] for p in parts),-.3889)
            self.assertAlmostEqual(min(p['min'][2] for p in parts),.037)
