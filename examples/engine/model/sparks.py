"""The ignition's and the cam cover's checks, read from the engine's model (`parts/engine.py` yields them last):

- each spark plug's reach against the head: its end flush with the chamber's roof at the ridge (neither proud, a hot
  spot, nor sunk, a pocket the flame must leave); the head's thread's strip strength under the plug's preload and
  the peak firing pressure on its end; its shell's whole thread engaged in the head's (stronger than the
  `thread-engagement` lint's 1·d, which reads the plug's found thread relation too);
- each plug's electrodes in its chamber: the spark gap under the roof, the ground strap's foot clear of the piston's
  crown at TDC, and the electrodes clear of every valve's face over the four-stroke cycle (each valve's lift from its
  cam drive at every crank angle sampled, as `model/top_end.py` reads the valves against the pistons);
- the coils' and the cam cover's bolts in their taps (`screw_fits`), the cover's cord gasket's squeeze and groove fill
  and its bolts' clamp on it, and the cover's crankcase pressure."""
import math

from aicad import M6, N, check, m, mm, screw_fits, thread
from aicad.core.sources import Source
from model.dims import CHAMBER_R, COMP_H, CYL_X, HEAD_Z, PEAK_PRESSURE, ROOF_H, valves
from model.head.dims import PLUG_BOSS, PLUG_SEAT_Z
from model.ignition.dims import COIL_BOLT, EAR_T, PLUG, PLUG_TORQUE, spark_plug
from model.ignition.spark_plug import CENTRE_D, STRAP, STRAP_X, gap_z, strap_foot
from model.top.dims import (
    CORD,
    CORD_SQUEEZE,
    COVER_BOLT,
    COVER_TORQUE,
    GROOVE_DEPTH,
    GROOVE_W,
    GROOVE_X,
    GROOVE_Y,
    LUG_T,
    PEAK_CRANKCASE,
)
from model.top_end import _disc, _point_disc, sampled

ROW = spark_plug(PLUG)
FLUSH = 0.5             # mm: the shell's end within this of the roof's ridge
MIN_CROWN = 3.0         # mm: the strap's foot over the crown at TDC (the crown's growth and the rod's stretch at the
                        # redline take about 0.5mm of it)
MIN_VALVE = 3.0         # mm: the electrodes clear of every valve's face, over the cycle
A356_SHEAR = 0.58 * 200.0   # MPa: A356-T6's yield (about 200MPa, typical) in shear (von Mises)
STRIP_SAFETY = 2.0
THREAD_FILL = 0.75      # the share of a thread's engaged cylinder its internal thread's shear area takes (about)
PLUG_COLLAR = 17.1      # mm: the plug's gasket's mean diameter (Ø20 by Ø14.2)
COVER_COLLAR = 8.5      # mm: an M6 hex's (AF10) mean bearing diameter on its 6.6 clearance hole
CORD_LOAD = 15.0        # N/mm: an NBR 70 cord's line load at 20% squeeze (Parker's compression-load chart)
FILL_MAX = 0.85
CORD_SOURCE = Source("Parker O-Ring Handbook ORD 5700, the compression-force chart", "a 70 Shore A section squeezed "
                     "20% takes about 2 to 4 lbf per linear inch for a 0.139in section (about 0.4 to 0.7 N/mm per mm "
                     "of section: some 10 to 20 N/mm for Ø4)", "typical",
                     note="from memory of the handbook's chart; not fetched")
PLUG_SOURCE = Source("NGK's fitting guide", "a plug's reach the head's thread's length: its end flush with the "
                     "chamber's wall", "typical", note="from memory; not fetched")


def spark_checks(engine):
    yield from plug_threads(engine)
    yield from electrodes(engine)
    yield from cover(engine)


def plug_threads(engine):
    engaged = min(PLUG_BOSS, ROW.reach - ROW.gasket)
    yield check("spark plugs' threads all engaged", engaged >= ROW.reach - ROW.gasket - 1e-6,
                measured=f"{engaged:.2f}mm of the shell's {ROW.reach - ROW.gasket:.2f} in the head's "
                         f"{PLUG_BOSS:.2f}mm thread ({ROW.thread})",
                expected=f"the shell's whole thread (its {ROW.reach:g}mm reach less the {ROW.gasket:g}mm crushed "
                         f"gasket) in the head's thread: {PLUG_SOURCE.title}")
    end = PLUG_SEAT_Z + ROW.gasket - ROW.reach
    ridge = HEAD_Z + ROOF_H
    yield check("spark plugs' ends flush with the roof", abs(end - ridge) <= FLUSH,
                measured=f"the shell's end at z {end:.2f}, the ridge at {ridge:.2f} ({end - ridge:+.2f}mm)",
                expected=f"within {FLUSH:g}mm of the roof's ridge (neither proud nor sunk: {PLUG_SOURCE.title})")
    d = int(ROW.thread[1:3])
    preload = thread.clamp_force(thread.metric(ROW.thread), torque=PLUG_TORQUE * N * m,
                                 collar=PLUG_COLLAR * mm).value
    gas = PEAK_PRESSURE * math.pi / 4 * d ** 2
    area = THREAD_FILL * math.pi * d * engaged
    tau = (preload + gas) / area
    allow = A356_SHEAR / STRIP_SAFETY
    yield check("spark plugs' head threads' strip strength", tau <= allow,
                measured=f"{tau:.1f}MPa: {preload / 1000:.1f}kN preload at {PLUG_TORQUE:g}N m and {gas / 1000:.2f}kN of "
                         f"{PEAK_PRESSURE:g}MPa on the plug's end, over {area:.0f}mm2 of the head's thread",
                expected=f"<= {allow:.0f}MPa (A356-T6's shear yield {A356_SHEAR:.0f}MPa over {STRIP_SAFETY:g})")


