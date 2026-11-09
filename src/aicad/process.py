"""Manufacturing processes and materials, per part (spec §3.1, §4.4).

A part declares how it is made and what it is made of with two plain class
attributes, `process` and `material` (`Part.process = None` and
`Part.material = None` by default):

    class Lid(Part):
        process = "fdm"
        material = "petg"

Neither is a param: they are not overridable from the command line.

**Effective value.** A part's effective process is its own `process`, else
the nearest ancestor's, else the project default (`[project] process` in
`project.toml`, i.e. `Profile.process`). The same goes for `material`
(`[project] material`, `Profile.material`); with no material named
anywhere, the part is the project's anonymous material, `"default"`,
whose density is `[material] density` (`Profile.density`, default PLA's).

**Processes** are a closed set, `PROCESSES`, the one registry every process
is wired through: each entry names its settings section in `project.toml`
(`aicad.profile` reads it), the body lints its parts get and the kernel
module that implements them (`aicad.kernel.lint` runs them), whether its
parts are machined or printed, the file the fab pack writes for each part
and the module that writes the pack's own folder for them
(`aicad.kernel.fab_export`), whether its drawings carry the general
tolerance, and its colour in the assembly STEP. Adding a process is one
entry here, plus its lints in `aicad.lints`, its lint module and (if it has
one) its settings section's reader in `aicad.profile`.

**Materials** are the built-in `MATERIALS` plus the project's own
`[materials.<name>] density = "..."` entries (`Profile.materials`), which
override a built-in of the same name.

An unknown process on a part is `unknown-process`, an unknown material
`unknown-material`; both stop the build, at the line of the class that set
the attribute.

**Print direction** (L1 spec §7). A part class may also set
`print_direction = (0, 0, -1)`, the direction its layers stack in, in its
own axes: its own, else the nearest ancestor's, else the profile's
`[fdm] print_direction` (`print_direction_of`). An ancestor's value, like
the profile's, is read in each part's own axes, not turned through its
placement. The print lints,
`max_overhang()`, the hole teardrop rule, the hole checks and
`export --each`'s pose read it. A value that is not three numbers, not all
zero, is `bad-profile` at the class line that set it.

**Pull direction** (casting): a `cast` part's class may set `pull_direction`, the way its pattern is drawn from the
mould, in its own axes: its own, else an ancestor's, else `[cast] pull_direction` (`pull_direction_of`). Its faces
`machined()` marks, and its `Holes`, are machined after casting: the casting lints leave them out.

**Mould** (moulding, the tire example): a `mould` part's class may set `mould = Mould.segmented(...)` or
`Mould.two_plate(...)` (`aicad.mould`), the pieces its mould opens into: its own, else an ancestor's, else a two-plate
mould drawn along `[mould] pull_direction` (`mould_of`). Faces `Part.cored()` names are a core's (a tire's bladder):
the moulding lints read no draft or way out for them.

**Shop** (R2): `shop_of` reads a part's `shop` ("send-out" or "self", inherited), else `[cnc] shop`: the CNC lints'
error line (`aicad.cnc_rules`).

**Mechanical data and service temperature** (E1): `mechanical_of` reads a material's stiffness and strength (`aicad.structure.data`); `service_temp_of` a part's `service_temp` (°C, a class attribute, inherited; 25°C by default), `bad-profile` when it is not a number from -50 to 300.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.core.units import Quantity
from aicad.errors import AicadError, _plain
from aicad.core.part_fields import optional


@dataclass(frozen=True)
class Process:
    """A manufacturing process, the registry's entry (`PROCESSES`):

    - `settings`: its `project.toml` section (None: it has none), read by `aicad.profile`.
    - `lints`: the codes of the body lints its parts get, in the order they run; `lints_module` the kernel module
      that implements its own (`CODES`, and `lint(code)`, a body lint: `aicad.kernel.lint.BODY_LINTS`).
    - `machined`: whether its parts are cut on a machine (a STEP in the shop frame, a hole table, a drawing; `machined`
      below); None: only a part whose own `shop = "self"` is (a bought part's process, `none`).
    - `printed`: whether its parts are built up in layers (a clip's printed host, `aicad.cables.clip_rules`).
    - `part_file`: the fab pack's `parts/` file for a part not machined: `"stl"` (printed, in its print pose, with a
      3MF), `"step"`, None (no file and no made row: `part_file_of`).
    - `own_axes`: its parts have no shop frame: a STEP and a blank in the part's own axes (a moulded part, as its mould
      is drawn).
    - `fab_module`: the kernel module that writes the fab pack's own folder for its parts (`INDEX`, `README`, `pack`:
      `aicad.kernel.fab_export`), None: none.
    - `tolerance`: whether its drawings' title block carries the general tolerance, `[cnc] tolerance`.
    - `colour`: its parts' colour in the assembly STEP (sRGB hex, `aicad.kernel.xcaf`).
    - `scopable`: the codes of `lints` that flag a feature, so `allow(code, on=)` narrows them (`aicad.diagnostics`'
      `SCOPABLE`); every code of `lints` is allowable (`ALLOWABLE`).
    - `blank`: `"module:function"` that words a made part's blank in the BOM (`kernel.fab_bom._blank`): called as
      `(node, frame, text, material, profile)` with the size `text` read in its shop `frame` (None: in its own axes),
      it returns the whole text (a turned part's bar, a sheet part's flat); None: the size alone. `unframed` how a part
      with no shop frame is made, after its size ("printed", "moulded").
    - `part_check`: `"module:function"` called as `(part, profile)` on each part of the process before a build
      (`check_parts`), raising `bad-profile` for its process's own class settings (a mould, a board's grain).
    - `places`: the decimals its drawings print sizes to: a sawn or planed part to the millimetre, sheet metal to
      0.1mm, a machined part to 0.001mm (`kernel.drawing_auto.places_of`)."""

    kind: str
    description: str
    settings: str | None
    lints: tuple[str, ...] = ()
    lints_module: str | None = None
    machined: bool | None = False
    printed: bool = False
    part_file: str | None = None
    own_axes: bool = False
    fab_module: str | None = None
    tolerance: bool = False
    colour: str = "#9A9A9A"  # grey, a bought part's (decision 15: machined blue, printed orange, bought grey)
    scopable: tuple[str, ...] = ()
    blank: str | None = None
    unframed: str = "printed"
    part_check: str | None = None
    places: int = 3  # the decimals its drawings print sizes to (drawings, round two: timber and wood 0, sheet 1)


_BLUE, _ORANGE = "#4A78A8", "#E8892B"  # decision 15: machined steel blue, printed orange

PROCESSES = {
    "fdm": Process("fdm", "FDM 3D printing (fused filament)", "fdm",
                   ("thin-wall", "potential-overhang", "exceeds-build-volume", "hole-edge"),
                   printed=True, part_file="stl", colour=_ORANGE,
                   scopable=("thin-wall", "potential-overhang", "hole-edge")),
    "sls": Process("sls", "powder-bed sintering (SLS, MJF, DMLS)", "sls", ("hole-edge",), printed=True,
                   part_file="stl", colour=_ORANGE, scopable=("hole-edge",)),
    "cnc": Process("cnc", "CNC machining (metal or wood)", "cnc",
                   ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-inside-corner",
                    "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut", "cnc-setups", "cnc-stock", "cnc-acute-edge",
                    "hole-edge"),
                   lints_module="aicad.kernel.cnc_lints", machined=True, tolerance=True, colour=_BLUE,
                   # the setups and the stock read the whole part
                   scopable=("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-inside-corner",
                             "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut", "cnc-acute-edge", "hole-edge"),
                   blank="aicad.kernel.cnc_lints:blank"),
    # sand cast, then machined where `Part.machined()` marks and where `Holes` drill (`aicad.kernel.cast_lints`)
    "cast": Process("cast", "sand casting (machined where marked: machined(), and its holes drilled)", "cast",
                    ("cast-draft", "cast-undercut", "cast-thin-wall", "cast-inside-corner", "cast-hole-tilt",
                     "hole-edge"),
                    lints_module="aicad.kernel.cast_lints", machined=True, fab_module="aicad.kernel.fab_cast",
                    scopable=("cast-draft", "cast-undercut", "cast-thin-wall", "cast-inside-corner", "cast-hole-tilt",
                              "hole-edge"),
                    blank="aicad.kernel.cast_lints:blank"),
    # moulded in an elastomer (rubber: compression, transfer or injection moulded; a tire cured in its press), read
    # against its mould's pieces (`aicad.mould`, `aicad.kernel.mould_lints`)
    "mould": Process("mould", "moulding in rubber or another elastomer (compression, transfer or injection; a tire "
                              "cured in its press)", "mould",
                     ("mould-draft", "mould-undercut", "mould-thin-wall", "mould-inside-corner", "mould-core-pin",
                      "mould-sink", "mould-rib", "mould-boss-sink", "hole-edge"),
                     lints_module="aicad.kernel.mould_lints", part_file="step", own_axes=True,
                     scopable=("mould-draft", "mould-undercut", "mould-thin-wall", "mould-inside-corner",
                               "mould-core-pin", "mould-sink", "mould-rib", "mould-boss-sink", "hole-edge"),
                     unframed="moulded", part_check="aicad.process:mould_of", fab_module="aicad.kernel.fab_mould"),
    # turned on a lathe from round bar about the part's turn axis (`turn_axis_of`); its drilled holes as a milled
    # part's (`aicad.kernel.turn_lints`)
    "turn": Process("turn", "turned on a lathe from round bar (its axis the part's turn_axis, +z by default); cross "
                    "holes and flats drilled or milled after", None,
                    ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-thin-wall", "turn-stock",
                     "turn-off-axis", "hole-edge"),
                    lints_module="aicad.kernel.turn_lints", machined=True, tolerance=True,
                    scopable=("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-thin-wall",
                              "turn-off-axis", "hole-edge"),
                    blank="aicad.kernel.turn_lints:blank"),
    # a blank turned on a lathe, its teeth then hobbed or shaped (its class's `gear_method`, `aicad.gear_rules`): the
    # turned part's lints, and the cutter's room and the hub's keyways (`aicad.kernel.gear_lints`)
    "gear": Process("gear", "a gear: its blank turned on a lathe about its turn_axis (+z by default), its teeth hobbed or "
                    "shaped (gear_method), a hub's keyway broached", None,
                    ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-thin-wall", "turn-stock",
                     "turn-off-axis", "gear-runout", "gear-keyway", "gear-teeth", "hole-edge"),
                    lints_module="aicad.kernel.gear_lints", machined=True, tolerance=True,
                    # the teeth's info reads the whole part
                    scopable=("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-thin-wall",
                              "turn-off-axis", "gear-runout", "gear-keyway", "hole-edge"),
                    blank="aicad.kernel.gear_lints:blank", part_check="aicad.gear_rules:check_part"),
    # cut from round tube stock and coped, slotted or socketed to be welded into a frame (`aicad.kits.weld`,
    # `aicad.kernel.tube_lints`); its holes drilled as a milled part's
    "tube": Process("tube", "cut from round tube stock, its ends coped to the tubes it is welded to (aicad.kits.weld)",
                    None, ("tube-stock", "tube-bend", "hole-edge"),
                    lints_module="aicad.kernel.tube_lints", machined=True, fab_module="aicad.kernel.fab_welds",
                    scopable=("hole-edge",), blank="aicad.kernel.tube_lints:blank"),
    # cut flat from one sheet (laser or punch), bent on a press brake, louvres formed (`aicad.kernel.sheet_lints`,
    # `aicad.sheet_rules`): read off the part's flat pattern (`aicad.kernel.unfold`)
    "sheet": Process("sheet", "sheet metal: cut flat (laser or punch), bent on a press brake, louvres formed", "sheet",
                     ("sheet-unfold", "sheet-size", "sheet-bend-radius", "sheet-flange-length", "sheet-hole-bend",
                      "sheet-hole-edge", "sheet-bend-relief", "sheet-louvre", "sheet-blank", "sheet-clinch",
                      "sheet-corner", "sheet-hem", "sheet-form", "sheet-bend-order", "sheet-brake-force", "hole-edge"),
                     lints_module="aicad.kernel.sheet_lints", part_file="step", fab_module="aicad.kernel.fab_sheet",
                     # the flat pattern and the blank read the whole part
                     scopable=("sheet-size", "sheet-bend-radius", "sheet-flange-length", "sheet-hole-bend",
                               "sheet-hole-edge", "sheet-bend-relief", "sheet-louvre", "sheet-clinch", "sheet-corner",
                               "sheet-hem", "sheet-form", "sheet-bend-order", "sheet-brake-force", "hole-edge"),
                     blank="aicad.kernel.sheet_lints:blank", places=1),
    # cut as a 2D profile from plate by a laser, a waterjet or a plasma torch: every face a plate face or a wall square
    # to them through the whole thickness (`aicad.kernel.cut_lints`, `aicad.cut_rules`); its profiles at 1:1 in the
    # fab pack's `cut/` (`aicad.kernel.fab_cut`)
    "cut": Process("cut", "profile cut from plate (laser, waterjet or plasma): a 2D outline and its holes through the "
                          "plate's thickness", "cut",
                   ("cut-profile", "cut-small-hole", "cut-thickness", "cut-stock", "hole-edge"),
                   lints_module="aicad.kernel.cut_lints", part_file="step", fab_module="aicad.kernel.fab_cut",
                   colour="#6F8FAF", scopable=("cut-profile", "cut-small-hole", "hole-edge"),
                   blank="aicad.kernel.cut_lints:blank", places=1),
    # sawn to length from a timber merchant's stock section, notched and trimmed where it bears, nailed into a frame
    # (`aicad.kits.framing`, `aicad.kernel.timber_lints`, `aicad.framing_rules`); its cut list in `timber.md`
    "timber": Process("timber", "sawn timber: cut to length from a merchant's stock section (the timber card), notched "
                      "and trimmed where it bears, nailed (aicad.kits.framing)", "timber", ("timber-stock", "timber-length", "hole-edge"),
                      lints_module="aicad.kernel.timber_lints", machined=True, fab_module="aicad.kernel.fab_timber",
                      colour="#C8A165", scopable=("hole-edge",), blank="aicad.kernel.timber_lints:blank", places=0),
    # solid wood, sawn from rough stock, planed and joined in a woodshop (by hand, a table saw, a router): the stock it
    # is dressed from and its grain (`aicad.kernel.wood_lints`, `aicad.wood_rules`); the cut list in the fab pack
    # (`aicad.kernel.fab_wood`)
    "wood": Process("wood", "solid wood: sawn from rough stock, planed and joined in a woodshop (hand tools, a table "
                            "saw, a router)", "wood", ("wood-stock", "wood-blank", "wood-mixed", "wood-grain", "wood-cup",
                                                     "hole-edge"),
                    lints_module="aicad.kernel.wood_lints", part_file="step", fab_module="aicad.kernel.fab_wood",
                    colour="#B5835A", scopable=("hole-edge",), blank="aicad.kernel.wood_lints:blank",
                    part_check="aicad.wood_rules:check_part", places=0),
    # filament wound: fibre tows wet with resin wound on a liner or mandrel turning about the part's axis (its
    # `turn_axis`, +z by default), then cured (`aicad.kits.composite`, `aicad.kernel.wound_lints`)
    "wound": Process("wound", "filament winding: fibre tows wet with resin wound on a liner or mandrel turning about the "
                     "part's axis (its turn_axis, +z by default), then cured in an oven (aicad.kits.composite)", None,
                     ("wound-cut", "hole-edge"), lints_module="aicad.kernel.wound_lints", part_file="step",
                     colour="#3C3C3C", scopable=("wound-cut", "hole-edge"), places=1),
    # sheet goods: plywood, OSB, MDF and cladding panels cut from the sheets a merchant sells, nested on them by the fab
    # pack's `boards.md` (`aicad.kernel.board_lints`, `aicad.board_rules`); a framing kit `Board` placed on the
    # members by its face and nailed (`aicad.kits.framing.sheet`)
    "board": Process("board", "sheet goods: plywood, OSB, MDF and cladding panels cut from the sheets a merchant sells "
                     "(the timber card's; aicad.kits.framing.sheet)", "board", ("board-stock", "board-size", "hole-edge"),
                     lints_module="aicad.kernel.board_lints", part_file="step", fab_module="aicad.kernel.fab_boards",
                     colour="#D6B97C", scopable=("hole-edge",), blank="aicad.kernel.board_lints:blank", places=0),
    # cut from a roll of fabric and sewn: a panel whose edges are hemmed or sewn into sleeves round rails
    # (`aicad.kits.sewn`, `aicad.kernel.sewn_lints`); its cut patterns at 1:1 in the fab pack's `sewn/`
    # (`aicad.kernel.fab_sewn`)
    "sewn": Process("sewn", "sewn textile: fabric panels cut from a roll, hemmed, and sewn into sleeves round their "
                            "rails (aicad.kits.sewn)", "sewn", ("sewn-stock", "sewn-width", "hole-edge"),
                    lints_module="aicad.kernel.sewn_lints", part_file="step", fab_module="aicad.kernel.fab_sewn",
                    colour="#8C7B55", scopable=("hole-edge",), blank="aicad.kernel.sewn_lints:blank", places=0),
    "none": Process("none", "no process: only the lints that are not about a process", None, ("hole-edge",),
                    machined=None, scopable=("hole-edge",)),
}

# Built-in materials: name -> density in g/cm³ (typical values).
MATERIALS = {
    "pla": 1.24,
    "petg": 1.27,
    "abs": 1.04,
    # E1: printed ASA and PolyMide CoPA (dry, and conditioned at 70% RH), typical (assumed: no density in the research's
    # sources; makers list about 1.07 and 1.12)
    "asa": 1.07,
    "pa": 1.12,
    "pa_wet": 1.12,
    "nylon": 1.01,  # PA12 as sintered (SLS/MJF); FDM PA6 is about 1.14: define your own
    "pa12": 1.01,  # the same as nylon
    "aluminium_6061": 2.70,
    # the capsule (2026-10-30), typical: Ti-6Al-4V 4.43 (ASM; a spacecraft's propellant tanks and COPV liners);
    # 2219-T87 2.84 (ASM; the welded or spun-formed aluminium of crewed pressure shells and launch vehicle tanks)
    "titanium_6al4v": 4.43,
    "aluminium_2219": 2.84,
    # typical: grey cast iron EN-GJL-250 (EN 1561), 7.20g/cm³ (KIPP's EN-GJL-250 sheet, https://kipp.es/en/en-gjl-250)
    "grey_iron": 7.20,
    "steel": 7.85,
    # typical: SAE 4130 chromoly, normalized, 7.8 (MakeItFrom, Normalized 4130 Cr-Mo Steel); frame tube
    "steel_4130": 7.85,
    # typical: S355J2H structural hollow section (EN 10210-1), a bridge's or a building's steel; 7.85 (EN 1991-1-1
    # Table A.4's 77 to 78.5kN/m³)
    "steel_s355": 7.85,
    "stainless_316": 8.00,
    "copper": 8.96,  # hardware spec §5: a DIN 7603 sealing ring's (pure copper, 8.94 to 8.96)
    "brass": 8.50,  # typical: free-cutting brass (CW614N, C36000), 8.4 to 8.5
    "fr4": 1.85,  # typical: FR-4 circuit board, 1.8 to 1.9
    # typical: cemented carbide, WC-6%Co 14.95 (Goodfellow, https://www.azom.com/article.aspx?ArticleID=2278); WC-Co
    # grades run 13.4 (20% Co) to 15 (a hobby end mill's 6 to 10% Co, about 14.5 to 14.95); the research gives none
    "carbide": 14.95,
    # effective densities of bought-in envelopes (aicad.parts), so a solid body weighs what the part does:
    # a stepper's 280g over aicad.parts.Nema(17)'s 40mm body (73.9cm³; Leison/Hanpose 17HS4401: its 34 and 48mm
    # motors read 240 and 334g against 220 and 350g)
    "stepper_motor": 3.79,
    # typical: an LM8UU's about 14g and a 608's about 12g over their solid rings (3.03 and 2.31cm³: 14.9 and 11.3g)
    "rolling_bearing": 4.9,
    # typical: a GT2 belt's 11.0 g/m (ISC's Gates 2MGT-06 weights) over its 6 x 1.38mm section (G2b)
    "gt2_belt": 1.33,
    # typical: effective densities, so Servo("SG90")'s body weighs TowerPro's 9g and Servo("MG90S")'s its 13.4g
    # (its metal gears; G2b: the Servo part reads the one named for its spec)
    "servo": 1.15,
    "servo_mg90s": 1.60,
    # typical: polyurethane and Buna-S bumpers, 1.1 to 1.2 (G2b: aicad.parts.Foot)
    "rubber": 1.10,
    # the hose valve's seals and spring (typical): an NBR 70 Shore A O-ring compound 1.2 to 1.3; spring wire EN 10270-3
    # 1.4310 (AISI 302) 7.9
    "nbr": 1.25,
    "stainless_302": 7.90,
    # the COPV's wound plies (typical): T700S carbon in epoxy at 60% fibre by volume (1.80 x 0.6 + 1.20 x 0.4), E-glass
    # in epoxy at 55% (2.54 x 0.55 + 1.20 x 0.45)
    "carbon_epoxy": 1.56,
    "glass_epoxy": 1.94,
    # the tire example's elastomers, each typical: carbon-black filled compounds run 1.10 to 1.20g/cm³ (a tread's
    # SBR/BR about 1.15, a sidewall's NR/BR about 1.12, a bead apex's hard filler about 1.20, a halobutyl inner liner
    # about 1.12; assumed: the makers' compound sheets are not open, so these are typical, not read)
    "tread_compound": 1.15,
    "sidewall_compound": 1.12,
    "apex_compound": 1.20,
    "liner_compound": 1.12,
    "skim_compound": 1.15,  # the rubber a ply's cords are calendered into (typical, as the compounds above)
    # cords (typical): PET (polyester) 1.38, nylon 6.6 1.14 (handbook densities of the fibres)
    "polyester": 1.38,
    "pa66": 1.14,
    # typical: a 12oz/yd² polyester (or cotton) duck canvas, about 407 g/m² and about 1mm thick, so about 0.40g/cm³
    # over its thickness (assumed: no maker's sheet read; 10 to 12oz duck runs 340 to 410 g/m², 0.8 to 1.1mm): a
    # sewn panel's (`aicad.kits.sewn`) weight per area is this times its thickness
    "polyester_canvas": 0.40,
    # typical: an effective density of a populated controller board (G2b: aicad.parts.Board), fitted so a Board
    # reads the Uno's 25g (Arduino's listed weight) over its solid outline x components envelope (70.7cm3, its
    # wells narrowed by its edge holes: `parts.boards.well_d`); the PCB (fr4, 1.85) is a tenth of that volume, the
    # components envelope is mostly air
    "pcb_assembly": 0.354,
    "pine": 0.55,
    # structural softwood by strength class, each its mean density (EN 338's C16 370 and C24 420kg/m3; typical, the
    # standard is sold: TDUK's and Polarlog's tables give them), and spruce-pine-fir dimensional lumber (typical, about
    # 420kg/m3 dry): the framing kit's members (`aicad.kits.framing`)
    "c16": 0.37,
    "c24": 0.42,
    "spf": 0.42,
    "oak": 0.75,
    # solid woods (the table example), each typical: the specific gravity at 12% moisture content (the Wood Handbook's
    # table 5-3, remembered: the cloud environment could not open it) times 1.12; their seasonal movement is
    # `aicad.wood_rules.SPECIES`
    "white_oak": 0.76,
    "red_oak": 0.70,
    "walnut": 0.61,
    "cherry": 0.56,
    "maple": 0.70,
    "ash": 0.67,
    "beech": 0.72,
    "birch": 0.69,
    "poplar": 0.47,
    "douglas_fir": 0.54,
    "white_pine": 0.39,
    "plywood": 0.60,
    # typical: OSB/3 (EN 300), about 600 to 650kg/m³ (makers' datasheets: West Fraser's SterlingOSB Zero, Kronospan's
    # OSB/3, remembered: the cloud environment could not open them; EN 300 sets no density): the shed's floor deck and
    # roof sheathing (`process = "board"`)
    "osb3": 0.62,
    # typical: fibreboards, each from a maker's datasheet. MDF: Roseburg Arreis, 753 and 726 kg/m³ (its two mills'
    # averages for 3/4in panels, ANSI A208.2 Grade 130). HDF (thin, dry-process): Kronospan-MOFA Thin HDF v5.5
    # (2020), 820 to 870 kg/m³ by grade, 855 its standard PLUS (EN 323). Hardboard (wet-process, Masonite; EN 622-2
    # HB): at least 900 kg/m³ (EN 316's hardboard; Finnish Fibreboard LION Oil Tempered, ≥ 900), up to about 1040
    # tempered (Wikipedia, Hardboard)
    "mdf": 0.75,
    "hdf": 0.86,
    "hardboard": 0.95,
    # R1: effective densities of aicad.parts.Spindle's bodies (its clamp band's cylinder, body_l long; a Kress its
    # collar and a 67.1 x 71.4mm body), so each weighs its catalogue mass (the nose, a parameter, left out)
    "spindle_dc52_500w": 4.253, "spindle_dc52_500w_48v": 4.253, "spindle_vfd65_1500w": 4.636, "spindle_vfd80_2200w": 5.044,
    "spindle_makita_rt0701c": 3.616, "spindle_dewalt_dwp611": 3.726, "spindle_kress_800": 1.240,
    # R1: effective densities of aicad.parts.Extrusion's envelopes (its outline less its slots' channels), so each
    # weighs Misumi's kg/m: mass per metre / that area (`ExtrusionSpec.body_area`); EN AW-6063's 2.70 is the metal's
    "extrusion_hfs5_2020": 1.953, "extrusion_hfs5_2040": 1.507, "extrusion_hfs5_2080": 1.323,
    "extrusion_hfs5_4040": 0.976, "extrusion_hfs6_3030": 1.331, "extrusion_hfs6_3060": 1.093,
    "aluminium_6063": 2.70,
}


# How the anonymous material (`[material] density`) reads in the tree,
# `inspect` and `measure`.
ANONYMOUS = "default"


class UnknownProcessError(AicadError):
    """A part's `process` is not one of `PROCESSES`."""

    code = "unknown-process"


