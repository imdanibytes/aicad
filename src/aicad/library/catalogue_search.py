"""Searching every catalogue: the catalog's own items (`aicad.catalog`), the bought-in parts', cables', clips' and
electrics' (`aicad.parts`, `aicad.cables`, `aicad.electrics`) and each kit's rows (`Kit.rows`). It sits above them
all, so `aicad.catalog` stays a leaf that those packages build on (the design audit's layering). Pure Python: never imports OCP or `aicad.kernel`."""
import re

from aicad.catalog import FLAT_WORDS, ITEMS, Bolt, import_name
from aicad.cables.catalogue import ITEMS as CABLES_AND_TERMINALS
from aicad.cables.clip_catalogue import ITEMS as CLIPS_AND_TIES
from aicad.electrics.device_sockets import ITEMS as SOCKETS
from aicad.kit import every_kit, function, kits, per_registry
from aicad.parts.clinch_data import ITEMS as CLINCH
from aicad.parts.data import HAND_SOCKETS, RATCHETS
from aicad.parts.data import ITEMS as TOOLS
from aicad.parts.fastener_data import ITEMS as FASTENERS
from aicad.parts.foot_data import ITEMS as FEET
from aicad.parts.gearbox_data import ITEMS as GEARBOX  # hardware spec §5: circlips, seals, shims, plugs
from aicad.parts.pin_data import ITEMS as PINS
from aicad.parts.plastic_screw_data import ITEMS as PLASTIC_SCREWS
from aicad import fastener


def kit_rows(rank: str | None = None) -> list[tuple[str, object]]:
    """`(kit module, row)` for each row a registered kit sells (`Kit.rows`, open core O5), in the kits' load order;
    with `rank`, only the kits' of that rank (`Kit.rank`: "parts" or "wiring")."""
    return [(kit.module, item) for kit in kits() if rank in (None, kit.rank) for name in kit.rows
            for item in function(name)]


def all_items() -> list[object]:
    """`loaded_items`, with every installed kit loaded."""
    every_kit()
    return loaded_items()


def loaded_items() -> list[object]:
    """The catalog's items as far as the loaded kits give them (every row a design holds is among them): the
    catalog's own, then the rows of each kit of `Kit.rank` "parts" (the mech kit's motion parts, the cnc kit's frame, head, boards and drag chains), then the core's tools that reach a screw, feet, cables, clips and
    sockets, then the rows of each kit of rank "wiring" (the devices kit's switches, supplies, drivers and mains
    side), then the rest of the core's (fasteners, pins, clinch nuts, plastics screws and gearbox hardware), and last
    the socket wrenches (#49: after the sockets a cable ends at, which "socket" means first). The order
    is a query's ranking (`lookup`): a machine's parts (a motor, a spindle, a board) before what wires or fixes them
    (a driver, a governor, a cable), as when they were all aicad.parts'."""
    wrenches = {id(v) for v in (*HAND_SOCKETS.values(), *RATCHETS.values())}
    return [*ITEMS, *(item for _, item in kit_rows("parts")), *(t for t in TOOLS if id(t) not in wrenches), *FEET, *CABLES_AND_TERMINALS, *CLIPS_AND_TIES,
            *SOCKETS, *(item for _, item in kit_rows("wiring")), *FASTENERS, *PINS, *CLINCH, *PLASTIC_SCREWS,
            *GEARBOX, *HAND_SOCKETS.values(), *RATCHETS.values()]


@per_registry
def _row_modules() -> dict:
    """id(row) -> (row, its kit's module), for every kit's row (the first kit's wins)."""
    return {id(row): (row, module) for module, row in reversed(kit_rows())}


def module_of(item) -> str:
    """The module a bought-in row is imported from: its kit's (`Kit.rows`), else `aicad.parts`."""
    found = _row_modules().get(id(item))
    return found[1] if found is not None and found[0] is item else "aicad.parts"


def rows(kind: str) -> dict:
    """`{name: row}` of the catalog's rows of `kind` (`"power_supply"`, `"stepper_driver"`, `"limit_switch"`), in
    the catalog's order: how the core reads a kit's rows (the devices kit's) without importing the kit."""
    return {i.name: i for i in all_items() if i.kind == kind}


