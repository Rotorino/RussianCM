"""Dropped cassette players and prerecorded tapes. Equipped layers stay with the music system."""
import argparse

import numpy as np

import build_models as bm
from author_map_recorders import RSI, build as cassette
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_music.yml'
PREFIX = 'CMU3DMapMusic'
BINDINGS = {
    'walkman_1': ['AU14CassettePlayerBlue'],
    'walkman': ['AU14CassettePlayerGray'],
    'cassette_worstmap': ['AU14CassetteTapeCLF'],
    'cassette_green': ['AU14CassetteTapeGreen'],
    'cassette_pink_stripe': ['AU14CassetteTapePink', 'RMCCassetteTapeRedQwesta'],
    'cassette_purple': ['AU14CassetteTapePurple'],
    'cassette_solaris': ['AU14CassetteTapeRedDirt'],
    'cassette_tan': ['AU14CassetteTapeUnitedAmericasVol1', 'AU14CassetteTapeUnitedAmericasVol2'],
    'cassette_regulation': ['AU14CassetteTapeWhite'],
    'cassette_gray': ['RMCCassetteTapeCustom', 'RMCCassetteTapeBolgarich'],
    'cassette_orange': ['RMCCassetteTapeQwertyquerty'],
    'cassette_blue': ['RMCCassetteTapeWigWoo1'],
}


def player(pool, state, pixels):
    y,x = np.indices((32,32))
    field = np.select([x==23,x>=19,y<11,(x>=10)&(x<=15)&(y>=14)&(y<=22),y>=13],
                      [1,2,3,4,5],6)
    levels = [('Transport buttons',.142), ('Motor side',.124), ('Battery cover',.108),
              ('Reel window',.113), ('Tape door',.129), ('Hinge',.119)]
    parts = cable_relief(pool,state.replace('_',''),pixels,field,levels)
    verify_top_projection(pool,parts,pixels,state)
    return parts


def author(check):
    pool = FixtureSurfaces('Music',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for state,owners in BINDINGS.items():
        pixels = np.asarray(src.frame(RSI,state))
        parts = (player(pool,state,pixels) if state.startswith('walkman') else
                 cassette(pool,state,pixels,0,pixels[:,:,3]>0))
        entries.append(dict(type='cmu3DModel',id=PREFIX+state.title().replace('_',''),label=state.replace('_',' '),
                            status='draft',sourcePrototypes=owners,referencePrototype=owners[0],
                            referenceRsi=RSI,referenceState=state,sourceDirections=1,
                            sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
                            parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                            description='See SOURCES_MAP_MUSIC.md for dropped cassette and player artwork.'))
    pool.finish()
    export_batch(MODEL,'author_map_music.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