class UnknownMaterialError(AicadError):
    """A part's `material` is neither built in nor defined in `project.toml`."""

    code = "unknown-material"


def process_kinds() -> str:
    return ", ".join(PROCESSES)


def is_printed(kind: str) -> bool:
    """Whether a part of process `kind` is built up in layers (`Process.printed`); an unknown kind is not."""
    entry = PROCESSES.get(kind) if isinstance(kind, str) else None
    return entry is not None and entry.printed


@dataclass(frozen=True)
class Resolved:
    """A part's effective `value` and where it comes from: `"own"` (the
    part's class sets it), an ancestor's path, or `"project"` (the project
    default in `project.toml`, or aicad's own default without one).
    `density` is set for a material. `value` is a string (a process or a
    material), or a tuple of three floats (a print direction)."""

    value: object
    origin: str
    density: Quantity | None = None

    @property
    def inherited(self) -> bool:
        return self.origin != "own"

    def to_dict(self) -> dict:
        out = {"value": self.value, "inherited": self.inherited, "from": self.origin}
        if self.density is not None:
            out["density"] = _plain(self.density)
        return out


def _declared(part, attr: str):
    """`(value, part)` of the nearest part, from `part` up through its
    owners, whose `attr` is not None; `(None, None)` if none sets it."""
    node = part
    while node is not None:
        value = getattr(node, attr, None)
        if value is not None:
            return value, node
        node = node.__dict__.get("_owner")
    return None, None


