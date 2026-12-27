"""Static alliance and records terminals. Keep the unrelated clocked faction artwork intact."""
from copy import deepcopy

from architecture_surface_batch import SurfaceBatch
from author_architecture_ship_computers import compact
from author_console_variants import RSI,META,compose,frame,serialize
from author_ship_hulls import box

ALLIANCE='AU14AllianceConsoleGovfor'
RECORDS='RMCSecurityRecordsConsole'
DIRECTIONS=('South','North','East','West')


class Art(SurfaceBatch):
    def store(self,image,context):
        return self.surface(image)


def records(art,direction):
    images=[frame('jas',i,0)[0] for i in range(4)]
    front=images[0].crop((4,0,28,16))
    front.paste((0,0,0,0),(4,7,18,13))
    parts=[]
    for label,x0,x1,z0,z1 in [('crown',4,28,0,7),('left upright',4,8,7,13),
                               ('right upright',22,28,7,13),('base',4,28,13,16)]:
        parts.append(box(label,((x0-16)/32,-.10,(23-z1)/32),((x1-16)/32,.277,(23-z0)/32),'#45494E'))
    def print_face(label,lo,hi,patch,axis='XZ',**extra):
        parts.append(box(label,lo,hi,'#FFFFFF',surface=art.surface(patch),surfaceAxis=axis,**extra))
    parts.append(box('display well',(-.25,-.052,10/32),(6/32,.277,16/32),'#2C3037'))
    print_face('glass',(-.25,-.055,10/32),(6/32,-.052,16/32),images[0].crop((8,7,22,13)))
    print_face('bezel',(-.375,-.103,7/32),(.375,-.10,23/32),front)
    parts.append(box('foot',(-.36,-.10,0),(.36,.277,7/32),'#40454D'))
    keyboard=images[0].crop((4,16,28,23))
    if direction==2:
        keyboard=images[2].crop((17,8,24,29)).rotate(-90,expand=True)
    elif direction==3:
        keyboard=images[3].crop((8,8,15,29)).rotate(90,expand=True)
    print_face('keyboard',(-.375,-.34,0),(.375,-.10,7/32),keyboard,'XY',shape='WedgeY')
    print_face('rear',(-.375,.277,0),(.375,.28,23/32),images[1].crop((4,0,28,21)).transpose(0))
    for side,patch in [(-1,images[2].crop((3,2,17,29))),(1,images[3].crop((15,2,29,29)).transpose(0))]:
        print_face('side profile',(side*.3765-.0015,-.10,0),(side*.3765+.0015,.28,23/32),patch,'YZ')
    return parts


def main():
    art=Art('ship_records','ArchitectureShipRecords','CMU3DShipRecordsArt')
    models=[]
    for ref,name,state in [(ALLIANCE,'Alliance','terminal'),(RECORDS,'Records','jas')]:
        poses=['CMU3DShip'+name+d for d in DIRECTIONS]
        for i,uid in enumerate(poses):
            parts=records(art,i) if state=='jas' else serialize(compose(state,0,art,i))
            m=dict(type='cmu3DModel',id=uid,label=name+' terminal '+DIRECTIONS[i],status='draft',
                   sourcePrototypes=[ref] if i==0 and ref!=ALLIANCE else [],referencePrototype=ref,
                   referenceRsi=RSI,referenceState=state,referenceDirection=i,sourceDirections=4,
                   sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                   directionalModels=poses,placement='surface',parts=deepcopy(parts),
                   spriteStates={state:dict(delays=[1],frames=[dict(parts=parts)])},
                   description='Source-specific display, keyboard and service panels. Hidden depth is inferred.')
            if ref==ALLIANCE:
                compact(m,.70)
                # A working gap behind the keyboard keeps the saved pen on the desk.
                for p in parts:
                    if p['label']=='base skid':
                        continue
                    for field in ('min','max'):
                        a,b,z=p[field].split(',')
                        p[field]=f'{a},{b}, {float(z)+.056:.8f}'
                parts[:]=[p for p in parts if p['label']!='base skid']
                for x in (-.182,.182):
                    parts.append(box('side foot',(x-.006,-.125,0),(x+.006,.174,.066),'#363431'))
                m['description']+=' Uniform .70 scale clears the neighboring withdrawal computer. Inferred side feet clear the saved pen. The shared FactionTerminal binding is retained as the identity owner.'
            else:
                for p in parts:
                    for field in ('min','max'):
                        a,b,z=p[field].split(',')
                        p[field]=f'{a},{b}, {float(z)+.003:.8f}'
                for side in (-1,1):
                    x=.416*side
                    parts.append(box('outboard foot',(x-.012,-.095,0),(x+.012,.22,.026),'#40454D'))
                    parts.append(box('foot flange',(min(.36*side,.404*side),-.095,.012),
                                     (max(.36*side,.404*side),.22,.026),'#40454D'))
                m['parts']=parts
                m['description']+=' The lower casing allows .003 tiles above the nominal surface bias for raised tabletop strips and the beige inset.'
            models.append(m)
    art.credit(RSI,META)
    art.write(models)


if __name__=='__main__':
    main()
