"""Bind squad spawn chambers to the existing open and closed hypersleep assemblies."""
import argparse

import yaml

import build_models as bm
from author_map_fixture_bindings import extend_existing
from inventory import component_map, load_yaml
from sprite_states import validate_source

ROOT_MODEL = 'CMU3DHyperSleepChamberCloudSouth'
MODEL_FILE = bm.WORLD_SOURCE / 'garrison_medical_cloud.yml'
SOURCE = bm.ROOT / 'Resources/Prototypes/_RMC14/Entities/Structures/Machines/hypersleep.yml'


def run(check):
    entries = {entry['id']: entry for entry in load_yaml(SOURCE.read_bytes())}
    base_id = 'CMHyperSleepChamber'
    base = component_map(entries[base_id])
    layer = 'enum.HyperSleepChamberLayers.Base'
    assert base['Sprite']['layers'] == [{'state': 'open', 'map': [layer]}]
    assert base['GenericVisualizer']['visuals']['enum.CryostorageVisuals.Full'][layer] in (
        {True: {'state': 'closed'}, False: {'state': 'open'}},
        {'True': {'state': 'closed'}, 'False': {'state': 'open'}})
    aliases = []
    for squad in ('Alpha', 'Bravo', 'Charlie', 'Delta'):
        uid = base_id + squad
        child = entries[uid]
        assert child['parent'] == base_id and set(child) == {'id','type','parent','suffix','components'}
        assert child['components'] == [{'type': 'SquadSpawner', 'squad': 'Squad'+squad}]
        aliases.append(uid)

    library = {m['id']: m for m in yaml.load(MODEL_FILE.read_bytes(), Loader=yaml.CSafeLoader)}
    for direction, uid in enumerate(library[ROOT_MODEL]['directionalModels']):
        model = bm.validate_model(library[uid])
        assert model['referenceDirection'] == direction
        assert model['referenceState'] == 'open' and model['referenceRsi'].removeprefix('/Textures/') == base['Sprite']['sprite']
        _, _, timing = validate_source(model, bm.resource_file)
        assert set(timing) == {'open','closed'} and timing['closed'][direction] == [.2]*7
        assert model['spriteStates']['open']['frames'][0]['parts'] != model['spriteStates']['closed']['frames'][0]['parts']
    extend_existing(MODEL_FILE, ROOT_MODEL, [base_id], aliases, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    run(parser.parse_args().check)
