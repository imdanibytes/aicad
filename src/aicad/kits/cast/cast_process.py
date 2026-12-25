"""The cast kit's processes (`process = "cast"`): each an `aicad.process.Process`, registered by the kit's
`Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` and `aicad.lints` alone (never OCP, `aicad.kernel` or the
kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.lints import LintInfo
from aicad.process import Process

# what each lint measures and its fix (`aicad.lints`, `aicad help lints`)
CAST_LINTS = (
    # the casting lints (`aicad.kits.cast.kernel.cast_lints`, `aicad.kits.cast.cast_rules`): the faces cast, not machined
    LintInfo(
        "cast-draft", "warning", ("cast",),
        "a cast plane within [cast] draft (1deg, Engineers Edge's least) of the part's pull direction, or a cast "
        "cylinder or cone on an axis along it with less draft; faces machined() marks and Holes are not cast",
        "Draft(faces, 1*deg, neutral=...) on the faces the mould forms, or self.machined(...) on those machined after",
    ),
    LintInfo(
        "cast-undercut", "warning", ("cast",),
        "a cast face a two-part mould drawn along the pull direction cannot form: rays from its samples, up the pull "
        "for a face facing up it, down for one facing down, either way for an upright one, meet the part (aicad's "
        "reading: no parting surface is modelled)",
        "open it to the pull direction, machine it, or allow('cast-undercut', on=..., reason=...) naming the core",
    ),
    LintInfo(
        "cast-closed-pocket", "error", ("cast",),
        "a pocket shut inside a cast part before its holes are drilled (Part.cored() faces too): the faces joined edge to "
        "edge that no cast or machined face joins to the outside",
        "open it: a core print through the outside, plugged after if it must be shut, or a passage to the cavity beside it",
    ),
    LintInfo(
        "cast-thin-wall", "warning", ("cast",),
        "a cast wall under [cast] min_wall (4mm; grey iron 3 to 6mm, Bowmanville Foundry), read by rays from each "
        "cast face into the material to the cast face facing back that they leave by (drafted walls too)",
        "thicken the wall, or allow('cast-thin-wall', on=..., reason=...) with the foundry's figure",
    ),
    LintInfo(
        "cast-inside-corner", "warning", ("cast",),
        "a concave edge between two cast faces (sharp), or a concave fillet between them under half a turn whose "
        "radius is under [cast] fillet (3mm, aicad's choice: the sources ask for fillets proportional to the wall)",
        "Fillet(r, edges_between=(a, b)), or allow('cast-inside-corner', on=a, with_=b, reason=...) naming the "
        "features that meet there (each corner's finding flags the two)",
    ),
    LintInfo(
        "cast-hole-tilt", "warning", ("cast",),
        "a Holes feature on a cast part drilled a little off the part's axes (over 0.01deg, under 10deg): drilled "
        "through a drafted face, it takes the face's normal, the draft's angle off square",
        "drill it through a Datum.frame(at=..., normal=\"+x\") square to the axis, or allow('cast-hole-tilt', on=..., "
        "reason=...) where the tilt is meant",
    ),
    LintInfo(
        "cast-look", "info", ("cast",),
        "what makes a casting read as boxes, counted once a part: outside edges between cast faces sharper than [cast] "
        "corner (2mm; not the parting line's), flat walls clear for over [cast] slab (20) times their thickness, and "
        "sections that step by more than 2:1 (Engineers Edge)",
        "Fillet the edges the mould forms, crown or rib a slab, taper a section, then render it and look "
        "(aicad skill designing-castings); allow('cast-look', reason=...) where the box is meant",
    ),
)

# sand cast, then machined where `Part.machined()` marks and where `Holes` drill (`aicad.kits.cast.kernel.cast_lints`)
CAST = Process("cast", "sand casting (machined where marked: machined(), and its holes drilled)", "cast",
               ("cast-draft", "cast-undercut", "cast-closed-pocket", "cast-thin-wall", "cast-inside-corner", "cast-hole-tilt",
                "cast-look", "hole-edge"),
               lints_module="aicad.kits.cast.kernel.cast_lints", lint_infos=CAST_LINTS, machined=True, plate=True,
               blank_only=True, part_check="aicad.kits.formed.mould:mould_of",
               pack="aicad.kits.cast.kernel.fab_cast", drawing="aicad.kits.cast.kernel.fab_cast:drawing_notes",
               scopable=("cast-draft", "cast-undercut", "cast-closed-pocket", "cast-thin-wall", "cast-inside-corner", "cast-hole-tilt",
                         "hole-edge"),
               blank="aicad.kits.cast.kernel.cast_lints:blank", grow="aicad.kits.cast.cast_rules:grow_rules")

PROCESSES = (CAST,)  # the kit's `processes`, in this order
