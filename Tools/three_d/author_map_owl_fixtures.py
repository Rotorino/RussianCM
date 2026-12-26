"""Author the F84 Owl's static weapons console and floor vent from their actual RSI states."""
import argparse
import numpy as np
from PIL import Image
import build_models as bm
from author_redux_coverage import Sources, part
from author_cash_cutlery import rectangles
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_owl_fixtures.yml'
CONSOLE = '_RMC14/Structures/Machines/shuttle_console.rsi'
VENT = '_RMC14/Structures/Machines/dropship_attachment_points.rsi'


def console(pool, sources):
    image = sources.frame(CONSOLE, 'consoleright')
    assert image.getchannel('A').getextrema() == (255,255)
    rebuilt = Image.new('RGBA', image.size)
    parts = [part('Console pedestal',[-.45,-.25,0],[.45,.32,.55],'#41362F'),
             part('Control deck housing',[-.5,-.34,.51],[.5,.33,.72],'#8A7E76'),
             part('Instrument rear casting',[-.5,.20,.72],[.5,.34,1.1575],'#958982')]
    def face(name,rect,axis,lo,hi):
        crop = pool.crop('Console'+name,image,rect)
        rebuilt.paste(image.crop(rect),rect[:2])
        parts.append(part(name,lo,hi,'#FFFFFF',surface=crop,surfaceAxis=axis))
    # Raised bezel frame encloses the three separate upper instrument groups.
    for i,(x0,x1) in enumerate(((0,10),(10,21),(21,32))):
        for j,(y0,y1) in enumerate(((0,6),(6,13),(13,14))):
            y=.16 if j!=1 else .18
            z0,z1=.72+(14-y1)/32,.72+(14-y0)/32
            lo,hi=(x0-16)/32,(x1-16)/32
            parts.append(part('Instrument panel casting',[lo,y,z0],[hi,.21,z1],'#41362F'))
            face(f'Instrument{i}Band{j}',(x0,y0,x1,y1),'XZ',[lo,y-.002,z0],[hi,y,z1])
    for i,(x0,x1) in enumerate(((0,7),(7,13),(13,19),(19,26),(26,32))):
        xl,xr=(x0-16)/32,(x1-16)/32
        z=.721 if i in (0,2) else .727
        parts.append(part('Switch bank',[xl,-.34,.719],[xr,.20,z],'#41362F'))
        face(f'ControlDeck{i}',(x0,14,x1,26),'XY',[xl,-.34,z],[xr,.20,z+.002])
    for i,(x0,x1) in enumerate(((0,5),(5,13),(13,19),(19,27),(27,32))):
        xl,xr=(x0-16)/32,(x1-16)/32
        y=-.342 if i in (1,3) else -.35
        parts.append(part('Lower panel',[xl,y,.5325],[xr,-.33,.72],'#514A46'))
        face(f'LowerGrille{i}',(x0,26,x1,32),'XZ',[xl,y-.002,.5325],[xr,y,.72])
    assert rebuilt.tobytes()==image.tobytes()
    return dict(type='cmu3DModel',id='CMU3DMapDropshipWeaponsControls',label='Dropship weapons controls',
                status='draft',sourcePrototypes=['CMComputerDropshipWeapons'],referenceRsi=CONSOLE,
                referenceState='consoleright',useEntityRotation=True,parts=parts,
                description='Stepped instrument panel, control deck and vented console fascia. See SOURCES_MAP_OWL_FIXTURES.md.')


def vent(pool, sources):
    image=sources.frame(VENT,'equip_base')
    opaque=np.asarray(image)[:,:,3]>0
    field=np.zeros((32,32),dtype=int)
    field[opaque]=2
    # Recess both intake wells and carry the four narrow longitudinal ribs
    # of each grille above the dark well floor.
    for left in (5,17):
        field[8:23,left:left+9]=1
        for x in range(left+1,left+9,2):
            field[9:22,x]=3
    assert np.array_equal(field>0,opaque)
    parts=[]
    rebuilt=image.copy()
    rebuilt.paste((0,0,0,0),image.getbbox())
    for i,((x0,y0,x1,y1),level) in enumerate(rectangles(field)):
        height=(.006,.024,.029)[level-1]
        lo,hi=(x0-16)/32,(x1-16)/32
        near,far=(16-y1)/32,(16-y0)/32
        ink=pool.crop('Vent'+str(i),image,(x0,y0,x1,y1))
        parts.append(part('Recessed well' if level==1 else 'Grille rib' if level==3 else 'Flush frame',
                          [lo,near,0],[hi,far,height],'#313131'))
        parts.append(part('Source finish',[lo,near,height],[hi,far,height+.001],'#FFFFFF',surface=ink,surfaceAxis='XY'))
        rebuilt.paste(image.crop((x0,y0,x1,y1)),(x0,y0))
    assert np.array_equal(np.asarray(rebuilt)[opaque],np.asarray(image)[opaque])
    return dict(type='cmu3DModel',id='CMU3DMapLifeSupportVent',label='LS-1 life support vent',
                status='draft',sourcePrototypes=['CMULifeSupportVent'],referenceRsi=VENT,referenceState='equip_base',
                useEntityRotation=True,parts=parts,description='Shallow stepped frame and twin recessed grilles. See SOURCES_MAP_OWL_FIXTURES.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('OwlFixtures',38700,38849,check)
    sources=Sources()
    entries=[console(pool,sources),vent(pool,sources)]
    entries.append(dict(entries[1], id='CMU3DMapEmptyUtilityMount', label='Empty dropship utility mount',
                        sourcePrototypes=['RMCUtilityAttachmentPoint'], emptyUtilityMount=True,
                        description='Empty equipment base with recessed mounting rails. See SOURCES_MAP_OWL_FIXTURES.md.'))
    pool.finish()
    export_batch(MODEL,'author_map_owl_fixtures.py',entries,check)
