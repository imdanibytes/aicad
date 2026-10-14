import sys; sys.path.insert(0,'scratch')
import numpy as np
from model import compliance
for name,p in {"stick 32.8 (2in OAL)":dict(stick=32.8,flute_l=12.7,t_up=20.0,t_base=16.0),
               "stick 20.1 (1.5in OAL)":dict(stick=20.1,flute_l=12.7,t_up=20.0,t_base=16.0),
               "stick 45.5 up20 base16":dict(t_up=20.0,t_base=16.0)}.items():
    worst=np.zeros(3)
    for pose in ((0,0,-40),(-150,-150,40),(150,150,-40),(-150,150,-40),(0,-150,-40),(150,-150,40)):
        C,_=compliance(*pose,p); worst=np.maximum(worst,np.diag(C))
    print(name, np.round(worst,3))