def _shown(value) -> str:
    """`'laser'` for a string; `(expected a string, got int)` for anything
    else, never a repr (which may carry an address)."""
    return repr(value) if isinstance(value, str) else f"(expected a string, got {type(value).__name__})"


def _temp_shown(value) -> str:
    """A service_temp as its refusal shows it: a string, a number (a bool, NaN) by its repr; anything else by its type,
    never a repr (which may carry an address)."""
    if isinstance(value, (str, int, float)):
        return repr(value)
    return f"(expected a number, got {type(value).__name__})"


def _origin(part, where) -> str:
    return "own" if where is part else where.path


def _setter_source(part, attr: str) -> str | None:
    """The class line of the class in `part`'s MRO that set `attr`; for a class of the aicad package (a kit's
    ready-made part, `ButtHinge`'s `process = "none"`), the part's own place, `source_of` (G1 Task 7, fix round 2)."""
    from aicad.core.part import source_of  # when called: this module stays free of the core model

    for klass in type(part).__mro__:
        if attr in vars(klass):
            in_aicad = klass.__module__ == "aicad" or klass.__module__.startswith("aicad.")
            return (None if in_aicad else getattr(klass, "_source", None)) or source_of(part)
    return source_of(part)


def process_of(part, profile, *, strict: bool = True) -> Resolved:
    """`part`'s effective process under `profile`. With `strict`, an unknown
    kind raises `unknown-process`; without, it is returned as is."""
    value, where = _declared(part, "process")
    if where is None:
        return Resolved(profile.process, "project")
    if strict and (not isinstance(value, str) or value not in PROCESSES):
        raise UnknownProcessError(
            f"unknown process {_shown(value)} (kinds: {process_kinds()})",
            path=where.path, source=_setter_source(where, "process"),
        )
    return Resolved(value, _origin(part, where))


