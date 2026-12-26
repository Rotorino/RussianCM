# CMU14 - furniture source review.
"""Station fixture variants and cabinet layer ownership."""
import unittest

from author_map_seatpeers import MODEL, PREFIX, SEATS
from inventory import load_yaml
from scene import normalize_tint, resolve_fold_pose
import build_models as bm
import cigarette_vendor_states


class SeatPeersTest(unittest.TestCase):
    def test_visible_chess_layers(self):
        rows = load_yaml((bm.WORLD_SOURCE / 'colony_architecture_ship_vendors.yml').read_bytes())
        model = next(r for r in rows if 'CMVendorChess' in r['sourcePrototypes'])
        self.assertEqual(model['id'], 'CMU3DShopCabinetShipChess')
        for changes, state in [({}, 'normal-unshaded'), ({'visible': False}, 'off'), ({'shader': 'unshaded'}, None)]:
            layers = [dict(state='off'), dict(state='normal-unshaded', **changes)]
            defaults = dict(Sprite=dict(sprite=model['referenceRsi'], layers=layers))
            instance = dict(prototype='CMVendorChess', matchKind='exact')
            record = dict(components=dict(Transform={}))
            selected = cigarette_vendor_states.resolve(instance, model, defaults, record, normalize_tint)
            self.assertEqual(selected, state is not None)
            self.assertEqual(instance.get('spriteState'), state)
            if selected:
                self.assertIn(state, model['spriteStates'])
            record['components']['Appearance'] = dict(data={'custom': True})
            self.assertFalse(cigarette_vendor_states.resolve(instance, model, defaults, record, normalize_tint))

    def test_seats_and_fold_pair(self):
        library = {m['id']:m for m in load_yaml(MODEL.read_bytes())}
        for owner,(rsi,state,_) in SEATS.items():
            m = library[PREFIX+owner]
            self.assertEqual((m['referenceRsi'],m['referenceState'],m['sourceDirections']),(rsi,state,4))
            self.assertLessEqual(len(m['parts']),128)
        instance = dict(modelId=PREFIX+'ChairFolding')
        for folded in (False,True,False):
            self.assertTrue(resolve_fold_pose(instance,dict(folded=folded),library))
            self.assertEqual(instance['referenceState'],'folding_folded' if folded else 'folding')
