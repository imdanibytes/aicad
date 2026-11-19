"""Compiler diagnostics (spec §4.2) in the structured form of spec §4.3.

A `Diagnostic` is data, not an exception: lints return lists of them, and
`to_dict()` gives the JSON-ready form the CLI and MCP output use.

Pure Python: never imports OCP or `aicad.kernel`."""
import os
import re
from dataclasses import dataclass, field

from aicad.analysis.kits import analysis_codes as kit_analysis_codes, codes as kit_codes
from aicad.errors import AicadError, _plain, _text
from aicad.process import PROCESSES, processes
from aicad.core.wording import count_text as _count

# The version of the structured output (`BuildResult.to_dict()` and every
# worker message carry it as `"schema"`); spec §4.3, §5.6.
SCHEMA = 1

ERROR = "error"
WARNING = "warning"
INFO = "info"
LEVELS = (ERROR, WARNING, INFO)

# Codes `Part.allow()` may suppress: the lints, which report on geometry that
# still built. Every other code (an error raised while recording or
# evaluating, e.g. `invalid-solid`) stops the build and cannot be allowed.
# The core's allowable codes, in two runs: `allowable()` puts every process's body lints (a kit's, `aicad.process`)
# between them.
_CORE_HEAD = ("thin-wall", "potential-overhang", "exceeds-build-volume", "fragile-reference", "unused-port",
             "uncacheable-part",
             # a positive Draft that moves a face outward: it already leaned further (fix round 1)
             "draft-reduces",
             # a G2 fillet's corner patch, tangent only, its curvature jump measured (freeform round two, `kernel.blends`)
             "blend-corner",
             # a blind hole or cut whose depth runs out of its wall and into more material (2026-10-27, `kernel.walls`)
             "cut-second-wall",
             # the port and assembly lints (`aicad.lints`)
             "port-obstructed", "load-on-brace", "load-across-layers", "opening-too-small",
             # a stated load on a face that bears on nothing (round 2 revisions)
             "load-unsupported",
             # a part carried on a hole pattern with no load stated where it touches (M2d, after the proof loop)
             "load-unstated",
             # a cut that leaves a closed void inside its target (friction 44)
             "internal-void",
             # a printed metric M5 thread: it prints, M6 and up print reliably (G2a)
             "printed-thread-small",
             # a carriage hung from a lead screw nut's screws (D1)
             "load-path",
             # G2b: a passing engineering check's warning (CheckResult.warns): Gates' rules for quiet running
             "belt-mesh", "belt-idler", "belt-face", "belt-tensioner",
             # G2b round 2: a clamp's span off its slide, its tension change under Gates' minimum
             "belt-align",
             # a passing engineering check's warning: an inertia ratio near or over Oriental's limit, a
             # servo holding a preload, a rod's sag over its judged limit
             "inertia-ratio", "servo-preload", "rod-sag",
             # E1: a passing screw_fits(load=) or holds that warns: a joint carrying load with no capacity data
             "capacity-unknown",
             # E1: a passing holds (or belt_ok frame rule) that warns: only its pinned bound fails (joint fixity
             # decides it), a member outside the beam model, a printed part near its HDT
             "fixity-decides", "needs-fea", "printed-near-heat",
             # E1 Fix C1: a passing screw_fits into a through nut trap whose screw's tip stands out of the far face
             "screw-protrudes",
             # R1: a screw drive's axis that falls when unpowered; a stalled motor's thrust past its support's or
             # coupler's rating
             "backdrives", "stall-thrust",
             # R1: a foot loaded under its window (it isolates poorly)
             "foot-load",
             # W1: cables_ok's warnings: a stock lead that can't turn at its typical 10·d, a cable not rated for a
             # moving chain, a clamp past 30·d or the fixed end's removed, a terminal over its rating, separators
             # unpublished, a compartment over 60%, a narrow chain with a large radius
             "cable-turn", "cable-unrated", "cable-clamp", "cable-current", "chain-separator", "chain-fill",
             "chain-narrow",
             # W3: electrics_ok's warnings: a limit switch wired normally open (grbl's wiring wiki), a motor over its
             # driver's current range
             "limit-no", "driver-current",
             # W5: wiring_ok's warning: a stepper winding landed reversed on its driver's phase (it turns the other way)
             "winding-reversed",
             # W2: cables_ok's clip warnings: a bundle near its clip's limit (or loose in a P-clip), an adhesive face
             # not printed on the bed, an adhesive mount past its temperature, surface, load or hanging a vertical run,
             # a printed mount's untested retention, a screw short of 2·d in aluminium; a span's warnings: a moving
             # span over 300mm, one ending at a bare port, a first clip too near its terminal, a bundle span over 305mm
             "clip-fit", "clip-face", "clip-adhesive", "clip-printed", "short-engagement", "cable-moving-span",
             "cable-unfixed", "cable-lead-in", "cable-bundle-ties",
             # sheaths: two bundle mates drawn through each other as they gather into the stop they share
             "cable-apart",
             # crossings: a cable in a cable's over= that it never crosses at any pose read
             "cable-over-unused",
             # a passing holds that carries nothing: its worst member under 1e-6 of its allowable, or the agent's
             # loads netting to zero with no supports= (probe FINDINGS quick fix 11)
             "holds-vacuous",
             # R2: a passing holds whose case's load reaches no ground on the path (its only holds are where the load
             # comes in), a block past its stated preload
             "load-not-carried", "preload-exceeded",
             # R2: a passing tip_ok whose band straddles its target (the deciding terms named with their fixes), whose
             # play alone is over its allowance, whose first mode (R3: the lumped model's) is under 30Hz, a torqued face-to-face
             # joint past its decompression moment or its slip capacity (μ a placeholder: a warning until sourced)
             "stiffness-straddles", "play-exceeds", "low-first-mode", "decompresses", "slips")
