"""Counter-mounted CMU coffee machine replacement for the static garrison binding."""
from architecture_staged_batch import StagedBatch,DRAFTS
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box

OUTPUT=DRAFTS/'colony_architecture_ship_coffee.yml'


def parts(batch,image):
    result=[]
    def front(name,l,t,r,b,near,far):
        for x,y,x1,y1,patch in opaque_rects(image.crop((l,t,r,b))):
            result.append(box(name,((x+l-16)/36,near,(24-t-y1)/32),
                              ((x1+l-16)/36,far,(24-t-y)/32),'#FFFFFF',
                              surface=batch.surface(patch),surfaceAxis='XZ'))
    front('Housing',7,2,24,10,-.16,.18)
    front('Grille',7,10,24,13,-.175,.18)
    front('Reservoir',7,13,17,20,-.17,.18)
    front('Dispensing head',17,13,24,14,-.145,.18)
    front('Bay back',17,14,18,19,.11,.18)
    front('Cup and tray',18,14,25,19,-.185,.09)
    front('Bay sill',17,19,24,20,-.19,.18)
    front('Controls',7,20,24,23,-.2,.18)
    front('Feet',7,23,24,24,-.16,.16)
    return result


def main():
    batch=StagedBatch('ship_coffee','BushCoffee','CMU3DShipCoffeeArt')
    batch.bound.remove('RMCCoffeeMachine')
    art=Sources()
    src='CMU14/Structures/Furniture/coffee_machine.rsi'
    states={state:dict(delays=[1],frames=[dict(parts=parts(batch,art.frame(src,state)))])
            for state in ('coffee_empty_on','coffee_cup','coffee_cup_generic','coffee_mug','coffee_mug_wy','coffee_mug_uscm')}
    batch.credit(src,art.metadata[src])
    batch.write([dict(type='cmu3DModel',id='CMU3DCoffeeMachineCloud',label='Countertop coffee machine',status='draft',
        sourcePrototypes=['RMCCoffeeMachine'],referencePrototype='RMCCoffeeMachine',referenceRsi=src,referenceState='coffee_empty_on',
        sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=False,useEntityRotation=False,placement='surface',
        parts=states['coffee_empty_on']['frames'][0]['parts'],spriteStates=states,
        description='Stock CMU coffee machine and six displayed cup states. Inferred .38 tile cabinet depth, recessed bay and 36 pixels per tile horizontally for paired counter runs.')])

if __name__=='__main__':
    main()
