"""R3 feasibility, item C: today's reference against the kinematic one (kin.py) on the tests' known hard cases.

Run: uv run python tools/quiet.py "<this dir>/c_cases.py"   (KIN_MODE=own|global|unit picks kin.py's scaling)
Per case and load: each solver's outcome (mechanism / refused / Undecided / finite: its largest displacement) on
today's reference and on the kinematic one; on `Linear`'s classification the free motions' count, the softest real
mode over the largest (scaled) and its gap to the free run, the load's work and reach (`_Free.work`, `bound`, over
its size and scale as `verdict` takes them), and the angle between the two references' free spaces."""
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
sys.path[:0] = [HERE, REPO]

import aicad.structure.frame as fr  # noqa: E402
import kin  # noqa: E402
from aicad.structure.frame import IllConditioned, Linear, Undecided, Unsolved, solve  # noqa: E402
from tests.structure.test_fuzz_r2_drive_per_load import armed, crit  # noqa: E402
from tests.structure.test_fuzz_r2_linear import R_I1, _rot, slender, tip_loads  # noqa: E402
from tests.structure.test_r2_drive_gaps import _arm, _hidden  # noqa: E402


def cases():
    out = []
    f, fixed, tip, R = slender(R_I1, free=(0,), at=2)
    out.append(("I1 slender repro: 1000x8 rods, last joint free along x", f, fixed, tip_loads(R, tip)))
    f, fixed, tip, R = slender(np.eye(3), rod=(1000.0, 0.5), block=(20.0, 100.0), free=(3,), at=2)
    out.append(("ill-conditioned hair: 1000x0.5 rods, last joint free about x", f, fixed, tip_loads(R, tip)))
    for side in (1.2, 1.0, 2.0):
        f, fixed, tip, R = slender(np.eye(3), rod=(1000.0, side), block=(20.0, 100.0), free=(0,), at=0)
        out.append((f"wire 1000x{side} rods, root free along x", f, fixed, tip_loads(R, tip)))
    for side, L in ((2.0, 1800.0), (2.6, 2000.0)):
        f, fixed, tip, R = slender(_rot(0.3, 0.7, 1.1), rod=(L, side), block=(20.0, 100.0), free=(), at=0)
        out.append((f"sound rods {L:g}x{side} (no free joint), turned", f, fixed, tip_loads(R, tip)))
    f, fixed, tip, R = slender(np.eye(3), rod=(1000.0, 2.0), free=(0,), at=0)
    out.append(("undecided: 1000x2 rods free along x, 30N across turned 3e-3", f, fixed,
                [{tip: np.r_[30 * np.sin(3e-3), 30 * np.cos(3e-3), 0, 0, 0, 0]}]))
    turn = (5.859079748638109, 2.5781963064388562, 1.3522793502612653)
    f, fixed, tip, R = slender(_rot(*turn), (1804.6705280613473, 6.512323307646627),
                               (20.409114452176368, 132.47411976686396), (3,), 2)
    out.append(("turned chain 1805x6.5 free about x (loads 1, 2 Undecided)", f, fixed, tip_loads(R, tip)))
    for rod, at, drive in [((1000.0, 2.0), 0, 3e-3), ((1000.0, 3.0), 0, 3e-4), ((2000.0, 3.0), 0, 1e-5),
                           ((2000.0, 3.0), 2, 1e-5), ((1000.0, 6.0), 0, 1e-5), ((2000.0, 6.0), 2, 3e-4)]:
        f, fixed, tip, R = slender(np.eye(3), rod=rod, free=(0,), at=at)
        out.append((f"slender slide {rod[0]:g}x{rod[1]:g} at {at}, drive {drive:g}", f, fixed,
                    [{tip: np.r_[30 * np.sin(drive), 30 * np.cos(drive), 0, 0, 0, 0]}]))
    f, fixed, tip, load = _hidden()
    out.append(("hidden (A3rr I1): 1666x5.15 rods, load square to Linear's free motion", f, fixed, [load]))
    for with_rod in (False, True):
        f, fixed, tip, load = crit(with_rod)
        out.append((f"crit (A2rr C1), rod {with_rod}: 0.06N of 30N along a slide", f, fixed, [load]))
    f, fixed, tip = _arm()
    out.append(("arm of 100 nodes, 3e-6 toward its slide / square", f, fixed,
                [{tip: np.r_[30 * np.sin(3e-6), 0, 30 * np.cos(3e-6), 0, 0, 0]}, {tip: np.r_[0, 0, 30.0, 0, 0, 0]}]))
    f, fixed, tip, load = armed(_rot(1.0, 2.0, 0.5), [(0, 1000.0, 2.0, (0.0, -1.5707963, 0.0)),
                                                      (4, 800.0, 2.5, (1.0, 0.3, 0.2))], 1e-5, 0.4)
    out.append(("armed, two slender rods hung, drive 1e-5", f, fixed, [load]))
    return out


