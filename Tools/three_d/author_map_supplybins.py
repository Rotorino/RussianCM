"""Storage crates with the stock split base, lid and label layers."""
import argparse

import build_models as bm
from author_map_storage_crates import crate
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_supplybins.yml'
REFS = {'Radioactive':['RMCCrateRadiation']}


def author(check):
    pool = FixtureSurfaces('SupplyBins',36864,53247,check,reuse_crops=True)
    entries = []
    for family,owners in REFS.items():
        model = crate(pool,family,owners,end_tabs=family=='Radioactive')
        model['description'] = 'Separate crate well, lid and clasps. See SOURCES_MAP_SUPPLYBINS.md.'
        entries.append(model)
    pool.finish()
    export_batch(MODEL,'author_map_supplybins.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
