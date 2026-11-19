from common import *
from tests.kernel.test_fuzz_ops import REGRESSIONS, apply, planar_tags, consumed_tags
from aicad.kernel.op_guards import box
from aicad.kernel.tagged import KernelOpError
which = sys.argv[1:] or [n for n,(b,s) in REGRESSIONS.items() if any(x[0]=="shell" for x in s)]
for name in which:
    (w,d,h), steps = REGRESSIONS[name]
    part = box("base", w, d, h)
    for i, (op,u,v,amount,pick) in enumerate(steps):
        if op == "shell":
            tags = (pick < 0 and consumed_tags(part)) or planar_tags(part)
            tag = tags[pick % len(tags)]
            faces = [k.face for k in part.ref(tag.feature, tag.role, tag.source)]
            if faces:
                a = sig(raw_shell(part.shape, faces, amount/2))
                b = sig(raw_shell(part.shape, faces, amount/2))
                s2, o2, t2 = load_case(f"{name}_{i}")
                c = sig(raw_shell(s2, o2, t2))
                print(name, i, "raw1", a, "\n   raw2", b, "\n   brep", c)
        try:
            after, _ = apply(part, i, op, u, v, amount, pick)
        except KernelOpError as e:
            print("  refused", i, op, str(e)[:120]); continue
        if op == "shell" and faces:
            print("   after aicad shell, raw3", sig(raw_shell(part.shape, faces, amount/2)))
        if after is not None: part = after
