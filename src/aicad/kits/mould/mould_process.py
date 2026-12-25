"""The mould kit's processes (`process = "mould"`): each an `aicad.process.Process`, registered by the kit's
`Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` and `aicad.lints` alone (never OCP, `aicad.kernel` or the
kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.lints import LintInfo
from aicad.process import Process

# what each lint measures and its fix (`aicad.lints`, `aicad help lints`)
MOULD_LINTS = (
    # the moulding lints (`aicad.kits.mould.kernel.mould_lints`, `aicad.kits.mould.mould_rules`): each face against its piece
    LintInfo(
        "mould-draft", "warning", ("mould",),
        "a moulded face with less than [mould] draft (0.5deg, Protolabs' least for rubber) to the piece of the part's "
        "mould that draws it (a two-plate half, a tire's tread segment or side plate, a slide, a lifter: aicad.kits.formed.mould); "
        "faces cored() names, machined() faces and Holes (mould-core-pin's) are not read",
        "draft the face toward the piece's way out, or self.cored(...) on the faces a core forms",
    ),
    LintInfo(
        "mould-undercut", "warning", ("mould",),
        "a moulded face no piece of the part's mould can draw: at a sample it leans back from its piece's way out, "
        "or a ray from it along that way meets the part (with a parting surface, a face's half is the side of it it "
        "lies on); or a core pin across the pull that no mould_slide() draws",
        "open it to the piece's way out, self.mould_slide(..., toward=...) or self.mould_lifter(..., toward=...) on the faces a "
        "side action or lifter forms, self.cored(..., core=...) on a core's, or allow('mould-undercut', on=..., "
        "reason=...) naming the elastomer's give",
    ),
    LintInfo(
        "mould-closed-pocket", "error", ("mould",),
        "a pocket shut inside a moulded part (Part.cored() faces too): the faces joined edge to edge that no moulded or "
        "machined face joins to the outside",
        "open it to the outside, or mould it in two halves and join them",
    ),
    LintInfo(
        "mould-thin-wall", "warning", ("mould",),
        "rays from each moulded face into the material, under [mould] min_wall (1mm, aicad's choice for rubber; "
        "Protolabs: 0.254mm in liquid silicone beside thicker sections)",
        "thicken the wall, or allow('mould-thin-wall', on=..., reason=...) with the moulder's figure",
    ),
    LintInfo(
        "mould-inside-corner", "warning", ("mould",),
        "a concave edge between two moulded faces (sharp), or a concave fillet between them under half a turn whose "
        "radius is under [mould] fillet (0.5mm, aicad's choice: Protolabs asks for fillets about the wall)",
        "round it (Fillet, or a fillet in the sketch), or allow('mould-inside-corner', on=..., reason=...)",
        either=True,  # the corner is where two features meet (a wear bar's root in its groove): either is allowed
    ),
    LintInfo(
        "mould-boss-sink", "info", ("mould",),
        "each hole.pilot given wall= (a thread-forming screw's boss): the thinnest wall round its pilot against 60% "
        "of that nominal wall, over which the boss may sink the face behind it (typical; hardware spec §5)",
        "core the boss round the screw, thin it toward EJOT's least, stand it off the wall on ribs, or "
        "allow('mould-boss-sink', on=..., reason=...) where the face is hidden",
    ),
    LintInfo(
        "mould-core-pin", "warning", ("mould",),
        "a hole a core pin forms (a Holes hole not machined(), or another bore of a two-plate moulding) deeper than "
        "Envalior's figure (blind 3 x its diameter, 2 x under 5mm; through twice that), or a Holes hole's straight pin "
        "under [mould] draft",
        "shorten it or core it from both sides, draft it (an Extrude cut with taper=), self.machined(...) on a hole "
        "drilled after moulding, or allow('mould-core-pin', on=..., reason=...)",
    ),
    LintInfo(
        "mould-sink", "warning", ("mould",),
        "a rib or boss standing on a wall that runs on past it, thicker than [mould] sink (0.6, Fabcon) times the "
        "wall: the face opposite sinks; a boss whose pilot stops short of its root reads its whole width",
        "thin it to 0.6 x the wall (core a boss out round its screw), or allow('mould-sink', on=..., reason=...) where "
        "the face opposite is hidden",
    ),
    LintInfo(
        "mould-rib", "warning", ("mould",),
        "a Rib taller than 3 x the wall it stands on (hard to fill and to eject) or thinner than 0.4 x it (its tip may "
        "not fill), Fabcon's figures",
        "make it 0.5 to 0.6 x the wall thick and at most 3 x the wall tall, or allow('mould-rib', on=..., reason=...)",
    ),
)

# moulded in an elastomer (rubber: compression, transfer or injection moulded; a tire cured in its press), read
# against its mould's pieces (`aicad.kits.formed.mould`, `aicad.kits.mould.kernel.mould_lints`)
MOULD = Process("mould", "moulding in rubber or another elastomer (compression, transfer or injection; a tire "
                         "cured in its press)", "mould",
                ("mould-draft", "mould-undercut", "mould-closed-pocket", "mould-thin-wall", "mould-inside-corner", "mould-core-pin",
                 "mould-sink", "mould-rib", "mould-boss-sink", "hole-edge"),
                lints_module="aicad.kits.mould.kernel.mould_lints", lint_infos=MOULD_LINTS, part_file="step", own_axes=True,
                scopable=("mould-draft", "mould-undercut", "mould-closed-pocket", "mould-thin-wall", "mould-inside-corner",
                          "mould-core-pin", "mould-sink", "mould-rib", "mould-boss-sink", "hole-edge"),
                unframed="moulded", part_check="aicad.kits.formed.mould:mould_of",
                pack="aicad.kits.mould.kernel.fab_mould", grow="aicad.kits.mould.mould_rules:grow_rules")

PROCESSES = (MOULD,)  # the kit's `processes`, in this order