def material_density(name: str, profile) -> Quantity | None:
    """The density of the material `name`: the project's entry, else the
    built-in one, else the anonymous material's for `"default"`, else None."""
    materials = profile.materials
    if name in materials:
        return materials[name]
    if name in MATERIALS:
        return Quantity(MATERIALS[name], "density")
    if name == ANONYMOUS:
        return profile.density
    return None


def material_names(profile) -> list[str]:
    return sorted(set(MATERIALS) | set(profile.materials) | {ANONYMOUS})


def _own_density(part, name: str) -> Quantity | None:
    """R1: the density a bought part carries for a material of its own (a `Spindle` or an `Extrusion` of a spec of
    your own: its mass over its body), from its class's `own_density(name)`; None when it has none. The part carries
    it, so no global registry is written (and two specs of one name keep their own)."""
    own = optional(type(part), "own_density")
    return own(part, name) if callable(own) else None


def material_of(part, profile, *, strict: bool = True) -> Resolved:
    """`part`'s effective material under `profile`, with its density (the
    project's, the built-in, or one the part carries itself: `_own_density`). No
    material named anywhere is the project's anonymous material (name None,
    `profile.density`), shown as `"default"`. With `strict`, an unknown
    name raises `unknown-material`; without, it comes back with no density."""
    value, where = _declared(part, "material")
    if where is None:
        name = profile.material
        if name is None:
            return Resolved(ANONYMOUS, "project", profile.density)
        return Resolved(name, "project", material_density(name, profile))
    density = material_density(value, profile) if isinstance(value, str) else None
    if density is None and isinstance(value, str):
        density = _own_density(where, value)
    if density is None and strict:
        raise UnknownMaterialError(
            f"unknown material {_shown(value)} (materials: {', '.join(material_names(profile))}; "
            f"define others in project.toml as [materials.<name>] density = \"1.2g/cm3\")",
            path=where.path, source=_setter_source(where, "material"),
        )
    return Resolved(value, _origin(part, where), density)


