"""Hunter Ship material counts, display offsets and shared pivots."""
import unittest

from author_map_hunter_materials import MODEL, PROTOTYPES
from author_map_hunter_sandstone import MODEL as SANDSTONE, STATES, OWNER
from sheet_pile_placement import apply
from inventory import component_map, load_yaml
from placement import vector
from scene import normalize_tint
from sprite_states import saved_pose


class HunterMaterialTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}
        cls.rows = {e['id']:e for e in load_yaml(PROTOTYPES.read_bytes()) if e.get('type')=='entity'}

    def test_material_variants_keep_pinned_sprite_and_tint(self):
        self.assertEqual(len(self.models),27)
        for owner,m in self.models.items():
            with self.subTest(owner=owner):
                row = self.rows[owner]
                sprite = {**component_map(self.rows.get(row['parent'],{})).get('Sprite',{}), **component_map(row).get('Sprite',{})}
                self.assertEqual(m['sourcePrototypes'],[owner])
                self.assertEqual(m['referenceRsi'],sprite['sprite'])
                self.assertEqual(m['referenceTint'],sprite['layers'][0].get('color','#FFFFFF'))
                self.assertEqual(vector(m['groundOffset']),
                                 tuple(round(x*32)/32 for x in vector(sprite.get('offset','0,0'))))
                self.assertEqual(saved_pose(m,dict(Sprite=sprite),{},normalize_tint),(m['referenceState'],None))
                other = dict(sprite, layers=[dict(state=m['referenceState'],color='#008080')])
                self.assertIsNone(saved_pose(m,dict(Sprite=other),{},normalize_tint)[0])

    def test_shelf_models_keep_original_owners(self):
        shelf = MODEL.with_name('colony_architecture_hunter_shelf_equipment.yml')
        mounted = {p for m in load_yaml(shelf.read_bytes()) for p in m.get('sourcePrototypes',[])}
        self.assertTrue(mounted.isdisjoint(self.models))

    def test_static_layer_list_and_override(self):
        model = self.models['CMUHunterShipPlacedSheetSteel10SheetMetalSouthOffset2x2']
        state = model['referenceState']
        sprite = dict(sprite=model['referenceRsi'],offset=model['sourceSpriteOffset'],noRot=True,
                      enableOverrideDir=True,overrideDir='South',layers=[dict(state=state,map=['base'])])
        defaults = dict(Sprite=sprite, Stack=dict(stackType='CMSteel',layerStates=[state]*3,baseLayer='base'))
        for n in (1,15,50):
            self.assertEqual(saved_pose(model,defaults,dict(Stack=dict(count=n)),normalize_tint),(state,None))
        self.assertIsNone(saved_pose(model,defaults,dict(Stack=dict(layerStates=['changed'])),normalize_tint)[0])

    def test_runed_stack_levels_and_shared_pivots(self):
        model, = load_yaml(SANDSTONE.read_bytes())
        defaults = dict(Sprite=dict(sprite=model['referenceRsi'],state='runed_4',
                                    layers=[dict(state='runed_4',map=['base'])],drawdepth='Items'),
                        Appearance={},Stack=dict(stackType='CMURunedSandstone',count=50,baseLayer='base',
                                                 layerStates=list(STATES)))
        for n in range(1,51):
            expected = STATES[min(3,n*4//50)]
            self.assertEqual(saved_pose(model,defaults,dict(Stack=dict(count=n)),normalize_tint),(expected,None))
        items = [dict(id=u,prototype=OWNER,modelId=model['id'],matchKind='exact',
                      position=[75.5,64.5,0],renderOffset=[0,0,.862],yaw=0) for u in range(206158,206185)]
        records = {e['id']:dict(prototype=OWNER,components={'Transform':{'parent':200002}})for e in items}
        apply(items,{model['id']:model},{},records,{OWNER:defaults})
        self.assertEqual([e['renderOffset'][:2] for e in items],[[0,0]]*27)
        self.assertEqual([e['renderOffset'][2] for e in items],[round(.862+.052*i,6)for i in range(27)])
