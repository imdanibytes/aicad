"""`aicad export --format cables` (W1 spec §7): a model's cut list and its WireViz harness, written under
`<out>/cables/`, read from `cables_ok`'s records: each cable's `length` line (`CheckResult.inputs`: every term with its
provenance, the poses, the clamp marks) and each chain's `stack` line (its layout). It solves nothing again.

- `<root>.cuts.tsv`: a row per cable (`COLUMNS`), how its cells make its cut (`CUT_SUM`), then two blocks: to buy
  (metres per cable type, each cut with its A-620 band, terminals per type (one per end), ferrules per size (one on
  each conductor: `Terminal.per_core`); no reel rounding: no source gives reel steps) and the chains as laid out. Its
  header names each warning the cables' checks raised, with its line.
- `<root>.power.tsv` (W3): where the model has a supply, `power_table`: each supply `electrics_ok` checks with its draw
  and margin, its loads (a model whose supplies none checks: one line saying so).
- `<root>.harness.yml`: a WireViz harness (its 0.4.1 `syntax.md`: `connectors`, `cables`, `connections`,
  `metadata`), written as indented JSON, which is YAML 1.2 (Decision 27). A connector per end port, named by its path
  (a junction is one connector with two cables on the same pins; on a `Socket` each cable takes its own pins); a
  cable per `Cable`, wire i to its pin i. W5: a landed cable (`aicad.kits.wiring.landing`) is drawn to its ports' real
  pins instead (`pinlabels` the port's pins in its part's order), core by core, its bridges WireViz `loops`; only a
  cable with no pinned end keeps the straight-through drawing. When a `wireviz` command is on
  PATH it is run on the file (its `.svg`, `.html` and `.bom.tsv` land beside it); aicad never imports it (GPL-3.0).
- `<root>.wiring.md` (W5 spec §5): where any cable has pins to land on, each cable's cores on their pins and each
  part's terminal table (`aicad.kits.wiring.wiring_tables.wiring_md`, read from the root's landings and nets: `wiring_of`); the fab
  pack writes the same text as its `wiring.md`.

Refused (`bad-export-args`): a model with no `Cable` ("no Cable to cut"), or a cable no `cables_ok` checks (the worst
pose needs the motions `by=` names). A failing `cables_ok` line blocks it (`export-blocked`, the lines listed): a cut
list from a failing check is a list of wrong lengths. That is checked before the unchecked cables: a `cables_ok`
refused at its call (a motion left out of `by=`) leaves no record, and its fix is its own line's. A cable two
`cables_ok` calls check is written once, from the root-most."""
import json
import shutil
import subprocess
from pathlib import Path

from aicad.diagnostics import WARNING
from aicad.errors import AicadError
from aicad.kernel.export import BAD_ARGS_CODE, file_tail, write_file, blocked, out_root
from aicad.kits.wiring.clip_rules import KINDS

DIR = "cables"
TEMPLATE_SEPARATOR = "~"  # WireViz's template separator, "." by default: a character no aicad path holds
NO_CHECKS = ("--format cables reads cables_ok's records (each cable's worst pose and cut length), so it runs the "
             "checks: drop --no-checks")
# the cut list's columns: (heading, the record's input, how it is shown)
COLUMNS = (("cable", "cable"), ("spec", "spec"), ("cores", "cores"), ("mm2", "mm2"), ("od mm", "od"),
           ("free mm", "free"), ("worst pose", "worst"), ("bound mm", "bound"), ("shortest pose", "shortest"),
           ("slack", "slack"), ("chain mm", "chain"), ("in-chain band", "in_chain_band"), ("clamps mm", "clamps"),
           ("end a", "terminal a"), ("end a mm", "end a"), ("end b", "terminal b"), ("end b mm", "end b"),
           ("loop mm", "loop"), ("cut mm", "cut"), ("band mm", "band"), ("clamp marks from end a", "marks"),
           ("clips from end a", "clip marks"), ("g/m", "g_per_m"), ("weight g", "weight"),
           # W2 fix (T4 I2): the cut's other terms, added after W1's columns (an export format: none moves)
           ("taut mm", "taut"), ("clips mm", "clips"), ("lanes mm", "lanes"))
# how a row's cells make its cut (W1 spec §7, W2 spec §5, §6), written under the rows
CUT_SUM = ("# cut mm = (free mm - taut mm) x (1 + slack) + taut mm + chain mm + clamps mm + clips mm + lanes mm "
           "+ end a mm + end b mm + loop mm, rounded up to 10mm (never down); free mm the free spans at their worst, "
           "the bound in, less the bracket-to-clamp spans (clamps mm); taut mm the part of it on still spans between "
           "supports, which takes no slack; a stock lead or a length= cable is not cut")
