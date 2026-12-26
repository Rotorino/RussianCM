# CMU14
"""Objective processor using the same housing and three-frame overlay as the AI CPU."""
import argparse

import build_models as bm
from author_redux_coverage import part
from inventory import load_yaml
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_objectivecpu.yml'
OWNER = 'AU14ObjectiveItemAIProcessor'


def models():
    source = bm.WORLD_SOURCE / 'cmu_map_ai_equipment.yml'
    cpu, = (entry for entry in load_yaml(source.read_bytes()) if entry['id']=='CMU3DMapAICPU')
    # The map decks end at -0.01. Inset pads leave the printed front unchanged.
    feet = [part('Rubber pad',[x-.05,y-.04,-.01],[x+.05,y+.04,0],'#282B30')
            for x in (-.33,.33) for y in (-.24,.24)]
    cpu['parts'] = cpu['parts'] + feet
    for pose in cpu['spriteStates'].values():
        for frame in pose['frames']:
            frame['parts'] = frame['parts'] + feet
    yield dict(cpu, id='CMU3DMapObjectiveCPU', label='Objective processor',
               referencePrototype=OWNER, sourcePrototypes=[OWNER], placement='surface',
               description='See SOURCES_MAP_OBJECTIVECPU.md for the shared CPU animation and support.')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_objectivecpu.py',list(models()),parser.parse_args().check)
