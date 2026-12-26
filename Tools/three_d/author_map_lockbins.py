"""WeYa and hydroponics crate shells with stock lock indicator layers."""
import argparse

import build_models as bm
from author_map_storage_crates import crate, NEAR, DEPTH
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_lockbins.yml'
REFS = {'SecureWeYa':['RMCCrateSecureWeYa'], 'SecureHydro':['RMCCrateSecureHydro']}
SOURCES = {'SecureWeYa':'secure_we_ya', 'SecureHydro':'secure_hydro'}


def secured(pool, family, owners):
    model = crate(pool,family,owners,source_name=SOURCES[family])
    source = Sources()
    poses = model['spriteStates']
    closed = poses.pop('closed')['frames'][0]['parts']
    for state in ('locked','unlocked'):
        lamp = source.frame(model['referenceRsi'],state)
        bounds = lamp.getbbox()
        l,t,r,b = bounds
        if lamp.crop(bounds).getchannel('A').getextrema() != (255,255):
            raise ValueError('Unexpected lock indicator silhouette')
        image = pool.crop(family+state,lamp,bounds)
        depth = NEAR-.002
        shift = (depth-NEAR)/DEPTH
        badge = part('Lock indicator',[(l-16)/32,depth,(30-b-shift)/16],
                     [(r-16)/32,NEAR,(30-t-shift)/16],'#FFFFFF',surface=image,surfaceAxis='XZ')
        badge['unshaded'] = True
        poses[state] = dict(frames=[dict(parts=[*closed,badge])],delays=[1])
    model.update(parts=poses['locked']['frames'][0]['parts'],referenceState='locked',
                 description='Recessed well and unshaded lock layer. See SOURCES_MAP_LOCKBINS.md.')
    return model


def author(check):
    pool = FixtureSurfaces('LockBins',36864,53247,check,reuse_crops=True)
    entries = [secured(pool,f,owners) for f,owners in REFS.items()]
    pool.finish()
    export_batch(MODEL,'author_map_lockbins.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