# the to-buy block's clip lines (W2 spec §9), said under it for the lines it has (`clips_note`)
CLIPS_NOTE = {
    "clips": "clips: one per catalogue clip, by row (a printed TIE_SLOT is its host's own feature: none bought)",
    "no clips": "clips: none bought (a printed TIE_SLOT is its host's own feature)",
    "ties": "ties: one per tie-based clip, by row",
    "screws": "screws: one per screwed mount, by size and length under the head (ISO 4762): MxL where the hole goes "
              "through, the clip's base (unpublished at its hole) taken at the clip's full height, so its tip may "
              "stand that much proud; length to suit where a blind tapped hole, a T-nut's slot floor or an insert's "
              "hole stops it: the clip's base at its hole plus the range given (each mount line says why); nuts (ISO "
              "4032), T-nuts and heat-set inserts one per screw that takes one"}


def clips_note(rows: dict, ties: dict, hardware: dict) -> str:
    """The footnote under the to-buy block, explaining only the clip, tie and screw lines the block has (a plotter's
    printed tie slots buy no clip and no screw: its note says so, and explains its ties)."""
    parts = ["clips" if rows else "no clips", *(["ties"] if ties else []), *(["screws"] if hardware else [])]
    return "# " + "; ".join(CLIPS_NOTE[p] for p in parts)


# how a record's provenance reads on the cut list
SAID = {"datasheet": "sourced", "typical": "typical", "declared": "parameter", "measured": "measured",
        "derived": "derived", "refused": "refused"}
LABELLED = ("od", "end a", "end b", "slack", "loop")  # the terms shown with their provenance (spec §7)


class CableExportBlocked(AicadError):
    code = "export-blocked"


def _plain(value) -> str:
    """A record's value as the cut list shows it: a quantity's number (mm, g) to 0.1, a number as it is, text."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if hasattr(value, "dim"):
        return f"{round(value.value, 1) + 0.0:g}"
    if isinstance(value, float):
        return f"{value:g}"
    return "" if value is None else str(value)


def _records(result) -> tuple[dict, list]:
    """`({cable path: {name: Input}}, [chain stack records])` from the `cables_ok` lines, the root-most declaring
    part's record for a cable two calls check."""
    out, chains = {}, {}
    for check in sorted(result.checks, key=lambda c: c.path.count(".")):
        got = {i.name: i for i in check.inputs}
        if "cut" in got and "cable" in got:
            out.setdefault(got["cable"].value, got)
        elif "layout" in got and "chain" in got:
            chains.setdefault(got["chain"].value, got)
    return out, list(chains.values())


def _clips(result) -> list:
    """Each catalogue clip's mount record (W2 spec §9: its row, its tie, its screws, nuts and inserts), once each, the
    root-most declaring part's."""
    found = {}
    for check in sorted(result.checks, key=lambda c: c.path.count(".")):
        got = {i.name: i for i in check.inputs}
        if "row" in got and "mount" in got and "clip" in got:
            found.setdefault(got["clip"].value, got)
    return list(found.values())


def _refusals(result, records: dict) -> None:
    """Refuse a model with no Cable, a failing `cables_ok` line (first: a `cables_ok` refused at its call, or a rule
    that fails with no record, leaves its cables unrecorded, and is to be fixed, not added again), and a cable no
    `cables_ok` checks."""
    from aicad.kits.wiring.cables import model_cables

    root = result.built.part
    cables = model_cables(root)
    if not cables:
        raise AicadError(f"no Cable to cut: {root.path} declares none (Cable(\"CF10_4X05C\", ends=(a, b), via=[...]) "
                         f"in build())", code=BAD_ARGS_CODE)
    failed = [f"{c.path}.{c.name}: {c.message}" for c in result.checks
              if c.name.startswith("cables_ok") and not c.passed]
    if failed:
        raise CableExportBlocked(f"cables_ok fails, so no cut list (a cut list from a failing check is a list of "
                                 f"wrong lengths): {'; '.join(failed)}")
    missing = [c.path for c in cables if c.path not in records]
    if len(missing) == len(cables):
        raise AicadError(f"{root.path} declares {len(cables)} Cable{'s' if len(cables) != 1 else ''} and checks none: "
                         f"add yield from cables_ok(self, by=[...]) (the motions that move them) in "
                         f"{type(root).__name__}.checks()", code=BAD_ARGS_CODE)
    if missing:
        raise AicadError(f"no cables_ok checks {', '.join(missing)}: the worst pose needs the motions its by= names; "
                         f"call cables_ok(self, by=[...]) in the assembly that holds them, or one above it",
                         code=BAD_ARGS_CODE)


def _warnings(result) -> list:
    """Each warning a `cables_ok` line raised (Decision 26's codes, read from the lines themselves), as
    `<code> at <path> (allowed: <reason>): <its line>`, so the header names the cable or chain it is about."""
    out = []
    for c in result.checks:
        if not (c.name.startswith("cables_ok") and c.passed and c.warns):
            continue
        said = next((d for d in result.diagnostics if d.level == WARNING and d.code == c.warns and d.path == c.path
                     and d.message.startswith(f"{c.name}: ")), None)
        allowed = f" (allowed: {said.suppressed_reason})" if said is not None and said.suppressed_reason else ""
        out.append(f"{c.warns} at {c.path}{allowed}: {c.name}")
    return out


