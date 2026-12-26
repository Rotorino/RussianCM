import unittest

from book_states import COVERS, RSI, resolve


class PrintedBooksTest(unittest.TestCase):
    def test_stock_covers_ignore_editor_only_layers(self):
        for owner, layers in COVERS.items():
            with self.subTest(owner=owner):
                item = dict(prototype=owner, matchKind='exact')
                stock = dict(Sprite=dict(sprite=RSI, layers=layers))
                record = dict(components=dict(Sprite=dict(offset='0.2,0', layers=[dict(state='other')])))
                self.assertTrue(resolve(item, dict(referencePrototype=owner), stock, record))
                self.assertEqual(item['spriteState'], 'paper')

    def test_altered_client_layers_fall_back(self):
        owner = 'BookBase'
        for changes in (dict(layers=COVERS[owner][:-1]), dict(offset='0.2,0'), dict(noRot=True)):
            sprite = dict(sprite=RSI, layers=COVERS[owner])
            sprite.update(changes)
            item = dict(prototype=owner, matchKind='exact')
            self.assertFalse(resolve(item, dict(referencePrototype=owner, id='test'), dict(Sprite=sprite), {}))
            self.assertIsNone(item['modelId'])
