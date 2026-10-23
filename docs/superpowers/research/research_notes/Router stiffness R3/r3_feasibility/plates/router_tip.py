"""R3 feasibility (plates), items 2-4: the router's tip along X, Y, Z (wood, 30N) with R2's plate bands, and with the
plate members (every term `_member_band` gives a plate band) swapped for the Ritz superelement, rigid-at-the-screws
(stiff) and RBE3-mean (soft) couplings, at N 16/20/24; each plate alone swapped; the costs; the null spaces.

    uv run python tools/quiet.py "<this folder>/router_tip.py" [quick] > router_tip.out.txt"""
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import router_common as rc  # noqa: E402

DIRS = "XYZ"


def show(label, b):
    cells = []
    for c in range(3):
        e = b[c]
        f = lambda x: "mech" if x is None else f"{x[0]:.1f}"  # noqa: E731
        cells.append(f"{DIRS[c]} {f(e['stiff'])}/{f(e['centre'])}/{f(e['soft'])} [{f(e['rigid'])}..{f(e['pinned'])}]")
    print(f"  {label:<44} " + "   ".join(cells))


def main(quick=False):
    got, result, dt = rc.build()
    c = got["tip_ok wood"]
    print(f"router built (only 'tip_ok wood'): {dt:.1f}s; its loop {c['loop_s']:.2f}s")
    loop = c["loop"]
    plates = [k for k, t in loop.terms.items() if t is not None and t.cls == "plate"]
    print("plate-banded terms:", plates)
    for u in plates:
        t = loop.terms[u]
        b = c["node"].children[u]
        from aicad.kernel.faces import bounds
        lo = bounds(b.shape)
        print(f"  {u}: {t.band.kind} strong {t.band.strong} weak {t.band.weak}; box "
              f"{lo[3] - lo[0]:.0f} x {lo[4] - lo[1]:.0f} x {lo[5] - lo[2]:.0f}mm; {len(t.beams)} beams")
    from aicad.kernel import tip
    t0 = time.perf_counter()
    base, readings, ts = rc.bands(c["node"], loop, c["decl"])
    print(f"\nµm along each axis at 30N, stiff/centre/soft [rigid..pinned]; solve_loop {ts:.2f}s")
    show("R2 (plate bands)", base)
    print(f"    the frame's reference at pose 0, scaled spectrum's low end: "
          f"{np.array2string(rc.reference_spectrum(loop)[:10], precision=2)}; mechanisms read: "
          f"{sorted({r.free for r in readings if r.free}) or 'none'}")
    for c_ in range(3):
        sh = rc.energies(readings, "centre", c_)
        print(f"    {DIRS[c_]} centre shares: " + ", ".join(f"{k} {v * 100:.0f}%" for k, v in list(sh.items())[:6]))
    flat = [u for u in plates if not u.startswith("brackets")]  # the foot brackets are angles: item 5
    variants = [(flat, "rigid", 20), (flat, "mean", 20)] + [([u], "rigid", 20) for u in flat] if quick else [
        (flat, "rigid", 16), (flat, "rigid", 20), (flat, "rigid", 24), (flat, "rigid", 28),
        (flat, "mean", 16), (flat, "mean", 20), (flat, "mean", 24), (flat, "mean", 28), (plates, "mean", 20)]
    for swap, how, N in variants:
        lp, log, b, rd, tshape, tsolve = rc.swapped_loop(c, swap, how, N)
        if b is None:
            print(f"  {'all plates' if swap is plates else ('flat plates' if swap is flat else swap[0])} SE {how} N{N}: "
                  f"REFUSED")
        else:
            show(f"{'all plates' if swap is plates else ('flat plates' if swap is flat else swap[0])} SE {how} N{N}", b)
        print(f"    shape {tshape:.2f}s (R2's {c['loop_s']:.2f}s), solve_loop {tsolve:.2f}s (R2's {ts:.2f}s)")
        for e in log:
            if "spectrum_ok" in e:
                print(f"    the frame's reference at pose 0 (every spring stiff), scaled spectrum's low end: "
                      f"{np.array2string(e['spectrum_ok'][:10], precision=2)}; mechanisms read: {e['free'] or 'none'}")
                continue
            if "error" in e:
                print(f"    the frame: {e['error']}\n    reference's scaled spectrum, low end: "
                      f"{np.array2string(e['spectrum'], precision=2)}")
                continue
            gi = e["geom"]
            print(f"    {e['unit']}: {e['nodes']} nodes, {e['coefs']} coefs, B rank {e['rank'][0]}/{e['rank'][1]}; "
                  f"geom {e['geom_s']:.2f}s ({gi['tris']} tris, {gi['up_tris']} up, {gi['gauss']} gauss, t "
                  f"{gi['t_range'][0]:.1f}-{gi['t_range'][1]:.1f}mm, area {gi['area']:.0f}mm²), assemble "
                  f"{e['assemble_s']:.2f}s, condense {e['condense_s']:.2f}s; null {e['null']} "
                  f"(low {np.array2string(e['low'][:8], precision=1)}), |K·rigid|/|K| {e['rigid_resid']:.1e}")
            if e["fallback"]:
                print(f"      {e['fallback']}: B rank {e['rank']}, residual {e['resid']:.1e}, S eigenvalues "
                      f"{e['S_eig']}, K diagonal {e['Kdiag']}")
            if how == "rigid" and N == 20:
                for w in e["words"]:
                    print("      " + w)
        for c_ in range(3 if rd else 0):
            sh = rc.energies(rd, "centre", c_)
            print(f"    {DIRS[c_]} centre shares: " + ", ".join(f"{k} {v * 100:.0f}%" for k, v in list(sh.items())[:6]))
    if not quick:
        print("\neach plate alone swapped (N 20), the rest R2's bands:")
        for u in flat:
            for how in ("rigid", "mean"):
                lp, log, b, rd, _, _ = rc.swapped_loop(c, [u], how, 20)
                if b is None:
                    print(f"  {u} SE {how}: REFUSED: {log[-1].get('error')}")
                else:
                    show(f"{u} SE {how}", b)


if __name__ == "__main__":
    main("quick" in sys.argv)