def cut_list(root: str, records: dict, chains: list, warnings: list, clips: list = ()) -> str:
    """The TSV: a header, a row per cable, the to-buy block (W2: the clips by row, their ties, screws, nuts and
    inserts) and the chains block."""
    lines = [f"# {root}: cut list: lengths from cables_ok's records; bands IPC/WHMA-A-620 (+, all -0)"]
    lines.append("# warnings: " + ("; ".join(warnings) if warnings else "none"))
    lines.append("\t".join(h for h, _ in COLUMNS))
    for path in sorted(records):
        got = records[path]
        given = got["given"].value
        cells = []
        for _, name in COLUMNS:
            item = got.get(name)
            text = "" if item is None else _plain(item.value)
            if name in LABELLED and item is not None and text and not (name == "loop" and not item.value.value):
                exit_ = name.startswith("end") and item.provenance == "derived"  # a part's own exit: none taken
                text += " (none: its lead starts there)" if exit_ else f" ({SAID.get(item.provenance, item.provenance)})"
            if name in ("worst", "shortest") and not text:
                text = "as built"
            if name == "cut" and given != "":  # a stock lead, or a length= cable: it comes in its length
                text = f"{_plain(given)} ({'given' if got['given'].provenance == 'declared' else 'stock'}: not cut)"
            if name == "band" and given != "":
                text = ""
            cells.append(text.replace("\t", " "))
        lines.append("\t".join(cells))
    lines += ["", CUT_SUM, "", "# to buy", "item\tquantity\tunit"]
    metres, terms, kept = {}, {}, []
    for path, got in sorted(records.items()):
        spec = got["spec"].value
        if got["given"].value != "":  # never bought by the metre: a motor's own lead, or a cable already cut
            kept.append(f"{path} ({spec}, {_plain(got['given'].value)}mm "
                        f"{'given length=' if got['given'].provenance == 'declared' else 'stock lead'})")
        else:  # its cut and its band: a cut may come out up to its band long (A-620 is plus-only)
            metres[spec] = metres.get(spec, 0.0) + (got["cut"].value.value + got["band"].value.value) / 1000
        for end in "ab":
            name, count = got[f"terminal {end}"].value, got.get(f"terminal {end} count")
            if name:  # a ferrule on each conductor, a housing (or a plug) once per end
                terms[name] = terms.get(name, 0) + (1 if count is None else int(count.value))
    lines += [f"{spec}\t{round(m, 2) + 0.0:g}\tm" for spec, m in sorted(metres.items())]
    lines += [f"{name}\t{n}\t{'ferrules' if name.startswith('FERRULE') else 'terminals'}"
              for name, n in sorted(terms.items())]
    rows, ties, hardware = {}, {}, {}
    for got in clips:  # W2 spec §9: clips by row, a tie per tie-based clip, the mounts' screws, nuts and inserts
        row = got["row"].value
        if row != "TIE_SLOT":
            rows[row] = rows.get(row, 0) + 1
        if got["tie"].value:
            ties[got["tie"].value] = ties.get(got["tie"].value, 0) + 1
        for name, item in got.items():
            if name.startswith("buy "):  # "buy <kind>: <item>" (`clip_rules.bought`): the kind is its unit
                kind, _, what = name[4:].partition(": ")
                hardware[(kind, what)] = hardware.get((kind, what), 0) + int(item.value)
    lines += [f"{name}\t{n}\tclips" for name, n in sorted(rows.items())]
    lines += [f"{name}\t{n}\tties" for name, n in sorted(ties.items())]
    order = list(KINDS)
    lines += [f"{what}\t{n}\t{KINDS.get(kind, kind)}" for (kind, what), n in
              sorted(hardware.items(), key=lambda h: (order.index(h[0][0]) if h[0][0] in order else len(order), h[0]))]
    if kept:
        lines.append("# not bought by the metre: " + "; ".join(kept))
    lines.append("# metres: each cut plus its A-620 band (a cut may come out that much long, never short); terminals "
                 "one per cable end, their crimp contacts not listed; ferrules one on each conductor")
    if rows or ties or hardware:
        lines.append(clips_note(rows, ties, hardware))
    lines += ["", "# chains", "chain\tspec\tlayout\tslots\tseparator\tfill"]
    for got in sorted(chains, key=lambda g: g["chain"].value):
        lines.append("\t".join((got["chain"].value, got["chain"].source, got["layout"].value, got["slots"].value,
                                got["separator"].value, got["fill"].value)))
    return "\n".join(lines) + "\n"


