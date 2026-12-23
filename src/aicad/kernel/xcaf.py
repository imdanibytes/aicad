"""The fab pack's assembly STEP (F1 spec §2.2, plan Task 5): a built tree written through XCAF
(`STEPCAFControl_Writer`), and read back (`STEPCAFControl_Reader`), which is its test.

- a product per sub-assembly and per part definition: parts of one class, one BOM name and congruent bodies in their
  own frames (`export._same_body`) share a product, so 12 carriages are 12 instances of one product;
- an instance per placement, named by its path, its location relative to its parent assembly;
- each part product named `<id> <designation>` (from the BOM's rows, `names`), each assembly `<Class> <short path>`;
- a colour per process (`process_colours()`), or the part's own `colour` (`aicad.colour`), in sRGB both ways (`Quantity_TOC_RGB`
  is linear).

The file's bytes depend only on the tree: a fixed header time stamp, the NAUO ids numbered again (OCCT-065,
`aicad.fab.canon.renumber_nauo`) and the colour block written canonically (OCCT-066, `canonical_tail`).
OCP 8.0.1 has no `TDF_LabelSequence` and binds `ColorTool.GetColor` for a shape only (OCCT-068), and a compound
product's colour reads back on its solids (OCCT-067, `_colour_leaves`).

M6c (spec §4): `export --format step` of an assembly writes this structure too, `names` None: a part product per
class and congruent body, named `<Class> <first instance path>`, a product per alike sub-assembly (its components
named relative to it), and the tree placed in the export root's world frame (`plain_step`). A part's plain STEP stays the flat `export._step`.

Kernel: every OCP call of the fab pack's STEP is here. It reads the build and changes nothing in it."""
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

from OCP.APIHeaderSection import APIHeaderSection_MakeHeader
from OCP.gp import gp_Pnt, gp_Trsf
from OCP.IFSelect import IFSelect_RetDone
from OCP.OCP.collections import (
    Sequence_TDF_Label,  # OCP 8.0.1: no OCP.TDF.TDF_LabelSequence (OCCT-068)
)
from OCP.Quantity import Quantity_Color, Quantity_TOC_sRGB
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs
from OCP.TCollection import (
    TCollection_AsciiString,
    TCollection_ExtendedString,
    TCollection_HAsciiString,
)
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_COMPOUND, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_ColorSurf, XCAFDoc_DocumentTool

from aicad.colour import colour_of, parse as parse_colour
from aicad.fab.canon import canonical_tail, renumber_nauo, share_values
from aicad.fab.step_count import OWN_BODY, joined, relative
from aicad.kernel import pmi
from aicad.kernel.export import (
    STEP_TIME_STAMP,
    ExportFailed,
    _same_body,
    _scratch,
    _step_settings,
    _with_marks,
    _write,
)
from aicad.kernel.occt_errors import OCCT_ERRORS
from aicad.kernel.step_body import unwritten, writable
from aicad.process import in_house_process, processes
from aicad.timing import timed
from aicad.kernel.common import quiet, short_path as _short

# mm (Precision::Confusion): how far two sub-assemblies' component locations may differ and still be one product
SHARE_TOLERANCE = 1e-7

def process_colours() -> dict:
    """Decision 15: machined steel blue, printed orange, bought grey (each process's `colour`, `aicad.process`), a
    part made in-house (`"self"`) as the process that makes it (`Process.in_house`: a milled one; with none, a bought
    one's), cables black: by process kind, as the registry stands."""
    every = processes()
    made = in_house_process() or every["none"]
    return {**{kind: p.colour for kind, p in every.items()}, "self": made.colour, "cable": "#202020"}


@dataclass(frozen=True)
class XcafStats:
    """What `write_xcaf` wrote: part products, assembly products, instances (the NAUOs written), `shared` (each part
    product with more than one instance in the tree, `(name, instances)`, in tree order), the seconds it took, and
    `placed`: the part instances in the tree the file describes (each leaf and each own body once, however many
    NAUOs a shared sub-assembly saves)."""

    products: int
    assemblies: int
    instances: int
    shared: tuple[tuple[str, int], ...]
    seconds: float
    placed: int = 0


