"""Measure stock decal coverage in a saved Hybrisa first-person frustum."""
import json
import math
import subprocess
import argparse
import base64
from io import BytesIO
import re
import shutil
from collections import defaultdict
from pathlib import Path
from functools import lru_cache
from tempfile import TemporaryDirectory
from urllib.parse import unquote
from threading import Event, Thread
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial

import numpy as np
from PIL import Image, ImageChops, ImageColor, ImageDraw

from planet_environment_inventory import RESOURCES, bm
from planet_grid_decals import indexed_decals, appearance
from scene import read_map, radians, normalize_tint
from inventory import resource_path

ORIGIN=(-43.5,-114.5)
PITCH=-.16
DISTANCE=24


def saved_view():
    path,=(RESOURCES/'Maps').rglob('hybrisa0.yml')
    _,records=read_map(path)
    definitions=json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())['decalDefinitions']
    @lru_cache(None)
    def art(uid):
        return appearance(bm.ROOT,definitions[uid])
    rows=[]
    for grid,record in records.items():
        components=record['components']
        if 'DecalGrid' not in components:
            continue
        for node,pos,index,saved in indexed_decals(components):
            uid=str(node['id'])
            tint=normalize_tint(node.get('color') or '#FFFFFF')
            if uid not in definitions or (len(tint)==9 and tint.endswith('00')):
                continue
            x,y=map(float,pos.split(','))
            if abs(x-ORIGIN[0])>DISTANCE+2 or abs(y-ORIGIN[1])>DISTANCE+2:
                continue
            visual=art(uid)
            size=np.array(visual['size'])/32
            assert grid==1 and not components['Transform'].get('rot')
            rows.append(dict(grid=grid,xy=(np.array([x,y])+size/2).tolist(),size=size.tolist(),texture=visual['textureUrl'],
                             index=index,z=int(node.get('zIndex',0)),source=uid,angle=radians(node.get('angle',0)),
                             tint=tint))
    return rows


@lru_cache(None)
def frame(url,w,h,tint):
    path=resource_path(bm.ROOT,unquote(url.removeprefix('/resources')))
    with Image.open(path) as sheet:
        image=sheet.convert('RGBA').crop((0,0,w,h))
    return ImageChops.multiply(image,Image.new('RGBA',image.size,ImageColor.getcolor(tint,'RGBA')))


def draw(image,row,matrix):
    # Inverse map destination pixel centers through the recorded screen-handle matrix.
    a,b,c,d,tx,ty=matrix
    w,h=(round(v*32) for v in row['size'])
    mapping=(a,b,w/2-a*tx-b*ty,c,d,h/2-c*tx-d*ty)
    ink=frame(row['texture'],w,h,row['tint'])
    image.alpha_composite(ink.transform(image.size,Image.Transform.AFFINE,mapping,Image.Resampling.NEAREST))


def projected(image,left,top):
    # Perspective floor hits for this saved camera, excluding rays beyond its configured 24 tiles.
    w,h=640,360
    px,py=np.meshgrid(np.arange(w)+.5,np.arange(h)+.5)
    focal=h*.5/math.tan(math.radians(75/2))
    vertical=(h/2-py)/focal
    dz=math.sin(PITCH)+vertical*math.cos(PITCH)
    t=(.005-1.65)/np.where(dz==0,1,dz)
    dx=t*(px-w/2)/focal
    dy=t*(math.cos(PITCH)-vertical*math.sin(PITCH))
    x=np.floor((ORIGIN[0]+dx)*32-left).astype(int)
    y=np.floor(top-(ORIGIN[1]+dy)*32).astype(int)
    valid=(t>0)&(abs(dx)<=DISTANCE)&(abs(dy)<=DISTANCE)&(x>=0)&(x<image.width)&(y>=0)&(y<image.height)
    result=np.zeros((h,w,4),dtype=np.uint8)
    result[valid]=np.asarray(image)[y[valid],x[valid]]
    return result


