import sys; sys.path.insert(0,'scratch')
import numpy as np
from model import compliance, R2
for pose in ((0,0,-40),(-150,-150,40)):
    C,sh = compliance(*pose, R2)
    print(pose, "C diag", np.round(np.diag(C),3))
    for k,nm in enumerate("xyz"):
        print("  ",nm, {t: round(float(v)*C[k,k]*30,1) for t,v in sorted(sh[k].items(), key=lambda kv:-kv[1]) if v>0.01}, "um at 30N (share x total)")
