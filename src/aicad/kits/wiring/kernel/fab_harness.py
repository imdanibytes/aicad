"""The wiring's part of the fab pack (`pack_of`, an `aicad.fab.pack.KitPack`), every figure read from the checked build:

- the BOM: a cable by the metre of its cut (or by its given length) from `cables_ok`'s records, a gap where the build
  ran no checks; the landings' link wires and twin ferrules (`electrics.wiring_tables.sundries`);
- the cut list: the harness's own (`harness.cut_list`) with the BOM ids, and a row for each crimp contact the catalogue
  names (one it does not is a gap, never a typed-in number);
- the build order: each cable and sheath a numbered step, and the notes on the switches set at assembly;
- `power.tsv`, `wiring.md` and `drawings/wiring.svg` and `.pdf`, and the electrics' lines of `GAPS.md`.

Kernel."""
from collections import Counter
from functools import cached_property

from aicad.kits.wiring.kernel.harness import _clips, _power, _records, _warnings, cut_list, wiring_text
from aicad.core.graph import walk
from aicad.core.part_fields import optional
from aicad.diagnostics import WARNING, Diagnostic
from aicad.kits.wiring.kernel.fab_electrics import adjusted_notes, electrics_gaps, seek_only_gaps, seek_only_notes
from aicad.kits.wiring.wiring_tables import FILE as WIRING_FILE
from aicad.fab.gaps import FabGap
from aicad.fab.pack import KitPack, Purchase, Unheld
from aicad.fab.tables import CutRow
from aicad.traits import has

POWER_FILE = "power.tsv"


def contacts(cables, records) -> tuple[list, list, list]:
    """`(rows, findings, gaps)` of `cables`: a row for each crimp contact their terminals take (`Terminal.contact_for`,
    by the cable's core section, with its source), a gap for each terminal that takes one and gives none, and a
    `fab-contact-wire` finding for a cable whose cores no contact of its terminal takes. A ferrule (one on each
    conductor) is its own crimp. Where a cable's core section is unpublished and its terminal has more than one
    contact, the row names each by its wire range."""
    from aicad.kits.wiring.cable_catalogue import Terminal

    used: Counter = Counter()
    seen: dict = {}
    housings: Counter = Counter()
    diags, warned = [], set()
    for cable in cables:
        got = records.get(cable.path)
        if got is None:
            continue
        spec = cable.spec
        section = getattr(getattr(spec, "mm2", None), "value", None)
        for i in range(2):
            term = cable.terminal_at(i)  # W3 (Decision 10): at a Socket port, what the end is crimped with
            if not isinstance(term, Terminal) or term.per_core:
                continue
            n = got.get(f"terminal {'ab'[i]} count")
            n = int(n.value) if n is not None else 1
            housings[term.name] += n
            seen[term.name] = term
            if not term.crimp_contacts():
                continue
            chosen, choices = term.contact_for(section)
            if chosen is None and section is not None:
                if (cable.path, term.name) not in warned:
                    warned.add((cable.path, term.name))
                    diags.append(Diagnostic(
                        WARNING, "fab-contact-wire", cable.path,
                        f"{cable.path}: its {section:.3g}mm² cores ({spec.name}) fit no {term.name} crimp contact: "
                        + "; ".join(f"{c.part} takes {c.range_text}" for c in choices)
                        + f" ({choices[0].source.title}): a cable whose cores one of them takes, or another housing",
                        source=cable.source))
                continue
            used[(term.name, chosen.part if chosen is not None else None)] += n
    rows, gaps = [], []
    for (name, part), count in used.items():
        term = seen[name]
        pins = term.pins
        tail = f", x {count} housings" + (f" of {pins} pins" if pins else "")
        if part is not None:
            c = next(c for c in term.crimp_contacts() if c.part == part)
            rows.append(CutRow("", "cables", c.part, "", "", "", "",
                               f"crimp contact for {name} ({c.range_text}){tail} ({c.source.title})"))
        else:
            choices = term.crimp_contacts()
            rows.append(CutRow("", "cables", " or ".join(c.part for c in choices), "", "", "", "",
                               f"crimp contact for {name}, by its wire (the cable's core section is unpublished): "
                               + "; ".join(f"{c.part} {c.range_text}" for c in choices)
                               + f"{tail} ({choices[0].source.title})"))
    for name, term in seen.items():
        if not term.crimp_contacts() and term.form != "plug":  # fab gaps 2026-11-07: a soldered plug crimps nothing
            n = housings[name]
            gaps.append(FabGap(name, f"{name}: its crimp contact's part number is not in aicad's catalogue "
                                     f"({n} housing{'s' if n != 1 else ''} used)",
                               "Terminal(..., contacts=(CrimpContact(\"<part number>\", wire=(low, high), "
                               "source=Source(...)),)) from the housing's maker, or read it from its catalogue page"))
    return rows, diags, gaps