POWER_BLOCKS = ("supply", "port", "volts", "rated", "derated at {ambient}°C", "draw", "margin", "source")
POWER_LOADS = ("load", "port", "volts", "amps", "rule", "source")
MEAN_WELL = 0.3  # margin=0.3: Mean Well's 70% load (parts.electrics.margin_text)


def electrics_records(result) -> dict:
    """`{supply port: {input name: Input}}` from `electrics_ok`'s `supply` lines (the draw, rating, derating, margin and
    ambient each was held to), the root-most declaring part's for a supply two calls check. A name the record gives
    twice is the check's own, its first (an analysis's assumptions, its own `ambient` among them, come after)."""
    out = {}
    for c in sorted(result.checks, key=lambda c: c.path.count(".")):
        if c.name.startswith("electrics_ok(supply, ") and c.name.endswith(")"):
            out.setdefault(c.name[len("electrics_ok(supply, "):-1], {i.name: i for i in reversed(c.inputs)})
    return out


def socket_poles(result) -> dict:
    """`{port name: (the socket's name, its poles or None, {cable path: the cores it lands there})}` for each cable end
    on a `Socket`: on a DC circuit `parts.links.lands`, the DC pair `cables_ok`'s conductors link counts (Decision 7),
    else each of its cores."""
    from aicad.kits.wiring.circuits import circuits_for
    from aicad.kits.wiring.cables import is_socket, model_cables
    from aicad.kits.wiring.links import is_dc, lands

    root = result.built.part
    cables = model_cables(root)
    walk = circuits_for(root) if cables else None
    out = {}
    for cable in cables:
        dc = is_dc(walk.of(cable))
        for port in cable.ends:
            if is_socket(port):
                _, _, there = out.setdefault(str(port), (port.hardware.name, port.hardware.poles, {}))
                there[cable.path] = lands(cable.spec, dc) if dc else cable.spec.cores  # an earth core lands too
    return out


def _src(source) -> str:
    if source is None or isinstance(source, str):
        return source or ""
    return f"{source.title} ({source.url})" if getattr(source, "url", "") else source.title


def _supplies(circ) -> list:
    """`(port, its Power, its name)` of each supply in `circ`: a power source with rail volts (a driver's motor output
    is its motor's, not a supply)."""
    from aicad.core.units import Quantity
    from aicad.kits.wiring.electrics_checks import power_of, subject_name

    out = []
    for circuit in circ:
        port = circuit.source
        pw = power_of(port)
        if circuit.kind == "power" and pw.set_by != "motor" and isinstance(pw.volts, Quantity):
            out.append((port, pw, subject_name(circ.root, port)))
    return out


def power_table(root: str, circ, records: dict) -> str:
    """`<root>.power.tsv` (W3 spec §7): a block per supply `electrics_ok` checked, with its volts, rating, rating
    derated at the ambient the check ran at, draw, how that sits against the margin it was held to and Mean Well's 70%
    load, and its source; under it each load with its volts, amps, the rule that gave them and the source, then the
    total. `circ` is the model's `Circuits` (`circuits_for`; the draw is `Circuits.draw`, the check's own), `records`
    `electrics_ok`'s supply lines (`electrics_records`): the ambient and the margin are only ever theirs. A supply no
    `electrics_ok` checks has no block, and a line says so; a model whose supplies none checks gets that one line, no
    table (no ambient or margin is assumed). A load with no figure is listed, not counted, and the margin cell says
    the draw is unknown rather than that it passes. Empty text where the model has no supply."""
    from aicad.kits.wiring.kernel.electrics_measured import _supply_spec
    from aicad.kits.wiring.electrics_checks import subject_name

    supplies = _supplies(circ)
    if not supplies:
        return ""
    checked = [s for s in supplies if s[2] in records]
    unchecked = [name for _, _, name in supplies if name not in records]
    if not checked:
        return (f"# {root}: no power table: electrics_ok checks none of its supplies ({', '.join(unchecked)}), so no "
                f"ambient or margin is declared to hold them to: yield from electrics_ok(self, ambient=...) in "
                f"checks()\n")
    blocks, notes = [], []
    for port, pw, name in checked:
        owner, _, pname = name.rpartition(".")
        rec = records[name]
        ambient = float(rec["ambient"].value)  # (M4): the numbers the check used, never its text
        margin = float(rec["margin"].value)
        draw = circ.draw(port)
        if draw is None:  # a refused circuit's source has no draw, never 0A
            notes.append(f"{name}: no block: its circuit is refused (cables_ok says why), so it has no draw")
            continue
        rating = pw.amps.value
        spec = _supply_spec(port)
        frac, basis = spec.derate(ambient) if spec is not None else (1.0, "no supply row: the port's own figure")
        avail = None if frac is None else rating * frac
        derated = f"not rated at {ambient:g}°C: {basis}" if avail is None else f"{avail:.3g}A ({basis})"
        used = draw.amps.value
        unknown = sum(1 for ld in draw.loads if ld.amps is None)
        uncounted = f"{unknown} load{'' if unknown == 1 else 's'} not counted"
        if avail is None:
            pct = "no rating to hold it against"
        elif avail <= 0:
            pct = f"nothing available at {ambient:g}°C: over"
        else:
            def fits(m):
                return ("over" if used > avail * (1 - m) + 1e-9 else
                        f"draw unknown: {uncounted}" if unknown else "passes")
            pct = f"{used / avail:.0%} ({margin * 100:.4g}% margin: {fits(margin)}"
            pct += ")" if abs(margin - MEAN_WELL) < 1e-9 else f"; Mean Well's 70%: {fits(MEAN_WELL)})"
        took = f"{round(used, 2):g}A" + (f" (not counted ({unknown}, no figure))" if unknown else "")
        block = ["\t".join(h.format(ambient=f"{ambient:g}") for h in POWER_BLOCKS),
                 "\t".join((owner, pname, f"{pw.volts.value:g}V", f"{rating:g}A", derated, took, pct,
                            pw.source or ""))]
        block.append("\t".join(POWER_LOADS))
        for ld in draw.loads:
            lname = subject_name(circ.root, ld.port)
            lo, _, lp = lname.rpartition(".")
            amps = "not found" if ld.amps is None else f"{round(ld.amps.value, 2):g}A"
            block.append("\t".join((lo, lp, f"{pw.volts.value:g}V", amps, ld.rule, _src(ld.source))))
        total = "" if draw.watts is None else f", {round(draw.watts.value, 1):g}W"
        block.append("\t".join(("total", "", f"{pw.volts.value:g}V", took, f"{len(draw.loads)} "
                                f"load{'' if len(draw.loads) == 1 else 's'}{total}", "")))
        blocks.append("\n".join(block))
    notes += [f"{name}: no block: no electrics_ok checks it" for name in unchecked]
    head = (f"# {root}: power table: each supply electrics_ok checks and its loads at their volts; the ambient and "
            f"margin are its records', the draw the circuit walk's (the check's own); a load with no figure is listed, "
            f"not counted")
    tail = "".join(f"# {n}\n" for n in notes)
    return head + "\n" + "\n\n".join(blocks) + ("\n" if blocks else "") + ("\n" + tail if tail and blocks else tail)


