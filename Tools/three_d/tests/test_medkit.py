"""Medical packets and instruments, including toggle artwork."""
import unittest

from author_map_medkit import MODEL, OWNERS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class MedKitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_visible_medical_art(self):
        self.assertEqual(set(self.models), set(OWNERS))
        for owner,(rsi,states) in OWNERS.items():
            sprite = dict(sprite=rsi, drawdepth='Items', noRot=False)
            if owner.startswith('CMScalpelLaser'):
                continue
            sprite['state'] = states[0]
            entity = dict(prototype=owner, matchKind='exact', yaw=.33)
            self.assertTrue(resolve_scene_pose(entity, self.models[owner], dict(Sprite=sprite), {}, normalize_tint), owner)
            self.assertEqual(entity['spriteState'], states[0])

    def test_toggle_layer(self):
        for owner in ('CMScalpelLaserImproved','CMScalpelLaserAdvanced'):
            rsi,(base,on) = OWNERS[owner]
            key = 'enum.ToggleableVisuals.Layer'
            sprite = dict(sprite=rsi, drawdepth='Items', noRot=False, layers=[dict(state=base, map=[key])])
            rules = {'enum.ToggleableVisuals.Enabled':{key:{'true':dict(state=on),'false':dict(state=base)}}}
            defaults = dict(Sprite=sprite, ItemToggle={}, GenericVisualizer=dict(visuals=rules))
            for active in (False,True):
                entity = dict(prototype=owner, matchKind='exact', yaw=.33)
                saved = dict(ItemToggle=dict(activated=active))
                self.assertTrue(resolve_scene_pose(entity, self.models[owner], defaults, saved, normalize_tint),entity)
                self.assertEqual(entity['spriteState'], on if active else base)
                saved['GenericVisualizer'] = {}
                self.assertFalse(resolve_scene_pose(entity, self.models[owner], defaults, saved, normalize_tint))

    def test_packet_pivot(self):
        for owner,offset in [('AU14PacketPillsEmpty','-0.1875,0.09375'), ('AU14PacketPillsEmpty','0.25,0.125'),
                             ('AU14PacketPillsEmpty','0,0.3125'), ('AU14PacketPillsTramadol','0.3125,0.3125'),
                             ('AU14PacketPillsTramadol','0.25,0')]:
            rsi,states = OWNERS[owner]
            sprite = dict(sprite=rsi, state=states[0], drawdepth='Items', noRot=False)
            entity = dict(prototype=owner, matchKind='exact', yaw=.33)
            override = dict(Sprite=dict(type='Sprite', offset=offset))
            self.assertTrue(resolve_scene_pose(entity, self.models[owner], dict(Sprite=sprite), override, normalize_tint))
            self.assertIsNone(entity.get('materialOffset'))
            override['Sprite']['scale'] = '2,2'
            self.assertFalse(resolve_scene_pose(entity, self.models[owner], dict(Sprite=sprite), override, normalize_tint))
