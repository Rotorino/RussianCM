"""Circuit boards, folded inflatables, disks, tools and machinery parts."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_engineeringstock.yml'
PREFIX = 'CMU3DMapEngineeringStock'
OWNERS = {
    'CMAPCElectronics': ('_RMC14/Objects/Misc/module.rsi', ('power_mod',)),
    'CMAutolatheMachineCircuitboard': ('_RMC14/Objects/Misc/module.rsi', ('id_mod',)),
    'CMSMESMachineCircuitboard': ('_RMC14/Objects/Misc/module.rsi', ('power_mod',)),
    'CMStockPartCapacitor': ('_RMC14/Objects/Misc/stock_parts.rsi', ('capacitor',)),
    'CMStockPartManipulatorMicro': ('_RMC14/Objects/Misc/stock_parts.rsi', ('micro_mani',)),
    'CMStockPartMatterAdvanced': ('_RMC14/Objects/Misc/stock_parts.rsi', ('advanced_matter_bin',)),
    'CMStockPartMatterBin': ('_RMC14/Objects/Misc/stock_parts.rsi', ('matter_bin',)),
    'CMUInflatableDoorFolded': ('_RMC14/Objects/Misc/inflatable_door.rsi', ('folded_door',)),
    'CMUInflatableDoorFolded1': ('_RMC14/Objects/Misc/inflatable_door.rsi', ('folded_door',)),
    'CMUInflatableWallFolded': ('_RMC14/Objects/Misc/inflatable_wall.rsi', ('folded_wall',)),
    'CMUInflatableWallFolded1': ('_RMC14/Objects/Misc/inflatable_wall.rsi', ('folded_wall',)),
    'RMCDiskData1': ('_RMC14/Objects/Misc/disks.rsi', ('datadisk0',)),
    'RMCEngineerKit': ('_RMC14/Objects/Misc/engineer_kit.rsi', ('toolkit', 'toolkit_empty')),
    'RMCFlightRecorderColonyProp': ('_RMC14/Objects/Misc/flight_recorder.rsi', ('flight_recorder',)),
    'RMCMechPropArmorBooster': ('_RMC14/Objects/Misc/mech_props.rsi', ('mecha_abooster_ccw',)),
    'RMCMechPropClamp': ('_RMC14/Objects/Misc/mech_props.rsi', ('mecha_clamp',)),
    'RMCMechPropDrill': ('_RMC14/Objects/Misc/mech_props.rsi', ('mecha_drill',)),
    'RMCNukeDisk': ('_RMC14/Objects/Misc/disks.rsi', ('nucleardisk',)),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    if state.endswith('_mod'):
        return np.select([x>=18,(x>=12)&(x<16)&((y==15)|(y==17)),(y>=20)&(x<14),y<13],
                         [1,2,3,4],5), [
            ('Connector bank',0,.074),('Socket',0,.052),('Control chip',0,.061),
            ('Contact strip',0,.031),('Board',0,.021)]
    if state.startswith('folded_'):
        # Both stock Stack amounts share a single folded bundle appearance.
        return np.select([x>=22,y>=19,y>=17,y<12,(x==12)|(x==14)|(x==16)],
                         [1,2,3,4,5],6), [
            ('Rolled edge',0,.128),('Bottom fold',0,.137),('Binding',0,.178),('Top fold',0,.138),
            ('Raised creases',0,.171),('Folded panel',0,.159)]
    if owner=='RMCEngineerKit':
        opened = state=='toolkit_empty'
        return np.select([y<(11 if opened else 13), (x==10)|(x==20),y<17,y>=22,
                          (x>=12)&(x<=18)&(y>=19)&(y<=20)], [1,2,3,4,5],6), [
            ('Handle',0,.051),('Side piping',0,.164),('Lid' if not opened else 'Recess',0,.105 if opened else .194),
            ('Base',0,.167),('Front pocket',0,.217),('Canvas',0,.189)]
    if state=='flight_recorder':
        return np.select([x>=20,(y==14)|(y==16),y>19,x==15,(x==10)|(x==19)],
                         [1,2,3,4,5],6), [
            ('Trailing lead',0,.039),('Retaining strap',0,.205),('End panel',0,.14),
            ('Center rail',0,.198),('Casing edge',0,.155),('Recorder',0,.184)]
    if state in ('datadisk0','nucleardisk'):
        return np.select([(y<14)&(x>12)&(x<19),y>=20,(y>=15)&(x>11)&(x<20)],[1,2,3],4), [
            ('Sliding cover',0,.029),('Edge',0,.022),('Label',0,.026),('Disk shell',0,.024)]
    if state.endswith('matter_bin'):
        return np.select([y<14,(x<13)|(x>18),y<18,y==18,y<23],[1,2,3,4,5],6), [
            ('Back rim',0,.152),('Raised wall',0,.16),('Opening',0,.086),
            ('Front rim',0,.175),('Inset panel',0,.114),('Foot',0,.128)]
    if state=='capacitor':
        return np.select([y<19,y==19,(x<=12)|(x>=18),y>=24],[1,2,3,4],5), [
            ('Terminal block',0,.103),('Collar',0,.14),('Sleeve',0,.109),
            ('Foot',0,.095),('Can',0,.128)]
    if state=='micro_mani':
        return np.select([x<13,x<17,(x>=20)&(y<16),y>17],[1,2,3,4],5), [
            ('Pincer',0,.046),('Pivot',0,.092),('Jaw',0,.041),
            ('Mount',0,.064),('Link',0,.071)]
    if state in ('mecha_drill','mecha_clamp'):
        joint = (x-5)**2+(y-(11 if state=='mecha_clamp' else 13))**2<8
        if state=='mecha_drill':
            return np.select([joint,x<9,x<16,x<18,(x%4)<2],[1,2,3,4,5],6), [
                ('Pivot',0,.208),('Bracket',0,.172),('Housing',0,.221),('Collar',0,.19),
                ('Helix',0,.088),('Flute',0,.061)]
        return np.select([joint,x<10,x>22,x>=19,(y==12)|(y==21)],[1,2,3,4,5],6), [
            ('Pivot',0,.211),('Bracket',0,.142),('Jaw',0,.077),('Clamping head',0,.156),
            ('Linkage',0,.073),('Arm',0,.119)]
    if state=='mecha_abooster_ccw':
        return np.select([x<9,(x>13)&(x<19)&(y>11)&(y<19),(y<6)|(y>25),
                          (y==9)|(y==21),(x>23)], [1,2,3,4,5],6), [
            ('Mounting tabs',0,.117),('Center recess',0,.142),('Edge flange',0,.139),
            ('Rib',0,.19),('Bevel',0,.136),('Panel',0,.168)]
    raise ValueError(state)


def printed(src,rsi,state):
    image = src.frame(rsi,state).copy()
    if state=='toolkit_empty':
        base = src.frame(rsi,'toolkit').copy()
        base.alpha_composite(image)
        return base
    return image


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
    pool = FixtureSurfaces('EngineeringStock',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for owner,(rsi,states) in OWNERS.items():
        poses = {}
        for state in states:
            src.frame(rsi,state)
            delays = next(s for s in src.metadata[rsi]['states'] if s['name']==state).get('delays',[[1]])[0]
            frames = [dict(parts=geometry(pool,owner,state,i,printed(src,rsi,state))) for i in range(len(delays))]
            poses[state] = dict(frames=frames,delays=delays)
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner,label=owner,status='draft',sourcePrototypes=[owner],
            referencePrototype=owner,referenceRsi=rsi,referenceState=states[0],sourceDirections=1,
            sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
            parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
            description='See SOURCES_MAP_ENGINEERINGSTOCK.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_engineeringstock.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
