import sys; sys.path.insert(0,'scratch')
import numpy as np
from model import compliance, R2
for nx,ny in ((21,20),(31,29),(41,39)):
    C,_=compliance(0,-150,-40,dict(R2,base_pitch_x=nx,base_pitch_y=ny)); print(nx,ny,np.round(np.diag(C),3))
