"""R3 feasibility, item B: router_modes.json (router_probe.py) as a table: Dunkerley, the lumped model's exact first
mode and Rayleigh per direction at each pose. Run: python3 "<this>" """
import json
import os

d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "router_modes.json")))
print("times", d["times"], "wall", round(d["wall"], 1))
for m in d["modes"]:
    if m["kind"] == "report":
        print(f"report {m['check']} c{m['c']} worst pose {m['pose']}: Rayleigh {m['rayleigh']:.3g}Hz")
for m in d["modes"]:
    if m["kind"] == "pose":
        ray = ", ".join(f"{x:.3g}" if isinstance(x, (int, float)) else str(x) for x in m["rayleigh"])
        print(f"{m['check']:18s} {m['pose']:55s} m {m['masses']:3d} ({m['kg']:.2f}kg)  Dunkerley {m['dunkerley']:.3g}  "
              f"exact {m['exact']:.3g}  Rayleigh x,y,z {ray}  axes-trace {', '.join(f'{x:.3g}' for x in m['axes_hz'])}"
              f"  top {', '.join(f'{n} {s:.0%}' for n, s in m['top'][:3])}  {m['seconds']:.2f}s")
