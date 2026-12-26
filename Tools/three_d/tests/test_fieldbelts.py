"""Storage state, client-side camouflage and folded hems on dropped belts."""
import unittest

from author_map_fieldbelts import FABRICS, MODEL, OWNERS, PREFIX, STATES
from inventory import load_yaml
from medic_belt_states import resolve
from scene import normalize_tint


class FieldBeltTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = {model['id']: model for model in load_yaml(MODEL.read_bytes())}

    def choose(self, style, camouflage, saved=None):
        model = self.library[PREFIX+style]
        owner, path = OWNERS[style]
        entity = dict(prototype=owner, matchKind='exact', yaw=.91)
        sprite = dict(sprite=model['referenceRsi'], state='icon', drawdepth='Items', noRot=False,
                      layers=[dict(state='icon'), dict(state='half', map=['openLayer']),
                              dict(state='full', map=['closedLayer'])])
        defaults = dict(Sprite=sprite, CMStorageVisualizer=dict(storageOpen='openLayer', storageClosed='closedLayer'))
        if path.endswith('/'):
            defaults['ItemCamouflage'] = dict(camouflageVariations={
                zone: path+FABRICS[key] for zone, key in [('Jungle',''), ('Classic',''), ('Snow','Snow'),
                                                         ('Urban','Snow'), ('Desert','Desert')]})
        if style == 'Tools':
            defaults['StorageFill'] = dict(contents=[dict(id='CMWrench')])
        resolve(entity, model, defaults, saved or dict(components={}), camouflage, normalize_tint, self.library)
        return entity

    def test_camouflage_and_contents(self):
        for style in OWNERS:
            for zone in ('Jungle', 'Snow', 'Desert', 'Urban', 'Classic'):
                chosen = self.choose(style, zone)
                suffix = {'Urban':'Snow', 'Snow':'Snow', 'Desert':'Desert'}.get(zone, '')
                expected = PREFIX+style+(suffix if style in ('Pouch', 'Webbing') else '')
                self.assertEqual(chosen['modelId'], expected)
                self.assertEqual(chosen['spriteState'], 'full' if style == 'Tools' else 'icon')
                self.assertEqual(set(self.library[expected]['spriteStates']), set(STATES))
            self.assertIsNone(self.choose(style, 'Jungle', dict(components=dict(Storage={})))['modelId'])
        self.assertIsNone(self.choose('Pouch', None)['modelId'])

    def test_bosenmori_ground_layer(self):
        override = dict(type='Sprite', state='source', sprite='CMU14/Bosenmori/Exact/9a5feba9e37e22bd2edd.rsi')
        record = dict(componentTypes=['Transform','Sprite','Clothing'],
                      components=dict(Sprite=override, Transform=dict(parent=1)))
        self.assertEqual(self.choose('Pouch','Desert', record)['modelId'], PREFIX+'PouchDesert')
        override['state'] = 'other'
        self.assertIsNone(self.choose('Pouch','Desert',record)['modelId'])
