"""The fab pack's CAM index (fab gaps 2026-11-08): what a CAM program and its programmer take for each made part, so
the pack goes to any CAM package (Fusion, FreeCAD Path, Carbide Create, a slicer, a laser's nester) with nothing to
ask. aicad writes no toolpaths or G-code: the shop's CAM does, from these files.

`cam_rows(made, tables, files)` one row per made BOM row: its process, material (with the yield the model read, where
it reads one: the temper the checks assumed), blank, the 3D model to program from, the 2D files (a sheet part's flat,
a drawing's DXF views), its hole table, the setups its holes are drilled from, and the threads to tap (the model holds
a tapped hole at its tap drill). `cam_csv` and `cam_md` write them. Pure Python."""
import csv
import io
from collections import Counter

CAM_FILE = "cam.md"
CAM_CSV = "cam.csv"
CAM_COLUMNS = ("id", "designation", "qty", "process", "material", "blank", "model", "2d", "holes", "setups",
               "threads", "note")
README = [(CAM_FILE, "the CAM index: for each made part its process, material, blank, the 3D model to program "
                     "from, its 2D files, hole table, setups and threads to tap (`cam.csv` the same as data); aicad "
                     "writes no toolpaths, the shop's CAM does"),
          (CAM_CSV, "the CAM index as CSV, one row per made part")]

MODEL_SUFFIXES = (".step", ".stp", ".stl", ".3mf")


def _yield_text(material: str) -> str:
    from aicad.structure.data import METAL

    metal = METAL.get(material) or METAL.get(f"aluminium_{material}")
    if metal is None:
        return ""
    return f"yield {metal.yield_.value / 1e6:g}MPa as the model reads it" if metal.yield_.value > 1e5 else \
        f"yield {metal.yield_.value:g}MPa as the model reads it"


def _setups(rows) -> str:
    seen = []
    for r in rows:
        key = (r.setup or "", r.face)
        if key not in seen:
            seen.append(key)
    return ", ".join(f"{face} ({setup})" if setup else face for setup, face in seen)


def _threads(rows) -> str:
    counts = Counter(r.size for r in rows if r.kind == "tapped")
    return "; ".join(f"{n} x {size}" for size, n in counts.items())


def cam_rows(made, tables: dict, files) -> list[dict]:
    """`made` the BOM's made rows; `tables` `{row id: its HoleRows}` (absent: no hole table, a printed part's);
    `files` every file the pack holds, by its path under the pack ("parts/P01-base.step")."""
    out = []
    for r in made:
        stem = r.file.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        own = sorted(f for f in files if f.rsplit("/", 1)[-1].rsplit(".", 1)[0] == stem)
        model = [f for f in own if f.lower().endswith(MODEL_SUFFIXES) and not f.startswith("drawings/")]
        flat = [f for f in own if f.lower().endswith(".dxf") and not f.startswith("drawings/")]
        views = [f for f in own if f.lower().endswith(".dxf") and f.startswith("drawings/")]
        holes = [f for f in own if f.startswith("holes/")]
        rows = tables.get(r.id)
        notes = []
        if rows and any(h.kind == "tapped" for h in rows):
            notes.append("tapped holes are modelled at their tap drill: tap them to the hole table")
        if flat:
            notes.append("cut the flat, then bend as sheet.md's bend table")
        if r.process in ("fdm", "sla", "sls"):
            notes.append("slice the STL or 3MF")
        yield_ = _yield_text(r.material)
        out.append({
            "id": r.id, "designation": r.designation, "qty": f"{r.qty:g}", "process": r.process,
            "material": f"{r.material} ({yield_})" if yield_ else r.material, "blank": r.stock,
            "model": ", ".join(model), "2d": ", ".join(flat + views), "holes": ", ".join(holes),
            "setups": _setups(rows) if rows else "", "threads": _threads(rows) if rows else "",
            "note": "; ".join(notes)})
    return out


def cam_csv(rows) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(CAM_COLUMNS)
    for row in rows:
        writer.writerow([row[c] for c in CAM_COLUMNS])
    return out.getvalue()


def _cell(text: str) -> str:
    return text.replace("|", "\\|") or " "


def cam_md(rows, root: str, tolerance: str) -> str:
    lines = [f"# CAM index of {root}", "",
             "Everything a CAM program needs for each made part. aicad writes no toolpaths or G-code: program each "
             "part in the shop's CAM (Fusion, FreeCAD Path, Carbide Create, VCarve; a slicer for a printed part; a "
             "laser's or press brake's own software for a sheet part) from the files named here.", "",
             "- Units are mm. Each model is in its part's shop frame (`bom.json` gives the frame for each part): "
             "+Z is the first setup's spindle side, and the origin is the blank's corner.",
             "- A tapped hole is modelled at its tap drill. Its thread, depth and setup are in its hole table "
             "(`holes/`), so drill to the model and tap to the table.",
             f"- Tolerance: {tolerance} unless a drawing (`drawings/`) says otherwise.",
             "- The material column gives the yield the checks assumed, so the temper is the one with that yield "
             "(276MPa for 6061 is T6).", "",
             "| " + " | ".join(CAM_COLUMNS) + " |", "|" + "---|" * len(CAM_COLUMNS)]
    for row in rows:
        lines.append("| " + " | ".join(_cell(row[c]) for c in CAM_COLUMNS) + " |")
    return "\n".join(lines) + "\n"
