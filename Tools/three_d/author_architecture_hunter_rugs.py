"""Lower ceremonial room perimeter. Leave the four center cells as saved."""
import json
from architecture_hunter_gallery_inventory import GENERATED
from architecture_staged_batch import StagedBatch
from author_hunter_deck import DIRECTIONS
from author_redux_coverage import Sources
from author_ship_hulls import box

OUTPUT=GENERATED/'architecture-private-models'/'colony_architecture_hunter_rugs.yml'


def main():
    rows=json.loads((GENERATED/'architecture-hunter-rugs.json').read_bytes())['placements']
    assert len(rows)==12
    sources=Sources()
    batch=StagedBatch('hunter_rugs','HunterRugs','CMU3DHunterRugArt')
    assert batch.output==OUTPUT
    models=[]
    src='CMU14/HunterShip/turf/floors/hybrisafloors.rsi'
    state='rug_colorable'
    for i,direction in enumerate(DIRECTIONS):
        ref='CMUHunterShipOverlayHybrisafloorsRugColorable'+direction+'Tint756e6a'
        assert any(r['prototype']==ref and r['sprite']==src for r in rows)
        image=sources.frame(src,state,i)
        assert image.getchannel('A').getextrema()==(255,255)
        surface=batch.surface(image)
        models.append(dict(type='cmu3DModel',id='CMU3DHunterRug'+direction,label='Rug '+direction,
            status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=src,referenceState=state,
            referenceDirection=i,sourceDirections=8,useEntityRotation=True,
            referenceTint='#756E6A',bakedSpriteTint='#756E6A',
            parts=[box('Weave',(-.5,-.5,0),(.5,.5,.006),'#756E6A',surface=surface,surfaceAxis='XY')],
            description='Pinned stock weave and layer tint. Inferred .006 tile pile above the ceremonial room deck.'))
    batch.credit(src,sources.metadata[src])
    batch.write(models)


if __name__=='__main__':
    main()
