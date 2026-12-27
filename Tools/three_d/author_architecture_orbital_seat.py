"""Build the anchored orbital-console seat from all four stock profiles."""
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_chairs import chair_parts
from author_redux_coverage import Sources
from map_fixture_batch import RSI_YAW_OFFSET


def main():
    batch=SurfaceBatch('orbital_seat','OrbitalSeat','CMU3DOrbitalSeatArt')
    rsi='_RMC14/Structures/objects.rsi'
    state='ob_chair'
    source='RMCOrbitalCannonChair'
    art=Sources()
    names=['CMU3DOrbitalSeat'+direction for direction in ('South','North','East','West')]
    models=[]
    for i,name in enumerate(names):
        # The north/east and south/west pairs are matching side profiles.
        # Their source pixels already locate the back along the X axis.
        frame=art.frame(rsi,state,i)
        assert frame.tobytes()==art.frame(rsi,state,(3,2,1,0)[i]).tobytes()
        parts=chair_parts(frame,'East',batch,'chair')
        models.append(dict(type='cmu3DModel',id=name,label='Orbital-console seat',status='draft',
                           referencePrototype=source,sourcePrototypes=[source] if i==0 else [],
                           referenceRsi=rsi,referenceState=state,referenceDirection=i,sourceDirections=4,
                           directionalModels=names,useEntityRotation=True,yawOffset=RSI_YAW_OFFSET[i],placement='surface',
                           sourceSpriteOffset='0, 0',parts=parts,
                           spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                           description='The stock side profile locates the console seat and back. The upholstered and frame depths are inferred.'))
    batch.credit(rsi,art.metadata[rsi])
    batch.write(models)


if __name__=='__main__':
    main()
