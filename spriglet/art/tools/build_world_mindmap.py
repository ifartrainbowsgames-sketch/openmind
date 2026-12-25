"""Run from docs/spriglet. Writes world-mindmap.png and world-mindmap.md."""
from PIL import Image,ImageDraw,ImageFont
P,N=1,0   # already planned / new idea
D=[
('Catch your frogs','#3f8f4f',[('Free home first','Your worm stick comes with it',P),('Worm on a cord','Throw it in the grass. It pulls? Tap!',P),('First two','A grown-up boy and a grown-up girl',P),('2 a week','The same for everyone',P),('In your inventory','Put him down near the home',P),('Later: bubbles','Common looks, one baby each',N)]),
('Coins and claw game','#b4761c',[('Coins','Hide in the grass, 15 a day',P),('Bugs','Treats, 3 a day. They win trust',N),('Claw machine','5 coins for one game',P),('Gifts','Hats, worm soup, bugs',P),('Miss','Three tries, then you get a bug',N),('Leaf whistle','Play his song and he answers',N)]),
('Win his trust','#c2571f',[('Only gifts count','Three a day: food or clothes',P),('1. Shy','Stays inside the home',P),('2. Curious','Looks out at you. 3 gifts, day 1',N),('3. Friend','Comes out, is tame. 10 gifts, day 4',P),('4. Best friend','Tells secrets. 25 gifts, day 9',N),('5. Family','Calls you by name. 50 gifts, day 17',N)]),
('He talks in bubbles','#4a6fc0',[('Always above him','Never at the house',P),('One gift, one bubble','No gift, no talking',P),('Funny lines','WAAAH! A big monster is outside!',P),('You answer','Hide with me! or I protect you!',P),('New lines','Better friends hear sillier stories',N),('Never spam','It fades away by itself',N)]),
('His home','#2b7f9e',[('Like an aquarium','Two frogs in one home',P),('Shy ones inside','He comes out when he is your friend',P),('Little ones','Stay beside it until they are grown up',N),('Bowl and board','Feeds them, shows how they are doing',P),('Door','Opens wider when he trusts you',P),('Garden','Fence, lantern, mailbox, flowers, a snail',N)]),
('Food a frog really eats','#c0563c',[('Fruit flies','A little treat, you catch them',N),('Crickets','His everyday food',N),('Earthworms','He loves them',N),('Moth','His favourite treat. Sparkle eyes',N),('Jar','20 coins. 20 meals, about 30 days',N),('Worm soup','Makes him well at once',N)]),
('Care and moods','#a3437f',[('Pet and cuddle','Fills up love, but no bubble',N),('Water mist','Frogs love wet skin',N),('Sleep','Naps by himself when tired',P),('Happy','Bounces and pink cheeks',P),('Hungry or lonely','He shows it with his eyes, not words',N),('Sick','Only when nobody feeds him. Never dies',N)]),
('Five kinds of eyes','#6b57b8',[('Everyday eyes','Big anime eyes, his normal look',P),('Sparkle eyes','He got a gift',P),('Dreamy eyes','Yummy! Full and sleepy',P),('Puppy eyes','Hungry, he begs for a snack',N),('Round eyes','Scared of the big monster',N),('Same eye color','Only the mood changes, never his looks',N)]),
('Boys and girls','#8f5a9c',[('Boy and girl','You need both for a baby',P),('Her look','A flower, a bit smaller. No lashes',N),('Half and half','Every baby has the same chance',N),('First 600','300 boys and 300 girls',N),('Same looks','Every color and pattern for both',N),('Always shown','You always see if it is a boy or a girl',N)]),
('Babies','#c24f6e',[('Boy and girl','Both grown up, both your friends',P),('Jelly bubble','He sleeps on his lily leaf',P),('Pop!','When he is done, you get your baby',P),('Glitter tail','His own color, all shiny. He outgrows it',P),('Growing','2 days in the bubble, grown up on day 7',N),('3 babies each','For life, with 7 days of rest',P)]),
('Looks to collect','#8a7a1e',[('8 body colors','New: lavender, pink, snow, midnight',N),('8 patterns','New: hearts, stars, strawberry, galaxy',N),('Eyes','8 colors, 3 shapes, star and heart pupils',N),('Belly and glitter','4 belly colors, 3 kinds of sparkle',N),('Feet, tail, voice','3 feet, 6 tails, 4 funny voices',N),('Collection book','About 1.77 million looks, 10 traits',N)]),
('Dress up','#b0483a',[('Clothes are gifts','They win trust, like food',P),('Ducky hat','Stays full longer for 7 days',N),('Little wizard','One more gift a day counts',N),('Sheriff frog','Shorter rest between babies',N),('Propeller cap','Hops more. Only fun',N),('Forever his','The boost ends, the look stays',N)]),
('Play','#2f8a7d',[('Hop race','First to the finish line',N),('Hide and seek','He hides in the grass, you look',N),('Monster hunt','Chase the monster. It is a snail',N),('Firefly chase','An evening game',N),('Puddle splash','After rain',N),('Frog choir','Each one sings a different note',N)]),
('Friends','#4d7a34',[('Visit','Bring him to a friend',N),('Group hunt','Search the grass together',N),('Cutest Spriglet show','Everyone votes',N),('Gift or trade','His family tree goes with him',P),('Family tree','See parents and grandparents',P),('Rescue meadow','A home for ones nobody wants',N)]),
('Seasons','#96701f',[('Spring','Blossoms, lots of singing',N),('Summer','Pond parties',N),('Autumn','Leaf piles to jump in',N),('Winter','Snuggles up in a warm nest',N),('Rain dance','He dances when it rains',N),('Night glow','Glowing mushrooms and fireflies',N)]),
('Coin shop','#6f6259',[('All free','No Linden dollars, never',P),('First home','Free, with a full bowl',N),('More homes','300 coins for the next one',N),('Food','Jars and worm soup for coins',N),('Boost clothes','50 coins, they help for 7 days',N),('Coins','You cannot buy or sell them',P)]),
]
F=lambda s,b=False: ImageFont.truetype('C:/Windows/Fonts/'+('segoeuib.ttf' if b else 'segoeui.ttf'),s)
W,BH,top=3000,640,250; half=8; Hh=top+half*BH+60
im=Image.new('RGB',(W*2,Hh*2),'#fff8e8'); d=ImageDraw.Draw(im); K=2
def T(x,y,t,f,c,a='lm'): d.text((x*K,y*K),t,font=f,fill=c,anchor=a)
def curve(a,b,c,w):
    (x0,y0),(x1,y1)=a,b; n=60; pts=[]
    for i in range(n+1):
        t=i/n; mx=(x0+x1)/2; u=1-t
        pts.append(((u**3*x0+3*u*u*t*mx+3*u*t*t*mx+t**3*x1)*K,(u**3*y0+3*u*u*t*y0+3*u*t*t*y1+t**3*y1)*K))
    d.line(pts,fill=c,width=w*K,joint='curve')
    for p in (pts[0],pts[-1]): d.ellipse([p[0]-w,p[1]-w,p[0]+w,p[1]+w],fill=c)
