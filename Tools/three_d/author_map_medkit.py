"""Dropped medical packets and surgical instruments."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_medkit.yml'
PREFIX = 'CMU3DMapMedKit'
OWNERS = {
    'AU14PacketPillsEmpty': ('_RMC14/Objects/Medical/pill_packets.rsi', ('pill_packet',)),
    'AU14PacketPillsTramadol': ('_RMC14/Objects/Medical/pill_packets.rsi', ('tramadol_packet',)),
    'CMAutopsy': ('_RMC14/Objects/Medical/Surgery/scalpel.rsi', ('scalpel_laser_2',)),
    'CMPacketPillsBicaridine': ('_RMC14/Objects/Medical/pill_packets.rsi', ('bicaridine_packet',)),
    'CMPacketPillsKelotane': ('_RMC14/Objects/Medical/pill_packets.rsi', ('kelotane_packet',)),
    'CMPacketPillsTricordrazine': ('_RMC14/Objects/Medical/pill_packets.rsi', ('tricordrazine_packet',)),
    'CMScalpel': ('_RMC14/Objects/Medical/Surgery/scalpel.rsi', ('scalpel',)),
    'CMScalpelLaserAdvanced': ('_RMC14/Objects/Medical/Surgery/scalpel.rsi', ('scalpel_laser_3', 'scalpel_laser_3_on')),
    'CMScalpelLaserImproved': ('_RMC14/Objects/Medical/Surgery/scalpel.rsi', ('scalpel_laser_2', 'scalpel_laser_2_on')),
    'CMScalpelManager': ('_RMC14/Objects/Medical/Surgery/scalpel.rsi', ('scalpel_manager',)),
    'CMScalpelPICT': ('_RMC14/Objects/Medical/Surgery/scalpel.rsi', ('pict_system',)),
    'CMScalpelPredator': ('_RMC14/Objects/Medical/Surgery/scalpel.rsi', ('predator_scalpel',)),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    if 'Packet' in owner:
        return np.select([(y==11)|(y==21),(x==10)|(x==20), (x%3==0)&(y%3==0)],
                         [1,2,3],4), [
            ('Crimp',0,.016), ('Seam',0,.022), ('Foil',0,.032), ('Sleeve',0,.028)]
    if state=='scalpel_manager':
        return np.select([x+y<27,x>19,x<11],[1,2,3],4), [
            ('Edge',0,.021), ('Ring',0,.048), ('Tip',0,.018), ('Housing',0,.064)]
    if state=='pict_system':
        return np.select([y>=16,x<10,y<11],[1,2,3],4), [
            ('Handle',0,.073), ('End',0,.041), ('Cap',0,.075), ('Housing',0,.105)]
    if state.startswith('scalpel_laser'):
        return np.select([y>=17,x<15,y<=13,x>24],[1,2,3,4],5), [
            ('Loop',0,.032), ('End',0,.043), ('Ridge',0,.052),
            ('Rear',0,.045), ('Housing',0,.076)]
    return np.select([x<11,x<15,(y<15)|(y>17)],[1,2,3],4), [
        ('Edge',0,.014), ('Neck',0,.026), ('Bevel',0,.032), ('Grip',0,.043)]


def geometry(pool, owner, state, frame, image):
    field, levels = sections(owner,state)
    alpha = np.asarray(image)[:,:,3].astype(int)
    image.putalpha(255)
    parts = []
    for i,(rect,code) in enumerate(rectangles(np.where(alpha,field*256+alpha,0))):
        index,opacity = divmod(code,256)
        label,low,high = levels[index-1]
        l,t,r,b = rect
        surface = pool.crop(owner+state.replace('-','').replace('_','')+'F'+str(frame)+'P'+str(i),image,rect)
        parts.append(part(label,[(l-16)/32,(16-b)/32,low],[(r-16)/32,(16-t)/32,high],
                          '#FFFFFF' if opacity==255 else f'#FFFFFF{opacity:02X}',
                          surface=surface,surfaceAxis='XY',**({'singleSided':True} if opacity<255 else {})))
    return parts


def author(check):
    pool = FixtureSurfaces('MedKit',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for owner,(rsi,states) in OWNERS.items():
        poses = {}
        for state in states:
            src.frame(rsi,state)
            delays = next(s for s in src.metadata[rsi]['states'] if s['name']==state).get('delays',[[1]])[0]
            frames = [dict(parts=geometry(pool,owner,state,i,src.frame(rsi,state,frame=i))) for i in range(len(delays))]
            poses[state] = dict(frames=frames,delays=delays)
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner,label=owner,status='draft',sourcePrototypes=[owner],
            referencePrototype=owner,referenceRsi=rsi,referenceState=states[0],sourceDirections=1,
            sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
            parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
            description='See SOURCES_MAP_MEDKIT.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_medkit.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
