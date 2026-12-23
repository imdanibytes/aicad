"""The cam belt's checks (engine spec §2, timing), read from the engine's model (`parts/engine.py` yields them after
the top end's):

- `mech.belt_ok`: the HTD 8M profile's rules on the solved loop (the path and each wrap, the teeth in mesh on every
  toothed wheel, the 18-groove floor, the rollers, the faces, the closed length against the stock loops, the
  tensioner's travel, the tension targets);
- the ratio: the crank's sprocket over each cam's pulley, in whole teeth, against the `ratio=` its `mech.CamDrive` is
  tied to the crank at (0.5, `mech.tie`), exactly;
- the crank's teeth in mesh: its wrap on the loop solved from the wheels as drawn (`belt_path.solve`, the solver the
  kernel runs, on the same pitch circles), at least 6 (Gates' full-rating line);
- the belt's effective tension from the cams' torque: each follower's contact force (its spring at its travel plus
  its train's mass times its acceleration) times its lift's slope, summed over both cams' sixteen followers at every
  crank degree of the cycle, at idle and at the redline; the peak over the cam pulley's pitch radius against the
  belt's rated working tension, and the slack span kept taut (the installed tension over half of it)."""
import math
from fractions import Fraction

from aicad import check, mass
from aicad.core.sources import Source
from aicad.kits import mech
from aicad.kits.mech.belt_path import Circle2, solve, teeth_in_mesh
from model.dims import IDLE, REDLINE
from model.timing.dims import CRANK, EXHAUST, IDLER, INTAKE, PUMP, ROLLER_D, TENSIONER

MESH_LEAST = 6          # teeth in mesh on the crank (Gates LP&P pp. 68, 104: full rating at 6 or more)
WIRE_DENSITY = 7.85e-3  # g/mm3: the valve springs' music wire (steel)
STEP = 1.0              # crank deg between the torque's samples
H = 0.25                # crank deg: the central differences' half step
TENSION_SOURCE = Source("Gates, Design Manual for PowerGrip timing belts", "a synchronous drive's effective tension "
                        "Te = 2T/d (T the driven torque, d the pitch diameter); the tight span carries Ti + Te/2 and "
                        "the slack Ti - Te/2, which must stay above zero", "maker",
                        note="the effective tension's definition, from memory of the manual's drive-design section")


def belt_checks(engine):
    yield from mech.belt_ok(engine.belt)
    yield from ratio(engine)
    yield from crank_mesh(engine)
    yield from cam_torque(engine)


def ratio(engine):
    """The crank's teeth over each cam pulley's, as an exact fraction, against its cam drive's tie to the crank
    (`mech.tie(..., ratio=)`)."""
    crank = engine.crank.sprocket.spec.teeth
    for drive, pulley in ((engine.intake_cams, engine.timing.intake_pulley),
                          (engine.exhaust_cams, engine.timing.exhaust_pulley)):
        cam = pulley.spec.teeth
        got = Fraction(crank, cam)
        want = Fraction(drive.tie.ratio).limit_denominator(1000)
        yield check(f"cam belt ratio: crank to {drive.name}", got == want,
                    measured=f"{crank}T crank sprocket to {cam}T cam pulley: {got.numerator}:{got.denominator}",
                    expected=f"the {drive.name}' tie ratio={drive.tie.ratio:g} ({want.numerator}:{want.denominator}),"
                             f" exactly: the cams turn once to the crank's twice")


def loop(engine) -> tuple:
    """The loop's pitch circles in the front view (y, z), in the belt's order, as the kernel makes them (a toothed
    wheel's pitch circle; a smooth roller's rim out to the belt's pitch line, by its tooth's height on the teeth side
    and by the back's over the pitch line on the back), and the solved path."""
    spec = engine.belt.spec
    teeth_side, back_side = spec.tooth_h.value + spec.pitch_offset.value, spec.thickness.value - spec.tooth_h.value \
        - spec.pitch_offset.value
    wheels = ((CRANK, engine.crank.sprocket.spec.pd.value / 2, 1),
              (TENSIONER, ROLLER_D / 2 + teeth_side, 1),
              (INTAKE, engine.timing.intake_pulley.spec.pd.value / 2, 1),
              (EXHAUST, engine.timing.exhaust_pulley.spec.pd.value / 2, 1),
              (PUMP, engine.cooling.pump_pulley.spec.pd.value / 2, 1),
              (IDLER, ROLLER_D / 2 + back_side, -1))
    circles = [Circle2(c, r, s) for c, r, s in wheels]
    return circles, solve(circles, None)


