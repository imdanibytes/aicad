"""R3 feasibility, item A (4): the Vlasov factor (twist with both ends' warping restrained over St Venant's) from
a_sections.json's FE J and C_w, 6061 (E 69GPa, G 26GPa): a torque at mid-span of a member fixed at both ends,
1 - tanh(kL/4)/(kL/4) (the prompt's form), and a torque at one end of a member whose two ends are warping-restrained,
1 - tanh(kL/2)/(kL/2); k = sqrt(GJ/(E·C_w)). Run: uv run python tools/quiet.py "<this>" """
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(HERE, "a_sections.json")))
E, G = 69000.0, 26000.0
print(f"{'section':40s} {'C_w/J mm²':>10s} {'1/k mm':>8s}   mid-span torque at L 200/300/500/700  |  end torque")
for r in d["rows"]:
    if r["cw"] <= 1e-9 * r["j_fe"]:
        continue
    k = math.sqrt(G * r["j_fe"] / (E * r["cw"]))
    f = lambda x: 1 - math.tanh(x) / x  # noqa: E731
    mid = [f(k * L / 4) for L in (200, 300, 500, 700)]
    end = [f(k * L / 2) for L in (200, 300, 500, 700)]
    print(f"{r['name']:40s} {r['cw'] / r['j_fe']:10.3g} {1 / k:8.3g}   " + " ".join(f"{x:.3f}" for x in mid) +
          "  |  " + " ".join(f"{x:.3f}" for x in end))