_CORE_TAIL = (  # R2: the face a rail is screwed to
             "rail-datum",
             # the weld kit's checks' warnings (`kernel.welds`): a dihedral under 30deg, a tube sealed with no vent
             "weld-acute", "weld-vent",
             # the framing kit's checks' warnings (`kernel.framing`): a nail out of the far side, a member a nail may
             # split, a deep notch
             "framing-nail-through", "framing-nail-split", "framing-notch",
             # the flex kit's checks' warnings (`kernel.flexures`): a leaf's life unknown or past its S-N data, a leaf
             # lying flat or not whole extrusion lines thick, a leaf meeting its body with no root fillet
             "flex-fatigue", "flex-layers", "flex-root",
             # the wood kit's checks' warnings (`kernel.wood_checks`): a tenon shorter than 5 times its thickness, a
             # glued tenon moving more than `wood_rules.GLUE_MOVE` across its glue line over the year
             "wood-tenon", "wood-tenon-width",
             # two parts sharing volume as built, made or bought (`kernel.overlaps`)
             "parts-overlap",
             # F1: the fab pack's screw lengths (`kernel.fab_screws`): a warning where no stock length fits (a GAP),
             # an info where the derived length is short of its target or a declared one differs
             "fab-screw-length",
             # F1: a B-rep hole no `Holes` feature or clip mount lists (`kernel.fab_holes`), raised by the pack only
             "unlisted-hole",
             # F1: a rail whose first hole is outside its maker's end distances (`kernel.fab_cuts`), raised by the pack
             "fab-rail-end",
             # hardware spec §6: a cut longer than its maker's longest piece, a cable core no crimp contact of its
             # terminal takes (`kernel.fab_cuts`), raised by the pack
             "fab-stock-length", "fab-contact-wire")
_CORE_ALLOWABLE = tuple(dict.fromkeys((*_CORE_HEAD, *_CORE_TAIL)))  # the core's own, without the processes'
# F1: the codes only `aicad export --format fab` raises: an allow for one is exempt from `unused-allow` in a plain
# build, which cannot use it (declared whole here; Task 6 registered `unlisted-hole`, Task 7 `fab-rail-end`)
PACK_CODES = frozenset({"fab-screw-length", "unlisted-hole", "fab-rail-end", "fab-stock-length", "fab-contact-wire"})


def _process_lints(every: dict) -> tuple:
    """Every process's body lints (the CNC, casting, moulding, turning, tube, timber, sheet-metal, profile-cutting and
    solid-wood lints; `hole-edge` on every process), in the registry's order: `every`, kind -> `Process`."""
    return tuple(dict.fromkeys(c for p in every.values() for c in p.lints))


def allowable() -> tuple:
    """`ALLOWABLE`: every code `allow()` takes: the core's lints and checks', every process's body lints
    (`aicad.process.processes()`), and each analysis kit's (P3, spec §2.8: `aicad.analysis.kits.Code`), read when
    asked, so a kit registered later is in it."""
    return tuple(dict.fromkeys((*_CORE_HEAD, *_process_lints(processes()), *_CORE_TAIL,
                                *(c.code for c in kit_codes()))))


def analysis_codes() -> frozenset:
    """`ANALYSIS_CODES`: the codes only an analysis raises (an analysis kit's), run by `aicad analyse` or `--only
    <kind>`: a build leaves an allow of one unjudged (never `unused-allow`)."""
    return kit_analysis_codes()


def core_codes() -> frozenset:
    """Every code the core itself names (allowable, the pack's, info notes, advisories, internal faults, stopping
    errors): what no kit may take (`aicad.kit.register`)."""
    # the processes' lints as registered so far (`PROCESSES`), read without loading the kits: this runs while a kit
    # registers
    return frozenset({*_CORE_ALLOWABLE, *_process_lints(PROCESSES), *PACK_CODES, *ALLOWABLE_ERRORS, *STOPPING,
                      *INFO_NOTES, *ADVISORY, *INTERNAL})


def __getattr__(name: str):
    if name == "ALLOWABLE":
        return allowable()
    if name == "ANALYSIS_CODES":
        return analysis_codes()
    if name == "SCOPABLE":
        return scopable()
    raise AttributeError(f"module 'aicad.diagnostics' has no attribute '{name}'")  # builtin-ok: the attribute protocol
# The allowable codes whose diagnostics carry `flags` (what they flagged), so `allow(code, on=x)` can narrow
# them to one feature, instance, face or port. The rest flag nothing narrower than their part
# (`exceeds-build-volume` measures the whole body): `on=` is refused for them, and they are allowed whole.
_SCOPABLE_HEAD = ("thin-wall", "potential-overhang", "unused-port", "port-obstructed", "load-on-brace",
                  "load-across-layers", "opening-too-small", "load-unsupported", "load-unstated", "internal-void")
_SCOPABLE_TAIL = (  # parts-overlap, by either part (on= a child holding it)
                  "parts-overlap",
                  # R2 (T10 I1): screw_fits' warning, by the into= holes it flags
                  "short-engagement",
                  # cables_ok's current warning, by the cable it flags (allow on= that cable)
                  "cable-current",
                  # electrics_ok's driver-current, by the driver's port it flags (allow on= that port, or
                  # on= the board or driver that owns it)
                  "driver-current")


def scopable() -> tuple:
    """`SCOPABLE`: the core's scopable codes and, between them, each process's lints that flag a feature (and its
    faces): `aicad.process.Process.scopable`, as the registry stands."""
    return (*_SCOPABLE_HEAD,
            *dict.fromkeys(c for p in processes().values() for c in p.scopable if c not in ("thin-wall",
                                                                                            "potential-overhang")),
            *_SCOPABLE_TAIL)
# R2 spec §6: the lints whose findings may be errors, which fail the build like a failed check until
# `allow(code, on=, reason=)` silences them, naming why (every other error stops the build and cannot be allowed)
ALLOWABLE_ERRORS = frozenset({"cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-inside-corner",
                              "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut",
                              # a gear's shoulder in its cutter's way (`aicad.kits.machining.kernel.gear_lints`)
                              "gear-runout",
                              # plan rev 2 item 10: a profile-cut part's face off its profile, machined after
                              "cut-profile"})
