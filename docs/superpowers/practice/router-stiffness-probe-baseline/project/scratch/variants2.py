import sys; sys.path.insert(0,'scratch')
import numpy as np
from model import compliance
for name, p in {"baseline": {}, "spindle 50 N/um": dict(spindle_k=50e3), "spindle 20 N/um": dict(spindle_k=20e3),
                "spindle 10 N/um": dict(spindle_k=10e3), "stub+up25+base20, spindle 20": dict(stick=20.1, flute_l=12.7, t_up=25.0, t_base=20.0, spindle_k=20e3)}.items():
    C,_ = compliance(0,0,-40,p); print(name, np.round(np.diag(C),3))
