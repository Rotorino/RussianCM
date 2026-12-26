"""Stock stack counts, unpainted auxiliary layer and unsupported appearance fallbacks."""
import unittest

from author_map_sacks import MODEL, OWNERS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class CanvasSacksTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_plain_stack(self):
        self.assertEqual(set(OWNERS),set(self.models))
        for owner,model in self.models.items():
            stack_type = owner.rstrip('0123456789')
            state = 'sandbag_pile' if stack_type=='CMSandbagFull' else 'sandbag_stack'
            sprite = dict(sprite=model['referenceRsi'],layers=[dict(state=state),dict(map=['acided'])])
            defaults = dict(Sprite=sprite,Stack=dict(stackType=stack_type,count=1))
            e = dict(prototype=owner,matchKind='exact',yaw=.3)
            self.assertTrue(resolve_scene_pose(e,model,defaults,dict(Stack=dict(count=3)),normalize_tint))
            self.assertEqual(e['spriteState'],state)
            for saved in (dict(SprayAcided={}),dict(Stack=dict(count=0)),dict(Stack=dict(layerStates=['other']))):
                self.assertFalse(resolve_scene_pose(e,model,defaults,saved,normalize_tint))
            sprite['layers'][1]['state']='paint'
            self.assertFalse(resolve_scene_pose(e,model,defaults,{},normalize_tint))

    def test_saved_sprite_offset_is_client_local(self):
        owner='CMSandbagFull50'
        model=self.models[owner]
        sprite=dict(sprite=model['referenceRsi'],layers=[dict(state='sandbag_pile'),dict(map=['acided'])])
        defaults=dict(Sprite=sprite,Stack=dict(stackType='CMSandbagFull',count=50))
        e=dict(prototype=owner,matchKind='exact',yaw=0)
        saved=dict(Sprite=dict(offset='0.09375,0.34375'))
        self.assertTrue(resolve_scene_pose(e,model,defaults,saved,normalize_tint))
        self.assertEqual(e['initializedSpriteOffset'],[0,0])
        self.assertEqual(saved['Sprite']['offset'],'0.09375,0.34375')
