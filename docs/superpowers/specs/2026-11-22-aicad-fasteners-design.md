# Fasteners: one parametric generator for any standard screw, bolt, nut and washer

**Date:** 2026-11-22. **Status:** in progress. **OCCT IDs:** 760-769.

## 1. The problem

Daniel (2026-11-22): "Should we make a nuts and bolts kit that can create any nut or bolt?", then "we can probably
replace fixed fasteners unless they're special and can't be parametrically modelled".

aicad's fasteners were fixed rows, typed in by whichever milestone needed one, in five places that did not know about
each other:

- `aicad.catalog.data`: eleven socket head cap screws (`M2` to `M12`, ISO 4762 with the ISO 4032 nut each carries),
  four ISO 10642 flat heads (`M3_FLAT` to `M6_FLAT`), the ISO 273 clearance table and DIN 974-1's counterbores, each
  keyed by those names; three inch screws.
- `aicad.parts.fastener_data`: hex bolts (ISO 4014/4017, M3 to M10), hex and nyloc nuts (M3 to M12), plain washers
  (ISO 7089/7093, M3 to M16), each a table of its own with its own copy of a size's numbers.
- `aicad.thread.spec`: its own ISO 262 coarse pitches (M3 to M20) and ISO 4032 nuts (M3 to M20).
- `aicad.parts.data`: DIN 911 key sizes for each head, by d.
- `aicad.hole.checks`: one list of stock lengths (4 to 50mm) for every metric screw, whatever its size.

An M14 socket screw, an M20 nyloc, a button head, a pan head, a cap nut, a fine pitch or any inch bolt could not be
asked for at all, and the same M8 lived in four tables.

## 2. What changes

### 2.1 One generator, `aicad.fastener`

A pure-Python core package (core, not a kit: holes, threads, the fab pack and the parts all read it). It holds the
standards' tables, each value sourced, and makes a spec of any size a standard lists:

- `fastener.screw("ISO 4762 M8")`, `fastener.screw("DIN 912 M8")` (a DIN number reads as its ISO successor),
  `fastener.screw("M8", head="button")`, `fastener.screw("M8x1")` (a fine pitch, ISO 261), `fastener.screw("1/4-20",
  head="socket")`, `fastener.screw("#10-32 BHCS")`.
- `fastener.nut("ISO 7040 M20")`, `fastener.nut("M8", style="flange")`, `fastener.nut("3/8-16 nyloc")`.
- `fastener.washer("ISO 7093 M8")`, `fastener.washer("M8", style="spring")`, `fastener.washer("1/4 W")`.
- `fastener.parse("ISO 4762 M8x30")` a designation with its length: `(spec, 30mm)`.
- `fastener.families()` lists every standard with its kind, head, drive and sizes; `fastener.sizes(standard)` one's.

Standards (each table cites the page it was read from; a value no page gave is on a `typical` source):

| kind | metric | inch |
|---|---|---|
| socket head | ISO 4762, ISO 10642 (flat), ISO 7380-1 (button), ISO 7380-2 (button, collar) | ASME B18.3 SHCS, BHCS, FHCS |
| hex head | ISO 4014 (part threaded), ISO 4017 (fully) | ASME B18.2.1 hex cap |
| set screw | ISO 4026 flat, 4027 cone, 4028 dog, 4029 cup | ASME B18.3 SSS |
| recessed | ISO 7045 pan (cross), ISO 7046-1 flat (cross), ISO 14580 cheese (hexalobular), ISO 1207 cheese (slot) | ASME B18.6.3 pan, flat, oval |
| nut | ISO 4032, 4035 thin, 7040 nyloc, 4161 flange, DIN 1587 cap, DIN 557/562 square | ASME B18.2.2 hex and jam, B18.6.3 machine screw, B18.16.6 nyloc |
| washer | ISO 7089, 7090, 7092, 7093-1, DIN 127 B spring | ASME B18.22.1 narrow and wide |