# Known error codes that stop the build (spec §4.2 plus the ones aicad adds),
# named when `allow()` refuses one.
STOPPING = frozenset({
    "invalid-solid", "no-effect", "feature-failed", "encapsulation", "port-mismatch", "reference-cardinality",
    "not-planar", "model-error", "unknown-role", "unknown-param", "duplicate-name", "unit-mismatch",
    "invalid-size", "unknown-hardware", "unknown-reference", "missing-frame", "bad-profile",
    # a part's `process` or `material` names none aicad or the project knows (`aicad.process`)
    "unknown-process", "unknown-material",
    # a Wrap's sketch or anchor that runs off the face it is laid on (freeform round two, `kernel.wrap`)
    "off-face",
    # a part's `colour` that is none of `aicad.colour`'s forms (the small gaps, 2026-10-27)
    "bad-colour",
    "user-code-error", "allow-needs-reason", "cannot-allow", "bad-arithmetic",
    # loading a part file and applying overrides (`aicad.project`), and
    # changing a feature after its part was recorded
    "bad-target", "ambiguous-part", "no-part", "import-error", "bad-override", "frozen-feature",
    "reserved-name", "bad-project-path", "frozen-part",
    # F1: a pack writer's Gap that names no fill (`aicad.fab.gaps`)
    "gap-no-fill",
    # the determinism check (`aicad.determinism`, spec §5.4)
    "nondeterministic-build",
    # the build worker (`aicad.client`, spec §5.6): it died of a signal, took too long, or exited
    "kernel-crash", "kernel-timeout", "worker-exit",
    # `WorkerClient.cancel()` stopped the request (the worker was restarted)
    "cancelled",
    # the MCP server (`aicad.mcp_server`) refused a malformed tool param before asking the worker
    "bad-request",
    # a part's build() read its owner (values flow parent -> child through params)
    "owner-read",
    # the modelling mistakes `model-error` (now only `ModelError`'s default) used to cover
    "not-a-child", "bad-feature-args", "needs-body", "missing-build", "bad-allow",
    "unassigned-feature", "timeline-order", "unsupported-feature", "foreign-reference", "bad-check-args", "bad-mechanism",
    "not-a-check", "unsupported-check",
    # the analysis layer (`aicad.analysis`): two writers of one facet, an undeclared loop, a plugin reading a facet
    # it did not declare, a facet nothing writes, a plugin breaking its own declaration, a coupling group that did not
    # converge (P7)
    "facet-two-writers", "analysis-loop", "undeclared-read", "missing-input", "bad-analysis", "analysis-unconverged",
    # a kit refused (`aicad.kit`): a malformed declaration, a name another kit has, a requirement missing, a cycle
    "bad-kit",
    # a build's --only or --skip prefix that starts no check's name (`aicad.checks.CheckFilter`): no check runs
    "unknown-check",
    # simulation mode (`aicad.sim`): a malformed probe or sweep range
    "bad-probe", "bad-sweep",
    # `follows()` (M2e): outside build(), a spec that is not one, an unknown role, a value of the wrong kind or
    # of another part, or a required role left unbound
    "bad-follows",
    # bad arguments to `aicad.kernel.render.render` (a view, size, section or highlight)
    "bad-render-args",
    # `render --animate --format mp4|webm` with no ffmpeg to encode it (`aicad.kernel.animate`)
    "needs-encoder",
    # a dotted path that names no part, feature, face or port (`aicad.paths.resolve`)
    "unknown-path",
    # a `measure` expression (`aicad.kernel.measure_expr`): malformed, naming something with no such measure,
    # or a face set whose faces disagree on it
    "bad-expression", "not-measurable", "ambiguous-measure",
    # `export` (`aicad.kernel.export`): refused while the build has errors, bad arguments, a kernel write
    # failure; and a malformed `query` selector (`aicad.kernel.query`)
    "export-blocked", "bad-export-args", "export-failed", "bad-query",
    # a sketch that is not one simple closed region (`aicad.core.sketch`, spec §3.4)
    "invalid-sketch",
    # an Assembly recorded a body feature (spec §3.1); a bad joint() (outside build(), of a non-port, of a part
    # to itself, or of a part already placed); joints and placements that place each other in a loop (§3.6);
    # port() of something that is not a frame (§3.2); a pattern joint that fits at several turns, given no turn=
    "assembly-feature", "bad-joint", "joint-cycle", "bad-port", "ambiguous-joint",
    # cuts between an assembly's parts that cut each other in a loop
    "cut-cycle",
    # a drill() that cannot be recorded or evaluated (matched holes spec §2): a target that is no part of the
    # assembly's (a pattern, a Tool, an assembly), a mate with no hole axis, an axis meeting no face square to it
    "bad-drill",
    # a joint a woodworker would not cut, refused by a kit's rule on its meeting
    "bad-joinery",
    # a spec card (`aicad.cards`, M2e): a malformed card or value, a card name that matches none, a size a spec
    # constructor has none of (`vesa.MIS_D(90)`, naming the sizes it has)
    "bad-card", "unknown-card", "unknown-spec",
    # a card rule's check (`aicad.kernel.cards.run_follows`, M2e): a failed one fails the build, as a failed check()
    "follows-rule",
    # a GearSpec, Mesh or Planetary refused at its line, with the fix (G1, aicad.kits.mech)
    "bad-gear",
    # a planar linkage or its statics refused at its line, with the fix (the folding chair, aicad.kits.mech.Linkage,
    # stands): its degrees of freedom, pins that do not meet, a range past a toggle or out of reach
    "bad-linkage",
    # a bought-in part (aicad.parts, D1) of a size or variant its tables lack, naming those they have
    "bad-part",
    # a parts catalog name that names no entry or several (aicad.library), a source that gives what is no Entry or
    # takes another's name or id
    "bad-catalog",
    # a pinned remote catalog part (library.get(..., version=)) not installed as catalog.lock pins it: no such version
    # locked, its files changed since install, or an index serving other bytes for a frozen release
    "catalog-pin",
    # a belt that cannot be solved (G2b, aicad.kits.mech.Belt): fewer than two wraps, crossing spans, a wrap or a clamp
    # off its plane, a toothed wrap on its back, ends that are not clamp frames, a closed loop with clamps
    "bad-belt",
    # a cable that cannot be declared or solved (W1, aicad.parts.Cable): an end or a clip with no direction, a via that
    # is neither a port nor a chain, a waypoint behind an unexported child, a stock lead through a chain, a junction
    # two cables both start or both end at
    "bad-cable",
    # a port's electrical role that cannot be declared (W3, aicad.Power): a volts that is not a voltage, an amps or
    # watts that is not over 0, a window the wrong way round, a share or efficiency outside (0, 1], an unknown form
    "bad-power",
    # a port's terminals that cannot be declared (W5, aicad.Pin, port(pins=)): an unknown role, a coil with no phase
    # end, a signal with no net, a level its role does not take, pins that disagree with the port's Power or overrun
    # its socket's poles
    "bad-pin",
    # a cable's cores on its pins that cannot be declared or landed (W5, aicad.parts.Cable(wiring=, spare=)): an unknown
    # core or pin, a core named twice, a pin two cores land on that do not share their other end, a core neither named
    # nor spare; a match left ambiguous or a needed pin left over, raised when a check reads the landing
    "bad-wiring",
    # a clip that cannot be declared or placed (W2, aicad.parts.Clip): a host that is not a direct child, no planar
    # face under it, its run out of the face's plane, a family the host's process refuses, a tie wider than it takes
    "bad-clip",
    # E1 (aicad.structure): a load on no port, a support on nothing, a path that is not connected
    "bad-load",
    # E1: a holds frame that is a mechanism under its loads, its joints rigid (a singular frame)
    "structure-unsolved",
    # (aicad.structure.frame): a frame with springs whose softest modes leave no clear gap to tell a free
    # motion from a soft one (holds, tip_ok)
    "ill-conditioned",
    # R3 (spec §5): tip_ok(measured=)'s fit needs the joints scaled outside 0.3 to 3x: the model misses a term
    "calibration-out-of-range",
    # a thread refused at its line (G2a, aicad.thread): an unknown designation, a size below the FDM floor, a profile
    # that does not fit its stock
    "bad-thread",
    # an O-ring, a gland or a spring refused at its line (aicad.kits.fluid, mech.CompressionSpring)
    "bad-seal", "bad-spring",
    # a dome, ply, liner or wound vessel refused at its line (aicad.kits.composite)
    "bad-winding",
    # the gear checks' failures (G1, mech.meshes_ok and mech.turns_ok), as follows-rule is a card rule's
    "gear-mesh-gap", "gear-interference",
    # a reach check's failure: a tool's envelope blocked by a part (D1, aicad.access)
    "tool-blocked",
    # a threads_mate with no zero-overlap window, and one whose pair cannot mate before it is turned: another thread,
    # a cosmetic nut, off the axis, too little engagement along the axis or radially (G2a, aicad.thread)
    "threads-interfere", "threads-misfit",
    # a hole spec misused (M6a, aicad.hole): a seat that does not match the head, hole.tapped(modelled=False) on FDM,
    # a negative recess, an unknown pilot kind or bore fit, a depth= no deeper than the seat
    "bad-hole",
    # a Stack misused (L1, aicad.core.stack): an unknown layer, a negative thickness, a bad axis
    "bad-stack",
    # an xyz that cannot be placed on its face (L1, aicad.core.xyz): an in-plane coordinate left out, off the plane,
    # or a pattern of faces
    "bad-point",
    # a reach check's state whose part has no straight way out (R2, aicad.access: without=, out=)
    "no-straight-escape",
    # W3: a cables_ok current rule's failure: a terminal that does not hold its core, a socket that does not take the
    # terminal or the section, more conductors than a socket's poles take (Decision 15: a crimp that does not hold is
    # not a judgement call, so it is not allowable)
    "cable-fit",
    # F1 (aicad.fab.declare.build_order, kernel.build_order): an assembly no build order frees, and an order= the plan
    # cannot keep; not allowable: the fab pack refuses to write an order it could not verify
    "no-build-order", "build-order-broken",
    # M9 (aicad.core.iso286, text): an ISO 286 class or size outside the tables (a drawing records it as a gap
    # and draws the plain fit name), a fit that is no ISO 286 class at all (a letter and a grade), an ISO 2768 class
    # that is none of f/m/c/v, an upper deviation below the lower, a character the PDF's Helvetica cannot show
    "fit-not-in-table", "bad-fit", "unknown-tolerance-class", "bad-tolerance", "not-winansi",
    # M9 (aicad.drawing.decl, sheet; kernel.drawing): a section, detail, view, sheet or scale a drawing cannot draw
    "bad-drawing-args",
})
# Info diagnostics that advise and never stop the build, and that `allow()`
# refuses: `unused-allow` (an allow that suppressed nothing in its scope
# during a build; allowing it would only hide a stale allow) and
# `override-kept` (a parent set a param an override had set; the override
# stayed, see `aicad.project.Overrides.keep`) and `override-overwritten` (the
# part's own build() replaced an override; `Overrides.overwritten`); and the
# warning `deprecated` (an old spelling that still builds, spec §3.7): act on
# it, since M3 removes the spelling; and the warning `bad-guide` (a design
# guide file or directory that could not be read, which the build skipped:
# `aicad.guides`, M2c); and `bad-skill` (a skill folder or directory that
# could not be read, which the build skipped: `aicad.skills`, M2d); and the
# info `card-available` (a part file names a spec card's keyword and the build
# follows no spec of that card: `aicad._build`, M2e); and the info
# `gears-available` (a part file names a gear word in prose, gears, gearbox,
# planetary, involute or a compound such as spur gear, `gear` alone being
# weak, and none of the build's part files imports aicad.kits.mech: it points
# to `aicad help gears` and `aicad://reference/gears`; `aicad._build`, G1);
# and the info `holes-available` (a `Holes(...)` of an FDM part takes a bare
# diameter that is the clearance of a catalog screw, printed (+ `[fits] hole`),
# unprinted or the old `clearance()` size (+ `[fits] clearance`), or an
# insert's hole, printed or not, of hardware its file names: it names the
# `aicad.hole` constructor; `aicad._build`, M6a); and the info
# `threads-available` (a part file draws a `Loft` or a `Sketch.path`, names a
# thread designation of M5 or larger, or a Tr one, and says "thread" in its
# prose, and no loaded file uses `aicad.thread` or `hole.tapped`: it points to
# `aicad help threads` and `aicad://reference/threads`; `aicad._build`, G2a);
# and the info notes a spec hole's cut makes (`INFO_NOTES`).
# The info notes evaluation makes (`kernel.holes`, reported by `kernel.lint` at the feature's line, cached with
# the part): `hole-stops-at-wall` (a spec hole with no depth stopped where it first came out, and the part has
# more material further on its axis: give depth= the span to go through it all); `hole-through-everything` (its
# material could not be measured, so it went through everything, as a diameter hole does); `hole-flat-turned` (an
# FDM D across a horizontal axis turned its flat to the print direction, not the drilled face's +v).
# The mouse (2026-10-26, `kernel.ops.shell`): `shell-smooth-offset`, a Shell built by the smooth (simple) offset
# because OCCT's join offset failed on its freeform body (OCCT-160), its walls measured.
# The small gaps (2026-10-27, `kernel.evaluate._note_fallback`): `batch-fallback`, a pattern whose one boolean
# failed, joined one instance at a time (its cost grows with the square of the count), with both routes' times.
# Through cuts stop at their wall (2026-10-27, `kernel.walls`): `hole-stops-at-wall` covers a diameter hole too, and
# `cut-stops-at-wall` is a through cut Extrude's (give until="all" to go through everything); the warning
# `cut-second-wall` is a blind hole's or cut's depth running out of its wall and into more material.
# Freeform round two (2026-10-28, `kernel.evaluate._apply_wrap`): `wrap-stretch`, a Wrap on a face that is not
# developable, its lengths stretched away from the anchor by the amount it says.
INFO_NOTES = frozenset({"hole-stops-at-wall", "hole-through-everything", "hole-flat-turned", "shell-smooth-offset",
                        "batch-fallback", "cut-stops-at-wall", "wrap-stretch"})