def _direction_ok(value: object) -> bool:
    return (isinstance(value, (tuple, list)) and len(value) == 3
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in value)
            and any(value))


def _shown_direction(value) -> str:
    """`(0, 0, 0)` for a tuple or list of plain numbers; else `_shown`'s
    type name, never a repr (which may carry an address)."""
    if isinstance(value, (tuple, list)) and all(isinstance(v, (int, float)) for v in value):
        return "(" + ", ".join(repr(v) for v in value) + ")"
    return f"(expected three numbers, got {type(value).__name__})"


def print_direction_of(part, profile) -> Resolved:
    """`part`'s effective print direction (L1 spec §7): its class's `print_direction`, else its nearest ancestor's,
    else the profile's `[fdm] print_direction`, as a tuple of three floats in the part's own axes: an ancestor's is
    read in each part's own axes, as the profile's is, not turned through its placement. A value that is not three
    numbers, not all zero, is `bad-profile` at the class line that set it."""
    value, where = _declared(part, "print_direction")
    if where is None:
        return Resolved(tuple(float(c) for c in profile.print_direction), "project")
    if not _direction_ok(value):
        raise AicadError(f"print_direction must be three numbers, not all zero, in the part's own axes, like "
                         f"(0, 0, -1), got {_shown_direction(value)}", path=where.path,
                         source=_setter_source(where, "print_direction"), code="bad-profile")
    return Resolved(tuple(float(c) for c in value), _origin(part, where))