Threads (ISO 261 coarse and fine, ASME B1.1 UNC/UNF), clearance holes (ISO 273, ASME B18.2.8), counterbores (DIN
974-1) and stock lengths (each standard's own range on its preferred length series) are the generator's too, for any
size.

A size a standard does not list is refused naming the sizes it does; a fastener no standard covers is your own spec,
as before.

### 2.2 One screw type, one nut type, one washer type

- **Screws are `aicad.catalog.Bolt`**, now with the standard, head (`socket`, `flat`, `button`, `hex`, `pan`, `cheese`,
  `none` for a set screw), drive (`hex`, `hexalobular`, `cross`, `slot`), drive size and depth, thread length `b`,
  bearing face `dw`, stock lengths and clearances. `HexBoltSpec` is gone: a hex bolt is a `Bolt` whose head is
  `hex`.
- **Nuts are `aicad.fastener.NutSpec`** (style `hex`, `thin`, `nyloc`, `flange`, `cap`, `square`), **washers
  `aicad.fastener.WasherSpec`** (`plain`, `chamfered`, `spring`). The old fixed `NutSpec`/`WasherSpec` tables in
  `aicad.parts.fastener_data` are gone.
- The catalog's names stay the names a model writes: `M3` is `fastener.screw("ISO 4762 M3")` (the socket head cap
  screw is aicad's default screw, named by its size alone), `M3_FLAT` is ISO 10642's, `UNC1_4_20` ASME B18.3's.
  Every other screw is named `<standard> <size>` (`ISO 4017 M8`, as the hex bolts were). Their values are the
  generator's, so they cannot drift from the tables.
- `aicad.thread` reads its pitches and `nut_hex` from the generator (any size, coarse or fine); a new
  `thread.unified("1/4-20")` models a UNC/UNF thread (ISO 68-1's profile at the inch pitch).

### 2.3 The parts: `Screw`, `Nut`, `Washer`

`aicad.parts.Screw(spec_or_designation, length=, thread=False)` builds any head the generator makes, with its drive
cut (a hex socket, a hexalobular socket, a cross recess, a slot), its point chamfered, and, with `thread=True`, its
thread modelled (`Thread`, a true helix) over its threaded length; without, the shank is its major diameter and
the thread is cosmetic (the drawing's). `Nut` builds every nut style (a nyloc's insert collar, a flange, a dome),
its thread's bore through (or modelled, `thread=True`); `Washer` every washer (a spring washer's split). These replace
`HexBolt`, `HexNut` and the old `Washer`; `Pivot`, the grip rules and the examples use them. Shoulder bolts, Chicago
screws, rivets and sleeves keep their own classes (their geometry is not a screw's).

### 2.4 Kept as fixed rows (special parts)

What a standard does not define or a maker owns: PEM clinch nuts and standoffs (PennEngineering's), EJOT PT screws
(EJOT's), Chicago screws (makers'), wood screws (pilot holes by species, makers' drill charts), T-nuts, ball and lead
screw nuts, seal washers, ISO 7379 shoulder bolts (two of its sizes are Ganter's), rivets.

### 2.5 The catalog and help

`aicad catalog "ISO 7380 M6"`, `"m20 nyloc"`, `"1/4-20 shcs"`: a query that reads as a designation is answered by the
generator, first. The parts catalog lists one entry per family (its standard, sizes and how to use it).
`aicad help fasteners` is the reference.

## 3. Checks

- Tests: every family's every size generates; the old rows' numbers are unchanged; designations round-trip; the parts
  build valid solids for every head, drive and nut style, with and without modelled threads.
- Fuzz (Hypothesis, `ci` and `fuzz` profiles): any listed size and length of any family makes a spec whose numbers keep
  the standard's order (a head wider than its thread, a nut's across flats wider than its bore, a washer's outside
  wider than its bore) and a part whose body is one valid solid; `parse` of a spec's own designation gives it back.

## Outcome

Landed 2026-11-22 (branch `claude/project-thread-31lktm`, merged straight to master).

- `aicad.fastener`: 40 families from their standards' tables (`metric.py`, `inch.py`), each value's page cited:
  metric screws (ISO 4762, 10642, 7380-1/-2, 4014, 4017, 4026-4029, 7045, 7046-1, 14580, 1207), nuts (ISO 4032, 4035,
  7040, 4161, DIN 1587, 557, 562), washers (ISO 7089, 7090, 7092, 7093-1, DIN 127 B); inch screws (ASME B18.3
  SHCS/FHCS/BHCS/SSS, B18.2.1, B18.6.3 pan/flat/oval), nuts (B18.2.2, jam, B18.6.3, B18.16.6) and washers (B18.22.1
  N/W); threads ISO 261 and ASME B1.1, clearances ISO 273 and ASME B18.2.8, counterbores DIN 974-1, stock lengths
  each standard's range on its preferred series. `screw`, `nut`, `washer`, `parse`, `families`, `sizes`;
  `aicad help fasteners` written from the families.
- The catalog's screws (M2-M12, M3_FLAT-M6_FLAT, UNC6_32, UNC1_4_20, UNC3_8_16) are the generator's; the fixed
  `CLEARANCE`, `COUNTERBORE`, `COARSE`, `NUTS`, the hex bolt, nut and washer rows, `HexBolt`, `HexNut`, the key
  tables (`KEY_FOR`, `FLAT_KEY_FOR`, `SET_KEY_FOR`) are gone. `Screw`, `Nut`, `Washer` (`aicad.parts`) build every
  head, drive and style, `thread=True` a true helix; `Pivot` takes any of them. `aicad catalog` answers a
  designation no row holds ("m14 flange nut") with the fastener made for it. `thread.unified` for UNC/UNF.
- Behaviour that changed on purpose: a standard screw's stock lengths, which rule C picks from and a joint's reach
  is judged by, are its standard's range (M3 ISO 4762 5-30mm, ISO 10642 M3 8-30mm; ISO 4014 M8 40-80mm, where
  Westfield's stock list ran to 200); a part may still name a longer length on the standard's series, sold to order
  past the range (`thread_sizes.longer_lengths`: the chair's M8x130 pivot bolt, was M8x125, off the series); a
  length off both is refused naming them. Every made screw carries ISO 273's clearances, so a joint's head bearing
  is over the 3.4mm hole of an M3, not 1.1d (the E1 worked example x0.0249 to x0.0258); `UNC6_32` is the oval
  countersunk head it is sold as (it was read as a socket head); ISO 4032 M5's dw is the 2023 edition's 7.2mm.
- Tests: `tests/parts/test_fastener_generator.py`, fuzz `tests/parts/test_fuzz_fastener.py` (found two bugs on its
  first fuzz run: a #12 nut had no screw to thread it, a gauge's name `1-64` read back as 1in). OCCT 760-769: none
  used.

Carry-overs: inch stock lengths (no table read gives them; an inch screw takes any length); ISO 7380-2's lengths;
the cross recess and hexalobular socket sizes (`CROSS_M`, `LOBES`) and B18.2.8's larger clearances are typical, from
memory; DIN 7984, ISO 7379 and the other special rows stay fixed.
