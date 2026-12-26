# CMU14 - saved fixture artwork and contact validation.
"""Source stack phases and the two edge clearances on Jeep."""
import unittest

from author_map_supplycloth import ART, MODEL, PROFILES
from inventory import load_yaml
from stack_states import saved_threshold_state


class SupplyStackTest(unittest.TestCase):
    def test_default_count_and_thresholds(self):
        for model in load_yaml(MODEL.read_bytes()):
            owner=model['referencePrototype']
            prefix=PROFILES[owner]
            states=[prefix,prefix+'_2',prefix+'_3']
            layer=dict(map=['base'],state='cotton_3' if prefix=='bones' else model['referenceState'])
            defaults=dict(Sprite=dict(sprite=ART,layers=[layer]),Appearance={},
                          Stack=dict(baseLayer='base',stackType=owner[8:],layerStates=states))
            for count,index in ((1,0),(9,0),(10,1),(19,1),(20,2),(30,2),(None,2)):
                saved={} if count is None else dict(Stack=dict(count=count))
                self.assertEqual(saved_threshold_state(defaults,saved,layer,model['spriteStates']),(states[index],None))
            for stack in (dict(count=0),dict(count=-1),dict(maxCountOverride=10),dict(baseLayer='other')):
                self.assertIsNone(saved_threshold_state(defaults,dict(Stack=stack),layer,model['spriteStates'])[0])

    def test_no_atlas_allocation(self):
        for model in load_yaml(MODEL.read_bytes()):
            for state in model['spriteStates'].values():
                parts=state['frames'][0]['parts']
                self.assertLessEqual(len(parts),128)
                self.assertFalse(any('surface' in p for p in parts))
