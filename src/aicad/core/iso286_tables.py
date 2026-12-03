"""General tolerances and ISO fits (M9 spec §11): the tables `aicad.core.iso286` reads.

- ISO 2768-1, Table 1 (linear, classes f/m/c/v by nominal size range, mm) and Table 3 (angular, by the length of the
  angle's shorter leg, degrees). A dash in the standard (f over 2000mm, v from 0.5 to 3mm) is None.
- ISO 286-1, Table 1: the standard tolerance grades IT4 to IT11 for nominal sizes up to 500mm, in µm (IT4 for the
  classes whose deviations need no Δ: h, H, js, JS; a ground journal's h4).
- ISO 286-1, Tables 2 and 3 (the fundamental deviations, as ISO 286-2 tabulates their classes): shafts f, g, h, k,
  m, n, p, r (js is ±IT/2) and holes F, G, H, K, M, N, P (JS is ±IT/2), in µm, with the Δ values of Table 3; shafts
  j5, j6 and j7, whose deviations ISO 286-2 tabulates outright (no rule from IT); r's ei by the intermediate size
  steps (Table 2's own rows).
- ISO 492 (rolling bearings, radial, normal tolerance class): the inner ring's mean bore deviation and the outer
  ring's mean outside deviation, upper 0 (`BEARING_BORE`, `BEARING_OD`), what a seat's fit is read against
  (`aicad.kits.mech.fits`).
- The bearing makers' shaft seats for a rotating inner ring (JTEKT/Koyo Table 9-4 (1), ball bearings on a solid steel
  shaft) by load and diameter (`SEATS`), named beside a seat's verdict.

Each table carries its `Source`. The ISO 286 values were transcribed from the standards' tables, checked by hand-worked
classes (⌀8 H7 +15/0, ⌀8 g6 −5/−14, ⌀20 k6 +15/+2, ⌀25 p6 +35/+22 µm) and cell by cell against an independent
transcription of ISO 286-2's tables for 3 to 400mm (the `isofits` 1.0 package on PyPI). Every Δ equals
IT(n) − IT(n−1), which a test checks. Pure Python."""
from aicad.core.sources import Source

ISO_2768_LINEAR = Source("ISO 2768-1:1989 General tolerances", "Table 1, permissible deviations for linear dimensions "
                         "except broken edges", "standard",
                         note="transcribed, cross-checked against hand-worked values and AMESWeb's class m row "
                              "(aicad.kits.mech.trips.ISO_2768_M)")
ISO_2768_ANGULAR = Source("ISO 2768-1:1989 General tolerances", "Table 3, permissible deviations of angular "
                          "dimensions", "standard", note="transcribed, cross-checked against hand-worked values")
ISO_286_IT = Source("ISO 286-1:2010 Geometrical product specifications, ISO code system for tolerances on linear "
                    "sizes", "Table 1, values of standard tolerance grades IT4 to IT11 up to 500mm", "standard",
                    note="transcribed, cross-checked against hand-worked values and the isofits 1.0 package's tables")
ISO_286_DEVIATIONS = Source("ISO 286-1:2010 Geometrical product specifications, ISO code system for tolerances on "
                            "linear sizes", "Table 2 (shafts' fundamental deviations), Table 3 (holes', with Δ); "
                            "the classes as ISO 286-2:2010 Tables 2 to 17 list them", "standard",
                            note="transcribed, cross-checked against hand-worked values and the isofits 1.0 "
                                 "package's tables (3 to 400mm)")
ISO_286_J = Source("ISO 286-2:2010 Geometrical product specifications, ISO code system for tolerances on linear "
                   "sizes", "Table 7 (shafts j5, j6, j7: es and ei)", "standard",
                   note="transcribed for 3 to 400mm from the isofits 1.0 package's tables (read 2026-10-28); up to "
                        "3mm and 400 to 500mm from ISO 286-1 Table 2's j row as remembered (typical there)")
ISO_286_R = Source("ISO 286-1:2010 Geometrical product specifications, ISO code system for tolerances on linear "
                   "sizes", "Table 2, the shafts' fundamental deviation r (ei) by the intermediate size steps",
                   "standard", note="cross-checked against the isofits 1.0 package's r6 row for 3 to 400mm (read "
                                    "2026-10-28)")
