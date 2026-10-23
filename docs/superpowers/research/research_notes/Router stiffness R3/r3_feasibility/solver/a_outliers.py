"""R3 feasibility, item A (2): the router's loop sections whose class-based J is over 10% off the FE J (a_router.pkl),
with their class, area, holes and how many stations share them. Run: uv run python tools/quiet.py "<this>" """
import os
import pickle

HERE = os.path.dirname(os.path.abspath(__file__))
rows = pickle.load(open(os.path.join(HERE, "a_router.pkl"), "rb"))
times = sorted(fe["time"] for _, _, _, fe, _, _ in rows)
print(f"{len(rows)} distinct; FE s at area/400: median {times[len(times) // 2]:.2f}, max {times[-1]:.2f}; "
      f"elements median {sorted(fe['elements'] for *_, fe, _, _ in rows)[len(rows) // 2]}")
by = {}
for part, kind, j, fe, fe2, n in rows:
    by.setdefault(kind, []).append(j / fe["j"])
for kind, rs in by.items():
    rs.sort()
    print(f"kind {kind}: {len(rs)} sections, today/FE {rs[0]:.3f} to {rs[-1]:.3f}, median {rs[len(rs) // 2]:.3f}, "
          f"over 1.10: {sum(r > 1.1 for r in rs)}, under 0.90: {sum(r < 0.9 for r in rs)}")
print("\nover 10% off:")
for part, kind, j, fe, fe2, n in sorted(rows, key=lambda r: -abs(r[2] / r[3]['j'] - 1)):
    r = j / fe["j"]
    if abs(r - 1) > 0.10:
        print(f"  {part:16s} {kind:6s} today {j:.4g} FE {fe['j']:.4g} ({r:.3f}) area {fe['area']:.0f}mm² stations {n}")
