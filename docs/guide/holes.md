# Holes

The hole vocabulary (`hole.clearance`, `tapped`, `pilot`, `insert`, `bore`, `panel`), sized for the part's process; the full reference is `uv run aicad help holes`. [Back to the guide](README.md)

Name the screw, the insert, the shaft or the panel part and what the hole is for; aicad resolves every number for the part's process, and the hole checks itself (`aicad help holes`). `from aicad import hole`: `hole.clearance(screw, fit=, seat=)` (a counterbore for a socket head, a countersink at a flat head's own angle; `slot=3*mm, along="x"` makes it a slot free that far along the part's axis, its counterbore slotted with it, for a part set at assembly: `screw_fits` passes a screw anywhere along it, `reach` tries its head at both ends, the fab pack's hole tables list it as a slot, and `mech.trips_ok` reads it as an adjusted switch's mount), `hole.tapped`, `hole.pilot(screw, kind=)` (with `material=` and `wall=` for a thread-forming screw in a moulded boss: [bought parts](bought-parts.md#sheet-and-moulded-hardware)), `hole.clinch(item)` (a PEM clinch nut's or standoff's hole in a sheet), `hole.insert`, `hole.bore(shaft, fit=, flat=)` and `hole.panel`. A D-shaft's flat faces +v of the drilled face, and a face's v follows its sketch's turn (a sketch turned 180deg flips the flat, with no message): `hole.bore(D_SHAFT_6, flat="+y")` pins it to the part's own axis (`"+x"` to `"-z"`, the part of it lying in the face's plane; one along the hole's axis is a `bad-hole`) or to the face's `"+u"`, `"-u"`, `"+v"`, `"-v"`, and an aimed flat is not turned up the print across a horizontal FDM axis. On FDM each printed hole gains `[fits] hole` (0.2mm; a bore its fit's own allowance instead, a pilot nothing), and a plain round hole whose axis lies across the print becomes a teardrop (a D, `hole.panel(PANEL_M8)` in an upright wall, turns its flat up the print and rises in the teardrop's sides to it: no `allow()`); a drilled or machined part gets the standard's nominal size. A hole with no depth (a spec's or a bare diameter's) goes through the material it starts in and stops where it first comes out: a panel hole in a box's front wall leaves the back wall whole. To go through several walls (a fork, a clevis, a housing's two bearing walls), give `until="all"` or drill each wall's face; a hole that stops short of more material on its axis says so (info `hole-stops-at-wall`, with the span), and a blind `depth=` that runs out of its wall and into more material is the warning `cut-second-wall`. A cut `Extrude` with no depth stops at its wall the same way (info `cut-stops-at-wall`). `spec.explain(process="fdm")` prints each number's derivation for a part of that process, with its sources (a `Holes` feature resolves its spec for the part it is on: a hole on a cnc part is a cnc hole).

```toml project.toml
[project]
process = "fdm"
material = "petg"

[fdm]
min_wall = "1.2mm"  # what under seat and the walls are held to

[fits]
hole = "0.2mm"  # the printed-hole allowance (the default)
```

```python
"""A 3.2mm printed plate with two countersunk M3 screw holes and an M3 heat-set insert in a boss: every hole size
comes from the screw, the insert and the part's process (FDM: 3.6mm bores, 7.32mm countersink mouths, a
4.2 x 6.7mm insert hole), and each hole checks what is left round or under it."""
from aicad import M3_FLAT, M3_HEATSET, Box, Cylinder, Holes, Part, hole, mm


class Plate(Part):
    process = "fdm"

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 3.2 * mm)  # 1.34mm under each 1.86mm-deep seat: min_wall and more
        self.screws = Holes(hole.clearance(M3_FLAT, seat="countersink"),
                            at=[(-12 * mm, 0 * mm), (12 * mm, 0 * mm)]).through(self.body.bottom)
        self.boss = Cylinder(4 * mm, 8 * mm).on(self.body.top)
        self.insert_hole = Holes(hole.insert(M3_HEATSET)).through(self.boss.top)


__main_part__ = Plate
```

`screw_fits(M3_FLAT, 8*mm, through=self.lid.screws, into=self.case.inserts)` checks a screw's length in an assembly, `no_interference(a, b, allow=8*mm3)` an intended overlap, and `aicad export FILE --format stl --each` writes each part in its print pose under `out/print/` (a bought-in part, `process = "none"`, beside parts that are made is skipped: `skipped: enclosure.pcb (process none: bought in)`). [examples/enclosure/](../../examples/enclosure/) checks its lid screws with `screw_fits` and writes its print files with `--each`.

## Fits on turned diameters

A machined `hole.bore` names its ISO 286 class (H7); the shaft half of the fit is declared on the feature that makes the diameter, `self.fit(feature, "k6")` in `build()` (a lower-case class a shaft's, an upper-case one a bore's: `self.fit(self.hole, "H7")` on a wheel's bore). It is metadata only: the model stays at its nominal size. `mech.fits_ok(self)` in an assembly's `checks()` finds every declared fit's mate by coaxial touch (no pair is typed), reads each pair's largest clearance and interference and names its kind, and passes when that is the kind the pair asks for: a bearing's rotating inner ring (its bore, ISO 492's normal class) a transition or interference fit (the makers' k5/k6/m6; JTEKT's class for the size is named beside it), its stationary outer ring in a classed bore a clearance or transition fit, a hub on a keyed seat a transition fit, anything else a clearance fit unless `fit(..., needs="interference")` says so. A pair must be that kind as made, at 20°C, and at its parts' temperatures too (a `thermal.network`'s, else a declared `service_temp`): an aluminium hub on a steel shaft grows more than the shaft and can come loose when warm. A material with no thermal expansion is read at 20°C only, and the check says so. A bearing on a diameter with no declared fit is a finding, as is a declared fit in a bore with no class. The drawing calls a fitted diameter out with its limits, `⌀15 k6 (+0.012/+0.001)`, as a bore's `⌀47 H7 (+0.025/0)`.

`mech.keyseat(self, "key", d=25*mm, z0=2*mm, z1=18*mm, fit="normal")` mills DIN 6885-1's keyseat for `d` on +y of the part's own z axis: the cut, its floor frame and the `key_seat` port a `mech.Key` is jointed to, the `turn-off-axis` allowance, and on the drawing its width's class (P9 tight, N9 normal) and its depth from the far side, `d - t1` with DIN 6885-1's tolerance.

```python fragment
class OutputShaft(Part):
    process = "turn"

    def build(self):
        self.seat_a = Cylinder(12.5 * mm, 25 * mm)                       # a 6205's seat
        self.spacer_run = Cylinder(15 * mm, 7 * mm).at(0 * mm, 0 * mm, 25 * mm)
        self.seat_g2 = Cylinder(15 * mm, 26 * mm).at(0 * mm, 0 * mm, 32 * mm)
        mech.keyseat(self, "key", d=30 * mm, z0=34 * mm, z1=56 * mm, fit="normal")
        self.fit(self.seat_a, "k6")      # the bearing's rotating inner ring: an interference fit
        self.fit(self.seat_g2, "k6")     # the wheel's H7 bore on its keyed seat: a transition fit
        self.fit(self.spacer_run, "g6")  # the spacer's H7 bore slides on: a clearance fit
```

[examples/reducer/](../../examples/reducer/) declares its shafts' fits this way and checks them with `yield mech.fits_ok(self)`.
