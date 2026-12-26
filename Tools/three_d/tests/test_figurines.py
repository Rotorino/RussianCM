"""Check dropped miniature display states and support planes."""
import unittest

from author_map_figurines import MODEL, OWNERS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class FigurinesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_figures_use_their_own_state(self):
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
            self.assertEqual({part['surfaceAxis'] for part in model['parts']},{'XZ'})
            self.assertEqual(min(float(p['min'].split(',')[2]) for p in model['parts']),0)

    def test_front_toy_uses_file_allocation_order(self):
        from sheet_pile_placement import separate_figurines
        first,second = 'ToyMauler','ToyOdysseus'
        rows = [(90,first,1),(3,second,1),(11,first,2)]
        items = [dict(id=u,prototype=o,modelId=self.models[o]['id'],matchKind='exact',
                      position=[40.5,-89.5,0],yaw=0,renderOffset=[0,0,.862]) for u,o,_ in rows]
        records = {u:dict(prototype=o,components=dict(Transform=dict(parent=g))) for u,o,g in rows}
        defaults = {o:dict(Sprite=dict(drawdepth='Items')) for _,o,_ in rows}
        separate_figurines(items,records,defaults,{v['modelId'] for v in items})
        self.assertEqual([v['renderOffset'][1] for v in items],[.1,-.1,0])
        for item in items:
            self.assertEqual(item['position'],[40.5,-89.5,0])