# Matched holes (2026-10-29, `aicad._build`): the info `drilled-in-assembly`, a part an assembly of its file drills
# (`drill()`), built without that assembly, so without those holes.
# M9b (`aicad.drawing.lint`): the info `undimensioned-feature`, a manufacturing feature its drawing neither locates
# nor sizes (or one of them); reported with the drawing and in the fab pack's GAPS.md, never by a build. M9c
# (`aicad.drawing.lint`): the warning `drawing-tolerance`, a declared dimension whose measured value lies outside the
# limits it is drawn with (spec §11); reported with the drawing and in GAPS.md, never by a build, never allowed.
# the info `undimensioned-body`, a body joined from several solids whose steps no `Dim` gives.
ADVISORY = frozenset({"unused-allow", "override-kept", "override-overwritten", "deprecated", "bad-guide",
                      "bad-skill", "card-available", "gears-available", "holes-available",
                      "threads-available", "undimensioned-feature", "undimensioned-body",
                      "drawing-tolerance", "drilled-in-assembly"}) | INFO_NOTES
# Codes that only mark an aicad bug or an abstract base class, never a
# modelling error a user should see: the `AicadError` and
# `ReferenceDiagnostic` defaults, and the guards on building a result by hand;
# also the build cache's own errors (`aicad.kernel.serialize`), which only
# ever turn into a cache miss, and `worker-error` (`aicad.client`: the build
# worker failed to start, broke the protocol or hit an aicad bug). Unlike the
# others, `worker-error` does reach the AI: the MCP server shows it as the
# one error of a crash-shaped reply, with `isError` set (spec §6). And
# `not-a-sheet` (`aicad.kits.sheet.kernel.unfold`): its reason only ever reaches the AI
# inside a `sheet-unfold` lint or a fab pack gap.
INTERNAL = frozenset({"error", "reference", "bad-check", "bad-diagnostic", "cache-corrupt", "cache-mismatch",
                      "worker-error", "not-a-sheet"})


