"""Rebuild the opaque pixel runs shared by the scene exporter and the client."""
from pathlib import Path

import yaml
from PIL import Image

root = Path(__file__).resolve().parents[2]
resources = root / 'Content.CMU/Resources'
client = Path('Content.CMU/Client/ThreeD/Scene')
toolsPath = Path('Tools/three_d')
table = resources / 'ThreeD/Prototypes/World/planet_deck_grates_art.yml'
art = {}
for entry in yaml.safe_load(table.read_bytes()):
    if 27388 <= entry['atlasIndex'] <= 27405:
        path = resources / entry['texture'].lstrip('/')
        art[entry['atlasIndex']] = (entry, Image.open(path).convert('RGBA'))

def save(path, text):
    (root / path).write_bytes(text.encode('utf-8'))

def strips(im,transpose=False):
 if transpose:im=im.transpose(Image.Transpose.TRANSPOSE)
 boxes=[];last={}
 for y in range(im.height):
  active={};x=0
  while x<im.width:
   c=im.getpixel((x,y));a=x;x+=1
   while x<im.width and im.getpixel((x,y))==c:x+=1
   key=a,x,c
   if key not in last:
    box=[a,y,x,y+1,c];boxes.append(box)
   else:box=last[key];box[3]=y+1
   active[key]=box
  last=active
 return [(y,x,v,u,c) if transpose else (x,y,u,v,c)for x,y,u,v,c in boxes]
def runs(im):return min((strips(im),strips(im,True)),key=len)
pytable=['# Opaque source rectangles in pixel coordinates, measured from the upper left.',
         '# Generated from planet_deck_grates_art.yml by author_deck_grate_runs.py.', 'GRATE_RUNS = {']
cstable=['// Generated from planet_deck_grates_art.yml by author_deck_grate_runs.py.',
         'namespace Content.Client.CMU14.ThreeD.Scene;', '',
         'internal static class CMU3DDeckGrateRuns','{',
         '    internal readonly record struct Run(byte Left, byte Top, byte Right, byte Bottom, byte R, byte G, byte B);',
         '    internal static readonly (int Width, int Height, Run[] Pixels)[] Surfaces = new (int, int, Run[])[]','    {']
assert list(art)==list(range(27388,27406))
for i,(q,im)in art.items():
 pytable.append(f"    '{q['id']}': ({im.width}, {im.height}, (")
 cstable.extend([f'        ({im.width}, {im.height}, new Run[]  // {i}', '        {'])
 for x,y,u,v,(red,green,blue,alpha) in runs(im):
  assert alpha==255
  pytable.append(f"        ({x}, {y}, {u}, {v}, '#{red:02X}{green:02X}{blue:02X}'),")
  cstable.append(f'            new({x}, {y}, {u}, {v}, {red}, {green}, {blue}),')
 pytable.append('    )),');cstable.append('        }),')
pytable.append('}');cstable.extend(['    };','}'])
save(toolsPath/'deck_grate_runs.py','\n'.join(pytable)+'\n')
save(client/'CMU3DDeckGrateRuns.cs','\n'.join(cstable)+'\n')