@dataclass
class Tree:
    """A read-back node: `name` the instance's (the root's product name at the root), `product` its product's name,
    `location` relative to its parent and `world` composed to the root, `colour` a part product's `#RRGGBB` (None for
    an assembly or none read), `children` its instances in file order."""

    name: str
    product: str
    location: gp_Trsf
    children: list["Tree"] = field(default_factory=list)
    world: gp_Trsf = field(default_factory=gp_Trsf)
    colour: str | None = None
    assembly: bool = False

    def walk(self):
        """This node and every node below it, depth-first in file order."""
        yield self
        for c in self.children:
            yield from c.walk()


def _rgb(hex_colour: str) -> tuple[float, float, float]:
    h = hex_colour.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _hex(colour: Quantity_Color) -> str:
    r, g, b = colour.Values(Quantity_TOC_sRGB)
    return "#" + "".join(f"{min(255, max(0, round(v * 255))):02X}" for v in (r, g, b))


def _name(label, text: str) -> None:
    """Name `label` `text`, read as UTF-8 (without `True` each byte of a non-ASCII name became its own
    character, and the file held `GerÃ¤t` for `Gerät`)."""
    TDataStd_Name.Set_s(label, TCollection_ExtendedString(text, True))


def _relative(parent, child) -> gp_Trsf:
    """`child`'s placement relative to `parent`'s (both map their own frame to the root's)."""
    pw = parent.placement if parent.placement is not None else gp_Trsf()
    cw = child.placement if child.placement is not None else gp_Trsf()
    return pw.Inverted().Multiplied(cw)


def _process(part, profile) -> str:
    from aicad.cables.kernel.solve import is_wiring
    from aicad.process import process_of

    if is_wiring(part):  # a sheath drawn as the cables it holds
        return "cable"
    return process_of(part, profile).value