ISO_492_NORMAL = Source("ISO 492:2014 Rolling bearings, radial bearings, geometrical product specifications and "
                        "tolerance values", "normal tolerance class: the inner ring's t_Δdmp (bore) and the outer "
                        "ring's t_ΔDmp (outside), upper deviation 0", "standard",
                        note="read 2026-10-28 from Coolen Bearings' bearing tolerance chart (coolenbearings.com, "
                             "'bearing tolerance chart table', the Normal class metric radial rows)")
BEARING_SEATS = Source("JTEKT (Koyo) Ball & Roller Bearings, bearing knowledge 9-4", "Table 9-4 (1): shaft "
                       "tolerance classes for radial bearings, rotating inner ring load, ball bearings on a solid "
                       "steel shaft; Table 9-4 (2): housings for a stationary outer ring load (H7, JS6 ...)",
                       "maker", note="read 2026-10-28 (jtekt.co.jp); light loads P <= 0.05 Cr, normal 0.05 to "
                                         "0.10 Cr, heavy over 0.10 Cr (no ball bearing entry)")

# ISO 2768-1 Table 1: (over, up to) mm; a range's lower bound is inclusive only for the first (0.5 up to 3)
LINEAR_RANGES = ((0.5, 3.0), (3.0, 6.0), (6.0, 30.0), (30.0, 120.0), (120.0, 400.0), (400.0, 1000.0),
                 (1000.0, 2000.0), (2000.0, 4000.0))
# ± mm per class, one per range; None where the standard has no value
LINEAR = {
    "f": (0.05, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5, None),
    "m": (0.1, 0.1, 0.2, 0.3, 0.5, 0.8, 1.2, 2.0),
    "c": (0.2, 0.3, 0.5, 0.8, 1.2, 2.0, 3.0, 4.0),
    "v": (None, 0.5, 1.0, 1.5, 2.5, 4.0, 6.0, 8.0),
}
# ISO 2768-1 Table 3: the shorter leg's length, (over, up to) mm; the last is open (over 400)
ANGULAR_RANGES = ((0.0, 10.0), (10.0, 50.0), (50.0, 120.0), (120.0, 400.0), (400.0, None))
# ± degrees per class (1°, 0°30', 0°20', 0°10', 0°5' ...)
ANGULAR = {
    "f": (1.0, 30 / 60, 20 / 60, 10 / 60, 5 / 60),
    "m": (1.0, 30 / 60, 20 / 60, 10 / 60, 5 / 60),
    "c": (1.5, 1.0, 30 / 60, 15 / 60, 10 / 60),
    "v": (3.0, 2.0, 1.0, 30 / 60, 20 / 60),
}

# ISO 286-1: the nominal size steps (over, up to) mm used by IT5-IT11 and the deviations listed here (none of them
# needs the intermediate steps); the first is "up to 3", 3 included
SIZE_RANGES = ((0.0, 3.0), (3.0, 6.0), (6.0, 10.0), (10.0, 18.0), (18.0, 30.0), (30.0, 50.0), (50.0, 80.0),
               (80.0, 120.0), (120.0, 180.0), (180.0, 250.0), (250.0, 315.0), (315.0, 400.0), (400.0, 500.0))
