import sys; sys.path.insert(0,'scratch')
import numpy as np
from model import *
fe, d = build(0,0,-40,(1,0,0))
for nm in ("UL0.0","UL272.5","UR0.0","UR272.5","X0","X16","XB","ZP","TB","YB","T"):
    n = fe.n(nm); print(nm, np.round(fe.u[6*n:6*n+3]*1000,3), "um", np.round(fe.u[6*n+3:6*n+6]*1e6,2),"urad")
en = fe.energy_by_tag(); print({k: round(v*2*1000,3) for k,v in en.items()})
