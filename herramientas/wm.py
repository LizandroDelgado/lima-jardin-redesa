import sys, math
from PIL import Image, ImageDraw, ImageFont
F='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
LEY='Imágenes ilustrativas. Diseño sujeto a cambios.'
def leyenda(im,s):
    d=ImageDraw.Draw(im); W,H=im.size; f=ImageFont.truetype(F.replace('-Bold',''),int(17*s))
    tw=d.textlength(LEY,font=f); x0,y0=28*s,H-28*s-36*s
    d.rounded_rectangle([x0,y0,x0+tw+32*s,y0+36*s],radius=10*s,fill=(15,38,34,170))
    d.text((x0+16*s,y0+8*s),LEY,font=f,fill=(239,230,210,255))
def watermark(src, dst, s=None):
    _o=Image.open(src); ICC=_o.info.get('icc_profile'); im=_o.convert("RGBA"); W,H=im.size; s=s or min(W/1600,H/900)
    # tiled diagonal text
    tile=Image.new('RGBA',(W*2,H*2),(0,0,0,0)); d=ImageDraw.Draw(tile)
    f=ImageFont.truetype(F,int(40*s)); txt='REDESA  ·  PROPUESTA'
    tw=d.textlength(txt,font=f); stepx=int(tw+140*s); stepy=int(190*s)
    for j,y in enumerate(range(0,H*2,stepy)):
        off=(j%2)*stepx//2
        for x in range(-stepx+off,W*2,stepx):
            d.text((x,y),txt,font=f,fill=(255,255,255,62))
    tile=tile.rotate(28,resample=Image.BICUBIC,center=(W,H)).crop((W//2,H//2,W//2+W,H//2+H))
    im=Image.alpha_composite(im,tile)
    # corner badge
    d=ImageDraw.Draw(im); fb=ImageFont.truetype(F,int(30*s)); fs=ImageFont.truetype(F.replace('-Bold',''),int(17*s))
    l1='REDESA'; l2='Propuesta conceptual · Uso exclusivo de presentación'
    w=max(d.textlength(l1,font=fb),d.textlength(l2,font=fs))+44*s; h=86*s
    x0,y0=W-w-28*s,H-h-28*s
    if W < H: y0 = H-h-28*s-36*s-24*s   # vertical: insignia arriba de la leyenda
    d.rounded_rectangle([x0,y0,x0+w,y0+h],radius=12*s,fill=(15,38,34,215))
    d.text((x0+22*s,y0+12*s),l1,font=fb,fill=(196,220,60,255))
    d.text((x0+22*s,y0+52*s),l2,font=fs,fill=(239,230,210,255))
    leyenda(im,s)
    out=im.convert('RGB')
    if dst.endswith('.png'): out.save(dst,icc_profile=ICC)
    else: out.save(dst,quality=92,optimize=True,icc_profile=ICC)
def limpia(src,dst,s=None):
    _o=Image.open(src); ICC=_o.info.get('icc_profile'); im=_o.convert('RGBA'); W,H=im.size; leyenda(im,s or min(W/1600,H/900)); im.convert('RGB').save(dst,quality=100,subsampling=0,icc_profile=ICC)
args=sys.argv[1:]; fn=watermark
if args and args[0]=='--limpia': fn=limpia; args=args[1:]
for a,b in zip(args[0::2],args[1::2]): fn(a,b)
