"""Model the saved empty Alamo, Normandy and Osprey attachment-point hulls."""
import json
from PIL import Image
import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_ship_hulls import hull_parts
from inventory import Resolver, component_map, load_prototypes


def main():
    batch=SurfaceBatch('attachment_hulls','AttachmentHullArt','CMU3DAttachmentHullSkin')
    resolver=Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    refs=[ship+state for ship in ('CMAlamoWall','CMNormandyWall') for state in ('61','65','84','84Flipped','85','85Flipped')]
    refs+=['CMUOspreyWall22','CMUOspreyWall29']
    models=[]
    for ref in refs:
        comp=component_map(resolver.resolve(ref))
        sprite=comp['Sprite'];layers=sprite['layers'];state=layers[0]['state'];rsi=sprite['sprite']
        assert layers[0]=={'state':state} and not sprite.get('noRot')
        if 'DropshipWeaponPoint' in comp:
            assert layers[1:]==[{'map':['enum.DropshipWeaponPointLayers.Layer'],'offset':'0.5, 0.5'}]
        else:
            assert 'DropshipPointVisuals' in comp and len(layers)==3
            assert all(l=={'map':['enum.DropshipPointVisualsLayers.'+key],'state':state} for l,key in zip(layers[1:],('AttachedUtility','AttachmentBase'),strict=True))
        folder=bm.resource_file(rsi);meta=json.loads((folder/'meta.json').read_bytes());batch.credit(rsi,meta)
        source=next(s for s in meta['states'] if s['name']==state);dirs=source.get('directions',1)
        assert dirs in (1,4) and 'delays' not in source
        sheet=Image.open(folder/(state+'.png')).convert('RGBA')
        names=['CMU3DAttachmentHull'+ref+facing for facing in ('South','North','East','West')[:dirs]]
        for i,name in enumerate(names):
            x,y=i%(sheet.width//32)*32,i//(sheet.width//32)*32
            art=sheet.crop((x,y,x+32,y+32))
            # Repeated empty utility layers have exactly the same opaque and transparent pixels.
            assert set(art.getchannel('A').tobytes())=={0,255}
            if i:
                art=art.transpose((None,Image.Transpose.ROTATE_180,Image.Transpose.ROTATE_270,Image.Transpose.ROTATE_90)[i])
            models.append(dict(type='cmu3DModel',id=name,label=ref+' attachment hull',status='draft',
                referencePrototype=ref,sourcePrototypes=[ref] if i==0 else [],referenceRsi=rsi,referenceState=state,
                sourceDirections=dirs,referenceDirection=i,useEntityRotation=True,directionalModels=names if dirs==4 else [],
                emptyHullMount=True,parts=hull_parts(art,batch.surface(art)),
                description='Source hull skin, inset shell and armor lip for the unoccupied mount. Hull depth and unseen sides are inferred.'))
    batch.write(models)
    print(len(models),'mount poses;',len(refs),'source owners')


if __name__=='__main__':
    main()
