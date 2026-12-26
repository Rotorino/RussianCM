"""Dropped food keeps the stock layer order and rejects unsupported content changes."""
import unittest

from author_map_stationfood import BOX, MODEL, OWNERS, printed_layers
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class StationFoodTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_egg_counter_states(self):
        model = self.models[BOX]
        rsi,states = OWNERS[BOX]
        names = [f'box{i}' for i in range(1,13)]
        self.assertEqual(set(model['spriteStates']),{'box-closed','box-open',*names})
        for i,name in enumerate(names):
            self.assertEqual(printed_layers(BOX,name),('box-open',*names[:i+1]))
        layers = [dict(state='box-closed',map=['closeLayer']),dict(state='box-open',map=['openLayer'],visible=False),
                  *[dict(state=n,map=[n],visible=False) for n in names]]
        defaults = dict(Sprite=dict(sprite=rsi,state='box-closed',noRot=False,layers=layers),
                        Appearance={},Storage=dict(type='Storage'),
                        ItemCounter=dict(type='ItemCounter',count=dict(tags=['Egg']),composite=True,layerStates=names))
        self.assertEqual(saved_pose(model,defaults,{},normalize_tint),('box-closed',None))
        self.assertIsNone(saved_pose(model,defaults,dict(Storage={}),normalize_tint)[0])
        defaults['Storage']['hideStackVisualsWhenClosed'] = False
        self.assertIsNone(saved_pose(model,defaults,{},normalize_tint)[0])

    def test_bowls_and_tinted_cutlet(self):
        self.assertEqual(set(OWNERS),set(self.models))
        for owner,(rsi,states) in OWNERS.items():
            if len(states)!=2:
                continue
            with self.subTest(owner=owner):
                layers = [dict(state=s) for s in states]
                if owner=='FoodMeatBearCutletCooked':
                    layers[1]['color'] = 'brown'
                defs = dict(Sprite=dict(sprite=rsi,noRot=False,layers=layers))
                model = self.models[owner]
                self.assertEqual(saved_pose(model,defs,{},normalize_tint),(states[0],None))
                layers[1]['color'] = 'red'
                self.assertIsNone(saved_pose(model,defs,{},normalize_tint)[0])
                layers.pop()
                self.assertIsNone(saved_pose(model,defs,{},normalize_tint)[0])

    def test_skewer_needs_empty_sequence(self):
        model = self.models['FoodKebabSkewer']
        layers = [dict(state='skewer'),dict(map=['foodSequenceLayers'])]
        defs = dict(Sprite=dict(sprite=model['referenceRsi'],noRot=False,layers=layers),
                    FoodSequenceStartPoint=dict(key='Skewer'))
        self.assertEqual(saved_pose(model,defs,{},normalize_tint),('skewer',None))
        self.assertIsNone(saved_pose(model,defs,dict(FoodSequenceStartPoint={}),normalize_tint)[0])

    def test_lv624_discarded_bowl_contacts_sack_after_barrel_clearance(self):
        from sheet_pile_placement import apply

        b = self.models['FoodBowlBigTrash']
        trash = next(m for m in load_yaml((MODEL.parent/'garrison_machinery_debris.yml').read_bytes())
                     if m['id']=='CMU3DDecorFloorTrashbags6')
        barrel = next(m for m in load_yaml((MODEL.parent/'garrison_supplies.yml').read_bytes())
                      if m['id']=='CMU3DRMCBarrelYellow')
        wall = next(m for m in load_yaml((MODEL.parent/'garrison_models.yml').read_bytes())
                    if m['id']=='CMU3DHybrisaWall')
        saved = [(26144,'FoodBowlBigTrash',b,17.49765,-65.11338),
                 (25952,'DecorFloorTrashbags6',trash,17.5,-64.5),
                 (26513,'RMCBarrelYellow',barrel,18.013275,-65.26963),
                 (31410,'RMCWallHybrisa',wall,16.5,-65.5)]
        library = {m['id']:m for m in [b,trash,barrel,wall]}
        items = [dict(id=i,prototype=o,modelId=m['id'],matchKind='exact',position=[x,y,0],yaw=0)
                 for i,o,m,x,y in saved]
        records = {i:dict(prototype=o,components=dict(Transform=dict(parent=1))) for i,o,*_ in saved}
        defaults = {o:dict(Sprite={}) for _,o,*_ in saved}
        apply(items,library,{},records,defaults)
        self.assertEqual(items[0]['support']['entity'],25952)
        self.assertAlmostEqual(items[0]['renderOffset'][2],.4475)
        self.assertEqual(items[0]['position'],[17.49765,-65.11338,0])
        records[25952]['components']['Transform']['parent'] = 2
        items[0].pop('renderOffset')
        items[0].pop('support')
        apply(items,library,{},records,defaults)
        self.assertNotIn('support',items[0])
