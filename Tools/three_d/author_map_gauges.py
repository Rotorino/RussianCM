"""Mapped portable canisters with a five-level liquid gauge."""
import argparse

import build_models as bm
import solution_glass_states as sg
from author_map_condiment_bottles import sections
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_gauges.yml'
RSI = '_RMC14/Objects/Tanks/minitank.rsi'
OWNERS = ['CMMiniTank', 'RMCES11MobileFuelCanister']


def author(check):
    source = Sources()
    pool = FixtureSurfaces('Gauges', 36864, 53247, check, reuse_crops=True)
    image = source.frame(RSI, 'icon')
    # Keep the nine-pixel face. The inferred seven-pixel depth fits two rows
    # between the corner caps of a storage rack.
    bands = [(name, mask, front*7/9, rear*7/9) for name, mask, front, rear in sections(image, 13)]
    shell = assembly(pool, image, 'Gauge', 'icon', 0, profiles=bands, pixels_per_tile=32)
    layers = [dict(role='Base', rsi=RSI, state='icon', parts=shell)]
    for i in range(1,6):
        state = 'minitank'+str(i)
        dial = source.frame(RSI, state)
        l,t,r,b = dial.getbbox()
        # A translucent box would blend the same reading twice. Keep the
        # source opacity on the outward material and sample opaque RGB.
        assert dial.crop((l,t,r,b)).getchannel('A').getextrema() == (230,230)
        dial.putalpha(255)
        face = pool.crop('Level'+str(i), dial, (l,t,r,b))
        parts = [part('Liquid gauge', [(l-16)/32,-.113,(24-b)/32],
                      [(r-16)/32,-.111,(24-t)/32], '#FFFFFFE6', singleSided=True, surface=face, surfaceAxis='XZ')]
        layers.append(dict(role='Fill', rsi=RSI, state=state, parts=parts))
    entries = []
    for owner in OWNERS:
        default = [sg.pose('Base', RSI, 'icon'), sg.pose('Fill', RSI, 'minitank1', False)]
        model = dict(type='cmu3DModel', id='CMU3DMapGauge'+owner, label=owner, status='draft',
                     sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=RSI, referenceState='icon',
                     sourceDirections=1, useEntityRotation=True, placement='surface',
                     solutionAppearance=dict(layers=layers,defaultLayers=default),
                     description='See SOURCES_MAP_GAUGES.md for the housing and solution visualizer.')
        model['parts'] = sg.compose_parts(model)
        entries.append(model)
    pool.finish()
    export_batch(MODEL, 'author_map_gauges.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
