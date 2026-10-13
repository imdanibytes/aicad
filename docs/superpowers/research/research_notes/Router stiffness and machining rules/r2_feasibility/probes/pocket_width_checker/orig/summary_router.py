"""Summarise results/router.json and results/router-holes.json as Markdown: per machined part, the pockets each run
found (closed or open, the narrowest width by b / c2 / d, the inscribed width by the offsets and shapely, corner radii),
the walls by i / b / c / r, the undercut faces, and the times; then the offset refusals when hole floors are read too.

Run: cd <worktree> && uv run python "<probes>/pocket_width/summary_router.py"
"""
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent


def f(x, nd=2):
    return "-" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def main():
    R = json.loads((HERE / "results/router.json").read_text())
    print("| part | faces (holes) | pockets: d, floor, open, w b / c2 / d, w_ins a3_arc / a3l_arc / c1, r d1 / d2 / c "
          "| wall i / b / c / r | undercut r / p | time pockets, wall b, wall c, undercut p (s) |")
    print("|---|---|---|---|---|---|")
    for name, res in R.items():
        b = res["body"]
        pk = []
        for p in res["pockets"]:
            d = "".join(("+" if c > 0 else "-") + "xyz"[i] for i, c in enumerate(p["d"]) if abs(c) > 0.5)
            pk.append(f"{d} {p['floor']:.1f} {'open' if p['open'] else 'closed'}{' through' if p['through'] else ''}: "
                      f"w {f(p['w_b'])}/{f(p['w_c2'])}/{f(p['w_d'])}, w_ins {f(p.get('w_ins_a3_arc'))}/"
                      f"{f(p.get('w_ins_a3l_arc'))}/{f(p.get('w_ins_c1'))}, r {f(p['r_d1'])}/{f(p['r_d2'])}/"
                      f"{f(p['r_c'])}")
        t = b["times"]
        print(f"| {name} | {b['faces']} ({b['hole_faces']}) | {'<br>'.join(pk) or 'none'} | "
              f"{f(b['wall_i'])} / {f(b['wall_b'])} / {f(b['wall_c'])} / {f(b['wall_r'])} | "
              f"{len(b['undercut_r'])} / {len(b['undercut_p'])} | {res['t_pockets']:.1f}, {t['wall_b']:.1f}, "
              f"{t['wall_c']:.1f}, {t['undercut_p']:.1f} |")
    hp = HERE / "results/router-holes.json"
    if hp.exists():
        H = json.loads(hp.read_text())
        print("\nWith hole floors read as pockets (router-holes):\n")
        print("| part | pockets | closed | a1u_arc refused | a1u_int refused | a3_arc refused | a3_int refused | "
              "a3l_arc refused | w_c2 none on closed | w_b none on closed |")
        print("|---|---|---|---|---|---|---|---|---|---|")
        tot = Counter()
        for name, res in H.items():
            c = Counter()
            for p in res["pockets"]:
                c["pockets"] += 1
                closed = not p["open"]
                c["closed"] += closed
                for k in ("a1u_arc", "a1u_int", "a3_arc", "a3_int", "a3l_arc"):
                    st = p["status"].get(k)
                    if isinstance(st, dict) and st.get("status") == "refused":
                        c[k] += 1
                if closed and p["w_c2"] is None:
                    c["c2none"] += 1
                if closed and p["w_b"] is None:
                    c["bnone"] += 1
            tot.update(c)
            print(f"| {name} | {c['pockets']} | {c['closed']} | {c['a1u_arc']} | {c['a1u_int']} | {c['a3_arc']} | "
                  f"{c['a3_int']} | {c['a3l_arc']} | {c['c2none']} | {c['bnone']} |")
        print(f"| all | {tot['pockets']} | {tot['closed']} | {tot['a1u_arc']} | {tot['a1u_int']} | {tot['a3_arc']} | "
              f"{tot['a3_int']} | {tot['a3l_arc']} | {tot['c2none']} | {tot['bnone']} |")


if __name__ == "__main__":
    main()
