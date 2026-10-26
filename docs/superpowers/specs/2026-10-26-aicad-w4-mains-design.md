# aicad W4: the mains side (design)

Date: 2026-10-26. Roadmap gap 1 of the buildability assessment (`/mnt/project-files/renders/buildable/STATUS.md`):
the router's mains side was not designed. W3 modelled every DC circuit and left each mains input "not checked:
mains". W4 makes mains a circuit like any other, adds the two safety rules a machine on the mains needs (its
protective earth and its emergency stop), and builds the router's mains box from catalogue parts.

Research: `docs/superpowers/research/reports/Mains side and safety.md` (its notes beside it), retrieved 2026-10-26.

## 1. General capability (the kernel and the walk)

- **AC sources and pass-throughs.** `Power.out(volts, amps, ac=True)` is a mains source (an inlet behind its fuse).
  `Power.out(None, amps, ac=True, passes="line")` is a pass-through output (a switch's or a contact's load side): it
  takes the volts of the circuit at its part's `passes` port, followed up as far as it goes. `coil="a1"` marks a
  contactor's pole, closed while the circuit at its part's `a1` is live.
- **A fuse keeps its own margin.** `Power.out(..., margin=0.25)`: Littelfuse loads a fuse to 75% (Fuseology), a
  source's own margin where it is larger than `electrics_ok(margin=)`.
- **Input current.** `Power.into(window, ac=True, ac_amps=((115*V, 6.8*A), (230*V, 3.4*A)))` draws its maker's input
  current at rated load at the circuit's volts: an exact row as given; between rows the one under it held at its
  volt-amps, never under the row above; under the lowest the lowest held at its volt-amps; over the highest the
  highest's amps. `rated=350*W` with `feeds=("dc_out",)` scales it by the output's load where the walk knows it, else
  it is read at rated load (never under-read). Rows whose amps rise with the volts are refused.
- **Contacts in parallel** (a start button and a hold-in onto one coil) are one circuit, its load counted once
  upstream.
- **`earthed`** (an `electrics_ok` rule, applied where the model has a PE origin, `Power.earth("source")`): every
  earth bond (`Power.earth()`) reaches the PE origin through earth conductors only (a cable whose spec has a
  green-yellow core), each at least the section of the line conductors feeding the part (IEC 60204-1 Table 1), a
  single core at least 2.5mm² (8.2.2); every cabled mains input's part is bonded, or double insulated
  (`class_ii = True`). A cord's green-yellow core is `Cable(..., pe=(a, b))`: the two earth terminals it runs
  between beside its ends.
- **`estop_ok(machine, stop, cuts=[...])`** (stop category 0, no restart on its own): with the stop's contact
  closed and a momentary start pressed, each cut output is live; with it open, each is dead; closed again with
  nothing pressed and every contactor dropped out, each stays dead (a latch's hold-in needs its own coil); the
  stop's contact opens positively (`positive_opening`, IEC 60947-5-1 Annex K). Liveness is a least fixed point
  over the contactors' poles.
- A mains input with no cable reaching it is still "not checked: mains" (a model whose mains side is not drawn).

## 2. The catalogue

`aicad.parts.mains_data`: the Schurter KD inlet (10A 250V, 5x20 fuse, 2-pole switch; its cut-out read from the
drawing, its depth assumed), Littelfuse 218 T6.3A/T8A/T10A, the Schneider Harmony XB5AS8444 e-stop (2 NC, positive
opening, AC-15 3A at 240V) and XB5AA31 start (1 NO), the Finder 22.34 (3 NO + 1 NC, 25A, 230V coil) and the TeSys
K LC1K0610P7 contactors, their terminals as sockets. Cables: H05VV-F 3G0.75/3G1/3G1.5 cords, H07V-K 1mm² and
2.5mm² green-yellow single cores; terminals: a 4.8mm receptacle and an M5 ring lug.

Parts (`aicad.parts.mains`): `IecInlet`, `MainsButton`, `Contactor`, `DinRail`, `EarthStud`, `CableGland` (an M16, its
sizes assumed: a cord's via through a panel). `PowerSupply` now
draws its row's `ac_amps` scaled by its output's load and has its FG (`fg`); `SpeedController` takes `places=` for
terminals whose place you know, and a mains-in governor draws its `ac_amps` (the kit governor's assumed: 600W over
0.85 and a 0.6 power factor) and has its case earth (`pe`).

## 3. The router

Part choices (picked, not asked; see the research for the alternatives):

- **Schurter KD with a T10A.** The only fused, switched C14 with a read cut-out; 2-pole switch. 10A is the
  inlet's own rating.
- **Harmony XB5AS8444 / XB5AA31.** Positive-opening NC, 22mm holes, AC-15 ratings published.
- **Finder 22.34 contactor** over the TeSys K: 25A poles (the TeSys K lists AC-3 6A only, under a capacitive
  supply's inrush), a 2VA coil, a 35mm module.
- **The mains box on the LRS-350's panel**, at the right edge, its e-stop on the operator's side: the biggest load's
  input closest. The box is a 6061 case pocketed from its open side (corners R25, a third of the depth), a 3mm
  cover on four M3 (a tool to open, IEC 60204-1 6.2.2).
- **One pole for the two Mean Wells, one for the governor, the third the hold-in.** The e-stop takes the power from
  all three supplies: the controller boots in its homing alarm after a reset ($22=1), so the axes are homed again
  before any move. The DLC32 has no spare input (the research): the stop is wired in the power circuit, not read by
  the controller.
- **The inlet in the box's rear wall**, the cord plugged in from the machine's back, under the contactor.
- **Cords under the base.** Each H05VV-F 3G1 cord leaves the box's floor through an M16 gland (`CableGland`, its
  sizes assumed), straight down past the base's edge (the glands at x 350: a cord's R29.7 bend clear of the base's
  x 290), turns in under the base onto a clip 14mm in from its edge (the bend's rise 3.3mm clear of the underside
  there), runs under the base on clips, and rises through the base under its supply's input; its green-yellow core
  lands on the box's earth stud. A gland's port is the cord's way through it at the wall's middle: a cable's via
  needs a body to sit on, and a bare hole in the case was 8.1mm off it.

## 4. Not modelled (carry-overs)

- The neutral and the coil's return (A2): one line per circuit.
- The IEC C13 cord and the wall socket's protection.
- The frame's bonding beyond the stud (the panel and the base bond through their screws: measure it, a continuity
  test at commissioning).
- 115V: at 115V the governor's assumed 10.2A alone is over the T10A's 75% and the KD's 10A; a 115V machine needs a
  15A inlet or two feeds (the research). The router is a 230V machine; `MainsBox.mains` is the variant's line.
- A conductor protected by its fuse (each conductor's rating at least its fuse's): not a rule yet.

## Outcome

(at close)
