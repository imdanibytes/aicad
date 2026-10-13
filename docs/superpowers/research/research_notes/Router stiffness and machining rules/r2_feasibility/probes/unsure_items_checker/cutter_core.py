"""Checker for unsure_items claims 3-4: how the Onsrud 63-620 (1 flute, 1/4in, 3/8in LOC, 2in OAL, 32.8mm out of an
ER11 at 18mm in) moves if its equivalent diameter is under MMC's 0.7 x D (MMC's page illustrates a 4-flute end mill; a
1-flute O-flute has a deeper gullet). 0.6 x D is an illustration, not a source. Also the stepped rod's formula by the
unit-load integral: delta/F = int_0^a (L-x)^2/(E I_s) dx + int_a^L (L-x)^2/(E I_f) dx = [(L^3 - l_f^3)/I_s + l_f^3/I_f]/(3E).

    python3 cutter_core.py
"""
import math

E, D = 600e3, 6.35
I = lambda d: math.pi * d ** 4 / 64  # noqa: E731
L, lf = 50.8 - 18.0, 0.375 * 25.4
for k in (0.8, 0.7, 0.6):
    uni = L ** 3 / (3 * E * I(k * D)) * 30e3
    st = ((L ** 3 - lf ** 3) / I(D) + lf ** 3 / I(k * D)) / (3 * E) * 30e3
    print(f"Onsrud 63-620 at {k} x D: uniform {uni:.1f}um, stepped {st:.1f}um at 30N")
L, lf = 63.5 - 18.0, 0.75 * 25.4
for k in (0.8, 0.7):
    st = ((L ** 3 - lf ** 3) / I(D) + lf ** 3 / I(k * D)) / (3 * E) * 30e3
    print(f"#201 at 45.5mm, stepped, {k} x D: {st:.2f}um at 30N")
