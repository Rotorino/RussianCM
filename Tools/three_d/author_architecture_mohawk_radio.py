"""Cabin radio on the inner face of the port hull in all eight layouts."""
from architecture_staged_batch import StagedBatch,DRAFTS
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box

OUTPUT=DRAFTS/'colony_architecture_mohawk_radio.yml'


def main():
    art=Sources()
    batch=StagedBatch('mohawk_radio','MohawkRadio','CMU3DMohawkRadioArt')
    src='Structures/Wallmounts/intercom.rsi'
    im=art.frame(src,'base',0)
    parts=[]
    for l,t,r,b,patch in opaque_rects(im):
        x0,x1=(l-16)/32,(r-16)/32
        z0,z1=1.55+(16-b)/32,1.55+(16-t)/32
        parts.append(box('Hull case',(x0,-.578,z0),(x1,-.50,z1),'#34373F'))
        parts.append(box('Radio face',(x0,-.582,z0),(x1,-.578,z1),'#FFFFFF',
                         surface=batch.surface(patch),surfaceAxis='XZ'))
    batch.credit(src,art.metadata[src])
    name='CMU3DMohawkDropshipRadio'
    batch.write([dict(type='cmu3DModel',id=name,label='Mohawk cabin radio',status='draft',
        referencePrototype='AU14DropshipRadioSet',sourcePrototypes=['AU14DropshipRadioSet'],
        referenceRsi=src,referenceState='base',sourceDirections=4,referenceDirection=0,
        directionalModels=[name,'','',''],useEntityRotation=True,yawOffset=90,sourceSpriteRotates=True,
        sourceSpriteOffset='0,0',parts=parts,spriteStates={'base':dict(delays=[1],frames=[dict(parts=parts)])},
        description='Saved south frame turned into the cabin at the shared port wall pivot. Inferred .082 case depth and 1.55 tile mounting datum. Only the saved facing is bound.')])


if __name__=='__main__':
    main()
