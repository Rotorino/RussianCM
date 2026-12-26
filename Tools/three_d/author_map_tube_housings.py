"""Empty and red-lamp RMC wall fixtures. The powered layer supplies the visible housing and lamp."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_tube_housings.yml'
PREFIX = 'CMU3DMapTubeHousing'
RSI = '_RMC14/Structures/Wallmounts/LightingOffset/light_tube.rsi'
FAMILIES = {
    'Single': ('tube', ['RMCLightFixtureEmpty']),
    'Blue': ('btube', ['RMCLightFixtureBlueEmpty']),
    'Double': ('ptube', ['RMCLightFixtureDoubleEmpty']),
    'BlueDouble': ('bptube', ['RMCLightFixtureBlueDoubleEmptyOffset']),
    'Red': ('tube', ['RMCLightFixtureRed']),
}
SUFFIXES = ('1','0','-empty','-broken','-burned')
BACKINGS = ['RMCERTShuttleWallStandard15','RMCERTShuttleWallStandard16','RMCERTShuttleWallSPP04',
            'RMCERTShuttleWallSPP05','RMCTSEDropshipWall75','RMCTSEDropshipWall81','RMCWallPrisonHull',
            'RMCWallHybrisaResearchReinforced','RMCWallStrataHull','CMWallMetal','CMWallSolarisReinforced','CMWallWood']


def pieces(src, prefix, suffix):
    image = np.asarray(src.frame(RSI,prefix+suffix))
    double = 'p' in prefix
    baseline = 36 if double else 37.5
    colors, codes = np.unique(image.reshape(-1,4), axis=0, return_inverse=True)
    y,x = np.indices(image.shape[:2])
    ends = (x<9)|(x>=25)
    lit = suffix=='1'
    halo = (image[:,:,3]<255)&lit
    rail = (y==36)&(suffix=='-empty')
    center = (y==36) if not double else (y==34)|(y==36)
    zones = np.select([halo,ends,rail,center],[1,2,3,4],5)
    fields = np.where(image[:,:,3]>0,zones*256+codes.reshape(image.shape[:2]),0)
    assert not fields[:28].any() and not fields[60:].any() and not fields[:,32:].any()
    for rect,code in rectangles(fields[28:60,:32]):
        l,t,r,b = rect
        zone,index = divmod(code,256)
        color = colors[index]
        label,front,back = {
            1:('Glow',.562,.558),
            2:('End fitting',.589,.5),
            3:('Mounting rail',.526,.5),
            4:('Glass crown',.584,.533),
            5:('Tube',.576,.533),
        }[zone]
        tint = '#%02X%02X%02X' % tuple(color[:3])
        extra = {}
        if color[3]<255:
            tint += '%02X' % color[3]
            extra['singleSided'] = True
        yield part(label,[(l-17)/32,-front,2.3+(baseline-b-28)/32],
                   [(r-17)/32,-back,2.3+(baseline-t-28)/32],tint,**extra)


def author(check):
    src = Sources()
    entries = []
    for name,(prefix,owners) in FAMILIES.items():
        default = prefix+('1' if name=='Red' else '-empty')
        states = {prefix+s:dict(parts=list(pieces(src,prefix,s))) for s in SUFFIXES}
        entries.append(dict(type='cmu3DModel',id=PREFIX+name,sourcePrototypes=owners,label=name+' tube fixture',
                            status='draft',wallMounted=True,sourceDirections=4,referenceRsi=RSI,
                            referenceState=default,parts=states[default]['parts'],poweredLightStates=states,
                            fitInsideWall=True,backWallMountTargets=BACKINGS,
                            description='See SOURCES_MAP_TUBE_HOUSINGS.md for the stock fixture and power states.'))
    export_batch(MODEL,'author_map_tube_housings.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
