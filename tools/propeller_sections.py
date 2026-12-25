"""Works out the wing sections the propeller kit reads (`aicad/kits/propeller/sections.json`) with XFOIL, a separate program
(Drela, GPL; Ubuntu: apt install xfoil), so that the kit itself needs no program:

    uv run python tools/propeller_sections.py          # about 10 minutes on 4 cores

NACA four-digit sections, most curved at 40% of the chord, of five cambers, four thicknesses and eight Reynolds numbers,
each with the air a little rough (n_crit 5) and smooth (n_crit 9): what a propeller meets lies between. Where XFOIL settles on no answer the value is interpolated between its
neighbours in angle, and past its last angle between the Reynolds numbers either side.

Ubuntu's build of XFOIL stops at the first division by zero. Where it does, build a library with
`void _gfortran_set_fpe(int x) {}` and name it in LD_PRELOAD."""
import itertools
import json
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1] / "src/aicad/kits/propeller/sections.json"
CAMBER = (0, 2, 4, 6, 8)  # % of the chord
THICK = (6, 9, 12, 16)  # % of the chord
REYNOLDS = (10_000, 20_000, 35_000, 60_000, 100_000, 200_000, 500_000, 1_000_000)
N_CRIT = (5, 9)
ANGLES = np.arange(-12.0, 18.01, 0.5)
REACH = 1.0  # deg: how far past the last angle XFOIL settled at its value is held


def polar(camber: int, thick: int, reynolds: int, n_crit: int) -> np.ndarray:
    """`(3, angles)`: lift, drag and quarter-chord moment coefficients, NaN where there is no answer near."""
    rows = {}
    with tempfile.TemporaryDirectory() as folder:
        for name, sweep in (("up", "0 18 0.5"), ("down", "-0.5 -12 -0.5")):
            asked = (f"PLOP\nG F\n\nNACA {camber}{4 if camber else 0}{thick:02d}\nPPAR\nN 200\n\n\nOPER\n"
                     f"VISC {reynolds}\nVPAR\nN {n_crit}\n\nITER 200\nPACC\n{name}.txt\n\nASEQ {sweep}\nPACC\n\nQUIT\n")
            try:
                subprocess.run(["xfoil"], input=asked, text=True, capture_output=True, timeout=60, cwd=folder)
            except subprocess.TimeoutExpired:  # it hunts without end at some angle: what it settled before stands
                pass
            found = Path(folder, f"{name}.txt")
            for line in found.read_text().splitlines()[12:] if found.exists() else ():
                a, cl, cd, _, cm, *_ = map(float, line.split())
                rows[a] = cl, cd, cm
    if not rows:
        return np.full((3, len(ANGLES)), np.nan)
    at = np.array(sorted(rows))
    values = np.array([rows[a] for a in at]).T
    out = np.array([np.interp(ANGLES, at, v) for v in values])
    out[:, (ANGLES < at[0] - REACH) | (ANGLES > at[-1] + REACH)] = np.nan
    return out


def main():
    asked = list(itertools.product(range(len(N_CRIT)), range(len(CAMBER)), range(len(THICK)), range(len(REYNOLDS))))
    with ThreadPoolExecutor() as pool:
        got = list(pool.map(lambda i: polar(CAMBER[i[1]], THICK[i[2]], REYNOLDS[i[3]], N_CRIT[i[0]]), asked))
    table = np.array(got).reshape(len(N_CRIT), len(CAMBER), len(THICK), len(REYNOLDS), 3, len(ANGLES))
    logs = np.log(REYNOLDS)
    lacking = 0
    for line in np.ndindex(len(N_CRIT), len(CAMBER), len(THICK), 3, len(ANGLES)):
        column = table[(*line[:3], slice(None), *line[3:])]
        gone = np.isnan(column)
        lacking += gone.sum()
        column[gone] = np.interp(logs[gone], logs[~gone], column[~gone])
    print(f"{lacking / table.size:.1%} taken from the Reynolds numbers either side")
    digits = {0: 4, 1: 5, 2: 4}
    data = {"made_by": "tools/propeller_sections.py, XFOIL 6.99", "n_crit": N_CRIT, "camber": CAMBER, "thick": THICK,
            "reynolds": REYNOLDS, "angles": ANGLES.tolist(),
            **{name: np.round(table[..., k, :], digits[k]).tolist() for k, name in enumerate(("lift", "drag", "moment"))}}
    OUT.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
