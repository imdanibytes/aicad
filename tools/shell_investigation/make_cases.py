from common import *
from tests.kernel.test_fuzz_ops import REGRESSIONS, apply, planar_tags, consumed_tags
from aicad.kernel.op_guards import box
from aicad.kernel.tagged import KernelOpError
for name, ((w,d,h), steps) in REGRESSIONS.items():
    if not any(s[0]=="shell" for s in steps): continue
    part = box("base", w, d, h)
    for i, (op,u,v,amount,pick) in enumerate(steps):
        if op == "shell":
            tags = (pick < 0 and consumed_tags(part)) or planar_tags(part)
            tag = tags[pick % len(tags)]
            faces = part.ref(tag.feature, tag.role, tag.source)
            save_case(f"{name}_{i}", part.shape, [k.face for k in faces], amount/2)
            print("saved", name, i)
        try:
            after, _ = apply(part, i, op, u, v, amount, pick)
        except KernelOpError as e:
            print("  refused", name, i, op, str(e)[:150]); continue
        if after is not None: part = after
