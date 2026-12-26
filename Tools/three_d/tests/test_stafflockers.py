"""Department lockers retain stock storage and lock layers."""
import unittest

from author_map_stafflockers import MODEL, STAFF
from inventory import load_yaml
from wooden_cabinet_states import MODELS, SECURE_LAYERS, resolve_scene_pose


class StaffLockersTest(unittest.TestCase):
    def test_stock_layers_and_override_fallback(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual({m['id'] for m in models},set(STAFF))
        self.assertEqual(len(models),7)
        for model in models:
            with self.subTest(model=model['id']):
                rsi = STAFF[model['id']]
                self.assertIn(model['id'],MODELS)
                self.assertEqual(rsi,model['referenceRsi'])
                self.assertEqual(model['sourcePrototypes'],[model['referencePrototype']])
                source = dict(Sprite=dict(type='Sprite',sprite=rsi,noRot=True,layers=SECURE_LAYERS),
                              Lock={},LockVisuals=dict(type='LockVisuals'),
                              EntityStorageVisuals=dict(stateBaseClosed='base',stateDoorClosed='closed',
                                                        stateDoorOpen='open'))
                for saved,state in [({},'locked'),(dict(Lock=dict(locked=False)),'unlocked'),
                                    (dict(EntityStorage=dict(open=True)),'open')]:
                    instance = dict(matchKind='exact')
                    self.assertTrue(resolve_scene_pose(instance,model,source,saved,False))
                    self.assertEqual(instance['spriteState'],state)
                    parts = model['spriteStates'][state]['frames'][0]['parts']
                    self.assertEqual(any(p['label']=='Open door' for p in parts),state=='open')
                    self.assertEqual(sum(p.get('unshaded',False) for p in parts),
                                     int(state!='open' and not rsi.endswith('/safe.rsi')))
                for override in (dict(Sprite=dict(state='other')),dict(Weldable=dict(welded=True)),
                                 dict(ContainerContainer=dict(containers=dict(paper_label=dict(ent=7))))):
                    self.assertFalse(resolve_scene_pose(dict(matchKind='exact'),model,source,override,False))

    def test_captured_close_keeps_lock_state(self):
        import hashlib
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from scene import apply_round_start_storage
        with TemporaryDirectory() as folder:
            path = Path(folder)/'map.yml'
            path.write_bytes(b'fixture')
            sample = dict(sha256=hashlib.sha256(b'fixture').hexdigest(),released=[],
                          stored=[dict(host=30685,hostPrototype='RMCLockerResearchDirector',
                                       uid=30327,prototype='RMCIntelRetrieveHealthAnalyzer')])
            storage = dict(EntityStorage=dict(open=True),Lock=dict(locked=False))
            records = {30685:dict(prototype='RMCLockerResearchDirector',components=storage),
                       30327:dict(prototype='RMCIntelRetrieveHealthAnalyzer',components={})}
            self.assertTrue(storage['EntityStorage']['open'])
            apply_round_start_storage(path,'map.yml',records,dict(maps={'map.yml':sample}))
            self.assertFalse(storage['EntityStorage']['open'])
            self.assertFalse(storage['Lock']['locked'])
            self.assertEqual(storage['ContainerContainer']['containers']['entity_storage']['ents'],[30327])
