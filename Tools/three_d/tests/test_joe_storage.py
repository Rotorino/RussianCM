"""CMU14. Charon storage appearance and shared backing regression tests."""
from pathlib import Path
import copy
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from author_joe_storage import BAY, POOL, RSI, state_name
from joe_storage_placement import share_bays
from planet_outdoor_appearance import complete_scenery_variants


class StorageTests(unittest.TestCase):
    def test_preview_requires_both_source_bags(self):
        first, second = state_name('Bluebag1'), state_name('Bluebag2')
        source = dict(id=POOL, randomSpriteChoices=[{'bag': {first: '', second: ''}}],
                      sprite=dict(type='Sprite', state=first, layers=[dict(state=first, map=['bag'])],
                                  sprite=RSI, drawdepth='Overdoors', offset='0,0.25', noRot=True))
        models = [dict(id='CMU3DJoeStorage' + key, referenceState=state_name(key), referenceRsi=RSI,
                       randomSpriteLayer='bag', sourceDirections=4, randomSpritePrototypes=[POOL])
                  for key in ('Bluebag1', 'Bluebag2')]
        self.assertTrue(complete_scenery_variants(source, models))
        self.assertFalse(complete_scenery_variants(source, models[:1]))
        for override in [dict(randomSpriteLayer='other'), dict(sourceDirections=1), dict(referenceRsi='other.rsi'),
                         dict(randomSpritePrototypes=[]), dict(referenceState=first), dict(id=models[0]['id'])]:
            self.assertFalse(complete_scenery_variants(source, [models[0], dict(models[1], **override)]))
        changed = copy.deepcopy(source)
        changed['randomSpriteChoices'][0]['bag'][first] = 'colored'
        self.assertFalse(complete_scenery_variants(changed, models))

    def test_occupied_bay_and_backing(self):
        full = dict(id=11572, prototype=BAY, matchKind='exact', position=[165.5, 109.5, 0],
                    renderYaw=3.14, modelId='CMU3DJoeStorageBluebag1')
        empty = dict(full, id=19910, prototype=BAY + 'WorkingJoeStorageEmptyAlt', modelId='CMU3DJoeStorageEmpty')
        records = {uid: {'components': {'Transform': {'parent': 1, 'pos': '165.5,109.5'}}} for uid in (11572, 19910)}
        for override in [dict(renderYaw=0), dict(position=[165.5, 109.5, 3]), dict(matchKind='inherited'),
                         dict(position=[166.5, 109.5, 0]), dict(unsupportedState='visible override')]:
            attempt = dict(empty)
            share_bays([dict(full, **override), attempt], records)
            self.assertEqual(attempt, empty)
        other = copy.deepcopy(records)
        other[11572]['components']['Transform']['parent'] = 2
        attempt = dict(empty)
        share_bays([full, attempt], other)
        self.assertEqual(attempt, empty)
        share_bays([attempt, full], records)
        self.assertIsNone(attempt['modelId'])
        self.assertEqual(attempt['sharedJoeBay'], 11572)
        self.assertEqual(full['modelId'], 'CMU3DJoeStorageBluebag1')


if __name__ == '__main__':
    unittest.main()
