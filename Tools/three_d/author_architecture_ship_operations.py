"""Paired and single operations consoles, using four views of the same RSI."""
from architecture_colmartech_inventory import survey
from architecture_staged_batch import StagedBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box

RSI='_RMC14/Structures/Machines/rmc_groundside_communications_console.rsi'
REFS=['RMCGroundsideOperationsConsole','RMCWarshipControlConsole']
IDS=['CMU3DShipOperations'+face for face in ('South','North','East','West')]


def parts(art,batch,index,scale):
    south,north,east,west=[art.frame(RSI,'on',i,index) for i in range(4)]
    w=9*scale
    result=[]
    def panel(label,lo,hi,patch,axis='XZ'):
        result.append(box(label,lo,hi,'#FFFFFF',surface=batch.surface(patch),surfaceAxis=axis))
    for name,l,t,r,b,depth in [('Crown',7,0,25,7,-.055),('Left bezel',7,7,11,13,-.055),
                ('Right bezel',21,7,25,13,-.055),('Display glass',11,7,21,13,-.036),
                ('Sill',7,13,25,16,-.055)]:
        for x,y,x1,y1,patch in opaque_rects(south.crop((l,t,r,b))):
            panel(name,((x+l-16)*scale,depth,(23-t-y1)/32),((x1+l-16)*scale,.238,(23-t-y)/32),patch)
    result.append(box('Plinth',(-w,-.055,0),(w,.238,7/32),'#44444B'))
    for l,t,r,b,patch in opaque_rects(south.crop((7,16,25,23))):
        panel('Key bed',((l-9)*scale,-.055-b/32,0),((r-9)*scale,-.055-t/32,7/32),patch,'XY')
    panel('Rear vents',(-w,.238,0),(w,.242,23/32),north.crop((7,0,25,21)).transpose(0))
    panel('Port profile',(-w-.003,-.055,0),(-w,.238,23/32),east.crop((3,3,16,24)),'YZ')
    panel('Starboard profile',(w,-.055,0),(w+.003,.238,23/32),west.crop((16,3,29,24)).transpose(0),'YZ')
    return result


def main():
    survey('rmc_groundside_communications_console.rsi',11,'architecture-ship-operations.json',set(REFS))
    art=Sources()
    batch=StagedBatch('ship_operations','ShipOperations','CMU3DShipOperationsArt')
    art.frame(RSI,'on')
    meta=art.metadata[RSI]
    delays=next(s for s in meta['states'] if s['name']=='on')['delays']
    assert len(delays)==4 and all(row==delays[0] and len(row)==12 for row in delays)
    batch.credit(RSI,meta)
    models=[]
    for d,name in enumerate(IDS):
        frames=[dict(parts=parts(art,batch,i,1/48 if d==2 else 1/36 if d==1 else 1/32)) for i in range(12)]
        models.append(dict(type='cmu3DModel',id=name,label='Operations console '+name[19:],status='draft',
          sourcePrototypes=REFS if d==0 else [],referencePrototype=REFS[0],referenceRsi=RSI,referenceState='on',
          sourceDirections=4,referenceDirection=d,directionalModels=IDS,useEntityRotation=True,
          sourceSpriteRotates=True,sourceSpriteOffset='0,0',placement='surface',parts=frames[0]['parts'],
          spriteStates={'on':dict(delays=delays[d],frames=frames)},
          description='Four source projections share the original clock. Face inset .019 tile. Inferred .516 tile depth and narrower east casing for the .4 tile paired stations. North case width .506 including side panels clears the saved Fiorina folder.'))
    batch.write(models)


if __name__=='__main__':
    main()