def _pins(got, end: str) -> int | None:
    """The pins end `end`'s terminal takes, where it gives them (`Terminal.pins`), else None."""
    found = got.get(f"terminal {end} pins")
    return None if found is None or found.value == "" else int(found.value)


def _span(pins: list) -> str:
    return f"pin {pins[0]}" if len(pins) == 1 else f"pins {pins[0]}-{pins[-1]}"


def harness(root: str, records: dict, poles: dict | None = None, landed: dict | None = None) -> dict:
    """The WireViz harness (0.4.1's keys): a connector per end port, a cable per `Cable`, straight through. A
    connector's pincount is its terminal's pins where it gives them (every connector
    was written 4 pins, a 3-pin JST XH too), else one per core landed there, said in its notes; a cable lands the
    cores both its ends take, wire i to its pin i, the rest cut back at both ends, said in its notes. A junction (a
    `Terminal` port two cables end at) is one set of pins both cables land on. W3 (spec §7): `poles` (`socket_poles`)
    names each port on a `Socket` with its pole count and the cores each cable lands there (a DC pair on a DC circuit,
    Decision 7; a 2-tuple `(name, poles)`: the cable's own cores); on a socket each cable takes its own consecutive
    pins, in path order, its pincount is its poles (else the cores landed), and its notes say the poles, the cores
    landed (their sum) and each cable's pins. Where the cores outnumber the poles (two to a pole) which share a pole
    is the builder's choice, so that end is not drawn, and the notes say so. A supply and its loads are connectors
    named by their ports.

    W5 (spec §5): `landed` (`wiring_of`'s `harness_wires`, by cable path) gives each landed cable's connectors their
    pins (`pinlabels`, the port's pins in its part's order, a junction's numbered), its cores to the real pins, core by
    core, and its bridges as `loops`; a cable it does not hold (W1's unpinned runs) is drawn straight through as
    above."""
    poles = poles or {}
    landed = landed or {}
    connectors, cables, connections, used, slots = {}, {}, [], {}, {}
    landed_of, why_of = {}, {}
    owned = _landed_connectors(landed, records, connectors, poles)
    for path in sorted(records):  # what each cable lands: the cores, its ends' pins, a socket's DC pair
        if path in landed:
            continue
        got = records[path]
        ports = [got[f"port {end}"].value for end in "ab"]
        pins = [_pins(got, end) for end in "ab"]
        pairs = [poles[p][2].get(path) if p in poles and len(poles[p]) > 2 else None for p in ports]
        count = min([int(got["cores"].value), *(n for n in (*pins, *pairs) if n is not None)])
        short = [p for p, n in zip(ports, pins) if n == count]
        paired = [p for p, n in zip(ports, pairs) if n == count and n < int(got["cores"].value)]
        why = [f"{' and '.join(short)} take{'s' if len(short) == 1 else ''} {count} pins"] if short else []
        if paired and not short:
            why.append(f"{' and '.join(paired)} land{'s' if len(paired) == 1 else ''} a DC pair (Decision 7)")
        landed_of[path], why_of[path] = count, why
    for path in sorted(records):  # each socket's pins, cable by cable
        if path in landed:
            continue
        got = records[path]
        for end in "ab":
            port = got[f"port {end}"].value
            if port in poles:
                start = used.get(port, 0)
                slots[(path, port)] = list(range(start + 1, start + landed_of[path] + 1))
                used[port] = start + landed_of[path]
    for path in sorted(records):
        got = records[path]
        if path in landed:
            cables[path], sets = _landed_cable(path, got, landed[path])
            connections.extend(sets)
            continue
        cores, landed_n = int(got["cores"].value), landed_of[path]
        labels = got["pins"].value.split() if got["pins"].value else []
        wires = list(range(1, landed_n + 1))
        ends = []
        for end in "ab":
            port, term, pins = got[f"port {end}"].value, got[f"terminal {end}"].value, _pins(got, end)
            entry = connectors.setdefault(port, {})
            if port in owned:  # a landed cable's connector: its pins are its port's (W5); this one straight through
                ends.append({port: [w for w in wires if w <= entry["pincount"]]})
                continue
            sock = poles.get(port)
            if term:
                entry["type"] = term
            if sock is not None:
                name, count = sock[0], sock[1]
                there = sorted(p for (p, q) in slots if q == port)
                over = count is not None and used[port] > count
                entry["pincount"] = pins if pins is not None else count if count else used[port]
                if labels and len(there) == 1 and not over:
                    entry["pinlabels"] = labels[:entry["pincount"]]
                each = "; ".join(f"{p} on {_span(slots[(p, port)])}" for p in there if slots[(p, port)])
                if over:
                    entry["notes"] = (f"{name}: {count} poles, {used[port]} cores landed ({each} if one to a pole): "
                                      f"more than one to a pole, and which share a pole is yours, so the cables are "
                                      f"not drawn to it")
                    ends.append(None)
                    continue
                entry["notes"] = (f"{name}: {count} poles, {used[port]} used by the cores landed: {each}" if count
                                  else f"{used[port]} pins, one per core landed: {each}")
                ends.append({port: slots[(path, port)]})
                continue
            used[port] = max(used.get(port, 0), landed_n)  # a junction: both cables on the same pins
            entry["pincount"] = pins if pins is not None else used[port]
            if labels:
                entry["pinlabels"] = labels[:entry["pincount"]]
            if pins is None:
                entry["notes"] = (f"{used[port]} pins, one per core used: "
                                  + (f"aicad's catalogue gives {term} no pin count (a 3-pin one: hardware="
                                     f"replace({term}, pins=3))" if term else "no terminal given"))
            ends.append({port: wires})
        length = got["given"].value if got["given"].value != "" else got["cut"].value  # the wire as it is
        cable = {"wirecount": cores, "length": round(length.value / 1000, 3), "type": got["spec"].value,
                 "shield": bool(got["shielded"].value)}
        if got["mm2"].value != "":
            cable["gauge"] = f"{got['mm2'].value:g} mm2"
        if got["colors"].value:
            cable["colors"] = got["colors"].value.split()
        notes = []
        if landed_n < cores:
            notes.append(f"core{'s' if cores - landed_n > 1 else ''} "
                         f"{', '.join(str(k) for k in range(landed_n + 1, cores + 1))} cut back at both ends: "
                         f"{' and '.join(why_of[path])}")
        notes += [f"its end at {got[f'port {end}'].value} is not drawn: which of that socket's poles it shares is "
                  f"yours" for end, at in zip("ab", ends) if at is None]
        if notes:
            cable["notes"] = "; ".join(notes)
        cables[path] = cable
        connections.append([*([ends[0]] if ends[0] else []), {path: wires}, *([ends[1]] if ends[1] else [])])
    # WireViz reads a "." in a designator as its template separator (0.4.1, `options.template_separator`), and every
    # designator here is a dotted path: "~" is in none of them
    return {"metadata": {"title": root, "notes": "lengths computed by aicad: each cable's cut length"},
            "options": {"template_separator": TEMPLATE_SEPARATOR},
            "connectors": connectors, "cables": cables, "connections": connections}


