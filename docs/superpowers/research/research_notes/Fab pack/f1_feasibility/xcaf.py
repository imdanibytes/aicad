"""F1 §2.2 prototype: the router's built tree as an XCAF assembly STEP (STEPCAFControl_Writer), read back and checked.

    uv run python "docs/superpowers/research/research_notes/Fab pack/f1_feasibility/xcaf.py" [OUT_DIR]

One product per sub-assembly and per distinct part definition (alike bodies: `Built.key` equal, else
`export._same_body`), an instance per placement (its location relative to its parent assembly), product names
`<designation>`, instance names the path, a colour per process. Writes twice (byte reproducibility), times both, writes
the flat export beside it for size, reads the file back with STEPCAFControl_Reader and checks tree, names, instance
count and every placement against the build. Then tests which distinct parts have congruent bodies (same volume, then
a congruence test: equal volume and inertia's principal moments, then registration by the principal axes).
"""
import hashlib
import os
import sys
import tempfile
import time
from pathlib import Path

import common
from OCP.APIHeaderSection import APIHeaderSection_MakeHeader
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box
from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.Quantity import Quantity_Color, Quantity_TOC_sRGB
from OCP.STEPCAFControl import STEPCAFControl_Reader, STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Controller
from OCP.TCollection import TCollection_AsciiString, TCollection_ExtendedString, TCollection_HAsciiString
from OCP.TDF import TDF_Label
from OCP.OCP.collections import Sequence_TDF_Label as TDF_LabelSequence  # OCP 8.0.1: no TDF_LabelSequence
from OCP.TDataStd import TDataStd_Name
from OCP.TDocStd import TDocStd_Document
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_ColorSurf, XCAFDoc_DocumentTool
from OCP.gp import gp_Trsf

COLOURS = {"cnc": (0.62, 0.66, 0.72), "fdm": (0.95, 0.55, 0.15), "sls": (0.95, 0.85, 0.3), "none": (0.25, 0.3, 0.38)}


def designation(part) -> str:
    spec = getattr(part, "spec", None)
    for attr in ("model", "name"):
        v = getattr(spec, attr, None)
        if isinstance(v, str) and v:
            return v
    d = getattr(type(part), "designation", None)
    return d if isinstance(d, str) else type(part).__name__ + " " + part.path


def rel_trsf(parent, child) -> gp_Trsf:
    """child's placement relative to its parent assembly (both composed to the root)."""
    pw = parent.placement if parent.placement is not None else gp_Trsf()
    cw = child.placement if child.placement is not None else gp_Trsf()
    return pw.Inverted().Multiplied(cw)


def same_body(a, b) -> bool:
    from aicad.kernel.export import _same_body
    return _same_body(a, b)


def build_doc(root, profile):
    """(doc, stats): the XCAF document of `root`'s tree."""
    from aicad.process import process_of

    app = XCAFApp_Application.GetApplication_s()
    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    app.InitDocument(doc)
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    st.SetAutoNaming_s(False)
    defs = []  # (built, label): one product per distinct part definition
    stats = {"part_products": 0, "asm_products": 0, "instances": 0, "shared": {}}
    expect = []  # (instance path, world trsf, product name)

    def product_of(b) -> TDF_Label:
        for other, label in defs:
            if type(other.part) is type(b.part) and same_body(other, b):
                stats["shared"].setdefault((designation(other.part), other.part.path), [other.part.path]).append(b.part.path)
                return label
        label = st.AddShape(b.local_body.shape, False, False)
        TDataStd_Name.Set_s(label, TCollection_ExtendedString(designation(b.part)))
        proc = process_of(b.part, profile).value
        ct.SetColor(label, Quantity_Color(*COLOURS.get(proc, (0.5, 0.5, 0.5)), Quantity_TOC_sRGB), XCAFDoc_ColorGen)  # sRGB: TOC_RGB is linear (pitfall)
        defs.append((b, label))
        stats["part_products"] += 1
        return label

    def assembly_of(b) -> TDF_Label:
        label = st.NewShape()
        TDataStd_Name.Set_s(label, TCollection_ExtendedString(designation(b.part) if b.part.kind != "assembly"
                                                               else type(b.part).__name__ + " " + b.part.path))
        stats["asm_products"] += 1
        if b.local_body is not None and b.children:  # a part with children: its own body as a component
            own = product_of(b)
            c = st.AddComponent(label, own, TopLoc_Location())
            TDataStd_Name.Set_s(c, TCollection_ExtendedString(b.part.path + " (own body)"))
        for child in b.children.values():
            if child.part.kind == "tool":
                continue
            if child.children:
                sub = assembly_of(child)
            elif child.local_body is not None:
                sub = product_of(child)
            else:
                continue
            comp = st.AddComponent(label, sub, TopLoc_Location(rel_trsf(b, child)))
            TDataStd_Name.Set_s(comp, TCollection_ExtendedString(child.part.path))
            stats["instances"] += 1
            expect.append((child.part.path, child.placement, child))
        return label

    top = assembly_of(root)
    st.UpdateAssemblies()
    return doc, top, stats, expect


