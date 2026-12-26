"""Loose surgical instruments and medical supplies."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_surgerytools.yml'
ROOT = '_RMC14/Objects/Medical/Surgery/'
OWNERS = {
    'CMBoneGel': ('bone_gel.rsi', 'bone-gel'),
    'CMBonesetter': ('bonesetter.rsi', 'bonesetter'),
    'CMBonesetterPredator': ('bonesetter.rsi', 'predator_bonesetter'),
    'CMCautery': ('cautery.rsi', 'cautery'),
    'CMCauteryPredator': ('cautery.rsi', 'predator_cautery'),
    'CMCircularSaw': ('saw.rsi', 'saw'),
    'CMCircularSawPredator': ('saw.rsi', 'predator_bonesaw'),
    'CMHemostatPredator': ('hemostat.rsi', 'predator_hemostat'),
    'CMRetractor': ('retractor.rsi', 'retractor'),
    'CMRetractorPredator': ('retractor.rsi', 'predator_retractor'),
    'CMSurgicalDrillPredator': ('drill.rsi', 'predator_drill'),
    'CMUFixOVein': ('healing.rsi', 'fixovein'),
}


def sections(state):
    y,x = np.indices((32,32))
    if state == 'bone-gel':
        return np.select([y<10,y<12,y>=24,(x<13)|(x>19)],[1,2,3,4],5), [
            ('Cap',.089),('Collar',.115),('Base',.126),('Shoulder',.136),('Tube',.155)]
    if state == 'fixovein':
        return np.select([y<12,x+y<31,x+y>36],[1,2,3],4), [
            ('Tab',.025),('Edge',.038),('Lower fold',.042),('Dressing',.05)]
    if state == 'saw':
        return np.select([y>=25,y>=15,x>=22,y<=8],[1,2,3,4],5), [
            ('Foot',.125),('Handle',.109),('Head',.048),('Ridge',.122),('Body',.146)]
    if state == 'predator_bonesaw':
        return np.select([x<8,x>=20,(y<14)|(y>18)],[1,2,3],4), [
            ('End',.042),('Handle',.086),('Rim',.071),('Body',.103)]
    if state == 'predator_drill':
        return np.select([(x==21)&(y>=11)&(y<=13),y<10,y>=19,x<13],[1,2,3,4],5), [
            ('Glint',.105),('Shaft',.047),('Grip',.074),('Side',.086),('Housing',.105)]
    if state in ('retractor','bonesetter','cautery'):
        axis = x+y if state != 'retractor' else x-y+32
        return np.select([axis<27,axis<35,axis<40],[1,2,3],4), [
            ('Arm',.046),('Joint',.063),('Shoulder',.054),('End',.038)]
    upper,lower = {'predator_hemostat':(11,19), 'predator_retractor':(9,16),
                   'predator_bonesetter':(12,18), 'predator_cautery':(10,18)}[state]
    return np.select([y<upper,y>=lower,(x<14)|(x>17)],[1,2,3],4), [
        ('Head',.052),('Handle',.057),('Frame',.062),('Joint',.078)]


def author(check):
    src = Sources()
    pool = FixtureSurfaces('SurgeryTools', 36864, 53247, check, reuse_crops=True)
    entries = []
    for owner, (sheet, state) in OWNERS.items():
        rsi = ROOT + sheet
        image = src.frame(rsi, state)
        pixels = np.asarray(image)
        field, levels = sections(state)
        parts = []
        for i, (rect, region) in enumerate(rectangles(np.where(pixels[:, :, 3], field, 0))):
            name, height = levels[region-1]
            if name == 'Glint':
                assert image.crop(rect).getchannel('A').getextrema() == (43,43)
                opaque = image.copy()
                opaque.putalpha(255)
                face = pool.crop(owner+'Glint', opaque, rect)
                parts.append(dict(box(name, rect, 0, height, '#FFFFFF2B', face), singleSided=True))
                continue
            face = pool.crop(owner + 'Facet' + str(i), image, rect)
            parts.append(box(name, rect, 0, height, '#FFFFFF', face))
        expected = pixels.copy()
        expected[expected[:,:,3]==43,3] = 255
        verify_top_projection(pool, parts, expected, state)
        entries.append(dict(type='cmu3DModel', id='CMU3DMapSurgeryTool'+owner, label=owner, status='draft',
                            sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=rsi,
                            referenceState=state, sourceDirections=1, sourceSpriteOffset='0,0',
                            sourceSpriteRotates=True, useEntityRotation=True, placement='surface', parts=parts,
                            spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                            description='See SOURCES_MAP_SURGERYTOOLS.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_surgerytools.py', entries, check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