# words naming hardware no screw, nut or washer table makes (its own rows answer, or none do)
NOT_MADE = {"wood", "heatset", "heat", "insert", "inserts", "standoff", "clinch", "pem", "rivet", "rivets", "shoulder",
            "chicago", "tnut", "ejot", "pt", "lead", "ball", "plug", "panel", "pin", "dowel", "sleeve", "spacer"}


def _made(query: str):
    """The fastener `aicad.fastener` makes for a designation (`"m8 nyloc"`, `"ISO 4017 M10"`, `"1/4-20 jam nut"`),
    or None when the query reads as none."""

    if not re.search(r"(?i)(?<![a-z0-9_])m\d|#\d|\d/\d|(?<![a-z0-9_])\d+-\d", query):
        return None  # no size a designation writes (M8, #10, 1/4, 6-32): a row's name ("D_SHAFT_6")
    if set(re.split(r"[^a-z]+", query.lower())) & NOT_MADE:
        return None  # a kind the tables do not make ("#2 wood screw", "m3 heatset")
    if re.search(r"(?i)stud|" + "|".join(t.replace(" ", r"[\s-]*") for t in fastener.STUDS), query):
        try:  # #64.2: a stud (DIN 835) by its designation
            return fastener.parse_stud(query)[0]
        except fastener.FastenerError:
            return None
    try:
        spec, _ = fastener.parse(query)
    except fastener.FastenerError:
        return None
    return spec


def _names_standard(query: str) -> bool:
    try:
        return fastener.read(query).family is not None
    except fastener.FastenerError:
        return False


def _names_more(query: str) -> bool:
    """Whether `query` names more than a size ("6-32 button", not "#6-32"): a head, a drive or a standard."""
    try:
        return bool(fastener.read(query).words)
    except fastener.FastenerError:
        return False


