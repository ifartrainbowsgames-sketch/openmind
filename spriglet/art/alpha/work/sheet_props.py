"""Join the rows of alpha_props_check.py into home.png, net.png and things.png."""
from PIL import Image, ImageDraw, ImageFont
W='C:/Users/ezraw/openmind/spriglet/art/alpha/'
F=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',23); BG=(255,240,199); INK=(84,56,38)
def sheet(out,width,rows):
    done=[]
    for parts in rows:
        k=width/sum(Image.open(f'{W}work/{n}.png').width for n,_ in parts)
        ims=[(Image.open(f'{W}work/{n}.png').convert('RGB'),t) for n,t in parts]
        ims=[(i.resize((round(i.width*k),round(i.height*k)),Image.LANCZOS),t) for i,t in ims]
        r=Image.new('RGB',(width,max(i.height for i,_ in ims)+40),BG); d=ImageDraw.Draw(r); x=0
        for i,t in ims: r.paste(i,(x,40)); d.text((x+16,5),t,font=F,fill=INK); x+=i.width
        done.append(r)
    o=Image.new('RGB',(width,sum(r.height for r in done)),BG); y=0
    for r in done: o.paste(r,(0,y)); y+=r.height
    o.save(W+out); print(out,o.size)
sheet('home.png',1880,[[('homemain','The mushroom house: one peeks out, one tame frog in front')],[('hometwo','Room for two'),('homeshy','Shy: the door is open 20 degrees')],[('homeout','Both in front of the house, with hats'),('homecut','From above, without the cap: two grown-ups with hats fit')],[('homeback','From behind')],[('homelods','LOD high, medium, low, lowest (enlarged)')]])
sheet('things.png',1900,[[('bugs','Cricket, fruit flies, earthworm, moth')],[('food','Worm soup, jar of crickets, jar of worms'),('gifts','The six hats as gifts')],[('spot','The frog spot: quiet, somebody looks out at the worm, a coin flies out')],[('thinglods','LOD high, medium, low, lowest (enlarged, not to the same scale)')]])
sheet('stick.png',1700,[[('stick','The worm stick. Hand, sleeve and cord are stand-ins: the cord will be a particle ribbon')],[('bait','The worm holds on to a bow, no hook. The leaf coin')],[('stickviews','LOD high, medium, low, lowest')]])
sheet('claw.png',2000,[[('clawmain','The claw machine beside a grown-up frog. A garden hat waits in the tray'),('clawfront','The claw at the left end of its rail')],[('clawclose','The claw at its lowest point'),('clawback','From behind and from the side')],[('clawprizes','sg_prize, one face each: bug, worm soup, strawberry, garden, ducky, wizard, sheriff, propeller')],[('clawlods','LOD high, medium, low, lowest (enlarged)')]])
sheet('shop.png',1900,[[('market','Frog spot, claw machine and Coin shop side by side, with a grown-up frog in front')],[('shopmain','The Coin shop')],[('shopclose','On the counter: a model of the home, a jar, soup, two hats, and the shopkeeper'),('shopback','From behind and from the side')],[('shoplods','LOD high, medium, low, lowest (enlarged)')]])
