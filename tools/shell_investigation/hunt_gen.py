import random, sys
sys.path.insert(0, "/Users/danibytes/workspace/aicad")
from tests.kernel.test_fuzz_ops import apply
from aicad.kernel.op_guards import box
from aicad.kernel.tagged import KernelOpError
seed, start, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
rng = random.Random(seed)
progs = []
for _ in range(start + n):
    base = (rng.uniform(10, 60), rng.uniform(10, 60), rng.uniform(10, 60))
    steps = [(rng.choice(["hole", "revolve", "revolve", "fillet", "pocket", "boss"]), rng.uniform(.2, .8), rng.uniform(.2, .8), rng.uniform(.5, 4), rng.randrange(-100, 1000)) for _ in range(rng.randrange(1, 4))]
    steps += [("shell", rng.uniform(.2, .8), rng.uniform(.2, .8), rng.uniform(.5, 4), rng.randrange(0, 1000)) for _ in range(rng.randrange(1, 3))]
    progs.append((base, steps))
for k, (base, steps) in enumerate(progs[start:], start):
    print(k, flush=True, file=sys.stderr)
    part = box("base", *base)
    for i, s in enumerate(steps):
        try:
            after, _ = apply(part, i, *s)
        except KernelOpError:
            continue
        if after is not None: part = after