def _landed_connectors(landed: dict, records: dict, connectors: dict, poles: dict | None = None) -> set:
    """W5: the connectors of the landed cables (`harness_wires`), each with its port's pins (`pinlabels`, in its
    part's order; a junction's numbered), its terminal, its bridges as WireViz `loops` and a note of which cable's
    cores land where (on a `Socket`, `poles`' name and pole count first). An end with no pins (an unpinned run's) is
    drawn straight through, a pin per core (its terminal's pins where it gives them). The names of the connectors
    given pins."""
    poles = poles or {}
    owned, said = set(), {}
    for path in sorted(landed):
        w, got = landed[path], records[path]
        for s, end in enumerate("ab"):
            name = w["ends"][s]
            if name not in w["pins"] and name not in owned:  # an unpinned end: as W1 drew it, a pin per core
                entry = connectors.setdefault(name, {})
                if got[f"terminal {end}"].value:
                    entry.setdefault("type", got[f"terminal {end}"].value)
                took = _pins(got, end)
                entry["pincount"] = max(entry.get("pincount", 0), took or int(got["cores"].value))
                entry["notes"] = ("no pins in the model: each core on its own pin, straight through"
                                  + (f" (its terminal's {took} pins)" if took else ""))
        for name, pins in w["pins"].items():
            entry = connectors.setdefault(name, {})
            for s, end in enumerate("ab"):
                if w["ends"][s] == name and got[f"terminal {end}"].value:
                    entry.setdefault("type", got[f"terminal {end}"].value)
            entry["pincount"] = len(pins)
            entry["pinlabels"] = list(pins)
            for loop in w["loops"].get(name, ()):
                if loop not in entry.setdefault("loops", []):
                    entry["loops"].append(loop)
            on = [(k, at[1]) for k, *ends in w["wires"] for at in ends if at is not None and at[0] == name]
            if on:
                said.setdefault(name, []).append(f"{path} " + ", ".join(f"core {k} on {pins[p - 1]}" for k, p in on))
            owned.add(name)
    for name in owned:
        entry = connectors[name]
        loops = entry.pop("loops", None)
        labels = entry["pinlabels"]
        sock = poles.get(name)
        on = f"{sock[0]}: {sock[1]} poles, this port's " if sock is not None and sock[1] else ""
        entry["notes"] = (f"{on}{len(labels)} pins, as its part lists them: "
                          + ("; ".join(said.get(name, ())) or "nothing landed")
                          + ("; bridged (a link wire): " + "; ".join(f"{labels[p - 1]} to {labels[q - 1]}"
                                                                    for p, q in loops) if loops else ""))
        if loops:
            entry["loops"] = loops
    return owned


