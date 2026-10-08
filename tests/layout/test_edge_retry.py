"""Fillet and chamfer failures say where (L1 spec §5): on failure only, aicad retries edge by edge to name the
failing edges (midpoint, length, the two face roles each joins) and bisects, at most 8 tries, for the largest size
that works on all of them; at most 64 operations a failure. The probe's rim chamfer (gadget.Base, its top's
edges) is the real case."""
import re
import shutil
from pathlib import Path

import pytest

from aicad import Box, Chamfer, Fillet, Part, build, mm
from aicad.kernel import edge_retry
from aicad.project import build_file

GADGET = Path(__file__).parent.parent / "fixtures" / "projects" / "l1_gadget"
LOOP = '''        for name in ("front", "back", "left", "right"):  # the rim's outer edges, on the bed
            self.add(f"bed_{name}", Chamfer(0.4 * mm, edges_between=(self.body.top, getattr(self.body, name))))
'''
RIM = "        self.rim = Chamfer({d} * mm, edges_of=self.body.top)  # the probe's first try\n"


def rim_project(tmp_path: Path, d: float = 0.4) -> Path:
    root = Path(shutil.copytree(GADGET, tmp_path / "gadget"))
    source = (root / "parts" / "gadget.py").read_text()
    assert LOOP in source
    (root / "parts" / "gadget.py").write_text(source.replace(LOOP, RIM.format(d=d)))
    return root


def error_of(result):
    [e] = [d for d in result.diagnostics if d.level == "error"]
    return e


def test_the_probes_rim_chamfer_names_its_failing_edges_and_the_size_that_works(tmp_path):
    root = rim_project(tmp_path)
    e = error_of(build_file("parts/gadget.py:Base", root=root))
    assert (e.code, e.path) == ("feature-failed", "base.rim")
    assert e.message.startswith("chamfer d=0.4mm failed on 4 of 18 edges: "), e.message
    # the two short edges where a boss meets the end wall, each between the rim and a boss's side
    for y in ("-16.12", "16.12"):
        assert re.search(rf"\(-29\.12, {y}, 25\.4\)mm, 0\.23mm long, between [^;]*body\.top", e.message), e.message
    works = re.search(r"; (\d+\.\d+)mm works on all 18", e.message)
    assert works is not None and 0.3 <= float(works.group(1)) < 0.4, e.message
    again = build_file("parts/gadget.py:Base", root=rim_project(tmp_path / "again", d=float(works.group(1))))
    assert not [d for d in again.diagnostics if d.level == "error"], str(again)  # the size it names does work


def test_a_retry_stops_at_its_cap_and_says_what_it_found(tmp_path, monkeypatch):
    monkeypatch.setattr(edge_retry, "MAX_OPS", 5)
    e = error_of(build_file("parts/gadget.py:Base", root=rim_project(tmp_path)))
    assert "(stopped at 5 operations" in e.message


class Oversized(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 4 * mm)  # 4mm sides: a 6mm round fails on each top edge alone
        self.round = Fillet(6 * mm, edges_of=self.base.top)


def test_a_fillet_too_big_for_every_edge_gives_the_size_that_fits():
    e = error_of(build(Oversized()))
    assert e.message.startswith("fillet r=6mm failed on 4 of 4 edges: ")
    works = re.search(r"; (\d+(?:\.\d+)?)mm works on all 4", e.message)
    assert works is not None and 3 <= float(works.group(1)) < 4, e.message


def test_a_passing_chamfer_never_retries(monkeypatch):
    def boom(*args):
        raise AssertionError("retried a chamfer that worked")

    monkeypatch.setattr(edge_retry, "edge_report", boom)

    class Fine(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 10 * mm)
            self.bevel = Chamfer(0.5 * mm, edges_of=self.base.top)

    assert build(Fine()).ok


def test_the_report_text():
    a = edge_retry.EdgeInfo((1.0, 2.004, 3.0), 0.227, ("p.top", "p.boss.side"))
    report = edge_retry.EdgeReport(total=16, failing=[a], works=0.18, ops=20,
                                   leave_out=[("p.body.top", "p.body.side")])
    assert report.text("chamfer d=0.4mm failed", None) == (
        "chamfer d=0.4mm failed on 1 of 16 edges: (1, 2, 3)mm, 0.23mm long, between p.top and p.boss.side; "
        "0.18mm works on all 16; or leave them out: edges_between=(p.body.top, p.body.side)")


def test_edges_that_work_alone_but_not_all_together_are_named_as_a_group():
    from aicad.kernel.faces import edges_of_keys
    from aicad.kernel.ops import box

    plate = box("plate", 40, 30, 3)
    edges = edges_of_keys(plate.ref("plate", "top"))
    report = edge_retry.edge_report(plate, edges, 2.0, lambda subset, s: len(subset) < 4 or s <= 1.0)
    assert (report.failing, [len(g) for g in report.together], report.works) == ([], [4], 1.0)
    text = report.text("fillet r=2mm failed", None)
    assert text.startswith("fillet r=2mm failed on 4 of 4 edges; these 4 fail only together: ("), text
    assert text.endswith("; 1mm works on all 4"), text
