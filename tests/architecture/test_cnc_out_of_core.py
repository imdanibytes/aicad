"""E7 (engine spec §2.7): the CNC layer lives in `aicad.kits.cnc`, out of the core. A ratchet on what is left:

- code: outside the kit (and the old paths kept as its aliases, which `source.modules()` skips only where the whole
  file is the alias shim), the words of a CNC machine's controller and head (grbl, FluidNC, a grbl `$NN` setting,
  spindle, collet, end mill, tip_ok, the EiBotBoard and the DLC32) in names and strings, docstrings and comments
  aside, per module. "cutter" is not counted: it is also a boolean's tool and a machined part's process
  word (the cnc lints, `[cnc] cutter`).
- help: the core's help topics (every topic whose page is not the kit's) say "router" no more than recorded.

Each count is the one recorded here, exactly: one that rises fails (move the code into the kit, or make it generic);
one that falls fails too, so the ratchet is lowered with it. `ALLOWED` and `ROUTER` say why each one stays.
Pure Python but for the help pages, which are read through `aicad.help_pages`."""
import io
import re
import tokenize

from tests.architecture.source import modules

# the controller's and the head's words, a grbl setting ($25, $130: a "$" and two or three digits), the kit's tool-tip
# check and the boards that run its firmware (E7 review: these were blind spots)
TERMS = re.compile(r"grbl|fluidnc|spindle|collet|end[ _-]?mill|tip_ok|eibot|dlc32|\$\d{2,3}\b", re.I)
KIT = "aicad.kits.cnc"

# module: (count, why it stays)
ALLOWED = {
    # the catalogue: aicad.parts sells every bought part under one roof, the kit's among them (by kind and name)
    "aicad.parts": (4, "the kit's parts kept under their old names (Spindle, EndMill, tool_data)"),
    "aicad.parts.drive_data": (71, "the boards' data: the MKS DLC32 (its firmware, FluidNC, and its spindle output) and the EiBotBoard"),
    "aicad.catalog_kinds": (5, "the catalogue's kinds, the kit's spindle, collet and end_mill among them"),
    "aicad.replies": (15, "the catalogue's 'your own' templates, one per kind, the kit's kinds among them"),
    "aicad.process": (7, "the effective densities of the catalogue's spindle bodies (a bought part's mass)"),
    "aicad.access": (1, "reach out='s refusal example (out={self.spindle: \"+z\"})"),
    "aicad.traits": (17, "the traits' catalogue of who carries each and who reads it (Spindle, tip_ok, the controller)"),
    # the electrics: a spindle is a load like any other, a board's firmware names its pins
    "aicad.electrics.devices": (6, "a speed controller's spindle output port (SpeedController feeds a spindle)"),
    "aicad.electrics.device_catalogue": (7, "the spindle controllers' catalogue rows"),
    "aicad.electrics.circuits": (4, "an input's stock pull-up, sourced to grbl's wiki (a stated amps= overrides it)"),
    "aicad.electrics.electrics_ok": (4, "the NC-switch advice, sourced to grbl's wiring guide"),
    "aicad.electrics.kernel.electrics_measured": (4, "the NC-switch advice sourced to grbl's wiring guide; the "
                                                   "speed controller's spindle output"),
    "aicad.electrics.wiring_ok": (1, "a board pin's firmware name (FluidNC's) in a refusal"),
    "aicad.electrics.elec_help": (16, "the electrics page's sources (grbl's wiring guide, pull-ups and pull-off)"),
    "aicad.electrics.wiring_help": (11, "the wiring page's outputs: FluidNC's pins, a spindle's terminals"),
    "aicad.fab_help": (10, "the fab pack's listing of the kit's controller/ files"),
    "aicad.fab.cam": (1, "a machined part's setup: +Z its spindle side"),
    # the seams and the pages that point into the kit
    "aicad.help_pages": (7, "the kit's topics' summaries (cutting, controller, tip)"),
    "aicad.mcp_server": (15, "the kit's resources' descriptions and the server's instructions pointing to them"),
    "aicad.parts.help": (10, "the cables page's worked bundle: a spindle's cable beside a motor's"),
    "aicad.kits.mech.trips": (6, "DEFAULT_HOMING (the kit's grbl) and the pull-off refusal's example"),
    "aicad.kits.mech.checks": (1, "turns(allow=)'s refusal names the kit's EndMill as a part with a tip port"),
    "aicad.kits.mech.kernel.tip_calibrate": (8, "tip_ok(measured=)'s calibration, still in the mech kit's kernel: its refusals name tip_ok"),
    "aicad.kits.weld_frame": (1, "a bicycle crank's spindle (the bottom bracket's), not a machine tool's"),
    # tip_ok named where the core's stiffness and frame words point to it (the frame's bands, a bracket's stiffness)
    "aicad.cli": (4, "--only/--skip's help: tip_ok its example of a declaring function"),
    "aicad.layout_help": (2, "the same --only example"),
    "aicad.kits.mech": (2, "tip_ok and Dial served under their old names from the kit"),
    "aicad.kernel.connections": (1, "a bracket's stiffness is tip_ok's, its strength unrated"),
    "aicad.parts.frame_data": (4, "a profile's torsion constant banded by the stiffness check (named tip_ok)"),
    "aicad.structure.help": (2, "the structure page's plates and ill-conditioned frames, named for tip_ok"),
    "aicad.structure.joints": (1, "a face-to-face joint's slip, read by the stiffness check (named tip_ok)"),
    "aicad.structure.kernel.structure_measured": (2, "holds' messages: a bracket's stiffness is the stiffness check's"),
    "aicad.structure.springs": (1, "the springs' rows: the guides' reverse-radial row, read by tip_ok"),
    "aicad.structure.stiffness_help": (2, "the generic page's pointers to the kit's (tip_ok: aicad help tip)"),
    # machining a part (the cnc process), not a CNC machine
    "aicad.lints": (3, "the cnc hole-depth lint's source (an end mill's 4 x D); a seat inside a part"),
    "aicad.processes.cnc.cnc_rules": (2, "the cnc process's hole depth (an end mill's 4 x D), a stepped cavity's "
                                       "collet nut"),
    "aicad.processes.cnc.kernel.cnc_lints": (1, "the cnc hole-depth lint's message (an end mill's 4 x D)"),
    # the CNC skill's own example
    "aicad.skills.building-a-cnc-machine.example.parts.z_axis": (9, "building-a-cnc-machine's example"),
}