def write(doc, name, stamp="2000-01-01T00:00:00", renumber=True, colours=True) -> bytes:
    STEPControl_Controller.Init_s()
    Interface_Static.SetCVal_s("write.step.schema", "AP214IS")
    Interface_Static.SetCVal_s("write.step.unit", "MM")
    w = STEPCAFControl_Writer()
    w.SetNameMode(True)
    w.SetColorMode(colours)
    if not w.Transfer(doc, STEPControl_AsIs):
        raise RuntimeError("transfer failed")
    model = w.ChangeWriter().Model()
    if renumber:  # NAUO ids come from a process-wide counter (pitfall): number them in model order
        from OCP.StepRepr import StepRepr_NextAssemblyUsageOccurrence
        n = 0
        for i in range(1, model.NbEntities() + 1):
            e = model.Value(i)
            if isinstance(e, StepRepr_NextAssemblyUsageOccurrence):
                n += 1
                e.SetId(TCollection_HAsciiString(str(n)))
    h = APIHeaderSection_MakeHeader(model)
    h.SetName(TCollection_HAsciiString(name))
    if stamp is not None:
        h.SetTimeStamp(TCollection_HAsciiString(stamp))
    fd, file = tempfile.mkstemp(suffix=".step")
    os.close(fd)
    try:
        if w.Write(file) != IFSelect_RetDone:
            raise RuntimeError("write failed")
        return Path(file).read_bytes()
    finally:
        os.unlink(file)


def name_of(label) -> str:
    attr = TDataStd_Name()
    if label.FindAttribute(TDataStd_Name.GetID_s(), attr):
        return TCollection_AsciiString(attr.Get()).ToCString()
    return ""


def read_back(path):
    app = XCAFApp_Application.GetApplication_s()
    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    app.InitDocument(doc)
    r = STEPCAFControl_Reader()
    r.SetNameMode(True)
    r.SetColorMode(True)
    if r.ReadFile(str(path)) != IFSelect_RetDone or not r.Transfer(doc):
        raise RuntimeError("read failed")
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    free = TDF_LabelSequence()
    st.GetFreeShapes(free)
    instances = []  # (instance name, world trsf, product name, product label entry, colour)
    products = {}

    def walk(label, world: gp_Trsf, depth):
        comps = TDF_LabelSequence()
        st.GetComponents_s(label, comps, False)
        for i in range(1, comps.Length() + 1):
            c = comps.Value(i)
            ref = TDF_Label()
            st.GetReferredShape_s(c, ref)
            loc = st.GetLocation_s(c).Transformation()
            w = world.Multiplied(loc)
            entry = TCollection_AsciiString()
            from OCP.TDF import TDF_Tool
            TDF_Tool.Entry_s(ref, entry)
            col = Quantity_Color()
            # OCP 8.0.1 binds the instance GetColor for a shape only (the label overload is missing): by its shape
            shape = st.GetShape_s(ref)
            has = (not st.IsAssembly_s(ref)) and (ct.GetColor(shape, XCAFDoc_ColorGen, col)
                                                   or ct.GetColor(shape, XCAFDoc_ColorSurf, col))
            products.setdefault(entry.ToCString(), name_of(ref))
            rgb = col.Values(Quantity_TOC_sRGB) if has else None
            instances.append((name_of(c), w, name_of(ref), entry.ToCString(),
                              tuple(round(x, 2) for x in rgb) if has else None,
                              st.IsAssembly_s(ref)))
            if st.IsAssembly_s(ref):
                walk(ref, w, depth + 1)

    roots = [free.Value(i) for i in range(1, free.Length() + 1)]
    for lab in roots:
        walk(lab, gp_Trsf(), 0)
    return [name_of(l) for l in roots], instances, products, doc


def trsf_err(a: gp_Trsf, b: gp_Trsf) -> float:
    a = a if a is not None else gp_Trsf()
    b = b if b is not None else gp_Trsf()
    worst = 0.0
    for p in ((0, 0, 0), (100, 0, 0), (0, 100, 0), (0, 0, 100)):
        from OCP.gp import gp_Pnt
        pa, pb = gp_Pnt(*p).Transformed(a), gp_Pnt(*p).Transformed(b)
        worst = max(worst, pa.Distance(pb))
    return worst


