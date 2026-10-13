"""Checker for unsure_items claim 8: does base_plate_fe.py's coupling (two rigid bodies tied to the plate's w, loaded
by the tip's moments, the tip read as their relative rotation x 135mm) reproduce closed-form beam results on a strip?
Its element was checked against Navier; this checks the ties, the load signs and the read-out.

The strip: 600 x 40 x 12 6061 (x -300..300, y -20..20), the "gantry" tied along the two end lines x = +-300 (w only:
pinned lines), the "bed" tied over x -60..60 (full width: a rigid middle). Each half is then a 240mm member: built-in
at the bed, its end on the gantry's line.
- Y (torsion): theta_rel = (F H / 2) a / (G J), J = b t^3 / 3 (Kirchhoff's strip, exact): tip = theta_rel H.
- X (bending): end forces P = F H / 600, each end a cantilever P a^3 / (3 E I) from the bed's tangent:
  theta_rel = 2 delta / 600; I between E b t^3 / 12 (free edges, beam) and D b (cylindrical bending).
- Z: F/2 at each end line: delta = (F/2) a^3 / (3 E I), the bodies' relative w.

    cd <worktree> && uv run python "<this file>"
"""
import importlib.util
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("bp", HERE.parent / "unsure_items" / "base_plate_fe.py")
bp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bp)

b, a, half = 40.0, 240.0, 300.0
bp.X0, bp.X1, bp.Y0, bp.Y1 = -half, half, -b / 2, b / 2
bp.FEET = [(-20.0, -10.0), (20.0, -10.0), (0.0, 10.0)]
bp.HOLD = list(bp.FEET)
bp.UP_BOLTS = [(-half, 0.0), (half, 0.0)]
bp.BED_BOLTS = [(-60.0, 0.0), (60.0, 0.0)]
bp.UP_PATCHES = [(-half, -half, -b / 2, b / 2), (half, half, -b / 2, b / 2)]
bp.BED_PATCH = [(-60.0, 60.0, -b / 2, b / 2)]

out = bp.solve("patches", "strip check", hmax=4.0)
E, G, D, T, F, H = bp.E, bp.G, bp.D, bp.T, bp.F, bp.H
J = b * T ** 3 / 3
EI_beam, EI_plate = E * b * T ** 3 / 12, D * b
y_exact = (F * H / 2) * a / (G * J) * H * 1000
P = F * H / (2 * half)
x_beam = 2 * (P * a ** 3 / (3 * EI_beam)) / (2 * half) * H * 1000
x_plate = 2 * (P * a ** 3 / (3 * EI_plate)) / (2 * half) * H * 1000
z_beam = (F / 2) * a ** 3 / (3 * EI_beam) * 1000
z_plate = (F / 2) * a ** 3 / (3 * EI_plate) * 1000
print(f"Y: FE {out['y'][0]:.2f}um, closed form {y_exact:.2f}um (Kirchhoff strip torsion, J = b t^3/3 = {J:.0f}mm4)")
print(f"X: FE {out['x'][0]:.2f}um, closed form {x_plate:.2f} (D b) to {x_beam:.2f}um (E b t^3/12)")
print(f"Z: FE {out['z'][0]:.2f}um, closed form {z_plate:.2f} (D b) to {z_beam:.2f}um (E b t^3/12)")