T(W/2,70,'The world of Spriglet',F(76*K,True),'#3d2b1c','mm')
T(W/2,150,'Filled dot = decided      Open dot = idea or first guess',F(34*K),'#6b5846','mm')
cx,cy=W/2,top+half*BH/2; R=215
f1,f2,f3=F(42*K,True),F(38*K,True),F(32*K)
warn=[]
items=[]
for i,(t,c,L) in enumerate(D):
    side=-1 if i%2==0 else 1; y=top+(i//2+.5)*BH
    items.append((t,c,L,side,y))
for t,c,L,s,y in items: curve((cx,cy),(cx+s*300,y),c,9)
for t,c,L,s,y in items:
    pw=d.textlength(t,font=f1)/K+56; x0=cx+s*300; x1=x0+s*pw
    lx=cx+s*860
    for j,(n,e,p) in enumerate(L):
        ly=y+(j-2.5)*94
        curve((x1,y),(lx,ly),c,4)
        r=11; ox=lx+s*4
        d.ellipse([(ox-r)*K,(ly-r)*K,(ox+r)*K,(ly+r)*K],fill=c if p else '#fff8e8',outline=c,width=4*K)
        a='lm' if s>0 else 'rm'; tx=lx+s*28
        T(tx,ly-20,n,f2,'#2e2118',a); T(tx,ly+21,e,f3,'#5d4b3b',a)
        for q,f in((n,f2),(e,f3)):
            end=28+860+d.textlength(q,font=f)/K
            if end>W/2-15: warn.append((q,end))
    if pw>520: warn.append((t,pw))
    d.rounded_rectangle([min(x0,x1)*K,(y-40)*K,max(x0,x1)*K,(y+40)*K],40*K,fill=c); T((x0+x1)/2,y-2,t,f1,'white','mm')
pic=Image.open('../../spriglet/art/renders/13_family.png').convert('RGB').crop((87,96,503,512)).resize((2*R*K,2*R*K),Image.LANCZOS)
m=Image.new('L',pic.size,0); ImageDraw.Draw(m).ellipse([0,0,*[v-1 for v in pic.size]],fill=255)
d.ellipse([(cx-R-10)*K,(cy-R-10)*K,(cx+R+10)*K,(cy+R+10)*K],fill='#8a7a1e'); im.paste(pic,(int((cx-R)*K),int((cy-R)*K)),m)
im.resize((W,Hh),Image.LANCZOS).save('world-mindmap.png',optimize=True); print(W,Hh,warn)
md='# The world of Spriglet\n\n**Status:** "Decided" items are product rules or were chosen by the Product Owner. "Idea" items are suggestions or first guesses.\n'
for t,c,L in D: md+=f'\n## {t}\n\n'+''.join(f'- **{n}:** {e} ({"decided" if p else "idea"})\n' for n,e,p in L)
open('world-mindmap.md','w',encoding='utf-8',newline='\n').write(md)
