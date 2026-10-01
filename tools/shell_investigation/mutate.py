from common import *
import glob, io
from OCP.BRepTools import BRepTools
def dump(s):
    p = f"{HERE}/tmp.brep"; BRepTools.Write_s(s, p); return open(p).read()
changed = 0
for p in sorted(glob.glob(f"{HERE}/capr/*.brep")):
    n = os.path.basename(p)[:-5]
    meta = json.load(open(p[:-5] + ".json")) if os.path.exists(p[:-5] + ".json") else None
    s, o, t = load_case(n)
    a = dump(s); raw_shell(s, o, t); b = dump(s)
    if a != b: changed += 1; print("input mutated:", n)
print("mutated", changed)
