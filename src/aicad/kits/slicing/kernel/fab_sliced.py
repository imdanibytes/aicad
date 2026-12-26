"""The printers' files written out: `aicad export --format sliced`, and the fab pack's `sliced/` (`pack_of`), of every part whose checks
ask for `slicing.prints_ok`. A file is written only where all that check asks holds of it, worked out again on the very file, and
only for a printer the project names."""
from aicad.checks import declared_by
from aicad.core.graph import walk
from aicad.errors import AicadError
from aicad.fab.gaps import FabGap
from aicad.fab.pack import KitPack
from aicad.kernel.common import find_node
from aicad.kernel.export import BAD_ARGS_CODE, blocked, file_tail, out_root, write_file
from aicad.kits.slicing.kernel.print_checks import UNTRIED, clean_faces, print_of, wrong_with
from aicad.kits.slicing.prints_ok import PrintsOk
from aicad.kits.slicing.slicer_ask import PRUSASLICER, printer_file
from aicad.process import material_of

DIR, SHEET = "sliced", "PRINTS.md"
NO_CHECKS = "--format sliced writes only files that pass their checks: export without --no-checks"


def declared(result) -> list:
    """`[(the node that says it, its PrintsOk)]` of the whole build, one for each part."""
    found = {find_node(n, d.part).part: (n, d) for n in walk(result.built) for d in declared_by(n.part) if isinstance(d, PrintsOk)}
    return list(found.values())


def written(result, profile) -> tuple:
    """`([(path under sliced/, data)], [FabGap])`."""
    files, gaps, rows = [], [], []
    for root, decl in declared(result):
        node = find_node(root, decl.part)
        path = node.part.path
        try:
            printing = print_of(node, profile, decl.supports)
            wrong = [w for _, w, _ in wrong_with(printing, clean_faces(root, decl, printing), decl.within)]
            if not wrong and not printing.ask.config.named:
                wrong = [f"no printer is named: [slicing] {'resin_printer' if printing.ask.resin else 'printer'} in project.toml"]
            if not wrong:
                data, suffix = printer_file(printing.ask, printing.part)
        except AicadError as err:
            wrong = [str(err)]
        if wrong:
            gaps.append(FabGap(path, f"no file for its printer: {'; '.join(wrong)}", "fix what slicing.prints_ok says of it "
                                                                                     "(aicad build --level heavy)"))
            continue
        files.append((f"{path}.{suffix}", data))
        again = suffix != printing.part.suffix
        rows.append(f"| `{path}.{suffix}` | {material_of(node.part, profile).value} | {printing.ask.config.named} | "
                    f"({', '.join(f'{v:.4g}' for v in printing.direction)}) | {printing.said()} | "
                    f"{'the same slice in PrusaSlicer’s own form; this file itself is not read back' if again else 'this file'} |")
    if files:
        files.append((SHEET, _sheet(rows).encode()))
    return files, gaps


def _sheet(rows: list) -> str:
    return "\n".join([
        "# Sliced prints", "",
        f"Sliced by PrusaSlicer {PRUSASLICER.version}, each file read back by aicad and {UNTRIED}. **Look through its layers before "
        "printing it, and stay with the first ones.**", "",
        "| File | Material | Printer | Up | Print | What was checked |", "|---|---|---|---|---|---|", *rows, "",
        "Checked: all of the part is in the file, nothing starts in mid-air or spans too far, supports keep off the faces that must be "
        "clean and can be reached, and it fits the bed.", "",
        "Not checked: heat, sticking to the bed, warping, the moves before and after the part, exposure, and how cleanly supports come "
        "off."]) + "\n"


class SlicedPack(KitPack):
    """The fab pack's `sliced/`."""

    def __init__(self, result):
        self.files, self.found = written(result, result.profile)

    def write(self, folder, write) -> None:
        for path, data in self.files:
            write(folder / DIR / path, data)

    def gaps(self) -> list:
        return self.found

    def readme(self) -> tuple:
        return [(f"{DIR}/", f"files for the printers, supports in them: {UNTRIED}")] if self.files else [], []


def pack_of(result) -> SlicedPack | None:
    return SlicedPack(result) if declared(result) else None


def export_sliced(result, part=None, out_dir=None, profile=None, each: bool = False) -> dict:
    """`aicad export --format sliced`: every asked part's file for its printer, under `<out_dir>/sliced/`."""
    if part is not None or each:
        raise AicadError("--format sliced writes a file for each part that asks: drop --part and --each", code=BAD_ARGS_CODE)
    if getattr(result, "checked", True) is False:
        raise AicadError(NO_CHECKS, code=BAD_ARGS_CODE)
    blocked(result)
    if not declared(result):
        raise AicadError("no part's checks() ask for a sliced file: yield slicing.prints_ok(self)", code=BAD_ARGS_CODE)
    made, gaps = written(result, profile or result.profile)
    if gaps:
        raise AicadError("; ".join(f"{g.where}: {g.what}" for g in gaps), code="export-failed")
    out, files = out_root(result, out_dir), []
    for path, data in made:
        write_file(out / DIR / path, data)
        files.append({"path": str(out / DIR / path), "bytes": len(data), "format": "sliced", "part": path.rsplit(".", 1)[0]})
    return file_tail(result, {"format": "sliced", "files": files})


export_sliced.needs_checks = NO_CHECKS
