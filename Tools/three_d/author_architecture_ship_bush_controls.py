"""Bush black mapping console and kitchen shutter switch. Keep both source clocks."""
from architecture_staged_batch import StagedBatch
from author_redux_coverage import Sources
from author_ship_hulls import box
from author_colony_platforms import opaque_rects

TOWER='_RMC14/Structures/hybrisa_computer_props.rsi'
BUTTON='_RMC14/Objects/door_button_br.rsi'


def tower(batch,image):
    result=[]
    for label,l,t,r,b,near in [('Long display',3,7,14,24,-.232),('Left bezel',1,7,3,24,-.261),
            ('Tower divider',14,7,16,24,-.261),('Cap',1,0,32,7,-.265),
            ('Upper panel',16,7,32,9,-.26),('Status glass',21,9,29,17,-.231),
            ('Left rail',16,9,21,17,-.26),('Right rail',29,9,32,17,-.26),
            ('Lower panel',16,17,32,24,-.26),('Base',1,24,32,32,-.29)]:
        for x,y,x1,y1,patch in opaque_rects(image.crop((l,t,r,b))):
            result.append(box(label,((x+l-16)/32,near,(32-t-y1)/18),
                              ((x1+l-16)/32,.265,(32-t-y)/18),'#FFFFFF',
                              surface=batch.surface(patch),surfaceAxis='XZ'))
    return result


def button(batch,image):
    result=[]
    for l,t,r,b,patch in opaque_rects(image):
        result.append(box('Painted switch',((l-16)/32,.14029,1.335+(16-b)/32),
                          ((r-16)/32,.20029,1.335+(16-t)/32),'#FFFFFF',
                          surface=batch.surface(patch),surfaceAxis='XZ'))
    return result


def main():
    batch=StagedBatch('ship_bush_controls','BushControlCases','CMU3DBushControlArt')
    art=Sources()
    models=[]
    for ref,name,rsi,pose,construct,note in [
        ('CMUTechTreeConsoleShipGovfor','CMU3DBushMappingTower',TOWER,'blackmapping_comp',tower,
         'Twin panel console. Inferred height 32/18 and .555 tile base depth.'),
        ('CMUButtonKitchenOpenForBusiness','CMU3DBushKitchenSwitch',BUTTON,'doorctrl',button,
         'Saved north facing. Inferred .06 case depth against the recessed wall and 1.335 center height.')]:
        art.frame(rsi,pose)
        meta=art.metadata[rsi]
        batch.credit(rsi,meta)
        states={}
        for entry in meta['states']:
            state=entry['name']
            if rsi==TOWER and state!=pose:
                continue
            delays=entry.get('delays',[[1]])[0]
            states[state]=dict(delays=delays,frames=[dict(parts=construct(batch,art.frame(rsi,state,0,i)))
                                                      for i in range(len(delays))])
        models.append(dict(type='cmu3DModel',id=name,label=name.removeprefix('CMU3DBush'),status='draft',
            referencePrototype=ref,sourcePrototypes=[ref],referenceRsi=rsi,referenceState=pose,sourceDirections=1,
            sourceSpriteOffset='0,0',useEntityRotation=True,sourceSpriteRotates=True,description=note,
            parts=states[pose]['frames'][0]['parts'],spriteStates=states))
    batch.write(models)


if __name__=='__main__':
    main()
