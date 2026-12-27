"""Lexington tandem screen shells using the saved security_cam display sequence."""
from copy import deepcopy

import yaml
import build_models as bm


def main():
    library={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'garrison_console_variants.yml') for m in group}
    models=[]
    for role in ('Pilot','Weapons'):
        ref='AU14GovforComputerDropship'+role+'Small'
        dirs=('South','North','East','West')
        for side in dirs:
            m=deepcopy(library['CMU3DCameraTerminal'+side])
            m['directionalModels']=['CMU3DShipLexington'+role+d for d in dirs]
            m.update(id='CMU3DShipLexington'+role+side,sourcePrototypes=[ref] if side=='South' else [],
                 referencePrototype=ref,placement='floor')
            forward=role=='Pilot'
            scale=.46 if forward else .40
            bottom=.72 if forward else .70
            # Saved pivot to inner nose wall, or to the forward seat's rear panel.
            rear=7-6.8783083 if forward else 6.736939-.29-5.8043156
            m['description']=('Inferred compact case at the saved tandem seat. The rear service cover meets '+
                              ('the nose wall.' if forward else 'the forward seat below the radio.')+
                              f' Uniform scale {scale}, lower edge {bottom} above deck.')
            for frame in m['spriteStates']['security_cam']['frames']:
                for p in frame['parts']:
                    for field in ('min','max'):
                        x,y,z=map(float,p[field].split(','))
                        p[field]=f'{x*scale:.8f}, {rear+(y-.294)*scale:.8f}, {bottom+z*scale:.8f}'
            m['parts']=m['spriteStates']['security_cam']['frames'][0]['parts']
            models.append(m)
    (bm.WORLD_SOURCE/'colony_architecture_ship_lexington.yml').write_text(
        yaml.safe_dump(models,sort_keys=False,width=110),encoding='utf-8')


if __name__=='__main__':
    main()