def build_doc(root, names: dict[str, str] | None, profile):
    """`(document, stats, marks)`: `root`'s tree as an XCAF document, `marks` every size, datum and tolerance put on its
    parts (`kernel.pmi`), in order. Reads the build; changes nothing in it.

    `names` None (the plain STEP, M6c): parts of one class, one effective process (so one colour) and congruent
    bodies share a product named by the first one's class and path (`Screw machine.screws[0]`), assemblies are named
    by class and full path, and the root's own placement is kept on its components, so the file is in the world frame
    the flat export writes. Alike sub-assemblies share one product too (`_plain_sub`): eight carriages are eight
    NAUOs of one `Carriage machine.carriages[0]`, whose components are named relative to it (`.block`,
    `.screws[2]`, `(own body)`), which `read_back` and `step_count` join to the instance's name (`joined`).

    A part with children is an assembly whose own body is a component, its product named ` (own body)` after its
    name, and placed at an identity `TopLoc_Location(gp_Trsf())`, never the empty `TopLoc_Location()` (OCCT-081: two
    components of one product at the empty location, in two assemblies, are one shape to the writer, which names one
    NAUO with the other's name and leaves the second unnamed)."""
    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    XCAFApp_Application.GetApplication_s().InitDocument(doc)
    shapes = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    colours = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    shapes.SetAutoNaming_s(False)  # the names are only those set here (study pitfall 9)
    defs: list = []  # [built, product name, label, instances, own body, process, colour, marks]: one product per part definition
    subs: list = []  # [class, components, label]: the plain STEP's sub-assembly products (`plain_sub`)
    count = {"assemblies": 0, "instances": 0}
    hues = process_colours()

    def product_of(b, own=False):
        """The part product of `b`'s body (`own`: a part with children's own body)."""
        process, given = _process(b.part, profile), None if names is None else names.get(b.part.path)
        painted = colour_of(b.part)
        hue = parse_colour(painted)[1] if painted is not None else hues.get(process, hues["none"])
        name = given or f"{type(b.part).__name__} {b.part.path if names is None else _short(root, b.part.path)}"
        if own and not given:  # a default name is its assembly's too: tell them apart
            name += " (own body)"
        marks = pmi.marks_of(b)
        for d in defs:
            if type(d[0].part) is not type(b.part):
                continue
            # the fab pack groups by BOM name (its colour in it); the plain STEP by process and part colour (one
            # colour) and own body or not
            alike = d[1] == name if names is not None else (d[4], d[5], d[6]) == (own, process, hue)
            if alike and d[7] == marks and _same_body(d[0], b):  # (tolerances of its own make a part its own product)
                d[3] += 1
                return d[2]
        # a copy: the STEP writer clears the faces' `Checked` flags of what it writes, and a part's body may be
        # shared by every instance of its key (M6c Task 3b); the document holds its own
        body = writable(b.local_body.shape)
        label = shapes.AddShape(pmi.unplaced(body) if marks else body, False, False)
        _name(label, name)
        rgb = _rgb(hue)
        colours.SetColor(label, Quantity_Color(*rgb, Quantity_TOC_sRGB), XCAFDoc_ColorGen)
        pmi.put(doc, label, marks)
        defs.append([b, name, label, 1, own, process, hue, marks])
        return label

    def plain_sub(b):
        """`b`'s product in the plain STEP, below its root: its components first (its own body, then each child's
        product), each `(name relative to b, product, location relative to b)`; then the product of an earlier
        sub-assembly of `b`'s class with the same components (the same names, the same products, so congruent
        bodies by `_same_body`, at locations within `SHARE_TOLERANCE`), else a new one. A child whose path is not
        under `b`'s keeps its full name and `b` its own product."""
        here, parts = b.part.path, []
        if b.local_body is not None:  # a part with children: its own body at its origin (OCCT-081)
            parts.append((OWN_BODY, product_of(b, own=True), gp_Trsf()))
        for child in b.children.values():
            if child.part.kind == "tool":
                continue
            if child.children:
                sub = plain_sub(child)
            elif child.local_body is not None:
                sub = product_of(child)
            else:
                continue
            path = child.part.path
            parts.append((path[len(here):] if path.startswith(here + ".") else path, sub, _relative(b, child)))
        shareable = all(relative(name) for name, _, _ in parts)
        for cls, theirs, label in subs if shareable else ():
            if cls is type(b.part) and len(theirs) == len(parts) and all(
                    n == m and p.IsEqual(q) and trsf_err(t, u) <= SHARE_TOLERANCE
                    for (n, p, t), (m, q, u) in zip(theirs, parts)):
                return label
        label = shapes.NewShape()
        _name(label, f"{type(b.part).__name__} {here}")
        count["assemblies"] += 1
        for name, sub, trsf in parts:
            component = shapes.AddComponent(label, sub, TopLoc_Location(trsf))
            _name(component, name)
            count["instances"] += 1
        if shareable:
            subs.append((type(b.part), parts, label))
        return label

    def assembly_of(b, outer=None):
        """`b`'s assembly product; `outer` (the plain STEP's root) is put before each component's location."""
        label = shapes.NewShape()
        _name(label, f"{type(b.part).__name__} {b.part.path if names is None else _short(root, b.part.path)}")
        count["assemblies"] += 1

        def at(trsf):
            return TopLoc_Location(trsf if outer is None else outer.Multiplied(trsf))

        if b.local_body is not None:  # a part with children: its own body is a component at its origin (OCCT-081)
            own = shapes.AddComponent(label, product_of(b, own=True), at(gp_Trsf()))
            _name(own, f"{b.part.path} (own body)")
            count["instances"] += 1
        for child in b.children.values():
            if child.part.kind == "tool":  # a cutter is no part of the machine (the flat export leaves it out too)
                continue
            if child.children:
                sub = assembly_of(child) if names is not None else plain_sub(child)
            elif child.local_body is not None:
                sub = product_of(child)
            else:
                continue
            component = shapes.AddComponent(label, sub, at(_relative(b, child)))
            _name(component, child.part.path)
            count["instances"] += 1
        return label

    assembly_of(root, root.placement if names is None and root.placement is not None else None)
    shapes.UpdateAssemblies()
    shared = tuple((d[1], d[3]) for d in defs if d[3] > 1)
    return doc, (len(defs), count["assemblies"], count["instances"], shared, sum(d[3] for d in defs)), \
        [m for d in defs for m in d[7]]