def _landed_cable(path: str, got: dict, w: dict) -> tuple:
    """W5: a landed cable's WireViz cable and its connection sets: its cores on their real pins, the cores between
    the same two connectors in one set of parallel wires, a core landed at one end alone in a set of its own; spares
    unconnected, said in its notes. An end with no pins is drawn straight through (core k on pin k, while its
    terminal has pins)."""
    cores = int(got["cores"].value)
    length = got["given"].value if got["given"].value != "" else got["cut"].value
    cable = {"wirecount": cores, "length": round(length.value / 1000, 3), "type": got["spec"].value,
             "shield": bool(got["shielded"].value)}
    if got["mm2"].value != "":
        cable["gauge"] = f"{got['mm2'].value:g} mm2"
    if got["colors"].value:
        cable["colors"] = got["colors"].value.split()
    took = [_pins(got, end) for end in "ab"]
    groups, cut = {}, []
    for k, *ends in w["wires"]:
        for s in (0, 1):
            name = w["ends"][s]
            if ends[s] is None and name not in w["pins"]:  # an unpinned end: core k on pin k (W1)
                if took[s] is None or k <= took[s]:
                    ends[s] = (name, k)
                else:
                    cut.append(f"core {k}'s end at {name} is not drawn: its terminal takes {took[s]} pins (cut it "
                               f"back there)")
        key = (ends[0][0] if ends[0] else None, ends[1][0] if ends[1] else None)
        groups.setdefault(key, []).append((k, ends[0][1] if ends[0] else None, ends[1][1] if ends[1] else None))
    sets = []
    for (a, b), rows in groups.items():
        sets.append([*([{a: [r[1] for r in rows]}] if a else []), {path: [r[0] for r in rows]},
                     *([{b: [r[2] for r in rows]}] if b else [])])
    notes = list(w["notes"]) + cut
    notes += [f"its end at {e} has no pins: drawn straight through" for e in w["ends"] if e not in w["pins"]]
    if notes:
        cable["notes"] = "; ".join(notes)
    return cable, sets


def yaml_text(value, depth: int = 0) -> str:
    """`value` as indented JSON, which is YAML 1.2 (Decision 27), a list of plain values on one line (`[1, 2, 3]`)."""
    pad, end = "  " * (depth + 1), "  " * depth
    if isinstance(value, dict):
        items = [f"{pad}{json.dumps(k)}: {yaml_text(v, depth + 1)}" for k, v in value.items()]
        return "{\n" + ",\n".join(items) + f"\n{end}}}" if items else "{}"
    if isinstance(value, list) and any(isinstance(v, (dict, list)) for v in value):
        return "[\n" + ",\n".join(f"{pad}{yaml_text(v, depth + 1)}" for v in value) + f"\n{end}]"
    return json.dumps(value)