# a core help topic: (times it says "router", why)
ROUTER = {
    "machines": (2, "examples/router named as the machine that does it, beside the generic words"),
    "electrics": (1, "the worked figures are the router's (its supplies and drivers)"),
    "wiring": (1, "a junction's example is the router's"),
    "fab": (2, "a fab pack's worked screw count and its example assembly"),
    "api": (3, "catalogue names (ROUTER_1_4, ROUTER_8MM)"),
}


def _docstrings(tree) -> set:
    import ast

    out = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and \
                    isinstance(first.value.value, str):
                out.add((first.lineno, first.col_offset))
    return out


def _count(m) -> int:
    skip = _docstrings(m.tree)
    kinds = {tokenize.NAME, tokenize.STRING, getattr(tokenize, "FSTRING_MIDDLE", tokenize.STRING)}
    return sum(len(TERMS.findall(tok.string)) for tok in tokenize.generate_tokens(io.StringIO(m.text).readline)
               if tok.type in kinds and not (tok.type == tokenize.STRING and tok.start in skip))


def _core_counts() -> dict[str, int]:
    return {name: n for name, m in modules().items()
            if not (name == KIT or name.startswith(KIT + ".")) and (n := _count(m))}


def test_the_core_holds_no_cnc_code_but_its_recorded_exceptions():
    got = _core_counts()
    allowed = {name: n for name, (n, _) in ALLOWED.items()}
    new = {name: n for name, n in got.items() if name not in allowed}
    assert not new, f"CNC words outside aicad.kits.cnc (move them into the kit, or make them generic): {new}"
    risen = {name: (got[name], n) for name, n in allowed.items() if got.get(name, 0) > n}
    assert not risen, f"more CNC words than recorded (got, recorded): {risen}"
    fallen = {name: (got.get(name, 0), n) for name, n in allowed.items() if got.get(name, 0) < n}
    assert not fallen, f"fewer than recorded: lower ALLOWED to (got, recorded): {fallen}"


def test_the_core_help_topics_do_not_teach_through_the_router():
    from aicad.help_pages import TOPICS, topic_text

    core = [name for name, page, _ in TOPICS if not page.startswith(KIT + ".")]
    assert "stiffness" in core and "machines" in core and "tip" not in core and "cutting" not in core
    got = {name: n for name in core if (n := len(re.findall(r"\brouter", topic_text(name), re.I)))}
    want = {name: n for name, (n, _) in ROUTER.items()}
    assert got == want, f"'router' in the core's help topics (got, recorded): {got} vs {want}"


def test_every_exception_says_why():
    assert all(why.strip() for _, why in [*ALLOWED.values(), *ROUTER.values()])


def test_only_a_pure_alias_shim_is_skipped():
    """A module with code of its own beside the alias line is counted like any other."""
    import ast

    from tests.architecture.source import is_alias

    shim = '"""Moved."""\nimport sys\n\nfrom aicad.kits.cnc import tools as _moved\n\nsys.modules[__name__] = _moved\n'
    assert is_alias(ast.parse(shim))
    assert not is_alias(ast.parse(shim + "GRBL = 1\n"))
    assert not is_alias(ast.parse("import sys\nGRBL = 1\nsys.modules[__name__] = _moved\n"))