def crank_mesh(engine):
    _, path = loop(engine)
    teeth = engine.crank.sprocket.spec.teeth
    arc = path.arcs[0].degrees
    n = teeth_in_mesh(arc, teeth)
    yield check("cam belt: teeth in mesh on the crank", n >= MESH_LEAST,
                measured=f"{n} of the {teeth}T sprocket's teeth over its {arc:.1f}deg of wrap (the loop "
                         f"{path.length:.1f}mm at the pitch line, the tensioner at mid-travel)",
                expected=f">= {MESH_LEAST} (Gates LP&P pp. 68, 104: under 6 a sprocket is derated)")


def _train_mass(f) -> float:
    """A follower train's moving mass (kg): its parts' and a third of its spring's (as `CamDrive.checks` takes it)."""
    m = mass(f.part, *f.carried).value
    if f.spring is not None:
        sp = f.spring
        m += WIRE_DENSITY * math.pi * sp.d.value ** 2 / 4 * math.pi * sp.D.value * sp.total / 3
    return m / 1000.0


def drive_torque(drive, rpm: float) -> list:
    """The torque (N m) the drive's followers put on its camshaft at each sampled crank angle, at crank speed `rpm`:
    each follower in touch (its lift past its lash) pushes back with its spring's force at that lift plus its train's
    mass times its acceleration along its line; the torque is that force times the lift's slope per radian of cam."""
    tie = drive.tie                                    # the cam's turn from the crank's
    w_cam = abs(tie.ratio) * rpm * 2 * math.pi / 60     # rad/s
    per_deg = abs(tie.ratio) * math.pi / 180            # cam rad per crank deg
    masses = [_train_mass(f) for f in drive.followers]
    out = []
    for k in range(int(720 / STEP)):
        c = k * STEP
        total = 0.0
        for j, f in enumerate(drive.followers):
            lo, mid, hi = (drive.lift(j, tie.value(c + d)) for d in (-H, 0.0, H))
            if mid <= f.lash:
                continue
            slope = (hi - lo) / (2 * H * per_deg)                 # mm per cam rad
            accel = (hi - 2 * mid + lo) / (H * per_deg) ** 2      # mm per cam rad^2
            force = drive.spring_force(j, mid) + masses[j] * accel * w_cam ** 2 / 1000.0
            total += max(force, 0.0) * slope / 1000.0
        out.append(total)
    return out


def cam_torque(engine):
    """The belt's effective tension from both cams' torque, at idle and at the redline: its peak against the belt's
    rated working tension, and the slack span's tension (the installed tension less half the peak) above zero."""
    spec = engine.belt.spec
    r = engine.timing.intake_pulley.spec.pd.value / 2 / 1000   # m
    rated, installed = spec.sdp_working.value, spec.t_general.value
    for label, rpm in (("idle", IDLE), ("redline", REDLINE)):
        both = [a + b for a, b in zip(drive_torque(engine.intake_cams, rpm), drive_torque(engine.exhaust_cams, rpm))]
        peak = max(both)
        # four pistons peak alike each half turn, a last digit apart: the first is named, on every machine
        at = next(k for k, torque in enumerate(both) if torque >= peak * (1 - 1e-9)) * STEP
        te = peak / r
        yield check(f"cam belt: effective tension at {label}", te <= rated,
                    measured=f"{te:.0f}N: both cams' peak torque {peak:.1f}N m at crank {at:g}deg over the "
                             f"{2 * r * 1000:.1f}mm pitch diameter ({rpm:g}rpm; mean over the cycle "
                             f"{sum(both) / len(both):.2f}N m)",
                    expected=f"<= {rated:.0f}N, the {spec.profile} {spec.width.value:g}mm belt's working tension "
                             f"({spec.sdp_working.source.title}; {TENSION_SOURCE.title})")
        slack = installed - te / 2
        yield check(f"cam belt: slack span taut at {label}", slack > 0,
                    measured=f"{slack:.0f}N: installed {installed:.0f}N less half the {te:.0f}N effective tension",
                    expected=f"> 0N (the slack span stays on its teeth; {TENSION_SOURCE.title})")
