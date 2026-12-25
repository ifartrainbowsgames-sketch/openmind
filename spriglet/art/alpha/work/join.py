"""join.py out.png row row ... : stack rendered rows to look at them"""
import sys
from PIL import Image
ims=[Image.open(f'{f}.png').convert('RGB') for f in sys.argv[2:]]
s=Image.new('RGB',(max(i.width for i in ims),sum(i.height for i in ims)));y=0
for i in ims: s.paste(i,(0,y));y+=i.height
s.save(sys.argv[1])