def _wireviz(path: Path) -> dict:
    """Run `wireviz` on `path` when it is on PATH: `{"ran": bool, "message"}`."""
    command = shutil.which("wireviz")
    if command is None:
        return {"ran": False, "message": f"wireviz is not on PATH: pipx install wireviz (GPL-3.0; aicad runs it, never "
                                         f"imports it), then wireviz {path}"}
    try:
        done = subprocess.run([command, str(path)], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as err:  # the files are written: say so, as a failed run does
        return {"ran": False, "message": f"wireviz could not run on {path} ({type(err).__name__}: {err}): run "
                                         f"wireviz {path} yourself"}
    if done.returncode != 0:
        return {"ran": False, "message": f"wireviz failed on {path}: {(done.stderr or done.stdout).strip()[-400:]}; "
                                         f"the cut list and the harness are written: run wireviz {path} to see why"}
    return {"ran": True, "message": f"wireviz drew {path.with_suffix('.svg').name} and its .html and .bom.tsv"}


def wiring_of(result) -> tuple:
    """W5: `(nets, landed, terminals)` of `result`'s machine: its `Nets` (from the root's landings, `nets_for`),
    `landed` `{cable path: harness_wires}` for the cables with pins, `terminals` `{cable path: (end a, end b)}` the
    terminals `cables_ok`'s records name (a ferrule, a housing, a ring: its form said)."""
    from aicad.kits.wiring.wiring_tables import Index, harness_wires
    from aicad.kits.wiring.nets import nets_for
    from aicad.kits.wiring.cable_catalogue import TERMINALS

    found = nets_for(result.built.part)
    index = Index(found)
    records, _ = _records(result)
    landed, terminals = {}, {}
    for ld in found.landings:
        path = ld.cable.path
        got = records.get(path)
        if got is None:
            continue
        w = harness_wires(ld, index)
        if w is not None:
            landed[path] = w
        names = []
        for end in "ab":
            name = got[f"terminal {end}"].value
            t = TERMINALS.get(name)
            form = None if t is None else t.form or ("ferrule" if t.per_core else "housing")
            names.append(f"{name} ({form})" if name and form else name or "")
        terminals[path] = tuple(names)
    return found, landed, terminals


def wiring_text(result) -> str:
    """`wiring.md` of `result`'s machine (`aicad.kits.wiring.wiring_tables.wiring_md`), empty where no cable has pins to land on;
    its terminals not read (`NO_TERMINALS`) where the build ran no `cables_ok`."""
    from aicad.kits.wiring.wiring_tables import wiring_md

    found, landed, terminals = wiring_of(result)
    if not any(ld.how != "unpinned" for ld in found.landings):
        return ""
    return wiring_md(result.built.part.path, found, terminals or None)  # no cable's record: no cables_ok ran


def _power(result, root: str) -> str:
    """The power table of `result`'s build (`power_table`), empty where it has no supply."""
    from aicad.kits.wiring.circuits import circuits_for

    return power_table(root, circuits_for(result.built.part), electrics_records(result))


def export_cables(result, part=None, out_dir=None, profile=None, each: bool = False) -> dict:
    """Write `result`'s cut list and harness under `<out_dir>/cables/` (see the module docstring); the reply is
    export's: `{"format": "cables", "files": [...], "warnings", "failed_checks", "wireviz"}`."""
    if part is not None or each:
        raise AicadError("--format cables writes the whole model's cables: drop --part and --each",
                         code=BAD_ARGS_CODE)
    if getattr(result, "checked", True) is False:  # built without its checks: no records to read
        raise AicadError(NO_CHECKS, code=BAD_ARGS_CODE)
    blocked(result)
    records, chains = _records(result)
    _refusals(result, records)
    root, out = result.built.part.path, out_root(result, out_dir)
    warnings = _warnings(result)
    folder = out / DIR
    files = []
    power = _power(result, root)
    found, landed, terminals = wiring_of(result)
    texts = [(f"{root}.cuts.tsv", cut_list(root, records, chains, warnings, _clips(result))),
             (f"{root}.harness.yml", yaml_text(harness(root, records, socket_poles(result), landed)) + "\n")]
    if power:  # W3: the supplies and their loads, where the model has a supply
        texts.append((f"{root}.power.tsv", power))
    if any(ld.how != "unpinned" for ld in found.landings):  # W5: each core on its pins, each part's terminals
        from aicad.kits.wiring.wiring_tables import wiring_md

        texts.append((f"{root}.wiring.md", wiring_md(root, found, terminals)))
    for name, text in texts:
        data = text.encode()
        write_file(folder / name, data)
        files.append({"path": str(folder / name), "bytes": len(data), "format": "cables", "part": root})
    drawn = _wireviz(folder / f"{root}.harness.yml")
    return file_tail(result, {"format": "cables", "files": files, "wireviz": drawn})


export_cables.needs_checks = NO_CHECKS
