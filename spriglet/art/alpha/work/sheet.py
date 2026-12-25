"""Join the check rows into alpha/check.png."""
from PIL import Image, ImageDraw, ImageFont
W='C:/Users/ezraw/openmind/spriglet/art/alpha/'
j=Image.new('RGB',(1920,884),(255,250,235))
for k in range(6): j.paste(Image.open(f'{W}work/join{k}.png').convert('RGB').crop((3,0,637,440)),((k%3)*640+3,(k//3)*444))
j.save(W+'work/join.png')
rows=[('big','The whole baby, three-quarter view'),('front','Four frogs assembled from the exported files'),('hats','The six hats: strawberry, garden, ducky, wizard, sheriff, propeller. All three eye shapes, girls 94%'),('hatsback','The hats from the side and back'),('talk','Talking. The words stand in for the hover text, which starts 0.6 of the local Z size above the middle of sg_leaf'),('side','Same frogs, side'),('back','Same frogs, back'),
('young','Bubble, baby, and the baby from behind'),('views','Baby from the front, side, back and straight behind'),('join','Close-up of the baby tail join, side and back: coral, midnight, butter'),('lids','Eyelids: closed and expressions, tinted like the body'),('younglods','Baby at LOD high, medium, low, lowest (enlarged)'),('jellylods','Bubble at LOD high, medium, low, lowest (enlarged)'),('talklods','Speech bubble at LOD high, medium, low, lowest (enlarged)'),('hatlods','Hats at LOD high, medium, low, lowest (enlarged)'),('lods','One frog at LOD high, medium, low, lowest (enlarged)')]
ims=[Image.open(f'{W}work/{r}.png').convert('RGB') for r,_ in rows]
H=sum(i.height+34 for i in ims); s=Image.new('RGB',(1920,H),(255,250,235)); d=ImageDraw.Draw(s)
f=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',21); y=0
for (r,t),i in zip(rows,ims):
    d.text((14,y+3),t,font=f,fill=(70,50,45)); s.paste(i,(0,y+34)); y+=i.height+34
s.save(W+'check.png'); print(s.size)
