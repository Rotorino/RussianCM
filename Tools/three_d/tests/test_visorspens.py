"""Check dropped eye protection and pen states and support planes."""
import unittest

from author_map_visorspens import MODEL, OWNERS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class VisorsPensTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_loose_items_use_their_own_state(self):
        self.assertEqual(set(self.models),set(OWNERS))
        for owner,model in self.models.items():
            rsi,(state,) = OWNERS[owner]
            defs = dict(Sprite=dict(sprite=rsi,noRot=False,state=state))
            item = dict(prototype=owner,matchKind='exact',yaw=1.25)
            self.assertTrue(resolve_scene_pose(item,model,defs,{},normalize_tint))
            self.assertEqual(item['spriteState'],state)

            self.assertTrue(model['useEntityRotation'])
            self.assertEqual(model['sourcePrototypes'],[owner])
            self.assertEqual(model['placement'],'surface')
            self.assertGreaterEqual(len({float(p['max'].split(',')[2]) for p in model['parts']}),4)
            self.assertEqual(min(float(p['min'].split(',')[2]) for p in model['parts']),0)

    def test_only_complete_displays_are_split(self):
        from sheet_pile_placement import separate_visor_pairs
        helmet = 'CMU3DRiotHelmetCloud'
        visor = 'CMU3DMapVisorsPensAU14HelmetGarbRiotVisor'
        models = {21:helmet,26:helmet,176:visor,186:visor}
        records = {u:dict(prototype=m,components=dict(Transform=dict(parent=1))) for u,m in models.items()}
        items = [dict(id=u,prototype=m,modelId=m,matchKind='exact',position=[-104.5,-129.5,0],yaw=0)
                 for u,m in models.items()]
        separate_visor_pairs(items[:3],records)
        self.assertFalse(any('renderOffset' in item for item in items))
        records[186]['components']['Transform']['parent'] = 2
        separate_visor_pairs(items,records)
        self.assertFalse(any('renderOffset' in item for item in items))
        records[186]['components']['Transform']['parent'] = 1
        separate_visor_pairs(items,records)
        self.assertEqual([v['renderOffset'][0] for v in items],[-.236,.236,-.236,.236])
        self.assertTrue(all(v['position']==[-104.5,-129.5,0] for v in items))

    def test_centered_visor_rests_on_the_pitched_shell(self):
        from sheet_pile_placement import apply
        helmet = next(m for m in load_yaml((MODEL.parent/'garrison_equipment_cloud.yml').read_bytes())
                      if m['id']=='CMU3DRiotHelmetCloud')
        visor = self.models['AU14HelmetGarbRiotVisor']
        library = {m['id']:m for m in (helmet,visor)}
        items = [dict(id=u,prototype=o,modelId=m['id'],matchKind='exact',position=[0,0,0],yaw=0)
                 for u,o,m in [(21,'ArmorHelmetRiot',helmet),(176,'AU14HelmetGarbRiotVisor',visor)]]
        records = {e['id']:dict(prototype=e['prototype'],components=dict(Transform=dict(parent=1))) for e in items}
        defaults = {e['prototype']:dict(Sprite=dict(drawdepth='Items')) for e in items}
        apply(items,library,{},records,defaults)
        self.assertEqual(items[1]['support']['entity'],21)
        self.assertAlmostEqual(items[1]['renderOffset'][2],.3098,places=5)