_FIX_WRITE = ("fix: export each part alone (aicad export FILE --part <path> --format step) to find the part whose "
              "shape the kernel cannot write, and report it as an OCCT issue with this model "
              "(docs/occt-issues.md)")
_FIX_READ = ("fix: open the file in another STEP reader to see whether it or the kernel's reader is wrong, and report "
             "it as an OCCT issue with this file (docs/occt-issues.md)")


def _write_doc(doc, name: str, marks: list = ()) -> str:
    """The STEP text of `doc`, its header named `name` with the fixed time stamp, its NAUOs numbered again and its
    colour block canonical."""
    with quiet(), _step_settings(marks):
        writer = STEPCAFControl_Writer()
        writer.SetDimTolMode(bool(marks))
        writer.SetNameMode(True)
        writer.SetColorMode(True)
        if not writer.Transfer(doc, STEPControl_AsIs):
            raise ExportFailed(f"{name}: the kernel could not transfer the assembly to STEP; {_FIX_WRITE}")
        header = APIHeaderSection_MakeHeader(writer.ChangeWriter().Model())
        header.SetName(TCollection_HAsciiString(name))
        header.SetTimeStamp(TCollection_HAsciiString(STEP_TIME_STAMP))
        file = _scratch(".step")
        try:
            if writer.Write(file) != IFSelect_RetDone:
                raise ExportFailed(f"{name}: STEPCAFControl_Writer failed to write the assembly STEP; {_FIX_WRITE}")
            text = Path(file).read_bytes().decode("latin-1")
        finally:
            os.unlink(file)
    if wrong := unwritten(text, [shape for _, shape in pmi.bodies(doc)]):
        raise ExportFailed(f"{name}: {wrong}; {_FIX_WRITE}")
    return canonical_tail(renumber_nauo(_with_marks(name, text, marks)))


def xcaf_bytes(root, names: dict[str, str] | None, profile) -> tuple[bytes, XcafStats]:
    """`(data, stats)`: `root`'s tree (a `Built`) as an XCAF assembly STEP (`build_doc`, `names` as there). A kernel
    failure is `export-failed` naming the file."""
    started = time.perf_counter()
    name = f"{root.part.path}.step"
    try:
        doc, (products, assemblies, instances, shared, placed), marks = build_doc(root, names, profile)
        text = _write_doc(doc, name, marks)
    except OCCT_ERRORS as err:
        raise ExportFailed(f"{name}: the kernel failed to write the assembly STEP ({err}); {_FIX_WRITE}") from None
    if names is None:  # the plain STEP (M6c): its repeated points, directions and 2D contexts written once
        text = share_values(text)
    return text.encode("latin-1"), XcafStats(products, assemblies, instances, shared, time.perf_counter() - started,
                                             placed)


def write_xcaf(root, names: dict[str, str] | None, path, profile) -> XcafStats:
    """Write `root`'s tree (a `Built`) to `path` as an XCAF assembly STEP; `names` maps each part's path to its
    product name, `<id> <designation>` (the fab pack), or is None (the plain STEP: `build_doc`). A kernel failure is
    `export-failed` naming the file."""
    data, stats = xcaf_bytes(root, names, profile)
    _write(Path(path), data)
    return stats


@timed("export.step.xcaf")
def plain_step(root, profile) -> tuple[bytes, XcafStats]:
    """The plain `--format step` of an assembly (M6c spec §4): `xcaf_bytes` with products named by class and first
    instance path, in the world frame."""
    return xcaf_bytes(root, None, profile)


