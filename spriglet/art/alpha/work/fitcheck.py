"""Does the bubble hold body and tail, and does the shrunk baby collar stay on the skin?"""
import sys; sys.path.insert(0,'C:/Users/ezraw/openmind/spriglet/art/tools')
import numpy as np, alpha_shapes as S
f,_,row=S._loft(8,12,60,.0025); b=S.body_skin('high').v
c,r,down=S.JELLY
for n,v in (('tail',f.v),('body',b)):
    v=v[v[:,2]>.05]; e=np.where(v[:,2]<c[2],down,r); print(n,'of bubble wall',np.sqrt((((v-c)[:,:2]/r)**2).sum(1)+((v[:,2]-c[2])/e)**2).max().round(3))
def h(v):
    d=S.unit(v-S.CEN); return ((v-S._skin(d))*d).sum(1)
print('jelly',[ (h(f.v[row==j]).min().round(4),h(f.v[row==j]).max().round(4)) for j in range(9)])
c0=S.tail_root(); v=c0+S.BABY_YOUNG*(f.v-c0); print('baby',[(h(v[row==j]).min().round(4),h(v[row==j]).max().round(4)) for j in range(6)])