def verify_world(browser,scene_file,images,pages,page_size,left,top,evidence):
    scene=json.loads(scene_file.read_bytes())
    generated=bm.ROOT/'Tools/three_d/generated'
    entities=[e for e in scene['instances'] if 'decalIndex' not in e]
    ids={e.get('modelId') for e in entities}
    for i,e in enumerate(entities,1):
        e.update(_pickId=i,_kind=e.get('matchKind','unmapped'))
    catalog=json.loads((generated/'models.json').read_bytes())
    models=[m for m in catalog['models'] if m['id'] in ids]
    available={m['id'] for m in models}
    missing=ids-available-{None}
    if missing:
        # Shared catalog publication can lag a batch in the same checkout.
        ids_in_yaml=re.compile(rb'(?m)^  id: ('+b'|'.join(re.escape(uid.encode()) for uid in sorted(missing))+rb')\r?$')
        for path in bm.WORLD_SOURCE.glob('*.yml'):
            if ids_in_yaml.search(path.read_bytes()):
                models.extend(bm.load_models(path,scene_model_ids=missing))
        assert ids <= {m['id'] for m in models}|{None}
    # Windows Edge can briefly retain a crash-report handle after the browser exits.
    with TemporaryDirectory() as folder, TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        work=Path(folder)
        shutil.copytree(Path(__file__).with_name('viewer'),work/'viewer')
        shutil.copy(Path(__file__).with_name('planet-scenery')/'dense-view-check.html',work/'index.html')
        textures=json.loads((generated/'surfaces.json').read_bytes())
        textures['imageUrl']='./surface-atlas.png'
        with Image.open(generated/'surface-atlas.png') as base:
            columns=base.width//page_size
            atlas=Image.new('RGBA',(base.width,base.height+page_size*math.ceil(len(images)*len(pages)/columns)))
            start=base.height
            atlas.paste(base,(0,0))
        slot=0
        used={str(tile['palette']) for tile in scene['tiles']}
        fixture=dict(models=models,entities=entities,variants=scene['geometryVariants'],origin=ORIGIN,pitch=PITCH,
                     tiles=scene['tiles'],palette={k:v for k,v in scene['tilePalette'].items() if k in used},art={},
                     capture=evidence is not None)
        for i,tile in enumerate(fixture['palette'].values()):
            url=tile.get('textureUrl','')
            if url.startswith('/resources'):
                src=resource_path(bm.ROOT,unquote(url.removeprefix('/resources')))
                if src:
                    shutil.copy(src,work/f'tile-{i}.png')
                    tile['textureUrl']=f'./tile-{i}.png'
        for label,image in images.items():
            poses=[]
            for n,(x,y) in enumerate(pages):
                l=x*page_size-left
                t=top-(y+1)*page_size
                ink=image.crop((l,t,l+page_size,t+page_size))
                if not ink.getbbox():
                    continue
                key=f'{label}-{n}'
                uid='decal:'+key
                px,py=slot%columns*page_size,start+slot//columns*page_size
                atlas.paste(ink,(px,py))
                textures['surfaces'][uid]=dict(rect=[px,py,page_size,page_size])
                slot+=1
                fixture['art'][uid]=dict(size=[page_size,page_size])
                poses.append(dict(modelId=uid,_kind='exact',_pickId=1,outdoorPresentation='saved grid decal',
                                  position=[(x+.5)*page_size/32,(y+.5)*page_size/32,0]))
            fixture[label]=poses
        atlas.save(work/'surface-atlas.png')
        textures['size']=list(atlas.size)
        (work/'surfaces.json').write_text(json.dumps(textures),encoding='utf8')
        (work/'fixture.json').write_text(json.dumps(fixture),encoding='utf8')
        complete=Event()
        messages=[]
        class QuietHandler(SimpleHTTPRequestHandler):
            def log_message(self,*args):
                pass
            def do_POST(self):
                if self.path!='/result':
                    self.send_error(404)
                    return
                messages.append(self.rfile.read(int(self.headers['Content-Length'])))
                self.send_response(204)
                self.end_headers()
                complete.set()
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=work))
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            process=subprocess.Popen([str(browser),'--headless=new','--no-first-run','--disable-extensions',
                '--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-background-networking','--disable-breakpad',
                f'--user-data-dir={profile}',f'http://127.0.0.1:{server.server_port}/'],
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                assert complete.wait(120),'Saved-scene WebGL check timed out'
            finally:
                process.terminate()
                process.wait(timeout=15)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
        assert messages[0].startswith(b'{'),messages[0]
        counts=json.loads(messages[0])
        captures=counts.pop('captures')
        print('Saved-scene depth test:',counts)
        assert counts['after']==0 and counts['solidParts']>0
        if ORIGIN==(-43.5,-114.5):
            assert counts['includingTies']>0
        if evidence:
            before,after=(Image.open(BytesIO(base64.b64decode(captures[k]))).convert('RGB') for k in ('before','after'))
            mask=np.any(np.asarray(before)!=np.asarray(after),axis=2)
            assert int(mask.sum())==counts['before']
            changed=after.copy()
            changed.paste('#FFE45E',mask=Image.fromarray(mask))
            w,h=before.size
            sheet=Image.new('RGB',(w*3,h+26),'#18212A')
            pen=ImageDraw.Draw(sheet)
            for i,(image,label) in enumerate(((before,'Previous admission'),(after,'Composited pages'),
                                              (changed,f'{counts["before"]} differing pixels in yellow'))):
                sheet.paste(image,(w*i,26))
                pen.text((w*i+8,6),label,fill='white')
            sheet.save(evidence)


def verify(browser,scene_file,evidence):
    rows=saved_view()
    source={tuple(row['index']):row for row in rows}
    with TemporaryDirectory() as folder:
        data=Path(folder)/'saved.json'
        out=Path(folder)/'compiled.json'
        data.write_text(json.dumps(dict(origin=ORIGIN,pitch=PITCH,rows=rows)),encoding='utf8')
        subprocess.run(['pwsh','-NoProfile','-File',str(Path(__file__).with_name('planet-scenery')/'check_live_catalog.ps1'),
                        str(data),str(out)],check=True)
        result=json.loads(out.read_bytes())
    records=sorted(result['layers'],key=lambda r:(source[tuple(r['index'])]['z'],*r['index']))
    limit=result['actorLimit']
    near=sorted(records,key=lambda row:row['distance'])
    if len(near)<=limit:
        raise ValueError(f'Camera {ORIGIN} admits {len(near)} source layers, below the legacy saturation threshold.')
    cutoff=near[limit-1]['distance']
    pages=defaultdict(list)
    for row in records:
        for cell in row['pages']:
            pages[cell['x'],cell['y']].append((source[tuple(row['index'])],cell['matrix']))
    assert len(near)>limit and len(pages)<=result['pageLimit']
    side=result['pageTiles']*32
    left=min(x for x,y in pages)*side
    top=(1+max(y for x,y in pages))*side
    size=((1+max(x for x,y in pages))*side-left,top-min(y for x,y in pages)*side)
    actual=Image.new('RGBA',size)
    for (x,y),commands in pages.items():
        page=Image.new('RGBA',(side,side))
        for row,matrix in commands:
            draw(page,row,matrix)
        actual.paste(page,(x*side-left,top-(y+1)*side))
    reference=Image.new('RGBA',size)
    old=Image.new('RGBA',size)
    tied=Image.new('RGBA',size)
    admitted={tuple(r['index']) for r in near[:limit]}
    for layer in records:
        key=tuple(layer['index'])
        row=source[key]
        # Stock camera faces north. All saved source rotations in this view are cardinal.
        turns=round(row['angle']/(math.pi/2))
        assert abs(row['angle']-turns*math.pi/2)<1e-5
        w,h=(round(v*32) for v in row['size'])
        ink=frame(row['texture'],w,h,row['tint']).rotate(turns*90,expand=True)
        loc=(math.ceil(row['xy'][0]*32-left-ink.width/2-.5),math.ceil(top-row['xy'][1]*32-ink.height/2-.5))
        reference.alpha_composite(ink,loc)
        if key in admitted:
            old.alpha_composite(ink,loc)
        if layer['distance']<=cutoff:
            tied.alpha_composite(ink,loc)
    target=projected(reference,left,top)
    before=int(np.any(target!=projected(old,left,top),axis=2).sum())
    after=int(np.any(target!=projected(actual,left,top),axis=2).sum())
    print(f'Hybrisa {ORIGIN} north, {DISTANCE} tiles. {len(records)} source decals / {len(pages)} pages. '
          f'Previous admission {limit} with no actors or {limit-32} with 32 actor slots occupied. '
          f'New admission {len(records)} decals with 0–{limit} actor slots occupied. '
          f'640x360 isolated decal-pass differences from stock ordering: {before} before / {after} after.')
    assert before>0 and after==0
    if browser:
        frames=dict(before=old,includingTies=tied,after=actual,stock=reference)
        bounds=(math.ceil((ORIGIN[0]-DISTANCE)*32-left-.5),math.ceil(top-(ORIGIN[1]+DISTANCE)*32-.5),
                math.ceil((ORIGIN[0]+DISTANCE)*32-left-.5),math.ceil(top-(ORIGIN[1]-DISTANCE)*32-.5))
        for label,image in frames.items():
            clipped=Image.new('RGBA',size)
            clipped.paste(image.crop(bounds),bounds[:2])
            frames[label]=clipped
        verify_world(browser,scene_file,frames,pages,side,left,top,evidence)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser',type=Path)
    parser.add_argument('--origin',type=float,nargs=2,default=ORIGIN,help='Grid coordinates of the north-facing camera.')
    parser.add_argument('--scene',type=Path,help='Hybrisa level 0 scene covering 26 tiles around the selected camera.')
    parser.add_argument('--evidence',type=Path,help='Save the assembled before/after view and screen-pixel difference.')
    args=parser.parse_args()
    ORIGIN=tuple(args.origin)
    if bool(args.browser)!=bool(args.scene) or args.evidence and not args.browser:
        parser.error('--scene and --browser must be supplied together')
    verify(args.browser,args.scene,args.evidence)
