from PIL import Image
def st(rows,out):
    ims=[]
    for r in rows:
        p=[Image.open(f'{n}.png').convert('RGB') for n in r]
        o=Image.new('RGB',(sum(i.width for i in p),max(i.height for i in p)));x=0
        for i in p:o.paste(i,(x,0));x+=i.width
        ims.append(o)
    o=Image.new('RGB',(max(i.width for i in ims),sum(i.height for i in ims)));y=0
    for i in ims:o.paste(i,(0,y));y+=i.height
    o.save(out)
st([['bugs'],['food','gifts'],['spot'],['thinglods']],'look/t2.png')
st([['homemain'],['hometwo','homeshy'],['homeback'],['homelods'],['homecut','netmain'],['netviews']],'look/h2.png')
