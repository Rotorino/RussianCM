"""Collapsed industrial loaders with their three original livery states."""
import argparse

import build_models as bm
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from painted_panels import painted_panels

MODEL = bm.WORLD_SOURCE / 'cmu_map_loaderwrecks.yml'
ART = '_RMC14/Objects/power_loader.rsi'
PREFIX = 'CMU3DMapCollapsedLoader'
STATES = {'Yellow':'wreck','Blue':'wreck_ft','Green':'wreck_jd'}
SECTIONS = [('Cab',26,37,(.237,.356,.195)),('Frame',37,47,(.196,.286,.167)),
            ('Track',47,58,(.116,.161,.103))]


def geometry(image, label, top, bottom, heights):
    for l,r,height in zip((20,31,42),(31,42,50),heights):
        for x,y,w,h,c,n in painted_panels(image.crop((l,top,r,bottom))):
            x += l
            y += top
            z = height+n*.001
            yield part(f'{label} {x}.{y}.{n}', [(x-32)/32,(42-y-h)/32,0 if n==0 else z-.001],
                       [(x+w-32)/32,(42-y)/32,z], '#%02X%02X%02X'%c[:3])


def models():
    src=Sources()
    for color,state in STATES.items():
        owner='RMCMechPowerLoaderWreckage'+('' if color=='Yellow' else color)
        image=src.frame(ART,state)
        assert image.getbbox()==(20,26,50,58)
        for section in SECTIONS:
            label=section[0]
            yield dict(type='cmu3DModel',id=PREFIX+color+label,label=color+' loader wreck '+label,
                       status='draft',sourcePrototypes=[owner] if label=='Frame' else [],
                       referencePrototype=owner,referenceRsi=ART,referenceState=state,sourceDirections=1,
                       useEntityRotation=False,placement='floor',parts=list(geometry(image,*section)),
                       description='See SOURCES_MAP_LOADERWRECKS.md.')


def author(check):
    export_batch(MODEL,'author_map_loaderwrecks.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
