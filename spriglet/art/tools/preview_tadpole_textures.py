import sys; from pathlib import Path
sys.path.insert(0,"C:/Users/ezraw/openmind/spriglet/art/tools"); S=sys.argv[1]
import numpy as np, build_textures as B
from PIL import Image
c=B.BodyCanvas(1024)
bc={g["BC"] for n,g in B.expand(B.P.MANIFEST["textures"]["spriglet_body"]) if n.startswith("body_BC03")}.pop()
pt=list(B.P.ALLELES["PT"].values()); print(pt)
keep=c.p[:,2]>.19
for k in ("ao","crease","ink"): setattr(c,k,np.where(keep,getattr(c,k),0))
c.thigh=c.thigh*0
B.P.thigh=lambda p: np.full(len(p),9.0)      # no thighs yet: one clean round belly
B.save(B.paint_body(c,bc,"clear" if "clear" in pt else pt[0]),"tp_body",Path(S)/"fam")
a=np.array(Image.open(S+"/fam/girl.png").convert("RGB")).astype(float); n=a.shape[1]//8
a[:n,:n]=np.clip(a[n:2*n,4*n:5*n]*[1.0,.80,1.15],0,255)       # sleeping: closed frame, coral lids
Image.fromarray(a.astype("uint8")).save(S+"/fam/tp_sleep.png")