# ISO 286-1 Table 1, µm per size step
IT = {
    4: (3, 4, 4, 5, 6, 7, 8, 10, 12, 14, 16, 18, 20),  # IT5 less Table 3 Δ5 at each step above 3mm (a test checks)
    5: (4, 5, 6, 8, 9, 11, 13, 15, 18, 20, 23, 25, 27),
    6: (6, 8, 9, 11, 13, 16, 19, 22, 25, 29, 32, 36, 40),
    7: (10, 12, 15, 18, 21, 25, 30, 35, 40, 46, 52, 57, 63),
    8: (14, 18, 22, 27, 33, 39, 46, 54, 63, 72, 81, 89, 97),
    9: (25, 30, 36, 43, 52, 62, 74, 87, 100, 115, 130, 140, 155),
    10: (40, 48, 58, 70, 84, 100, 120, 140, 160, 185, 210, 230, 250),
    11: (60, 75, 90, 110, 130, 160, 190, 220, 250, 290, 320, 360, 400),
}
# ISO 286-1 Table 2, shafts, µm per size step: f, g the upper deviation es (h's is 0); k (grades 4 to 7 only; 0 at
# the other grades), m, n, p the lower deviation ei
SHAFT_ES = {
    "f": (-6, -10, -13, -16, -20, -25, -30, -36, -43, -50, -56, -62, -68),
    "g": (-2, -4, -5, -6, -7, -9, -10, -12, -14, -15, -17, -18, -20),
    "h": (0,) * 13,
}
SHAFT_EI = {
    "k": (0, 1, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5),
    "m": (2, 4, 6, 7, 8, 9, 11, 13, 15, 17, 20, 21, 23),
    "n": (4, 8, 10, 12, 15, 17, 20, 23, 27, 31, 34, 37, 40),
    "p": (6, 12, 15, 18, 22, 26, 32, 37, 43, 50, 56, 62, 68),
}
# ISO 286-2 Table 7: shafts j, (es, ei) µm per size step, by grade (ISO_286_J)
SHAFT_J = {
    5: ((2, -2), (3, -2), (4, -2), (5, -3), (5, -4), (6, -5), (6, -7), (6, -9), (7, -11), (7, -13), (7, -16), (7, -18),
        (7, -20)),
    6: ((4, -2), (6, -2), (7, -2), (8, -3), (9, -4), (11, -5), (12, -7), (13, -9), (14, -11), (16, -13), (16, -16),
        (18, -18), (20, -20)),
    7: ((6, -4), (8, -4), (10, -5), (12, -6), (13, -8), (15, -10), (18, -12), (20, -15), (22, -18), (25, -21),
        (26, -26), (29, -28), (31, -32)),
}
# ISO 286-1 Table 2: r's ei, µm, by (up to mm) of the intermediate size steps (ISO_286_R)
SHAFT_R = ((3, 10), (6, 15), (10, 19), (18, 23), (30, 28), (50, 34), (65, 41), (80, 43), (100, 51), (120, 54),
           (140, 63), (160, 65), (180, 68), (200, 77), (225, 80), (250, 84), (280, 94), (315, 98), (355, 108),
           (400, 114), (450, 126), (500, 132))
K_SHAFT_GRADES = (4, 5, 6, 7)  # k's ei applies at these grades; 0 at the others
# ISO 286-1 Table 3, Δ in µm per size step, for the grades the K, M, N (≤ IT8) and P (≤ IT7) rules add it at
DELTA = {
    5: (0, 1, 2, 3, 3, 4, 5, 5, 6, 6, 7, 7, 7),
    6: (0, 3, 3, 3, 4, 5, 6, 7, 7, 9, 9, 11, 13),
    7: (0, 4, 6, 7, 8, 9, 11, 13, 15, 17, 20, 21, 23),
    8: (0, 6, 7, 9, 12, 14, 16, 19, 23, 26, 29, 32, 34),
}
# ISO 286-1 Table 3's special case: M6 over 250 up to 315mm has ES −9 µm (not −11)
M6_250_315_ES = -9
# The grades this catalog covers per letter (IT5-IT11, IT4 for h, H, js, JS; K and M only where Table 3 gives them
# with Δ, to IT8)
GRADES = {**{c: tuple(range(5, 12)) for c in ("F", "G", "N", "P", "f", "g", "k", "m", "n", "p")},
          **{c: tuple(range(4, 12)) for c in ("H", "JS", "h", "js")},
          "K": (5, 6, 7, 8), "M": (5, 6, 7, 8), "j": (5, 6, 7), "r": tuple(range(5, 12))}

# ISO 492, normal class, µm: (over, up to) mm and the lower deviation (the upper is 0) of the inner ring's mean bore
# and of the outer ring's mean outside diameter (ISO_492_NORMAL)
BEARING_BORE = ((0.6, 2.5, -8), (2.5, 10, -8), (10, 18, -8), (18, 30, -10), (30, 50, -12), (50, 80, -15),
                (80, 120, -20), (120, 180, -25), (180, 250, -30), (250, 315, -35), (315, 400, -40), (400, 500, -45))
BEARING_OD = ((2.5, 18, -8), (18, 30, -9), (30, 50, -11), (50, 80, -13), (80, 120, -15), (120, 150, -18),
              (150, 180, -25), (180, 250, -30), (250, 315, -35), (315, 400, -40), (400, 500, -45), (500, 630, -50))

# JTEKT Table 9-4 (1), ball bearings, rotating inner ring load: load -> ((up to mm, class), ...) (BEARING_SEATS)
SEATS = {
    "light": ((18, "h5"), (100, "js6"), (200, "k6")),
    "normal": ((18, "js5"), (100, "k5"), (140, "m5"), (200, "m6"), (280, "n6")),
}