def _electrode_points(cyl: int) -> list:
    """The electrodes' extreme points (engine axes): the centre electrode's end round its rim, and the ground strap's
    foot's corners and its leg's outer edge."""
    x = CYL_X[cyl]
    base = PLUG_SEAT_Z + ROW.gasket
    w, _ = STRAP
    centre_z = base - ROW.reach - ROW.tip
    foot = base + strap_foot()
    pts = [(x + CENTRE_D / 2 * math.cos(a), CENTRE_D / 2 * math.sin(a), centre_z)
           for a in (2 * math.pi * i / 8 for i in range(8))]
    for dx in (-CENTRE_D / 2, STRAP_X):
        for dy in (-w / 2, w / 2):
            pts.append((x + dx, dy, foot))
    for z in (foot, base - ROW.reach):
        for dy in (-w / 2, w / 2):
            pts.append((x + STRAP_X, dy, z))
    return pts


def electrodes(engine):
    lk = engine.cycle
    gap = PLUG_SEAT_Z + ROW.gasket + gap_z()
    ridge = HEAD_Z + ROOF_H
    yield check("spark gaps in the chambers", HEAD_Z < gap < ridge,
                measured=f"the gap's middle at z {gap:.2f}: {ridge - gap:.2f}mm under the ridge, {gap - HEAD_Z:.2f}mm "
                         f"over the head's face",
                expected=f"between the head's face (z {HEAD_Z:g}) and the roof's ridge (z {ridge:.2f}), on the "
                         f"chamber's axis")
    foot = PLUG_SEAT_Z + ROW.gasket + strap_foot()
    tdc = max(lk.travel("bore 1", a) for a in range(0, 360, 2)) + COMP_H
    yield check("spark plugs' straps over the crowns at TDC", foot - tdc >= MIN_CROWN,
                measured=f"{foot - tdc:.2f}mm (the strap's foot at z {foot:.2f}, the crown at TDC at {tdc:.2f})",
                expected=f">= {MIN_CROWN:g}mm")
    drives = {1: engine.intake_cams, -1: engine.exhaust_cams}
    order = valves()
    worst = (math.inf, None, None)
    points = {i: _electrode_points(i) for i in range(len(CYL_X))}
    for c in sampled():
        for side, cams in drives.items():
            for j, (i, k) in enumerate(order):
                disc = _disc(side, i, k, cams.travel(j, cams.tie.value(c)))
                d = min(_point_disc(p, disc) for p in points[i])
                if d < worst[0]:
                    worst = (d, c, f"cylinder {i + 1}'s {'intake' if side > 0 else 'exhaust'} valve {k + 1}")
    d, c, where = worst
    yield check("spark plugs' electrodes clear of the valves", d >= MIN_VALVE,
                measured=f"{d:.2f}mm at crank {c}deg ({where})",
                expected=f">= {MIN_VALVE:g}mm from each electrode to every valve's face over the 720deg cycle "
                         f"({len(sampled())} crank angles), the chamber's radius {CHAMBER_R:g}")


def cover(engine):
    head, top, ign = engine.head.casting, engine.top.cover, engine.ignition
    yield screw_fits(M6, COVER_BOLT * mm, through=top.bolt_holes, into=[head.cover_taps_in, head.cover_taps_ex],
                     name="cam cover's bolts in the head's lugs")
    for i, coil in enumerate(ign.coils):
        yield screw_fits(M6, COIL_BOLT * mm, through=coil.bolt_hole, into=top.coil_taps,
                         name=f"coil {i + 1}'s bolt in the cam cover (its {EAR_T:g}mm ear)")
    squeeze = 1 - GROOVE_DEPTH / CORD
    lo, hi = CORD_SQUEEZE
    yield check("cam cover gasket's squeeze", lo <= squeeze <= hi, measured=f"{squeeze:.0%} (Ø{CORD:g} in a "
                f"{GROOVE_DEPTH:g}mm deep groove)", expected=f"{lo:.0%} to {hi:.0%} (a static elastomer seal's)")
    fill = math.pi * CORD ** 2 / 4 / (GROOVE_W * GROOVE_DEPTH)
    yield check("cam cover gasket's groove fill", fill <= FILL_MAX, measured=f"{fill:.0%}",
                expected=f"<= {FILL_MAX:.0%} (the rubber is incompressible: room to swell in oil and heat)")
    length = 2 * (2 * GROOVE_X) + 2 * (2 * GROOVE_Y)
    preload = thread.clamp_force(thread.metric("M6"), torque=COVER_TORQUE * N * m, collar=COVER_COLLAR * mm).value
    clamp = 8 * preload
    push = PEAK_CRANKCASE * 0.1 * (2 * GROOVE_X) * (2 * GROOVE_Y)
    need = CORD_LOAD * length + 1.5 * push
    yield check("cam cover bolts' clamp on its gasket", clamp >= need,
                measured=f"{clamp / 1000:.1f}kN (8 x {preload / 1000:.2f}kN at {COVER_TORQUE:g}N m, {LUG_T:g}mm lugs)",
                expected=f">= {need / 1000:.1f}kN: the cord's {length:.0f}mm at {CORD_LOAD:g}N/mm ({CORD_SOURCE.title}) "
                         f"and 1.5 x the crankcase's {PEAK_CRANKCASE:g} bar over the groove's inside "
                         f"({push / 1000:.2f}kN)")
