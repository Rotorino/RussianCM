import unittest

from author_map_drinkstock import MODEL, OWNERS, PACK, ROOT
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class DrinkStockTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_bottle_and_tea_states(self):
        self.assertEqual(set(self.models),set(OWNERS))
        for owner,(rsi,state) in OWNERS.items():
            if owner == PACK:
                continue
            with self.subTest(owner=owner):
                defaults = dict(Sprite=dict(sprite=ROOT+rsi,state=state,noRot=False))
                self.assertEqual(saved_pose(self.models[owner],defaults,{},normalize_tint),(state,None))

    def test_composite_requires_proven_fill(self):
        model = self.models[PACK]
        names = [f'6-pack-{i}' for i in range(1,7)]
        self.assertEqual(set(model['spriteStates']),set(names))
        sprite = dict(sprite=ROOT+OWNERS[PACK][0],noRot=False,
                      layers=[dict(state=n,map=[n],visible=False) for n in names])
        counter = dict(type='ItemCounter',composite=True,count=dict(tags=['SequoiaBeer']),layerStates=names)
        fill = dict(storagebase=dict(id='RMCDrinkCanSequoiaBeer',amount=6))
        defaults = dict(Sprite=sprite,ItemCounter=counter,Appearance={},Storage={},
                        EntityTableContainerFill=dict(containers=fill))
        self.assertEqual(saved_pose(model,defaults,{},normalize_tint),('6-pack-6',None))
        self.assertIsNone(saved_pose(model,defaults,dict(Storage={}),normalize_tint)[0])
        fill['storagebase']['amount'] = 3
        self.assertIsNone(saved_pose(model,defaults,{},normalize_tint)[0])

    def test_lv624_queens_clear_each_other_away_from_the_pizza_box(self):
        from sheet_pile_placement import apply

        owner = 'RMCDrinkAlcoholVodkaChessBlackQueen'
        model = self.models[owner]
        records = {u:dict(prototype=owner,components=dict(Transform=dict(parent=1))) for u in (28468,28469)}
        defaults = {owner:dict(Sprite=dict(drawdepth='Items'))}
        for order in ((28468,28469),(28469,28468)):
            xs = {28468:83.756096,28469:83.49925}
            items = [dict(id=u,prototype=owner,modelId=model['id'],matchKind='exact',
                          position=[xs[u],104.311424,0],yaw=0) for u in order]
            apply(items,{model['id']:model},{},records,defaults)
            centers = {e['id']:e['position'][0]+e.get('renderOffset',[0,0,0])[0] for e in items}
            self.assertEqual(centers[28468],xs[28468])
            self.assertAlmostEqual(centers[28468]-centers[28469],11/32+.002,places=5)
            for item in items:
                self.assertEqual(item['position'][0],xs[item['id']])
                self.assertEqual(item.get('renderOffset',[0,0,0])[2],0)
