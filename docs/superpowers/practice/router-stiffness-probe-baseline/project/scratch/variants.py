import sys; sys.path.insert(0,'scratch')
import numpy as np
from model import compliance
V = {
 "baseline": {},
 "stub cutter 20.1/12.7": dict(stick=20.1, flute_l=12.7),
 "upright 25": dict(t_up=25.0),
 "upright 30": dict(t_up=30.0),
 "base 20": dict(t_base=20.0),
 "base 25": dict(t_base=25.0),
 "stub+up25+base20": dict(stick=20.1, flute_l=12.7, t_up=25.0, t_base=20.0),
 "stub+up25+base20, rigid": dict(stick=20.1, flute_l=12.7, t_up=25.0, t_base=20.0, joints="rigid"),
 "MGN15H-ish k 87": dict(carriage_k=87e3),
 "spindle shaft 20N/um": dict(spindle_k=20e3),
}
for name, p in V.items():
    worst = np.zeros(3)
    for pose in ((0,0,-40), (-150,-150,40), (150,150,-40), (-150, 150, -40)):
        C, sh = compliance(*pose, p)
        worst = np.maximum(worst, np.diag(C))
    C, sh = compliance(0,0,-40,p)
    print(f"{name:28s} worst diag um/N x {worst[0]:.3f} y {worst[1]:.3f} z {worst[2]:.3f} | centre shares x:",
          {t: round(v,2) for t, v in sorted(sh[0].items(), key=lambda kv: -kv[1])[:4]})
