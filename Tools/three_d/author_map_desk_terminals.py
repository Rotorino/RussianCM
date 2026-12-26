"""Additional desk terminals sharing the original console variants' four poses."""
import argparse
from copy import deepcopy

import build_models as bm
from inventory import load_yaml
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_desk_terminals.yml'
PREFIX = 'CMU3DMapDesk'
FAMILIES = {'ResearchTerminal': ['CMUResearchDataTerminalCorporate']}


def author(check):
    rows = load_yaml((bm.WORLD_SOURCE/'garrison_console_variants.yml').read_bytes())
    catalog = {m['id']:m for m in rows}
    entries = []
    for family,owners in FAMILIES.items():
        base = catalog['CMU3D'+family+'South']
        ids = [PREFIX+uid.removeprefix('CMU3D') for uid in base['directionalModels']]
        for direction,original in enumerate(base['directionalModels']):
            model = deepcopy(catalog[original])
            if model['referenceDirection']!=direction or model['placement']!='surface':
                raise ValueError(original)
            model.update(id=ids[direction],sourcePrototypes=owners if direction==0 else [],
                         referencePrototype=owners[0],directionalModels=ids,
                         description='Shared desk terminal geometry and timing. See SOURCES_MAP_DESK_TERMINALS.md.')
            entries.append(model)
    export_batch(MODEL,'author_map_desk_terminals.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
