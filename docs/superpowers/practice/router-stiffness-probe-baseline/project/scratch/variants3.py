import sys; sys.path.insert(0,'scratch')
import numpy as np
from model import compliance
STUB = dict(stick=20.1, flute_l=12.7)
V = {
 "stub": STUB,
 "stub+up20": dict(STUB, t_up=20.0),
 "stub+up25": dict(STUB, t_up=25.0),
 "stub+base16": dict(STUB, t_base=16.0),
 "stub+up20+base16": dict(STUB, t_up=20.0, t_base=16.0),
 "stub+up25+base16": dict(STUB, t_up=25.0, t_base=16.0),
 "stub+up25+base16 rigid": dict(STUB, t_up=25.0, t_base=16.0, joints="rigid"),
 "stub+up25+base16 spindle20": dict(STUB, t_up=25.0, t_base=16.0, spindle_k=20e3),
}
for name, p in V.items():
    worst = np.zeros(3)
    for pose in ((0,0,-40), (-150,-150,40), (150,150,-40), (-150, 150, -40), (0,-150,-40), (150,-150,40)):
        C, sh = compliance(*pose, p); worst = np.maximum(worst, np.diag(C))
    print(f"{name:30s} worst um/N x {worst[0]:.3f} y {worst[1]:.3f} z {worst[2]:.3f}")