@dataclass(frozen=True)
class Diagnostic:
    """One finding about a part. `path` is the part at fault (for geometric
    lints, the part that owns the body) and `source` its `file.py:LINE`.
    `measured`/`expected` may be Quantities (rendered with units by
    `to_dict()`) or strings; `location` is a world-space (x, y, z) point in
    mm for highlighting. `suppressed_reason` is set when the author allowed
    this code with a reason.

    Two optional fields appear in `to_dict()` only when set: `cause`, the
    plain-language reason a kernel op failed (spec §5.5; the message already
    ends with it), and `detail`, the formatted exception chain behind an
    error, which only a `debug=True` build records.

    `flags` (M2d, internal: never serialized, never compared) holds what a
    lint flagged, for `allow(..., on=)`: a port lint's port (and the
    features covering it), a tool, or a body lint's face tags (the tag of
    the feature behind each flagged face, latest in the part's timeline,
    as `source` reads)."""

    level: str
    code: str
    path: str
    message: str
    source: str | None = None
    measured: object = None
    expected: object = None
    location: tuple[float, float, float] | None = None
    suppressed_reason: str | None = None
    cause: str | None = None
    detail: str | None = None
    flags: frozenset = field(default=frozenset(), compare=False, repr=False)

    def __post_init__(self):
        if self.level not in LEVELS:
            raise AicadError(
                f"diagnostic level must be one of {', '.join(LEVELS)}, got {self.level!r}",
                path=self.path, code="bad-diagnostic",
            )

    def to_dict(self) -> dict:
        out = {
            "level": self.level,
            "code": self.code,
            "path": self.path,
            "source": self.source,
            "message": self.message,
            "measured": _plain(self.measured),
            "expected": _plain(self.expected),
            "location": _plain(self.location),
            "suppressed_reason": self.suppressed_reason,
        }
        if self.cause is not None:
            out["cause"] = self.cause
        if self.detail is not None:
            out["detail"] = self.detail
        return out


# --- text form (spec §4.3) ----------------------------------------------------------------


def sort_diagnostics(diagnostics) -> list[Diagnostic]:
    """Errors, then warnings, then info; stable (tree order) within a level."""
    return sorted(diagnostics, key=lambda d: LEVELS.index(d.level))


def display_source(source: str | None, root: str | os.PathLike | None = None) -> str:
    """`file.py:LINE` with the file relative to `root` (default: the working
    directory) when it lies under it; otherwise as given. `-` when there is
    no source."""
    if not source:
        return "-"
    file, sep, line = source.rpartition(":")
    if not sep or not line.isdigit() or not os.path.isabs(file):
        return source
    base = os.path.abspath(root if root is not None else os.getcwd())
    for f, b in ((file, base), (os.path.realpath(file), os.path.realpath(base))):
        if os.path.commonpath([f, b]) == b:
            return f"{os.path.relpath(f, b)}:{line}"
    return source