def _label_name(label) -> str:
    attr = TDataStd_Name()
    if label.IsAttribute(TDataStd_Name.GetID_s()) and label.FindAttribute(TDataStd_Name.GetID_s(), attr):
        return TCollection_AsciiString(attr.Get()).ToCString()
    return ""


def _colour_of(colours, shape) -> str | None:
    c = Quantity_Color()
    if colours.GetColor(shape, XCAFDoc_ColorGen, c) or colours.GetColor(shape, XCAFDoc_ColorSurf, c):
        return _hex(c)
    return None


def _colour_leaves(colours, shape) -> str | None:
    """A part product's colour, by its shape (OCCT-068: the label overload is unbound). A compound's (a cable's) is
    read back on its solids, never on the compound (OCCT-067, aicad-level): their one colour, where they agree."""
    own = _colour_of(colours, shape)
    if own is not None or shape.ShapeType() != TopAbs_COMPOUND:
        return own
    found, explorer = set(), TopExp_Explorer(shape, TopAbs_SOLID)
    while explorer.More():
        found.add(_colour_of(colours, explorer.Current()))
        explorer.Next()
    return found.pop() if len(found) == 1 else None


def read_back(path) -> Tree:
    """The tree of the XCAF STEP at `path` (`STEPCAFControl_Reader`): its root, each instance's name, product,
    location, world placement and colour. An instance in a sub-assembly named relative to it (the plain STEP names a
    sub-assembly's components so, as one product may stand for several) is named by its parent instance's name and
    its own (`step_count.joined`: `machine.carriages[3]` and `.screws[2]`: `machine.carriages[3].screws[2]`), so a
    leaf under a shared sub-assembly reads back by its path in the build. A file it cannot read is
    `export-failed`."""
    try:
        found = pmi.read(path)
        if found is None:
            raise ExportFailed(f"{path}: STEPCAFControl_Reader could not read the assembly STEP; {_FIX_READ}")
        doc, reader = found
        shapes = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
        colours = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
        free = Sequence_TDF_Label()
        shapes.GetFreeShapes(free)
        if free.Length() != 1:
            raise ExportFailed(f"{path}: {free.Length()} root shapes read back, not one; {_FIX_READ}")

        def walk(node: Tree, label, top: bool) -> None:
            components = Sequence_TDF_Label()
            shapes.GetComponents_s(label, components, False)
            for i in range(1, components.Length() + 1):
                c = components.Value(i)
                ref = TDF_Label()
                shapes.GetReferredShape_s(c, ref)
                loc = shapes.GetLocation_s(c).Transformation()
                assembly = shapes.IsAssembly_s(ref)
                name = _label_name(c)
                if not top:  # a sub-assembly's component may be named relative to it
                    name = joined(node.name, name)
                child = Tree(name, _label_name(ref), loc, [], node.world.Multiplied(loc),
                             None if assembly else _colour_leaves(colours, shapes.GetShape_s(ref)), assembly)
                node.children.append(child)
                if assembly:
                    walk(child, ref, False)

        top = free.Value(1)
        tree = Tree(_label_name(top), _label_name(top), gp_Trsf(), assembly=True)
        walk(tree, top, True)
        return tree
    except OCCT_ERRORS as err:
        raise ExportFailed(f"{path}: the kernel failed to read the assembly STEP ({err}); {_FIX_READ}") from None


def trsf_err(a: gp_Trsf | None, b: gp_Trsf | None) -> float:
    """The largest distance, in mm, between where `a` and `b` (None: the identity) put the origin and a point 100mm
    along each axis."""
    a = a if a is not None else gp_Trsf()
    b = b if b is not None else gp_Trsf()
    return max(gp_Pnt(*p).Transformed(a).Distance(gp_Pnt(*p).Transformed(b))
               for p in ((0, 0, 0), (100, 0, 0), (0, 100, 0), (0, 0, 100)))
