"""Reuse the audited Dollar stack plies and artwork for additional initial counts."""
import argparse
from copy import deepcopy

import build_models as bm
from author_cash_cutlery import CASH, STATES
from inventory import load_yaml
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_dollar_stacks.yml'
PREFIX = 'CMU3D'
OWNERS = {'RMCSpaceCash'+str(n): (CASH, tuple(STATES)) for n in (50,200,500)}


def author(check):
    rows = load_yaml((bm.WORLD_SOURCE/'garrison_cash_cutlery.yml').read_bytes())
    base = next(m for m in rows if m['id']=='CMU3DRMCSpaceCash1')
    if base['referenceRsi']!=CASH or set(base['spriteStates'])!=set(STATES):
        raise ValueError('Dollar stack artwork or poses have changed')
    models = []
    for owner in OWNERS:
        state = 'spacecash_'+owner.removeprefix('RMCSpaceCash')
        model = deepcopy(base)
        model.update(id=PREFIX+owner,label=owner.removeprefix('RMC'),referencePrototype=owner,
                     sourcePrototypes=[owner],referenceState=state,
                     parts=deepcopy(base['spriteStates'][state]['frames'][0]['parts']))
        models.append(model)
    export_batch(MODEL,'author_map_dollar_stacks.py',models,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
