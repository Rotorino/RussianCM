"""Same-grid display and dropped-state regressions for the Bosenmori guardian."""
import unittest

from author_map_clanwear import MODEL
from clan_wear_placement import MASK, ROBOT, WALL, apply
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class ClanWearTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = {m['id']:m for m in load_yaml(MODEL.read_bytes())}
        for file,model in [('cmu_map_robot_showcases',ROBOT),('colony_architecture_walls',WALL)]:
            cls.library[model] = next(m for m in load_yaml(MODEL.with_name(file+'.yml').read_bytes()) if m['id']==model)

    def test_display_requires_same_grid_and_position(self):
        for host in (ROBOT,WALL):
            models = [MASK,host]
            if host == ROBOT:
                models += ['CMU3DMapClanWearCMUYautjaHeavyClanArmor','CMU3DMapClanWearCMUYautjaClanGreaves2']
            entries = [dict(id=i+1,prototype=self.library[m]['referencePrototype'],modelId=m,
                            position=[1.5,2.5,0],yaw=0,matchKind='exact') for i,m in enumerate(models)]
            defaults = {e['prototype']:dict(Sprite=dict(drawdepth='Items')) for e in entries}
            records = {e['id']:dict(prototype=e['prototype'],components=dict(Transform=dict(parent=123))) for e in entries}
            records[2]['components']['Transform']['parent'] = 456
            variants = {}
            apply(entries,self.library,variants,records,defaults)
            self.assertFalse(variants)
            records[2]['components']['Transform']['parent'] = 123
            entries[1]['position'][0] += 1
            apply(entries,self.library,variants,records,defaults)
            self.assertFalse(variants)
            entries[1]['position'][0] -= 1
            apply(entries,self.library,variants,records,defaults)
            self.assertEqual(len(variants),len(entries)-1)
            mask = entries[0]
            self.assertEqual(mask['support']['entity'],3 if host==ROBOT else 2)
            for p in variants[mask['geometryKey']]:
                self.assertEqual(p['surfaceAxis'],'XZ')
                self.assertGreater(p['min'][2],.3 if host==ROBOT else 1.3)
                if host==ROBOT:
                    self.assertGreater(p['min'][1],.33)
                else:
                    self.assertLessEqual(p['max'][1],-.48)

    def test_mapper_offsets_use_stock_icon_pivots(self):
        for owner,offset in [('CMUYautjaMaskPred01Ebony','0,-0.3125'),('CMUYautjaHeavyClanArmor','0.25,-0.25'),
                             ('CMUYautjaClanGreaves2','0.125,-0.15625')]:
            model = self.library['CMU3DMapClanWear'+owner]
            defaults = dict(Sprite=dict(sprite=model['referenceRsi'],noRot=False,state='icon'))
            item = dict(prototype=owner,matchKind='exact',yaw=0)
            self.assertTrue(resolve_scene_pose(item,model,defaults,dict(Sprite=dict(offset=offset)),normalize_tint))
            self.assertEqual(item['initializedSpriteOffset'],[0,0])
            self.assertEqual(item['spriteState'],'icon')
