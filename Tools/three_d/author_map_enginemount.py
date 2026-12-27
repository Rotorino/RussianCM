# CMU14 - empty dropship engine socket.
"""Build the four stock directions of the empty dropship engine socket."""
import argparse

import build_models as bm
from author_colony_glazing import color_blocks
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_enginemount.yml'
OWNER = 'RMCEngineAttachmentPoint'
ART = '_RMC14/Objects/dropship_attachments.rsi'
STATE = 'fuel_base'
NAMES = ['CMU3DMapEngineMount' + facing for facing in ('South', 'North', 'East', 'West')]


def geometry(frame, direction):
    assert frame.size == (64, 64) and set(frame.getchannel('A').tobytes()) == {0, 255}
    # Cancel the cardinal turn. The scene rotates these local parts with the grid.
    art = frame.rotate((0, 180, -90, 90)[direction])
    for l, t, r, b, rgba in color_blocks(art):
        # The flat shoulder seats against the wing underside at 2.76.
        # The exposed end has raised highlights and recessed seams.
        top = 2.76 if t < 32 else 2.75 + .005 + .004 * max(rgba[:3]) / 255
        yield part(f'Socket {l}.{t}', [l/32-1, 1-b/32, 2.75], [r/32-1, 1-t/32, top],
                   '#%02X%02X%02X' % rgba[:3])


def author(check):
    src = Sources()
    entries = []
    for direction, name in enumerate(NAMES):
        frame = src.frame(ART, STATE, direction)
        entries.append(dict(type='cmu3DModel', id=name, status='draft', label='Empty engine socket',
            referencePrototype=OWNER, sourcePrototypes=[OWNER] if not direction else [],
            referenceRsi=ART, referenceState=STATE, sourceDirections=4, useEntityRotation=True,
            referenceDirection=direction, directionalModels=NAMES, emptyHullMount=True,
            parts=list(geometry(frame, direction)),
            description='Stock engine socket on the hull skin. Relief depth is inferred. See SOURCES_MAP_ENGINEMOUNT.md.'))
    export_batch(MODEL, 'author_map_enginemount.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