def steps(plans, row_of: dict, root, first: int) -> list:
    """Fab gaps 2026-11-07: the cables each assembly fits last, as numbered steps after the parts' (the pack used to
    name them in one line): each cable from its first end to its second, through the clips and chains it rides in
    order, its cores landed as `wiring.md` lists; each sheath slid over the cables it bundles. Read from the model's
    `Cable(ends=, via=)`; the route itself is `cables_ok`'s (not re-verified here)."""
    top = root.part.path + "."
    parts = {n.part.path: n.part for n in walk(root)}

    def short(path: str) -> str:
        return path.removeprefix(top)

    def port(p) -> str:
        return f"{short(getattr(getattr(p, 'owner', None), 'path', '?'))}.{p.name}"

    lines: list = []
    n = first
    for plan in plans:
        if not plan.last:
            continue
        cables, sheaths = [], []
        for name in plan.last:
            part = parts.get(f"{plan.node}.{name}")
            (sheaths if part is not None and has(part, "sheath") else cables).append((name, part))
        count = len(cables) + len(sheaths)
        lines += [f"## {short(plan.node)}: cables ({count} step{'s' if count != 1 else ''})", "",
                  f"Fitted once the parts above are in, in this order; each core lands on the pin `{WIRING_FILE}` "
                  "gives it.", ""]
        for name, part in cables:
            row = row_of.get(f"{plan.node}.{name}")
            head = f"{row.id} {name}" if row is not None else name
            ends = getattr(part, "_ends", None)
            if not ends:
                lines.append(f"{n}. {head}")
                n += 1
                continue
            bits = [f"from {port(ends[0])} to {port(ends[1])}"]
            via = [short(getattr(v, "path", None) or port(v)) for v in getattr(part, "_via", ())]
            if via:
                bits.append("through " + ", ".join(via))
            pe = getattr(part, "_pe", None)
            if pe:
                bits.append(f"its green-yellow core from {port(pe[0])} to {port(pe[1])}")
            lines.append(f"{n}. {head} ({'; '.join(bits)})")
            n += 1
        for name, part in sheaths:
            clips = [short(getattr(c, "path", "?")) for c in getattr(part, "_clips", ())]
            lines.append(f"{n}. {name} (a sleeve over the cables it bundles, at {' to '.join(clips)}: slide it on "
                         f"before their second ends are landed)")
            n += 1
        lines.append("")
    return lines


