"""Two-bay cabinet. Co-located network owners require a single visible case."""
from architecture_staged_batch import StagedBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

SRC='_RMC14/Structures/Machines/chemical_storage.rsi'
REF='RMCChemStorageGroundWeYu'
IDS=['CMU3DShipSupplyBank'+name for name in ('South','North','East','West')]


def main():
    art=Sources()
    batch=StagedBatch('ship_storage','ShipSupplyBank','CMU3DShipSupplyBankArt')
    models=[]
    for d,name in enumerate(IDS):
        image=art.frame(SRC,'chemstorage',d)
        batch.credit(SRC,art.metadata[SRC])
        parts=[]
        for label,l,t,r,b,near in [('Side',0,0,3,32,-.263),('Upper pipes',3,0,26,11,-.323),
                    ('Controls',3,11,9,21,-.32),('Frame',9,11,25,13,-.354),
                    ('Meter',9,13,25,20,-.327),('Key shelf',9,20,25,21,-.364),
                    ('Divider',25,11,26,21,-.354),('Service base',3,21,9,32,-.322),
                    ('Terminal',9,21,26,32,-.381),('Join',26,0,29,30,-.29),
                    ('Manifold',29,0,39,23,-.34),('Lower grill',29,23,39,30,-.316),
                    ('Tubes',39,0,64,14,-.322),('Rim',39,14,64,18,-.345),
                    ('Fins',39,18,64,28,-.314),('Plinth',39,28,64,30,-.344),
                    ('Feet',26,30,64,32,-.216)]:
            if d in (1,3):
                l,r=64-r,64-l
            for x,y,x1,y1,patch in opaque_rects(image.crop((l,t,r,b))):
                parts.append(box(label,((l+x-32)/32,near,(32-t-y1)/24),
                   ((l+x1-32)/32,.317,(32-t-y)/24),'#FFFFFF',surface=batch.surface(patch),surfaceAxis='XZ'))
        models.append(dict(type='cmu3DModel',id=name,label=name[9:],status='draft',
            referencePrototype=REF,sourcePrototypes=[REF] if d==0 else [],sourceDirections=4,
            referenceRsi=SRC,referenceState='chemstorage',referenceDirection=d,directionalModels=IDS,
            sourceSpriteOffset='0.5,0',groundOffset='0.5,0',sourceSpriteRotates=True,useEntityRotation=True,
            yawOffset=[0,-180,-90,90][d],placement='floor',parts=parts,
            spriteStates={'chemstorage':dict(delays=[1],frames=[dict(parts=parts)])},
            description='Stock .5 tile right offset from the left bay. Inferred .698 tile depth. Bush upper shares identical paint and pivot across six network owners. Hold that assembly for master overlap review.'))
    batch.write(models)


if __name__=='__main__':
    main()
