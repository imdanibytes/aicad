import sys, time, importlib
sys.path.insert(0, '.')
import aicad
from aicad import build
from parts import odd
for name in sys.argv[1:]:
    t=time.time()
    try:
        r=build(getattr(odd,name)(),level="heavy")
        print("==",name,"ok",r.ok,round(time.time()-t),"s")
        for c in r.checks:
            if "'day'" in c.name or c.status!="pass": print("   ",c.status,c.code,c.name[-70:],"|",c.message.split(": ",1)[-1][:330])
        if not r.checks or not r.ok: print("   ",str(r)[:500])
    except Exception as e:
        import traceback; print("== RAISED",name,traceback.format_exc()[-500:])
