"""Rebuild UBUNDROID launcher artwork using Pillow (no SVG rasterizer needed)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps

scale=4
size=512*scale
def coords(values):return tuple(round(v*scale) for v in values)
mask=Image.new('L',(size,size));draw=ImageDraw.Draw(mask)
draw.rounded_rectangle(coords((16,16,496,496)),radius=100*scale,fill=255)
gradient=Image.linear_gradient('L').resize((size,size))
tile=ImageOps.colorize(gradient,'#FF8A45','#E95420').convert('RGBA')
tile.putalpha(mask)
line=ImageDraw.Draw(tile)
line.rounded_rectangle(coords((17,17,495,495)),radius=99*scale,outline='#FFAD70',width=2*scale)
line.rounded_rectangle(coords((128,86,384,442)),radius=52*scale,outline='white',width=22*scale)
def stroke(points,color,width):
 line.line([coords(point) for point in points],fill=color,width=width*scale,joint='curve')
 for x,y in (points[0],points[-1]):
  r=width/2
  line.ellipse(coords((x-r,y-r,x+r,y+r)),fill=color)
stroke([(200,56),(224,90)],'#481035',14)
stroke([(312,56),(288,90)],'#481035',14)
stroke([(226,120),(286,120)],'#481035',12)
stroke([(232,405),(280,405)],'white',12)
u=Image.new('L',(size,size));ud=ImageDraw.Draw(u)
points=[(188,190),(188,276)]
for n in range(101):
 t=n/100;v=1-t
 points.append((v**3*188+3*v*v*t*188+3*v*t*t*324+t**3*324,v**3*276+3*v*v*t*364+3*v*t*t*364+t**3*276))
points.append((324,190))
ud.line([coords(point) for point in points],fill=255,width=32*scale,joint='curve')
for x,y in (points[0],points[-1]):ud.ellipse(coords((x-16,y-16,x+16,y+16)),fill=255)
letter=ImageOps.colorize(gradient,'#562047','#250019').convert('RGBA');letter.putalpha(u)
tile=Image.alpha_composite(tile,letter)
root=Path(__file__).resolve().parent/'icons';root.mkdir(exist_ok=True)
for target in (16,24,32,48,64,128,256,512):tile.resize((target,target),Image.Resampling.LANCZOS).save(root/f'ubundroid-{target}.png')
