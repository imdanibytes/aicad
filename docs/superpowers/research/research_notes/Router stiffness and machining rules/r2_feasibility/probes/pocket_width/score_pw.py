"""Score results/fixtures.json against the fixtures' truth; print per-fixture readings and per-method counts
(correct / wrong / none / refused) and times, as Markdown.
Run: cd <worktree> && uv run python "<probes>/pocket_width/score_pw.py"
A reading is correct within max(0.05mm, 1%) of the truth.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from fixtures import FIXTURES  # noqa: E402

R = json.loads((HERE / "results/fixtures.json").read_text())
W_M = ["w_b", "w_c2", "w_d"]
WI_M = ["w_ins_a1_arc", "w_ins_a1_int", "w_ins_a1u_arc", "w_ins_a1u_int", "w_ins_a2_arc", "w_ins_a2_int",
        "w_ins_a3_arc", "w_ins_a3_int", "w_ins_a3l_arc", "w_ins_a3l_int", "w_ins_a3r_arc", "w_ins_a3r_int",
        "w_ins_c1"]
R_M = ["r_d1", "r_d2", "r_c"]
WALL_M = ["wall_i", "wall_b", "wall_c", "wall_r"]
U_M = ["undercut_r", "undercut_p"]


def ok(v, t):
    return v is not None and abs(v - t) <= max(0.05, 0.01 * abs(t))


def status_of(p, m):
    key = m.replace("w_ins_", "")
    st = p["status"].get(key)
    if isinstance(st, dict):
        if st.get("status") == "refused" or "refused" in st.get("statuses", []):
            return "refused"
    return None


counts = {m: dict(correct=0, wrong=0, none=0, refused=0, t=0.0, n=0) for m in W_M + WI_M + R_M + WALL_M + U_M}
rows = []
for name, (_cls, truth) in FIXTURES.items():
    res = R.get(name)
    if res is None:
        rows.append(f"| {name} | NOT RUN |")
        continue
    got = res["pockets"]
    for tp in truth["pockets"]:
        cand = [p for p in got if all(abs(a - b) < 1e-6 for a, b in zip(p["d"], tp["d"]))
                and abs(p["floor"] - tp["floor"]) < 1e-3]
        if not cand:
            rows.append(f"| {name} | floor {tp['floor']} | MISSED (no pocket found) |")
            for m in W_M + WI_M + R_M:
                if (m in W_M and tp["w"] is not None) or (m in WI_M and tp["w_ins"] is not None) or \
                        (m in R_M and tp["r"] is not None):
                    counts[m]["none"] += 1
            continue
        p = cand[0]
        cells = []
        for group, truth_v, ms in (("w", tp["w"], W_M), ("w_ins", tp["w_ins"], WI_M), ("r", tp["r"], R_M)):
            if truth_v is None:
                continue
            for m in ms:
                if m.startswith("w_ins_a") and tp.get("through") and ("a1" in m or "a2" in m):
                    continue  # no floor face for a through cut-out
                v = p.get(m)
                st = status_of(p, m)
                c = counts[m]
                tkey = {"w_b": "b", "w_c2": "c2", "w_d": "d", "r_d1": "d1", "r_d2": "d2", "r_c": "c",
                        "w_ins_c1": "c1"}.get(m, m.replace("w_ins_", ""))
                c["t"] += p["times"].get(tkey, 0.0)
                c["n"] += 1
                if st == "refused":
                    c["refused"] += 1
                    cells.append(f"{m}=REFUSED")
                elif v is None:
                    c["none"] += 1
                    cells.append(f"{m}=none")
                elif ok(v, truth_v):
                    c["correct"] += 1
                else:
                    c["wrong"] += 1
                    cells.append(f"{m}={v:.3f}")
        rows.append(f"| {name} | floor {tp['floor']} | w {tp['w']} w_ins {tp['w_ins']} r {tp['r']} | "
                    f"{'; '.join(cells) or 'all correct'} |")
    b = res["body"]
    if truth.get("wall") is not None:
        cells = []
        for m in WALL_M:
            c = counts[m]
            c["t"] += b["times"][m]
            c["n"] += 1
            v = b[m]
            if v is None:
                c["none"] += 1
                cells.append(f"{m}=none")
            elif ok(v, truth["wall"]):
                c["correct"] += 1
            else:
                c["wrong"] += 1
                cells.append(f"{m}={v:.3f}")
        rows.append(f"| {name} | body | wall {truth['wall']} | {'; '.join(cells) or 'all correct'} |")
    cells = []
    for m in U_M:
        c = counts[m]
        c["t"] += b["times"][m]
        c["n"] += 1
        flagged = len(b[m]) > 0
        if flagged == truth["undercut"]:
            c["correct"] += 1
        else:
            c["wrong"] += 1
            cells.append(f"{m}={'undercut' if flagged else 'none'} ({len(b[m])} faces)")
    rows.append(f"| {name} | body | undercut {truth['undercut']} | {'; '.join(cells) or 'all correct'} |")

print("| fixture | where | truth | wrong or missing readings |\n|---|---|---|---|")
print("\n".join(rows))
print("\n| method | correct | wrong | none | refused | mean time (ms) |\n|---|---|---|---|---|---|")
for m, c in counts.items():
    if c["n"] == 0:
        continue
    print(f"| {m} | {c['correct']} | {c['wrong']} | {c['none']} | {c['refused']} | {1000 * c['t'] / c['n']:.1f} |")
extra = []
for name, res in R.items():
    truth = FIXTURES[name][1]
    for p in res["pockets"]:
        if not any(all(abs(a - b) < 1e-6 for a, b in zip(p["d"], tp["d"])) and abs(p["floor"] - tp["floor"]) < 1e-3
                   for tp in truth["pockets"]):
            extra.append(f"{name}: extra pocket d={p['d']} floor={p['floor']} open={p['open']} w_c2={p['w_c2']}")
print("\nextra pockets found (not in the truth):", len(extra))
print("\n".join(extra))
