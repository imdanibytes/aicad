"""R3 feasibility (plates), item 3: the cost on the router, as R3 would run it (the plates not sliced: R2's slicing of
them skipped, `router_common.swapped_loop(..., slice_=False)`), mean coupling at N 16 and 20, against R2's loop, three
repeats each, single-threaded BLAS (OMP_NUM_THREADS=1: the machine is shared; threaded BLAS thrashed, 60x slower on a
975-square Cholesky). Both of the router's tip checks share one loop (`tip._LOOPS`), so a build pays the shape once and
the solves twice.

    OMP_NUM_THREADS=1 uv run python tools/quiet.py "<this folder>/cost.py" > cost.out.txt"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import router_common as rc  # noqa: E402

got, result, dt = rc.build()
c = got["tip_ok wood"]
from aicad.kernel import tip  # noqa: E402

plates = [k for k, t in c["loop"].terms.items() if t is not None and t.cls == "plate" and not k.startswith("brackets")]
print(f"router built {dt:.1f}s; plates swapped: {plates}")
for rep in range(3):
    t0 = time.perf_counter()
    shape = tip._shape(c["node"], c["decl"], c["profile"])
    loop = tip._bind(shape, c["node"], c["decl"], c["declared"])
    t1 = time.perf_counter()
    b, _, ts = rc.bands(c["node"], loop, c["decl"])
    print(f"  R2: shape {t1 - t0:.2f}s, solve_loop {ts:.2f}s; X soft {b[0]['soft'][0]:.1f}µm")
    for N in (16, 20):
        lp, log, b, rd, tshape, tsolve = rc.swapped_loop(c, plates, "mean", N, slice_=False)
        se = sum(e.get("total_s", 0.0) for e in log)
        print(f"  SE mean N{N}, unsliced: shape {tshape:.2f}s (the superelements {se:.2f}s of it), solve_loop "
              f"{tsolve:.2f}s; X {b[0]['stiff'][0]:.1f}-{b[0]['soft'][0]:.1f}µm")
