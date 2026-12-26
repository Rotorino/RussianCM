# CMU14 - saved fixture artwork and contact validation.
"""Initialized stock contents and unsupported overrides for dropped accessories."""
import unittest
from author_map_pocketgoods import MODEL, COLORS, PAINT
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose, resolve_scene_pose


class SmallGoodsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library={p:m for m in load_yaml(MODEL.read_bytes()) for p in m['sourcePrototypes']}

    def test_stock_carton(self):
        model=self.library['RMCCrayonBox']
        defaults=dict(Sprite=dict(sprite=PAINT,state='crayonbox'),
                      ItemMapper=dict(mapLayers={c:dict(whitelist=dict(tags=['Crayon'+c.title()])) for c in COLORS}),
                      StorageFill=dict(contents=[dict(id='RMCCrayon'+c.title()) for c in COLORS]))
        self.assertEqual(saved_pose(model,defaults,{},normalize_tint),('crayonbox',None))
        for key in ('Storage','ItemMapper','StorageFill','ContainerContainer'):
            self.assertIsNone(saved_pose(model,defaults,{key:{}},normalize_tint)[0])
        defaults['StorageFill']['contents'].pop()
        self.assertIsNone(saved_pose(model,defaults,{},normalize_tint)[0])

    def test_static_offsets_do_not_replace_the_prototype(self):
        for owner in ('ClothingEyesGlassesCheapSunglasses','RMCCrayonGreen'):
            model=self.library[owner]
            defaults=dict(Sprite=dict(sprite=model['referenceRsi'],state=model['referenceState']))
            item=dict(prototype=owner,matchKind='exact',yaw=0)
            saved=dict(Sprite=dict(type='Sprite',offset='.125,-.25'))
            self.assertTrue(resolve_scene_pose(item,model,defaults,saved,normalize_tint))
            self.assertEqual(item['spriteState'],model['referenceState'])
            saved['Sprite']['state']='unknown'
            self.assertFalse(resolve_scene_pose(item,model,defaults,saved,normalize_tint))

    def test_key_housings(self):
        for owner in ('CMEncryptionKeyWEYU','CMEncryptionKeyWEYUColony'):
            self.assertIs(self.library['AU14EncryptionKeyWEYU'],self.library[owner])
        self.assertNotEqual(self.library['CMEncryptionKeyColony']['referenceState'],
                            self.library['CMEncryptionKeyMasterShip']['referenceState'])