def lookup(query: str, items: list | None = None) -> list[object]:
    """Items (`items`; None: every installed kit's) whose name, import name, kind or aliases match `query`,
    case-insensitively: either the whole query is a substring, or every
    whitespace-separated word in it is (so `"m3 heat"` finds `M3_HEATSET`,
    and `"m4 nut"` the M4 bolt, which carries its nut's dimensions). A
    leading `#` on a word is the US gauge mark: `"#6-32"` finds `6-32`, as
    `UNC6_32` does (and `UNC1_4_20` the camera screw `1/4-20`). A battery
    contact's query words also match its own `words` (its cell, maker and
    style), each whole: `"aa spring"` finds the AA spring contacts, not
    the AAA one, `"d contact"` the D contacts and `"c contact"` the C
    ones (a one-letter word, like a bare number, is whole for an item
    with its own words). A wood screw's own words are
    its gauge and head: `"#8 wood screw"` finds `WOOD_8` and `WOOD_8_PAN`,
    `"8 pan"` the pan head. A flat-head bolt (`M3_FLAT`) is found only when a query word names its head (`flat`,
    `countersunk`, `csk`, `10642`): `"m3"` stays the socket head. A query that names a standard (`"ISO 4017 M10"`) or
    finds no row (`"m8 nyloc"`, `"m14 flange nut"`) and reads as a fastener's designation finds the fastener
    `aicad.fastener` makes for it, first. A shaft's own words are `d` for a D-shaft
    (`"d shaft"`), a panel part's its `also` (`"jack"`). A bought-in part (`aicad.parts`, D1) is found by its name or
    import name (a query word a substring of them), or by its kind and aliases as whole words (`"screw"` is a lead
    screw, not a screwdriver; `"lm8uu bearing"`, `"mgn12 rail"`, `"hex key 2.5"`), its kind also as the catalogue
    prints it (`"drag_chain"`, `"drag_chain r48"`); a query that is another kind's name alone (its `not_alone`: `"tie"`)
    does not find it by its name (`TIE_SLOT` is a clip: `"tie slot"` finds it)."""
    words = [w.lstrip("#") for w in query.strip().lower().split()]
    q = " ".join(words)
    results = []
    for item in all_items() if items is None else items:
        if getattr(item, "head", None) == "flat" and not any(f in w for w in words for f in FLAT_WORDS):
            continue  # M6a: a flat head is found by naming its head; a bare size or "bolt" means the socket head
        # `M2_5` is also found as "m2.5"
        # D1: a bought-in part is found by its name or import name (a query word a substring of them, as ever), and
        # by its kind and aliases as whole words: "screw" finds the lead screws, not the screwdrivers; "bearing" the
        # LM, ball and housed bearings; "lm8uu bearing" and "mgn12 rail" name a size and a kind
        bought = getattr(item, "bought_in", False)
        if bought:
            named = " ".join((item.name, item.name.replace("_", "."), item.import_name or "")).lower()
            kind_words = " ".join((item.kind.replace("_", " "), *item.aliases)).lower()
            haystack = f"{named} {kind_words}"
        else:
            named = haystack = " ".join((item.kind, item.name, item.name.replace("_", "."), import_name(item) or "",
                                         *item.aliases)).lower()
            kind_words = ""
        # an item's own `words` (a contact's cell, "AA") match whole, so "aa" is not "aaa"; and an item with own words
        # takes a bare number whole too, a token of its haystack or one of its words ("#2" is not WOOD_12)
        own = {t for w in getattr(item, "words", ()) for t in w.lower().split()}
        tokens = set(re.split(r"[^a-z0-9.]+", haystack)) | own
        # a panel part takes bare numbers whole too, with or without words of its own ("8 pan" is not PANEL_M8)
        strict = bool(own) or item.kind == "panel_part"

        def short(w: str) -> bool:  # a bare number or one letter: never part of a longer word ("c" in "contact")
            return w.isdigit() or len(w) == 1

        def hit(w: str) -> bool:
            if strict and short(w):
                return w in tokens
            if bought and len(w) == 1:  # "d shaft" is the D-shaft, not ROD8 (a "d" in its name) as a "linear shaft"
                return w in tokens
            # quick fix 8: a kind as the catalogue prints it, "drag_chain", as well as spaced
            return w in named or w in own or (bought and (w == item.kind or w in set(re.split(r"[^a-z0-9.]+",
                                                                                             kind_words))))

        whole = q in named and not (strict and any(short(w) for w in words))  # "2 wood screw" in "wood_12 wood .."
        if bought and re.search(rf"(?<![a-z0-9]){re.escape(q)}(?![a-z0-9])", kind_words):
            whole = True  # an alias or kind phrase, whole words ("lead screw")
        if bought and q in getattr(item, "phrases", ()):
            whole = True  # a phrase matched only whole ("collet nut"; "nut" alone is a bolt's)
        if bought and q in getattr(item, "not_alone", ()):
            continue  # W2 fix: another kind's name alone ("tie") finds that kind, not a clip named for it (TIE_SLOT)
        needs = getattr(item, "needs", ())  # bought, or a thread-forming screw (hardware spec §5)
        if needs and not any(t in needs for w in words for t in re.split(r"[^a-z0-9]+", w)):
            continue  # hardware spec §2: pivot hardware is found by a word naming it ("m8 nyloc"); "m8" stays the bolt
        if whole or (words and all(hit(w) for w in words)):
            results.append(item)
    # W3 (a deviation from the plan, which asked for KIND_QUERIES' order): a narrow rule, not a general ranking. It
    # reorders only a one-word query that is an alias and one word of a multi-word kind; "controller" still lists the
    # boards before the speed controllers, and "key" the hex keys before the battery contacts (tests/test_electrics_rows.py
    # pins these orders so a later change is seen).
    # A kind that is named by the query ranks first: "driver" lists the stepper drivers (a kind of two words, one
    # of them the query) before the screwdrivers, whose alias it also is; then (W3 fix 5, fix 2's re-review n5) an
    # item whose own phrase is the whole query: "inductive sensor" lists the inductive rows before the kind's levers;
    # the order is otherwise the catalogue's
    made = _made(query)
    bolts = [r for r in results if isinstance(r, Bolt)]
    other_head = isinstance(made, Bolt) and bool(bolts) and _names_more(query) and all(
        r.head != made.head for r in bolts)
    if made is not None and all(r.name != made.name for r in results) and (
            not results or other_head or _names_standard(query)):
        results.insert(0, made)  # the fasteners spec: any standard nut, bolt or washer, made for the query
    return sorted(results, key=lambda i: (0 if getattr(i, "bought_in", False) and len(q.split()) == 1 and q in
                                          i.aliases and q in i.kind.split("_") and len(i.kind.split("_")) > 1 else 1,
                                          0 if getattr(i, "bought_in", False) and q in getattr(i, "phrases", ())
                                          else 1))