def pull_direction_of(part, profile) -> Resolved:
    """`part`'s effective pull direction (a casting's): its class's `pull_direction`, else its nearest ancestor's, else
    the profile's `[cast] pull_direction`, as three floats in the part's own axes, read as `print_direction_of` reads
    a print direction; a bad value is `bad-profile` at the class line that set it."""
    value, where = _declared(part, "pull_direction")
    if where is None:
        return Resolved(tuple(float(c) for c in profile.cast_pull), "project")
    if not _direction_ok(value):
        raise AicadError(f"pull_direction must be three numbers, not all zero, in the part's own axes, like "
                         f"(0, 0, 1), got {_shown_direction(value)}", path=where.path,
                         source=_setter_source(where, "pull_direction"), code="bad-profile")
    return Resolved(tuple(float(c) for c in value), _origin(part, where))


def mould_of(part, profile) -> Resolved:
    """`part`'s mould (`aicad.mould.Mould`): its class's `mould`, else its nearest ancestor's class's, else a two-plate
    mould drawn along the profile's `[mould] pull_direction`. Anything but a `Mould` is `bad-profile` at the class line
    that set it. Read only for a `mould` part (`check_parts`), so a casting assembly's child named `mould` is no
    concern."""
    from aicad.mould import Mould, mould_problem

    value, where = None, None
    node = part
    while node is not None:  # the class's own (a child or feature named `mould`, an instance's, is not a mould)
        found = getattr(type(node), "mould", None)
        if found is not None:
            value, where = found, node
            break
        node = node.__dict__.get("_owner")
    if where is None:
        return Resolved(Mould("two_plate", pull=_unit3(profile.mould_pull)), "project")
    problem = mould_problem(value)
    if problem is not None:
        raise AicadError(problem, path=where.path, source=_setter_source(where, "mould"), code="bad-profile")
    return Resolved(value, _origin(part, where))