class HarnessPack(KitPack):
    """The wiring's `KitPack` of the build `result`."""

    def __init__(self, result):
        self.result, self.root = result, result.built
        self.power = self.wiring = self.cut_text = ""  # what `write` and `cut_list` wrote

    @cached_property
    def records(self) -> tuple[dict, list]:
        """`cables_ok`'s records (`harness._records`), none where the build ran no checks."""
        return _records(self.result) if getattr(self.result, "checks", None) else ({}, [])

    def purchase(self, part) -> Purchase | None:
        if has(part, "sheath"):  # sheaths spec §1: its cables are listed, its ties are its clips' rows
            return None
        spec = str(getattr(optional(part, "spec"), "name", type(part).__name__))
        rec = self.records[0].get(part.path)
        if rec is None:
            return Purchase(f"{spec} cable", "each", 1.0, "length unread: the build ran no checks", FabGap(
                part.path.removeprefix(self.root.part.path + "."),
                f"{spec} cable: its length is read from cables_ok's record, and this build ran no checks",
                "build with checks (aicad build FILE), then export"))
        given = rec["given"].value
        if given != "":
            return Purchase(f"{spec} cable {getattr(given, 'value', given):g}mm", "each", 1.0, "given length, not cut")
        return Purchase(f"{spec} cable", "m", (rec["cut"].value.value + rec["band"].value.value) / 1000,
                        "metres: each cut plus its A-620 band")

    def bom(self) -> list:
        """The landings' link wires and twin ferrules, group "wiring"."""
        from aicad.kits.wiring.wiring_tables import sundries
        from aicad.fab.bom import WIRING_GROUP, Row
        from aicad.kits.wiring.nets import nets_for

        return [Row("", kind, name, qty, "each", "none", "", "cut to length" if kind == "stock" else "", "", where,
                    src, note, group=WIRING_GROUP)
                for kind, name, qty, where, src, note in sundries(nets_for(self.root.part))]

    def cuts(self) -> tuple:
        from aicad.kits.wiring.cables import model_cables

        return contacts(model_cables(self.root.part), self.records[0])

    def cut_list(self, row_of: dict) -> str:
        """The harness's cut list as `--format cables` writes it, its cable rows given the BOM id of their stock row;
        "" where the build has no cables or ran no checks."""
        records, chains = self.records
        if not records:
            return ""
        text = cut_list(self.root.part.path, records, chains, _warnings(self.result), _clips(self.result))
        out, table = [], False
        for line in text.split("\n"):
            cells = line.split("\t")
            if cells[0] == "cable" and len(cells) > 1 and cells[1] == "spec":
                out.append("id\t" + line)
                table = True
            elif table and line and not line.startswith("#") and cells[0] in records:
                row = row_of.get(cells[0])
                out.append(("" if row is None else row.id) + "\t" + line)
            else:
                table = table and bool(line)
                out.append(line)
        self.cut_text = "\n".join(out)
        return self.cut_text

    def notes(self) -> dict:
        return adjusted_notes(self.result)

    def unheld(self) -> dict:
        gaps = {g.where: g for g in seek_only_gaps(self.result)}
        return {path: Unheld(note, gaps[path]) for path, note in seek_only_notes(self.result).items()}

    def steps(self, plans: list, row_of: dict, first: int) -> list:
        return steps(plans, row_of, self.root, first)

    def write(self, folder, write) -> None:
        from aicad.drawing.kernel.drawing_export import DIR
        from aicad.kits.wiring.kernel.drawing_wiring import write_wiring

        self.power = _power(self.result, self.root.part.path)  # W3: the supplies electrics_ok checks and their loads
        if self.power:
            write(folder / POWER_FILE, self.power.encode())
        self.wiring = wiring_text(self.result)  # W5: each core on its pins, each part's terminals
        if self.wiring:
            write(folder / WIRING_FILE, self.wiring.encode())
        write_wiring(self.result, folder / DIR, formats=("svg", "pdf"), keep_going=True)

    def gaps(self) -> list:
        return electrics_gaps(self.result)

    def readme(self) -> tuple:
        rows = []
        if self.power:
            rows.append((POWER_FILE, "the power table: each supply with its draw, derated rating and margin, and its "
                                     "loads with their volts, amps and sources" if "\nsupply\t" in self.power else
                         "no power table: electrics_ok checks none of the supplies (the file's one line names them)"))
        if self.wiring:
            rows.append((WIRING_FILE, "the wiring to the pin: per cable each core's colour, its pin at each end, its "
                                      "terminals, how it was landed (matched or declared) and the rule; its bridges, "
                                      "spares and the pins left open; then per part each pin with what lands there and "
                                      "where it comes from"))
        return rows, ["cables: `cuts.tsv` and `cuts.md` carry W1's cable cut list with BOM ids; the harness is `aicad "
                      "export FILE --format cables`" if self.cut_text.strip() else
                      "no cables in this model: no cable block in cuts"]


def pack_of(result) -> HarnessPack:
    return HarnessPack(result)
