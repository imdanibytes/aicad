"""Checker: the single and twin item 40x40 figures (spec §3 and §11 Torsion) through aicad's own frame solver
(`aicad.structure.frame`, read-only use: Beam, Tie, Frame, solve), under each end condition the band could mean.

Beams along x, 400 mm, E 69 GPa and G 26 GPa (Hydro 6063, what `frame_model` passes for an extrusion), It 1.88 cm^4,
I 13.96 cm^4 (item24, 0.0.026.03), Euler-Bernoulli (shear areas 0) unless noted. A rigid carriage (arms) ties the
beams' mid-span nodes to the tool tip 150 mm below the beams' centre line; 50 N across the beams at the tip.
Twin beams are 100 mm apart (stacked: z = +-50), so the tip couple is taken by the beams' opposite lateral bending
and by their own torsion.

End conditions: "SS, twist free" = translations held (aicad's pinned bound for one screw); "SS, twist held" =
translations and twist held (fork supports); "fixed" = all six held (aicad's rigid bound).

Run:  cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<this file>"
"""
import numpy as np

from aicad.structure.frame import Beam, Frame, Tie, solve

E, G, A, I, J = 69000.0, 26000.0, 916.0, 13.96e4, 1.88e4
L, H, F, NSEG = 400.0, 150.0, 50.0, 8
ENDS = {"SS, twist free": (0, 1, 2), "SS, twist held": (0, 1, 2, 3), "fixed": (0, 1, 2, 3, 4, 5)}


def beam_line(fr, y, z, shear):
    nodes = [fr.node((L*k/NSEG, y, z)) for k in range(NSEG + 1)]
    sa = 5/6*A if shear else 0.0          # aicad: KAPPA (5/6) x A, members.py:308
    for a, b in zip(nodes[:-1], nodes[1:]):
        fr.beams.append(Beam(a, b, E, G, A, I, I, J, sa, sa, (0.0, 1.0, 0.0)))
    return nodes


def run(zs, ends, shear=False, torsion=True):
    fr = Frame()
    lines = [beam_line(fr, 0.0, z, shear) for z in zs]
    if not torsion:
        for b in fr.beams:
            b.J = 1e-9*J
    tip = fr.node((L/2, 0.0, -H))
    for ln in lines:
        fr.ties.append(Tie(tip, ln[NSEG//2], arm=True))
    fixed = {}
    for ln in lines:
        fixed[ln[0]] = ends
        fixed[ln[-1]] = ends
    sol = solve(fr, fixed, {tip: np.array([0.0, F, 0.0, 0.0, 0.0, 0.0])})
    uy = sol.u[tip][1]*1000          # um
    rot = sol.u[tip][3]*H*1000       # the roll's share at the tip, um (theta_x times the 150 mm arm)
    return uy, abs(rot)


if __name__ == "__main__":
    print("single 40x40 (tip 150 mm below its axis): tip motion across the beam, um (roll part in brackets)")
    for name, ends in ENDS.items():
        try:
            uy, r = run([0.0], ends)
            print(f"   {name:15s}: {uy:8.1f}  ({r:.1f} from the roll)")
        except Exception as e:  # twist free at both ends: the beam spins about its own axis
            print(f"   {name:15s}: {type(e).__name__}: {e}")
    print("twin 40x40s 100 mm apart (z = +-50): tip motion, um (roll part in brackets)")
    for name, ends in ENDS.items():
        uy, r = run([50.0, -50.0], ends)
        uy0, r0 = run([50.0, -50.0], ends, torsion=False)
        uys, rs = run([50.0, -50.0], ends, shear=True)
        print(f"   {name:15s}: {uy:6.1f} ({r:5.1f} roll)   members' torsion off: {uy0:6.1f} ({r0:5.1f} roll)"
              f"   with aicad's shear area 5/6 A: {uys:6.1f} ({rs:5.1f} roll)")