def _unit3(v) -> tuple:
    n = math.sqrt(sum(float(c) * float(c) for c in v))
    return tuple(float(c) / n for c in v)


def turn_axis_of(part, profile) -> Resolved:
    """`part`'s effective turn axis (a turned or gear part's, or a wound part's winding axis, through its own origin): its class's `turn_axis`, else its
    nearest ancestor's, else +z, as three floats in the part's own axes; a bad value is `bad-profile` at the class
    line that set it."""
    value, where = _declared(part, "turn_axis")
    if where is None:
        return Resolved((0.0, 0.0, 1.0), "project")
    if not _direction_ok(value):
        raise AicadError(f"turn_axis must be three numbers, not all zero, in the part's own axes, like (0, 0, 1), got "
                         f"{_shown_direction(value)}", path=where.path, source=_setter_source(where, "turn_axis"),
                         code="bad-profile")
    return Resolved(tuple(float(c) for c in value), _origin(part, where))


def mechanical_of(part, profile):
    """`(name, data)`: `part`'s effective material and its stiffness and strength (`aicad.structure.data.Printed` or
    `Metal`), or `(name, None)` when aicad has none for it (E1)."""
    from aicad.structure.data import material

    name = material_of(part, profile).value
    return name, material(name) if isinstance(name, str) else None


