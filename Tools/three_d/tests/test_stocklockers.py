# CMU14
"""Stock storage layers for Solaris and jeep_test."""
import unittest

from author_map_stocklockers import CASES, MODEL, RSI
from inventory import load_yaml
from wooden_cabinet_states import LAYERS, SECURE_LAYERS, resolve_scene_pose


class StockLockerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = load_yaml(MODEL.read_bytes())

    def test_closed_open_and_labels(self):
        self.assertEqual({m['referencePrototype'] for m in self.entries}, set(CASES))
        for model in self.entries:
            owner = model['referencePrototype']
            base, door, steel = CASES[owner]
            layers = [dict(x) for x in (SECURE_LAYERS if steel else LAYERS)]
            layers[0]['state'] = 'generic'
            layers[1]['state'] = 'generic_door'
            defaults = dict(Sprite=dict(sprite=RSI, noRot=True, layers=layers),
                            EntityStorageVisuals=dict(stateBaseClosed=base, stateDoorClosed=door,
                                                      stateDoorOpen=base+'_open'))
            if steel:
                defaults.update(Lock={}, LockVisuals={'type':'LockVisuals'})
            cases = [({}, 'locked' if steel else door), ({'EntityStorage':{'open':True}}, base+'_open'),
                     ({'Sprite':{}}, None), ({'Paintable':{}}, None),
                     ({'ContainerContainer':{'containers':{'paper_label':{'ent':1}}}}, None)]
            if steel:
                cases.append(({'Lock':{'locked':False}}, 'unlocked'))
            for saved, expected in cases:
                item = dict(matchKind='exact')
                ok = resolve_scene_pose(item,model,defaults,saved,None)
                self.assertEqual(ok,expected is not None, (owner,saved,item))
                if ok:
                    self.assertEqual(item['spriteState'],expected)
                    self.assertLessEqual(len(model['spriteStates'][expected]['frames'][0]['parts']),128)
