# CMU14 - map fixture review.
"""Pinned display variants of the existing Hunter shelf clothing."""
import argparse
import build_models as bm
from inventory import load_yaml
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_shelfwear.yml'
SHELF = bm.WORLD_SOURCE / 'colony_architecture_hunter_shelf_equipment.yml'
PREFIX = 'CMUHunterShipPlacedClothing'
PROFILES = {
    'Gloves': ('HandsGlovesCombatBlackSouthOffset', '0x9', '9x0', '0.2813,0', 'black'),
    'Uniform': ('UniformJumpsuitGladiatorGladiatorSouthOffset', 'Neg9x9', '0xNeg9', '0,-0.2813', 'gladiator'),
    'Hat': ('HeadHatGladiatorGladiatorSouthOffset', '0xNeg9', '0x9', '0,0.2813', 'gladiator'),
}


def models():
    shelf = {v['referencePrototype']: v for v in load_yaml(SHELF.read_bytes()) if v['type'] == 'cmu3DModel'}
    for label, (item, old, new, pivot, state) in PROFILES.items():
        owner = PREFIX + item + new
        base = shelf[PREFIX + item + old]
        assert base['sourcePinnedFacing'] and base['referenceState'] == state
        yield dict(base, id='CMU3DHunterShelfDisplay' + label, label='Hunter display ' + label.lower(),
                   referencePrototype=owner, sourcePrototypes=[owner], sourceSpriteOffset=pivot,
                   groundOffset=pivot, placement='surface', description='See SOURCES_MAP_SHELFWEAR.md.')


def author(check):
    export_batch(MODEL, 'author_map_shelfwear.py', list(models()), check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
