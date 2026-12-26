"""Complete the saved crane rail T junctions and the four source corner facings."""
from copy import deepcopy
from PIL import Image, ImageFilter

from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from map_fixture_batch import RSI_YAW_OFFSET


def main():
    batch = SurfaceBatch('crane_junctions','CraneRailJunctions','CMU3DCraneJunctionArt')
    art,models = Sources(),[]
    rsi = '_RMC14/Structures/overhead_crane_track.rsi'
    for num,state in ((3,'t-joint'),(7,'corner'),(12,'t-joint4')):
        ref = f'RMCOverheadCraneTrack{num}'
        ids = ['CMU3DCraneJunction'+str(num)+d for d in (('South','North','East','West') if num==7 else ('',))]
        for direction,uid in enumerate(ids):
            source = art.frame(rsi,state,direction)
            mask = source.getchannel('A')
            # Extend the boundary for erosion so the rail web meets a neighboring tile.
            padded = Image.new('L',(34,34))
            padded.paste(mask,(1,1))
            for x in range(32):
                for y in (0,31):
                    padded.putpixel((x+1,0 if y==0 else 33),mask.getpixel((x,y)))
                    padded.putpixel((0 if y==0 else 33,x+1),mask.getpixel((y,x)))
            web = padded.filter(ImageFilter.MinFilter(3)).crop((1,1,33,33))
            parts = []
            for label,alpha,low,high,color in (
                ('lower bearing flange',mask,2.82,2.86,'#646464'),
                ('inset support web',web,2.86,2.95,'#808080'),
                ('recessed rust channel',Image.frombytes('L',source.size,bytes(a if r>g else 0 for r,g,b,a in source.get_flattened_data())),2.95,2.965,'#FFFFFF'),
                ('upper running flange',Image.frombytes('L',source.size,bytes(a if r<=g else 0 for r,g,b,a in source.get_flattened_data())),2.95,3.02,'#FFFFFF')):
                layer = source.copy()
                layer.putalpha(alpha)
                for l,t,r,b,crop in opaque_rects(layer):
                    paint = dict(surface=batch.surface(crop),surfaceAxis='XY') if low==2.95 else {}
                    parts.append(box(label,((l-16)/32,(16-b)/32,low),((r-16)/32,(16-t)/32,high),color,**paint))
            model = dict(type='cmu3DModel',id=uid,label=f'Cargo crane rail {state}',status='draft',
                referencePrototype=ref,sourcePrototypes=[ref] if direction==0 else [],referenceRsi=rsi,
                referenceState=state,referenceDirection=direction,sourceDirections=len(ids),sourceSpriteOffset='0, 0.45',
                sourceSpriteRotates=True,useEntityRotation=True,parts=parts,
                spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
                description='Source-colored running flange and rust channel on a recessed web. Heights match the adjacent crane rails.')
            if len(ids)>1:
                model.update(directionalModels=ids,yawOffset=RSI_YAW_OFFSET[direction])
            models.append(model)
    batch.credit(rsi,art.metadata[rsi])
    batch.write(models)


if __name__=='__main__':
    main()
