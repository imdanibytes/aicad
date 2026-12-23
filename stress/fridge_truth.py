"""The redesign's fridge worked out apart from aicad: its circuit with CoolProp's R134a and its heat as three lumps and the food,
stepped by scipy with the thermostat's switches found as events. Run with CoolProp installed (not in aicad's environment).

    python stress/fridge_truth.py EVAPORATOR_KG CONDENSER_KG COMPRESSOR_KG ALU_CP STEEL_CP"""
import sys

import numpy as np
from CoolProp.CoolProp import PropsSI
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

P = {t: PropsSI("P", "T", t + 273.15, "Q", 1, "R134a") for t in np.arange(-45, 90, 0.5)}
T = np.array(sorted(P))
TABLE = {n: np.array([PropsSI(k, "T", t + 273.15, "Q", q, "R134a") for t in T]) for n, k, q in (
    ("p", "P", 1), ("d", "D", 1), ("hg", "H", 1), ("sg", "S", 1), ("hf", "H", 0))}


def look(n, t):
    return np.exp(np.interp(t, T, np.log(TABLE[n]))) if n in "pd" else np.interp(t, T, TABLE[n])


def lifted(a, b):
    return PropsSI("H", "P", look("p", b), "S", look("sg", a), "R134a") - look("hg", a)


def cycle(cold, warm):
    def at(te, tc):
        flow = 3e-6 * 50 * 0.65 * look("d", te)
        power = flow * lifted(te, tc) / 0.55
        taken = flow * (look("hg", te) - look("hf", tc))
        return power, taken, taken + power * 0.65

    def condensing(te):
        return brentq(lambda t: 30 * (t - warm) - at(te, t)[2], warm + 1e-6, 88, xtol=1e-5)
    te = brentq(lambda t: 25 * (cold - t) - at(t, condensing(t))[1], -44, cold - 1e-6, xtol=1e-5)
    tc = condensing(te)
    return (te, tc, *at(te, tc))


def day(room, masses, cps, over=4 * 3600):
    ce, cc, ck = masses[0] * cps[0], masses[1] * cps[1], masses[2] * cps[1]
    walls = 2.4 * 0.022 / 0.05

    def rate(t, x, on, door):
        food, evap, cond, comp = x
        q = cycle(evap, cond) if on else (0, 0, 0, 0, 0)
        g = walls + (12.0 if door else 0.1)
        return [(g * (room - food) - 5 * (food - evap)) / 40000, (5 * (food - evap) - q[3]) / ce,
                (9 * (room - cond) + q[4]) / cc, (0.9 * (room - comp) + 0.35 * q[2]) / ck]
    # the start: the food at 4 C, the rest as they settle with it held there and the compressor off
    x, on, now, peak, foods, comps, switches = np.array([4.0, 4.0, room, room]), False, 0.0, 0.0, [4.0], [room], []
    cuts = [3600, 3720, 7200, 7320, over]
    while now < over:
        end = next(c for c in cuts if c > now)
        door = 3600 <= now < 3720 or 7200 <= now < 7320

        def flip(t, x, on=on, door=door):
            return x[0] - (3 if on else 5)
        flip.terminal, flip.direction = True, -1 if on else 1
        got = solve_ivp(rate, (now, end), x, args=(on, door), events=flip, max_step=20, rtol=1e-6, atol=1e-6)
        for y in got.y.T:
            foods.append(y[0])
            comps.append(y[3])
            if on:
                peak = max(peak, look("p", cycle(y[1], y[2])[1]) / 1e5)
        now, x = got.t[-1], got.y[:, -1]
        if got.status == 1:
            on = not on
            switches.append(round(now / 60, 1))
    return dict(room=room, food=round(max(foods), 2), shell=round(max(comps), 2), discharge_bar=round(peak, 2), switches_min=switches)


if __name__ == "__main__":
    kg = [float(v) for v in sys.argv[1:4]]
    for room in (24, 43):
        print(day(room, kg, [float(v) for v in sys.argv[4:6]]))
