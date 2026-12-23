"""The forge kit's process (`process = "forge"`), an `aicad.process.Process`. Light: it imports `aicad.process` and
`aicad.lints` alone (never OCP, `aicad.kernel` or the kit's heavier modules); its kernel modules are named as strings, read
on first use."""
from aicad.lints import LintInfo
from aicad.process import Process

# what each lint measures and its fix (`aicad.lints`, `aicad help lints`)
FORGE_LINTS = (
    LintInfo(
        "forge-draft", "warning", ("forge",),
        "a forged face with less draft than [forge] draft (3deg; 3 to 7deg on a finished forging, FIA) to the die that "
        "forms it; faces machined() marks and Holes are not forged",
        "Draft(faces, 3*deg, neutral=...) from the parting line, or self.machined(...) on those machined after",
    ),
    LintInfo(
        "forge-undercut", "warning", ("forge",),
        "a forged face neither die can form: at some sample it leans back from its die's way out, or a ray from it along "
        "that way meets the part; a die has no core and no loose piece",
        "open it to the pull, move the parting line (mould = Mould.two_plate(pull, parting=...)), or machine it "
        "(self.machined(...))",
    ),
    LintInfo(
        "forge-thin-wall", "warning", ("forge",),
        "a web or a rib under [forge] min_wall (3mm; 3 to 6mm, SSG MFG), read by rays from each forged face into the "
        "material to the forged face facing back that they leave by",
        "thicken it, or allow('forge-thin-wall', on=..., reason=...) with the forge's figure",
    ),
    LintInfo(
        "forge-rib", "warning", ("forge",),
        "a rib higher than 4 times its width (SSG MFG): two forged faces standing up the pull with metal between them, "
        "their height along the pull against the least width between them",
        "make it wider or lower, or allow('forge-rib', on=..., reason=...) with the forge's figure",
    ),
    LintInfo(
        "forge-inside-corner", "warning", ("forge",),
        "a concave edge between two forged faces (sharp), or a fillet between them under [forge] fillet (3mm, SSG MFG; "
        "FIA asks 6mm at a 25mm rib): the metal folds over itself there (a lap)",
        "Fillet(r, edges_between=(a, b)), or allow('forge-inside-corner', on=a, with_=b, reason=...)",
    ),
    LintInfo(
        "forge-outside-corner", "warning", ("forge",),
        "a convex edge between two forged faces one die forms (sharp), or a round between them under [forge] corner "
        "(1.5mm, FIA and SSG MFG): the die's own corner cracks and does not fill; the parting line's edge stays sharp",
        "Fillet(r, edges_of=...), or machine one of its faces",
    ),
)
CODES = tuple(info.code for info in FORGE_LINTS)

# hammered or pressed between two closed dies, its flash trimmed, then machined where `Part.machined()` marks and where
# `Holes` drill (`aicad.kits.forge.kernel.forge_lints`)
FORGE = Process("forge", "closed-die forging (machined where marked: machined(), and its holes drilled)", "forge",
                (*CODES, "hole-edge"), lints_module="aicad.kits.forge.kernel.forge_lints", lint_infos=FORGE_LINTS,
                machined=True, plate=True, blank_only=True, part_check="aicad.kits.formed.mould:mould_of",
                pack="aicad.kits.forge.kernel.fab_forge", drawing="aicad.kits.forge.kernel.fab_forge:drawing_notes",
                scopable=(*CODES, "hole-edge"), blank="aicad.kits.forge.kernel.forge_lints:blank")

PROCESSES = (FORGE,)  # the kit's `processes`
