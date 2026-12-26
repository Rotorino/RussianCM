"""The two remaining transport navigation stations on the 201-file snapshot."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
from architecture_colmartech_inventory import survey
from architecture_surface_batch import SurfaceBatch
from author_architecture_ship_shuttle_consoles import parts
from author_redux_coverage import Sources
import build_models as bm

SOURCES={'CLF':('_RMC14/Structures/Dropships/clf.rsi','93'),
         'TSE':('_RMC14/Structures/hybrisa_computer_props.rsi','blacksensor_comp2')}


def main(root):
    survey('.rsi',4,'architecture-ship-relief-consoles.json',
           {'CMComputerDropshipNavigationERT'+suffix+'ThirdParty' for suffix in SOURCES},master_root=root)
    art=Sources()
    batch=SurfaceBatch('ship_relief_consoles','ReliefConsoleBays','CMU3DShipReliefArt')
    models=[]
    for suffix,(src,state) in SOURCES.items():
        ref='CMComputerDropshipNavigationERT'+suffix+'ThirdParty'
        for file in ['Resources/Prototypes/_RMC14/Entities/Structures/Machines/shuttle_console.yml',
                     'Resources/Textures/'+src+'/'+state+'.png']:
            assert sha256((root/file).read_bytes()).digest()==sha256((bm.ROOT/file).read_bytes()).digest()
        art.frame(src,state)
        entry=next(v for v in art.metadata[src]['states'] if v['name']==state)
        current=json.loads((root/'Resources/Textures'/src/'meta.json').read_bytes())
        assert current['size']==art.metadata[src]['size']
        assert entry==next(v for v in current['states'] if v['name']==state)
        delays=entry.get('delays',[[1]])[0]
        frames=[dict(parts=parts(art.frame(src,state,0,i),batch)) for i in range(len(delays))]
        batch.credit(src,current)
        models.append(dict(type='cmu3DModel',id='CMU3DShipRelief'+suffix,label=suffix+' transport console',
              status='draft',referencePrototype=ref,sourcePrototypes=[ref],referenceRsi=src,referenceState=state,
              sourceDirections=1,sourceSpriteOffset='0,0',useEntityRotation=True,sourceSpriteRotates=True,
              parts=frames[0]['parts'],spriteStates={state:dict(frames=frames,delays=delays)},
              description='Saved navigation bay. Inferred console height .72 below the instrument face. Original screen timing.'))
    batch.write(models)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    main(parser.parse_args().root)
