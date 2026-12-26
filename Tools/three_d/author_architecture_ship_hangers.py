"""Ordinary galley rack uses its own live status rather than a pinned Hunter source."""
from architecture_staged_batch import StagedBatch
from author_redux_coverage import Sources
from author_architecture_hunter_kitchen import rack

ID='CMU3DShipGalleyRack'
SRC='Structures/meat_spike.rsi'
REF='KitchenSpike'


def main():
    art=Sources()
    batch=StagedBatch('ship_hangers','ShipGalleyRack','CMU3DShipGalleyArt')
    states={}
    for state in ('spike','spikebloody'):
        image=art.frame(SRC,state)
        parts=rack(image,batch)
        states[state]=dict(delays=[1],frames=[dict(parts=parts)])
    batch.credit(SRC,art.metadata[SRC])
    batch.write([dict(type='cmu3DModel',id=ID,label='Galley hanging rack',status='draft',
        sourcePrototypes=[REF],referencePrototype=REF,referenceRsi=SRC,referenceState='spike',
        sourceDirections=1,sourceSpriteRotates=True,useEntityRotation=False,sourceSpriteOffset='0,0',
        parts=states['spike']['frames'][0]['parts'],spriteStates=states,placement='floor',
        description='Same inferred .14 rear registration, .096 foot depth and 2.01 height as the Hunter rack. Two stock visualizer states. Raise by supporting catwalk bars plus .002.') ])


if __name__=='__main__':
    main()