def _temp_ok(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and -50 <= value <= 300


def service_temp_of(part, profile) -> Resolved:
    """`part`'s service temperature in °C (E1 spec §1): its class's `service_temp`, else its nearest ancestor's, else
    25°C (`"project"`: aicad's default). A value that is not a number from -50 to 300 is `bad-profile` at the class
    line that set it."""
    value, where = _declared(part, "service_temp")
    if where is None:
        return Resolved(25.0, "project")
    if not _temp_ok(value):
        raise AicadError(f"service_temp is the part's temperature in use, in °C, a number like 50 (beside a stepper's "
                         f"40-60°C case), got {_temp_shown(value)}",
                         path=where.path, source=_setter_source(where, "service_temp"), code="bad-profile")
    return Resolved(float(value), _origin(part, where))


def shop_of(part, profile) -> Resolved:
    """`part`'s shop (R2 spec §6), for the CNC lints: its class's `shop` ("send-out" or "self": the spoilboard, cut on
    the machine as its first job), else its nearest ancestor's, else the profile's `[cnc] shop` ("send-out" by
    default). Anything else is `bad-profile` at the class line that set it."""
    value, where = _declared(part, "shop")
    if where is None:
        return Resolved(profile.cnc_shop, "project")
    from aicad.cnc_rules import shop_problem

    problem = shop_problem(value)
    if problem is not None:
        raise AicadError(problem, path=where.path, source=_setter_source(where, "shop"), code="bad-profile")
    return Resolved(value, _origin(part, where))


def machined(part, profile) -> bool:
    """Whether `part` is cut on a machine: its effective process is a machined one (`Process.machined`: cnc, turn, gear,
    tube and cast, whose holes and marked faces are machined: it gets a machined part's STEP, hole table and drawing), or
    its process is neither machined nor not (`none`: bought in) and a part's own `shop = "self"` (the spoilboard, cut
    on the machine as its first job) is declared on it or an owner. The profile's `[cnc] shop = "self"` makes no part
    machined: it says who machines the cnc parts, not which parts are (F1: the fab pack's files and hole tables)."""
    known = PROCESSES[process_of(part, profile).value].machined
    if known is not None:
        return known
    value, where = _declared(part, "shop")
    return where is not None and value == "self"


def part_file_of(part, profile) -> str | None:
    """The fab pack's `parts/` file for `part`: `"step"` (in its shop frame) for a machined part (`machined`), else its
    process's `part_file` (`"stl"` for a printed part, in its print pose; `"step"` for a sheet or moulded part), else None (no
    file and no made row)."""
    return "step" if machined(part, profile) else PROCESSES[process_of(part, profile).value].part_file


def named(hook: str):
    """The function a registry entry's `"module:function"` names."""
    import importlib

    module, _, name = hook.partition(":")
    return getattr(importlib.import_module(module), name)


def check_parts(root, profile) -> None:
    """Raise `unknown-process`, `unknown-material` or (a bad
    `print_direction`) `bad-profile` for the first part in `root`'s
    recorded tree (parents first) whose own or inherited value is
    unknown."""
    process_of(root, profile)
    material_of(root, profile)
    print_direction_of(root, profile)
    service_temp_of(root, profile)
    shop_of(root, profile)
    hook = PROCESSES[process_of(root, profile).value].part_check  # its own class settings (a mould, a grain)
    if hook is not None:
        named(hook)(root, profile)
    for child in root.__dict__.get("_children", {}).values():
        check_parts(child, profile)
