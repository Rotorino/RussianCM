# CMU14 - saved fixture artwork and contact validation.
"""Stock storage layers for Tartarus, Bosenmori and Hybrisa."""
import unittest

from author_map_steelclosets import CASES, MODEL, RSI
from inventory import load_yaml
from wooden_cabinet_states import LAYERS, SECURE_LAYERS, resolve_scene_pose, seat_steel_lockers


class SteelClosetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = load_yaml(MODEL.read_bytes())

    def test_closed_open_and_labels(self):
        self.assertEqual({m['referencePrototype'] for m in self.entries}, set(CASES))
        for model in self.entries:
            owner = model['referencePrototype']
            steel = owner == 'LockerSteel'
            base, door = CASES[owner]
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

    def test_same_grid_grille_only(self):
        pump = 'CMU3DFloorVentPumpWest'
        library = {pump:dict(parts=[dict(min=[-.2,-.2,0],max=[.2,.2,.096])])}
        for parent in (1,2):
            locker = dict(id=8262,matchKind='exact',modelId='CMU3DMapSteelClosetLockerSteel',position=[0,0,0])
            vent = dict(id=5594,matchKind='exact',modelId=pump,position=[0,0,0])
            records = {k:dict(components=dict(Transform=dict(parent=g))) for k,g in ((8262,1),(5594,parent))}
            seat_steel_lockers([locker,vent],records,library)
            self.assertEqual(locker.get('renderOffset'), [0,0,.098] if parent==1 else None)
