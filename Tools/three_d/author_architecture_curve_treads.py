"""Paint existing fitted stair solids with the directional elevation drawn by their source RSI."""
import json
import math
from PIL import Image
import yaml
import build_models as bm
from architecture_surface_batch import SurfaceBatch
from inventory import Resolver, component_map, load_prototypes

SOURCES = ('CMUMultiZStairsFlight','CMUMultiZStairs','CMUMultiZStairsAlmayerTop',
           'CMUMultiZStairsSolo','AU14ZStairUp','CMUMultiZStairsNoPreview',
           'CMUMultiZStairsStrataSolo','CMUMultiZStairsKutjevoSolo')


def main():
    batch = SurfaceBatch('curve_treads','CurveTreadArtwork','CMU3DCurveSkin')
    resolver = Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    styles = []
    for ref in SOURCES:
        sprite = component_map(resolver.resolve(ref))['Sprite']
        rsi,state = sprite['sprite'],sprite['state']
        folder = bm.resource_file(rsi)
        meta = json.loads((folder/'meta.json').read_bytes())
        batch.credit(rsi,meta)
        w,h = meta['size']['x'],meta['size']['y']
        assert w==32 and h in (32,64) and sprite.get('offset','0,0').replace(' ','')==('0,0' if h==32 else '0,0.5')
        source = next(s for s in meta['states'] if s['name']==state)
        assert source['directions']==4 and 'delays' not in source
        sheet = Image.open(folder/(state+'.png')).convert('RGBA')
        strips = {}
        for direction in range(4):
            x,y = w*(direction%(sheet.width//w)),h*(direction//(sheet.width//w))
            frame = sheet.crop((x,y,x+w,y+h))
            # The tall cap depicts the same physical tile with raised treads above its pivot.
            # Map its ink envelope to the fitted flight. Retain each source pixel and every internal cutout.
            paint = frame.crop(frame.getbbox())
            sx,sy = math.lcm(12,paint.width),math.lcm(12,paint.height)
            planar = paint.resize((sx,sy),Image.Resampling.NEAREST)
            for axis in ('x','y'):
                pieces=[]
                replay=Image.new('RGBA',planar.size)
                for step in range(12):
                    rect=(step*sx//12,0,(step+1)*sx//12,sy) if axis=='x' else (0,(11-step)*sy//12,sx,(12-step)*sy//12)
                    crop=planar.crop(rect)
                    # Reduce redundant nearest-neighbour samples along the unsliced axis.
                    size=(crop.width,paint.height) if axis=='x' else (paint.width,crop.height)
                    tile=crop.resize(size,Image.Resampling.NEAREST)
                    replay.paste(tile.resize(crop.size,Image.Resampling.NEAREST),rect[:2])
                    assert tile.getbbox(),(ref,direction,axis,step)
                    pieces.append(batch.surface(tile))
                assert planar.tobytes()==replay.tobytes()
                strips[f'{direction}{axis}']=pieces
        styles.append(dict(type='cmu3DStairSkin',id='CMU3DCurve'+ref,referenceRsi=rsi,referenceState=state,
                           sourceOffset=sprite.get('offset','0, 0'),sourceTint=sprite.get('color','#FFFFFF'),strips=strips))
    batch.write([])
    rows=yaml.load(batch.output.read_bytes(),Loader=yaml.CSafeLoader)
    batch.output.write_text(yaml.safe_dump([*styles,*rows],sort_keys=False,width=110),encoding='utf-8')
    print(len(styles),'source owners;',len(batch.entries),'unique tread strips')


if __name__ == '__main__':
    main()