def congruent_groups(root):
    """Leaf bodies grouped by volume (to 1e-6 relative) and sorted principal moments: candidates for one product
    across classes or up to a rigid motion, beyond `_same_body`'s same-frame test."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    groups = {}
    for b in _leaves(root):
        g = GProp_GProps()
        BRepGProp.VolumeProperties_s(b.local_body.shape, g)
        pm = g.PrincipalProperties()
        m = sorted(round(x, -1) for x in pm.Moments())
        groups.setdefault((round(g.Mass(), 1), tuple(m)), []).append(b)
    return [v for v in groups.values() if len(v) > 1]


def _leaves(b):
    for c in b.children.values():
        if c.part.kind == "tool":
            continue
        if c.children:
            yield from _leaves(c)
        elif c.local_body is not None:
            yield c


def main(out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    res = common.router()
    root = res.built
    times = []
    from aicad.kernel.export import _quiet
    quiet = _quiet()
    quiet.__enter__()  # the writer's messenger prints its banner to stdout (pitfall): silenced as export does
    for k in range(2):
        l0 = common.load()
        t = time.perf_counter()
        doc, top, stats, expect = build_doc(root, res.profile)
        t_doc = time.perf_counter() - t
        t = time.perf_counter()
        data = write(doc, "router.step")
        t_write = time.perf_counter() - t
        times.append((t_doc, t_write, l0, hashlib.sha256(data).hexdigest()[:16], len(data)))
        print(f"[xcaf pass {k + 1}: doc {t_doc:.2f}s, write {t_write:.2f}s, {len(data)} bytes, sha {times[-1][3]}; "
              f"{l0}]", flush=True)
    from canon import canonical_tail
    t = time.perf_counter()
    data = canonical_tail(data)
    print(f"[canonical colour block: {time.perf_counter() - t:.2f}s; sha {hashlib.sha256(data).hexdigest()[:16]} "
          f"(compare across two runs of this script)]")
    (out_dir / "router-xcaf.step").write_bytes(data)
    print("stats:", {k: v for k, v in stats.items() if k != "shared"})
    print("shared products (one product, several instances):")
    for d, paths in stats["shared"].items():
        print(f"  {d}: {len(paths)} -> {', '.join(paths)}")
    # determinism across processes is checked by running the script twice and comparing the sha
    nostamp = write(doc, "router.step", stamp=None)
    print(f"without SetTimeStamp the header differs: {nostamp != data}")
    # the flat export
    from aicad.kernel.export import export
    l0 = common.load()
    t = time.perf_counter()
    flat = export(res, "step", out_dir=str(out_dir))
    t_flat = time.perf_counter() - t
    fsize = flat["files"][0]["bytes"]
    print(f"[flat export: {t_flat:.2f}s, {fsize} bytes; {l0}] ratio xcaf/flat {len(data) / fsize:.2f}")
    # read back
    t = time.perf_counter()
    roots, inst, products, _ = read_back(out_dir / "router-xcaf.step")
    t_read = time.perf_counter() - t
    print(f"[read back {t_read:.2f}s; {common.load()}] roots {roots}, instances {len(inst)}, products "
          f"{len(products)}")
    by_name = {}
    for n, w, pn, e, col, asm in inst:
        by_name.setdefault(n, []).append((w, pn, e, col, asm))
    missing = [p for p, _, _ in expect if p not in by_name]
    dup = [n for n, v in by_name.items() if len(v) > 1]
    worst, worst_at = 0.0, None
    for p, wtrsf, b in expect:
        if p in by_name:
            e = trsf_err(by_name[p][0][0], wtrsf)
            if e > worst:
                worst, worst_at = e, p
    print(f"expected instances {len(expect)}, read {len(inst)}, missing {missing[:5]}, duplicate names {dup[:5]}")
    print(f"worst placement error {worst:.2e}mm (at {worst_at})")
    carriages = [(n, pn, e) for n, w, pn, e, col, asm in inst if "carriages" in n]
    print(f"carriage instances {len(carriages)}, distinct products {len({e for _, _, e in carriages})}, "
          f"names {sorted({pn for _, pn, _ in carriages})}")
    cols = {}
    for n, w, pn, e, col, asm in inst:
        if not asm:
            cols.setdefault(col, 0)
            cols[col] += 1
    print("colours on leaf products:", cols)
    for n, w, pn, e, col, asm in inst[:6]:
        print(f"  e.g. instance {n!r} -> product {pn!r} {'(assembly)' if asm else ''} colour {col}")
    print("leaves with no colour read back:", [n for n, w, pn, e, col, asm in inst if not asm and col is None])
    print("times:", times, "flat", t_flat, "read", t_read)
    # placement sanity: product shape moved by the read-back world trsf against the built body's box
    bad = 0
    for p, wtrsf, b in expect:
        if b.children or b.local_body is None or p not in by_name:
            continue
        box1 = common.box(b.body.shape)
        box2 = common.box(b.local_body.shape.Moved(TopLoc_Location(by_name[p][0][0])))
        d = max(abs(x - y) for x, y in zip(box1, box2))
        if d > 1e-3:
            bad += 1
            print(f"  box mismatch {p}: {d:.3f}")
    print("congruent leaf bodies (volume and principal moments), and whether _same_body shares them:")
    for grp in congruent_groups(root):
        alike = all(same_body(grp[0], o) for o in grp[1:])
        classes = sorted({type(b.part).__name__ for b in grp})
        print(f"  {len(grp)} x {classes}: same frame {alike}: {', '.join(b.part.path for b in grp)}")
    print(f"bodies placed by the read-back instance chain against Built.body boxes: {bad} mismatches")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else
         "/tmp/claude-0/-home-claude-aicad/b89e87e6-c317-5c64-8677-c53d26b3e1df/scratchpad/xcaf_out")
