"""R3 feasibility, item C on the router: every `Linear` the two tip_ok loops built (router_probe.py's
router_linear.pkl), every placement and zero pattern their solves used, classified on today's reference and on the
kinematic one (kin.py); per pattern the free motions, the softest real mode and gap, and each load's verdict, work
and reach.

Run: uv run python tools/quiet.py "<this dir>/c_router.py" """
import os
import pickle
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import aicad.structure.frame as fr  # noqa: E402
import kin  # noqa: E402


def classify(lin, ks):
    kvec = lin._kvec(ks)
    t = time.perf_counter()
    try:
        free = lin._classified(ks)
    except fr.IllConditioned:
        return None, time.perf_counter() - t, None
    dt = time.perf_counter() - t
    A = lin._Akin if kin._ORIG else lin.A
    ref = np.concatenate([fr.reference(k, c) for k, c in zip(kvec.reshape(-1, 6), lin._scales)])
    K = A + (lin.H.T * ref) @ lin.H
    d = fr._jacobi(K)
    w = np.linalg.eigvalsh(K / d[:, None] / d[None, :])
    rel = np.maximum(w / w[-1], fr.ROUNDED)
    return free, dt, rel


def main():
    data = pickle.load(open(os.path.join(HERE, "router_linear.pkl"), "rb"))
    print(f"linears {len(data['linears'])}, placements {len(data['places'])}, solve keys {len(data['solves'])}")
    changes, rows = 0, []
    for lid, L in data["linears"].items():
        frame = pickle.loads(L["frame"])
        fixed = {k: v for k, v in L["fixed"].items()}
        print(f"\nLinear {lid}: {len(frame.nodes)} nodes, {len(frame.beams)} beams, {len(frame.springs)} springs, "
              f"reduced {L['r']} dofs (its init in the build {L['init_s']:.2f}s)")
        built = {}
        for mode in ("today", "kinematic"):
            if mode == "kinematic":
                kin.install()
            t = time.perf_counter()
            built[mode] = fr.Linear(frame, fixed)
            if mode == "kinematic":
                kin.uninstall()
            print(f"  {mode} Linear init {time.perf_counter() - t:.2f}s")
        for key, S in data["solves"].items():
            a, placed, pattern = key.split(":")
            if int(a) != lid:
                continue
            springs, at = pickle.loads(data["places"][f"{a}:{placed}"])
            pat = np.frombuffer(bytes.fromhex(pattern), dtype=bool).reshape(-1, 6)
            ks = [tuple(float(x) for x in p) for p in pat]
            out = {}
            for mode in ("today", "kinematic"):
                lin = built[mode]
                if mode == "kinematic":
                    kin.install()
                try:
                    lin.place(springs, at)
                    free, dt, rel = classify(lin, ks)
                    per = []
                    if free is not None:
                        for load in S["loads"]:
                            F = np.zeros(6 * lin.n)
                            for n, v in load.items():
                                F[6 * n:6 * n + 6] += v
                            Fr = lin.Z.T @ F
                            size = float(np.linalg.norm(F))
                            atr = lin.Z[fr._loaded(F, lin.n)]
                            s = free.scale(Fr, size, atr)
                            per.append((free.verdict(Fr, size, atr), free.work(Fr) / (size * s),
                                        free.bound(Fr) / size))
                    out[mode] = (free, dt, rel, per)
                finally:
                    if mode == "kinematic":
                        kin.uninstall()
            line = []
            for mode in ("today", "kinematic"):
                free, dt, rel, per = out[mode]
                if free is None:
                    line.append(f"{mode}: ill-conditioned")
                    continue
                nf = free.Q.shape[1]
                soft = rel[nf]
                gap = rel[nf] / rel[nf - 1] if nf else float("nan")
                und = [p for p in per if p[0] == "undriven"]
                drv = [p for p in per if p[0] == "driven"]
                line.append(f"{mode}: {nf} free, softest real {soft:.2g}, gap {gap:.2g}, classify {dt:.2f}s; "
                            f"{len(und)} undriven (work ≤ {max([p[1] for p in und], default=0):.2g}, reach ≤ "
                            f"{max([p[2] for p in und], default=0):.2g}), {len(drv)} driven (work ≥ "
                            f"{min([p[1] for p in drv], default=0):.2g}), "
                            f"{sum(p[0] == 'undecided' for p in per)} undecided")
                rows.append((mode, nf, soft, gap, dt, per))
            vt = [p[0] for p in out["today"][3]]
            vk = [p[0] for p in out["kinematic"][3]]
            if vt != vk:
                changes += 1
                line.append(f"VERDICTS CHANGE: {vt} -> {vk}")
            ang = None
            if out["today"][0] is not None and out["kinematic"][0] is not None and \
                    out["today"][0].Q.shape[1] == out["kinematic"][0].Q.shape[1] and out["today"][0].Q.shape[1]:
                qa, qb = out["today"][0].Q, out["kinematic"][0].Q
                ang = float(np.linalg.svd(qb - qa @ (qa.T @ qb), compute_uv=False).max())
            print(f"  placement {placed[:6]} pattern {pattern[:6]}.. ({S['count']} solves, {len(S['loads'])} loads)"
                  + (f", free spaces apart by sin {ang:.2g}" if ang is not None else ""))
            for x in line:
                print("    " + x)
    for mode in ("today", "kinematic"):
        rs = [r for r in rows if r[0] == mode]
        und = [p for r in rs for p in r[5] if p[0] == "undriven"]
        drv = [p for r in rs for p in r[5] if p[0] == "driven"]
        print(f"\n{mode}: {len(rs)} classifications, {np.mean([r[4] for r in rs]):.2f}s mean, softest real "
              f"{min(r[2] for r in rs):.2g}, least gap {min(r[3] for r in rs if r[1]):.2g}; undriven loads "
              f"{len(und)}: work ≤ {max(p[1] for p in und):.2g}, reach ≤ {max(p[2] for p in und):.2g}; driven "
              f"{len(drv)}: work ≥ {min([p[1] for p in drv], default=float('nan')):.2g}")
    print(f"\npatterns whose verdicts change: {changes}; kinematic builds {kin.STATS['builds']} "
          f"({kin.STATS['seconds']:.2f}s)")


if __name__ == "__main__":
    main()