def outcome(fn):
    try:
        u = fn()
        return f"finite {float(np.nanmax(np.abs(u))):.4g}"
    except Unsolved:
        return "mechanism"
    except Undecided as e:
        return f"Undecided({'capped' if e.capped else 'grey'})"
    except IllConditioned:
        return "ill-conditioned"


def lin_outcomes(f, fixed, loads):
    out = []
    for load in loads:
        def one():
            got = Linear(f, fixed).solve([load], keep=True)
            if got.modes[0] is not None:
                raise Unsolved(got.modes[0])
            return got.u[0]
        out.append(outcome(one))
    return out


def sol_outcomes(f, fixed, loads):
    return [outcome(lambda load=load: solve(f, fixed, load).u) for load in loads]


def spectrum(f, fixed, loads):
    """(free count, softest real over largest, gap, per load (work/size/scale, reach/size), Q) on Linear's ref."""
    lin = Linear(f, fixed)
    kvec = lin._kvec(None)
    A = getattr(lin, "_Akin", None) if kin._ORIG else None
    ref = np.concatenate([fr.reference(k, c) for k, c in zip(kvec.reshape(-1, 6), lin._scales)])
    K = (A if A is not None else lin.A) + (lin.H.T * ref) @ lin.H
    d = fr._jacobi(K)
    w = np.linalg.eigvalsh(K / d[:, None] / d[None, :])
    rel = np.maximum(w / w[-1], fr.ROUNDED)
    try:
        free = lin._classified(None)
    except IllConditioned:
        return None, float(rel[0]), None, [], None, rel[:4]
    nf = free.Q.shape[1]
    soft = float(rel[nf]) if nf < len(rel) else None
    gap = soft / float(rel[nf - 1]) if nf else None
    per = []
    for load in loads:
        F = np.zeros(6 * len(f.nodes))
        for n, v in load.items():
            F[6 * n:6 * n + 6] += v
        Fr = lin.Z.T @ F
        size = float(np.linalg.norm(F))
        at = lin.Z[fr._loaded(F, len(f.nodes))]
        s = free.scale(Fr, size, at)
        per.append((free.work(Fr) / (size * s), free.bound(Fr) / size))
    return nf, soft, gap, per, (lin.Z @ free.Q if nf else None), rel[:4]


def angle(Qa, Qb):
    if Qa is None or Qb is None or Qa.shape[1] != Qb.shape[1]:
        return None
    qa, qb = np.linalg.qr(Qa)[0], np.linalg.qr(Qb)[0]
    s = np.linalg.svd(qb - qa @ (qa.T @ qb), compute_uv=False)
    return float(s.max())


def main():
    mode = os.environ.get("KIN_MODE", "own")
    print(f"kinematic scaling: {mode}; DRIVEN {fr.DRIVEN:g}, REACH_CAP {fr.REACH_CAP:g}, FREE_LEAK {fr.FREE_LEAK:g}")
    changed = 0
    for name, f, fixed, loads in cases():
        t = time.perf_counter()
        today = (lin_outcomes(f, fixed, loads), sol_outcomes(f, fixed, loads), spectrum(f, fixed, loads))
        t1 = time.perf_counter()
        kin.install(mode)
        try:
            kinem = (lin_outcomes(f, fixed, loads), sol_outcomes(f, fixed, loads), spectrum(f, fixed, loads))
        finally:
            kin.uninstall()
        t2 = time.perf_counter()
        print(f"\n{name}  ({len(f.nodes)} nodes, {len(f.beams)} beams; today {t1 - t:.3f}s, kinematic {t2 - t1:.3f}s)")
        for label, (lo, so, (nf, soft, gap, per, Q, low)) in (("today", today), ("kinem", kinem)):
            gaps = "refused, lowest rel " + ", ".join(f"{x:.2g}" for x in low) if nf is None else \
                f"{nf} free, softest real {soft:.3g}, gap {gap:.3g}" if nf else f"0 free, softest {soft:.3g}"
            print(f"  {label}: {gaps}")
            for c, (a, b) in enumerate(zip(lo, so)):
                wr = f"work {per[c][0]:.3g}, reach {per[c][1]:.3g}" if c < len(per) else ""
                print(f"     load {c}: Linear {a:24s} solve {b:24s} {wr}")
        ang = angle(today[2][4], kinem[2][4])
        if ang is not None:
            print(f"  free spaces apart by sin {ang:.3g}")
        for c in range(len(loads)):
            if today[0][c].split()[0] != kinem[0][c].split()[0] or today[1][c].split()[0] != kinem[1][c].split()[0]:
                changed += 1
    print(f"\nloads whose outcome changes in either solver: {changed}")
    print(f"kinematic reference builds {kin.STATS['builds']}, {kin.STATS['seconds']:.3f}s")


if __name__ == "__main__":
    main()