def _one_line(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", " ⏎ ")


def _error_count(codes: list[str]) -> str | None:
    """The errors' share of the counts line, naming the first error's code so a reader of that line alone knows why
    the build failed: `1 error (bad-override)`, `3 errors (bad-override, +2)` (`+2` more errors, whatever their
    codes); None where there are none."""
    if not codes:
        return None
    rest = f", +{len(codes) - 1}" if len(codes) > 1 else ""
    return f"{_count(len(codes), 'error')} ({codes[0]}{rest})"


def _check_message(check) -> str:
    """A failed check's message as its text-form row shows it: a `follows-rule` check's (M2e) leaves out the rule
    sentence its name already ends with, `measured 129mm, expected <= 115mm (<source>)`; a `no_interference`
    (by its name) whose message is over `CLASH_BUDGET` bytes, its first pairs and a count of the rest (`clash_text`,
    M6c §2; a shorter one is as before M6c)."""
    head, sep, rest = check.message.partition(": measured ")
    if check.code == "follows-rule" and sep and check.name.endswith(f": {head}"):
        return f"measured {rest}"
    if check.name.startswith("no_interference(") and len(check.message.encode()) > CLASH_BUDGET:
        return clash_text(check.message)
    return check.message


# --- across a pattern (M6c spec §2) -------------------------------------------------------------------------------

_INDEX = re.compile(r"\[(\d+)\]")
_LETTERS = "ijklmnpq"  # a varying index in a collapsed row's message: brackets[i], carriages[i].screws[j]
PAIRS_SHOWN = 3  # a failure over patterns names this many pairs in full, then counts the rest
# the sizes past which the text form collapses (M6c §2, Principle 1: a small model's text is as before M6c): a
# no_interference message (`_check_message`: a 10-pair failure, about 4 KB, prints as before; the fixture's 40
# pairs, 11 KB, do not), and a build's diagnostic rows (`format_result`: the fixture's 17 cnc-stock rows are 5 KB)
CLASH_BUDGET = 8000
DIAG_BUDGET = 4000
# one clash of `no_interference`'s message (`kernel.measure._no_interference`), at its start or after "; "
_CLASH = re.compile(r"(?:^|(?<=; ))(\S+) and (\S+) overlap by (\S+)")
_IN_ALL = re.compile(r"^(?P<clashes>.*) \((?P<total>[^()]+) in all\)(?P<tail>(?:, over the allowed .*)?)$", re.S)


def range_text(indices) -> str:
    """`0-5`, `0-4,6,9-11`: pattern indices as sorted runs."""
    runs = []
    for i in sorted(set(indices)):
        if runs and i == runs[-1][1] + 1:
            runs[-1][1] = i
        else:
            runs.append([i, i])
    return ",".join(str(a) if a == b else f"{a}-{b}" for a, b in runs)


def alike_groups(entries: list) -> list[list]:
    """`entries` (`(diagnostic, n)`: `format_result`'s identical-merged rows) grouped where they differ only by a
    pattern index (M6c §2): the same level, code, source, allowance, count and detail, and the same path and message once
    the path's indices are taken out (the message naming the path itself). Each group is the exact product of an
    index set per bracket of the path (`[(d, n), ...]`, first appearance first; the groups in the order of their
    first entries), so a row's ranges expand back to exactly its entries; an entry alike to none is its own."""
    groups = []
    for d, n in entries:
        found = [int(i) for i in _INDEX.findall(d.path)]
        key = (d.level, d.code, d.source, d.suppressed_reason, n, d.detail, _INDEX.sub("[#]", d.path),
               d.message.replace(d.path, "\x00")) if found else None
        groups.append({"key": key, "specs": [frozenset([i]) for i in found], "members": [(d, n)]})
    for p in reversed(range(max((len(g["specs"]) for g in groups), default=0))):  # the last bracket first
        merged, seen = [], {}
        for g in groups:
            if g["key"] is None or len(g["specs"]) <= p:
                merged.append(g)
                continue
            k = (g["key"], tuple(s for j, s in enumerate(g["specs"]) if j != p))
            if k in seen:  # its other brackets the same: the union at bracket p is still an exact product
                seen[k]["specs"][p] |= g["specs"][p]
                seen[k]["members"] += g["members"]
            else:
                seen[k] = {**g, "specs": list(g["specs"]), "members": list(g["members"])}
                merged.append(seen[k])
        groups = merged
    return [g["members"] for g in groups]


def _brackets(path: str, cells: list) -> str:
    """`path` with its brackets' indices replaced by `cells`, in order."""
    cells = iter(cells)
    return _INDEX.sub(lambda m: f"[{next(cells)}]", path)


def alike_row(members: list) -> tuple[str, str]:
    """A group's `(path, message)` as its row shows them: `machine_scale.brackets[0-15]` and `(16 alike)
    machine_scale.brackets[i]: 40 x 40 x 40mm, ...` (the first entry's message, its path's varying indices
    lettered); one entry's own."""
    d = members[0][0]
    if len(members) == 1:
        return d.path, d.message
    columns = list(zip(*([int(i) for i in _INDEX.findall(m.path)] for m, _ in members)))
    letters = iter(_LETTERS)
    path = _brackets(d.path, [range_text(c) for c in columns])
    generic = _brackets(d.path, [next(letters) if len(set(c)) > 1 else c[0] for c in columns])
    return path, f"({len(members)} alike)  {d.message.replace(d.path, generic)}"


def _pair_template(a: str, b: str) -> tuple[str, str]:
    """A clash's two paths with their indices lettered by bracket position (`a.c[i].s[j]`); a bracket of `b` that
    has one of `a` at its position takes its letter, offset where it differs (`a.p[i] and a.p[i+1]`), and one
    beyond `a`'s brackets keeps its index: two pairs are alike only when these are the same."""
    ia, ib = [int(i) for i in _INDEX.findall(a)], [int(i) for i in _INDEX.findall(b)]
    letter = lambda p: _LETTERS[p % len(_LETTERS)]  # noqa: E731
    cells =[letter(p) if p < len(ia) and v == ia[p] else f"{letter(p)}{v - ia[p]:+d}" if p < len(ia) else v
             for p, v in enumerate(ib)]
    return _brackets(a, [letter(p) for p in range(len(ia))]), _brackets(b, cells)


def clash_text(message: str) -> str:
    """A `no_interference` failure's message (`kernel.measure._no_interference`'s: `A and B overlap by V in ...,
    bounded by ...; ... (T in all)`) as its row shows it (M6c §2): over `PAIRS_SHOWN` overlapping pairs, the first
    ones in full, then the rest counted, grouped where alike (`_pair_template`, the same volume): `...; and 37 more
    pairs alike (a.screws[i] and a.washers[i], 56.478mm³ each; 2259.12mm³ in all)`. Any other message as it is;
    the JSON keeps every pair."""
    whole = _IN_ALL.match(message)
    if whole is None:
        return message
    clashes = whole["clashes"]
    starts = [m.start() for m in _CLASH.finditer(clashes)]
    if len(starts) <= PAIRS_SHOWN or starts[0] != 0:
        return message
    pieces = [clashes[a:b - 2] for a, b in zip(starts, starts[1:])] + [clashes[starts[-1]:]]
    rest = {}
    for piece in pieces[PAIRS_SHOWN:]:
        a, b, volume = _CLASH.match(piece).groups()
        key = (*_pair_template(a, b), volume)
        rest[key] = rest.get(key, 0) + 1
    n = len(pieces) - PAIRS_SHOWN
    pairs = "pair" if n == 1 else "pairs"
    alike = [(count, key) for key, count in rest.items() if count > 1]
    if len(alike) == 1 and alike[0][0] == n:
        count, (a, b, volume) = alike[0]
        more = f"and {n} more {pairs} alike ({a} and {b}, {volume} each; {whole['total']} in all)"
    else:
        shown = alike[:PAIRS_SHOWN]
        others = n - sum(count for count, _ in shown)
        cells = [f"{count} alike: {a} and {b}, {volume} each" for count, (a, b, volume) in shown]
        cells += [f"{others} other{'' if others == 1 else 's'}"] if others else []
        more = f"and {n} more {pairs} ({'; '.join(cells)}; {whole['total']} in all)"
    return "; ".join(pieces[:PAIRS_SHOWN]) + f"; {more}" + whole["tail"]


def coord_text(value: float) -> str:
    """A coordinate in mm rounded to 0.01mm, without trailing zeros or `-0` (`3.5`, `-2`, `12345.67`)."""
    return f"{round(float(value), 2) + 0.0:.2f}".rstrip("0").rstrip(".")


def point_text(point) -> str:
    """`(x, y, z)mm`, each coordinate rounded to 0.01mm: a point as a failure names it (L1)."""
    return "(" + ", ".join(coord_text(c) for c in point) + ")mm"


def _check_detail(check) -> str | None:
    """`measured X; required Y; at (x, y, z)mm` under a failed check's row (L1 spec §6), each part only when it
    is set and its text is not already in the message (most messages say both: `measured 3.1mm, expected >= 4mm`);
    the location is in the checking part's frame (`CheckResult.local_location`), to 0.01mm."""
    parts = []
    if check.measured is not None and _text(check.measured) not in check.message:
        parts.append(f"measured {_text(check.measured)}")
    if check.expected is not None and _text(check.expected) not in check.message:
        parts.append(f"required {_text(check.expected)}")
    local = getattr(check, "local_location", None)
    if local is not None and point_text(local) not in check.message:
        parts.append(f"at {point_text(local)}")
    return "; ".join(parts) or None


def _inputs_detail(check) -> str | None:
    """G2b: an engineering check's record under its row: `inputs: T = 44.5N (datasheet: Gates Table 8); ...`."""
    inputs = getattr(check, "inputs", ())
    return ("inputs: " + "; ".join(str(i) for i in inputs)) if inputs else None


def filter_text(only, skip) -> str:
    """`--only cables_ok,turns --skip reach`: a build's check filter as typed (`aicad.checks.CheckFilter`)."""
    return " ".join(f"--{flag} {','.join(given)}" for flag, given in (("only", only), ("skip", skip)) if given)


def partial_text(partial: dict) -> str:
    """`4 of 156 checks run (--only cables_ok)`: a partial build's (`"partial"` of its reply, or of `aicad test`'s)."""
    of = partial["of"]
    return f"{partial['run']} of {of} {'check' if of == 1 else 'checks'} run ({filter_text(partial['only'], partial['skip'])})"


ANALYSIS_MARK = " [analysis: "  # P3: a skipped analysis's entry in `BuildResult.deferred`: `... [analysis: <kind>]`


def analysis_entry(path: str, label: str, function: str | None) -> str:
    """P3: a skipped analysis's entry in `BuildResult.deferred`, its kind (its function's first word, what `--only`
    takes) after it."""
    kind = (function or label).split(".")[0]
    return f"{path}: {label}{ANALYSIS_MARK}{kind}]"


def owed_to_pack(deferred) -> list:
    """The entries of `BuildResult.deferred` the fab pack runs (`build_order`), the analyses left out."""
    return [label for label in deferred if ANALYSIS_MARK not in label]


def deferred_text(deferred) -> str:
    """F1: the line a build that declared deferred checks prints after its counts, `build_order on 4 assemblies: run
    by `aicad export --format fab` or `aicad build --only build_order``; P3: the analyses (an analysis kit's) on a
    line of their own, `run by `aicad analyse FILE` or `aicad build --only <kind>``."""
    def said(labels) -> tuple:
        paths = list(dict.fromkeys(label.split(": ", 1)[0] for label in labels))
        names = list(dict.fromkeys(label.split(": ", 1)[-1].split("(")[0] for label in labels))
        return ", ".join(names), "1 assembly" if len(paths) == 1 else f"{len(paths)} assemblies", names

    lines = []
    pack = owed_to_pack(deferred)
    if pack:
        names, where, listed = said(pack)
        lines.append(f"{names} on {where}: run by `aicad export --format fab` or "
                     f"`aicad build --only {','.join(listed)}`")
    analyses = [label for label in deferred if ANALYSIS_MARK in label]
    if analyses:
        kinds = list(dict.fromkeys(label.rsplit(ANALYSIS_MARK, 1)[1].rstrip("]") for label in analyses))
        names, where, _ = said([label.rsplit(ANALYSIS_MARK, 1)[0] for label in analyses])
        lines.append(f"{names} on {where}: run by `aicad analyse FILE` or `aicad build --only {','.join(kinds)}`")
    return "\n".join(lines)


def format_result(result, root: str | os.PathLike | None = None, *, passed: bool = False, brief: bool = False) -> str:
    """The compact text form of a `BuildResult` (L1 spec §6). The first line counts:
    `ok — 18 checks passed, 1 warning, 1 info` or `FAILED — 1 error (bad-override), 18 checks passed, 1 failed,
    1 warning`: the errors' count names the first error's code (`3 errors (bad-override, +2)`: two more follow),
    so the line alone says why a build failed; zero counts are left out, except checks passed (always shown:
    `0 checks passed` means no checks ran); errors come first, info last; allowed diagnostics are listed but not
    counted; a result whose checks did not run (`checked` False: `inspect`, `measure`, `query` and `render` by
    default) reads `checks not run` in place of the checks passed. A partial build (`--only`, `--skip`: its
    `partial`) says so before its checks passed, `4 of 156 checks run (--only cables_ok)`, and its status is
    `partial`, never `ok`, when what ran passed (`partial — 4 of 156 checks run (--only cables_ok), 4 checks
    passed`). A build over a minute (its `slowest`) then names its slowest check groups and the prefix to skip,
    `slowest: turns 120s, cables_ok 25s: aicad build --skip turns to iterate`. Then one row per item: errors, failed
    checks (each followed, indented four spaces, by
    `measured X; required Y` where its message does not already say them, and an engineering check's inputs, G2b),
    passing checks with `passed` only (`--checks`, MCP `checks="all"`; an engineering check's inputs under its row),
    warnings, then info. Columns are separated by two spaces and left-aligned; sources are shown relative to `root`
    when under it (by default the result's own `root`, else the working directory). Newlines in a cell read ` ⏎ `;
    identical diagnostics share one row with a ` (×N)` suffix; past `DIAG_BUDGET` bytes of rows, rows alike but for
    a pattern index share one too, with the range (`alike_groups`, M6c §2). A diagnostic's `detail` (debug builds) follows its
    row, indented four spaces. `brief` (`aicad build --brief`) leaves the info rows out; the counts line still counts
    them."""
    if root is None:
        root = getattr(result, "root", None)
    diags = sort_diagnostics(result.diagnostics)
    failed = [c for c in result.checks if not c.passed]
    passing = [c for c in result.checks if c.passed]

    merged: dict[tuple, list] = {}  # insertion-ordered: first occurrence wins the position
    for d in diags:
        key = (d.level, d.code, d.path, d.source, d.message, d.suppressed_reason)
        merged.setdefault(key, [d, 0])[1] += 1

    def diag_row(members: list) -> tuple[str, ...]:
        d, n = members[0]
        path, message = alike_row(members)
        if d.suppressed_reason is not None:
            message += f" [allowed: {d.suppressed_reason}]"
        if n > 1:
            message += f" (×{n})"
        return (display_source(d.source, root), path, d.level, d.code, message)

    def table(groups: list) -> list[str]:
        # (row, detail) pairs: the detail is printed under its row, unaligned
        rows = [(diag_row(g), g[0][0].detail) for g in groups if g[0][0].level == ERROR]
        rows += [((display_source(c.source, root), c.path, "FAIL", c.name, _check_message(c)),
                  "; ".join(x for x in (_check_detail(c), _inputs_detail(c)) if x) or None) for c in failed]
        if passed:
            rows += [((display_source(c.source, root), c.path, "pass", c.name, c.message), _inputs_detail(c))
                     for c in passing]
        rows += [(diag_row(g), g[0][0].detail) for g in groups
                 if g[0][0].level != ERROR and not (brief and g[0][0].level == INFO)]
        rows = [(tuple(_one_line(cell) for cell in row), detail) for row, detail in rows]
        out = []
        if rows:
            widths = [max(len(row[i]) for row, _ in rows) for i in range(len(rows[0][0]) - 1)]
            for row, detail in rows:
                cells = [cell.ljust(width) for cell, width in zip(row, widths)] + [row[-1]]
                out.append("  ".join(cells).rstrip())
                if detail:
                    out.extend("    " + line for line in detail.rstrip("\n").splitlines())
        return out

    entries = [(d, n) for d, n in merged.values()]
    shown = [e for e in entries if not (brief and e[0].level == INFO)]
    # M6c §2: past DIAG_BUDGET bytes of diagnostic rows (the check rows not counted), rows alike but for a pattern
    # index print once
    big = sum(len("  ".join(diag_row([e])).encode()) + 1 for e in shown) > DIAG_BUDGET
    rows = table(alike_groups(entries) if big else [[e] for e in entries])

    unsuppressed = [d for d in diags if d.suppressed_reason is None]
    error_codes = [d.code for d in unsuppressed if d.level == ERROR]
    warnings = sum(d.level == WARNING for d in unsuppressed)
    infos = sum(d.level == INFO for d in unsuppressed)
    checked = getattr(result, "checked", True)
    partial = getattr(result, "partial", None) if checked else None
    counts = [_error_count(error_codes),
              partial_text(partial.to_dict(False)) if partial is not None else None,  # `4 of 156 checks run (...)`
              "checks not run" if not checked else
              f"{len(passing)} check passed" if len(passing) == 1 else f"{len(passing)} checks passed",
              f"{len(failed)} failed" if failed else None,
              _count(warnings, "warning") if warnings else None,
              f"{infos} info" if infos else None]  # an info row is easy to miss without its count
    # a partial build (--only, --skip) is never ok: what did not run did not pass
    status = "ok" if result.ok else "partial" if partial is not None and not error_codes and not failed else "FAILED"
    lines = [f"{status} — " + ", ".join(c for c in counts if c)]
    slowest = getattr(result, "slowest", None)  # a build over a minute (probe FINDINGS quick fix 2)
    if slowest is not None:
        lines.append(slowest["hint"])
    deferred = getattr(result, "deferred", None)  # F1: declared, run by the pack (build_order)
    if deferred:
        lines.append(deferred_text(deferred))
    lines += rows
    return "\n".join(lines)
