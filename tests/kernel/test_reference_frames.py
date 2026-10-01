"""Every row of `aicad.reference.DEFAULT_FRAMES` (the default-pose frame
table of `aicad help features`, spec §3.3 and §5.2) against evaluated
geometry: the feature built on the part's origin, its role's nominal frame
(or the datum's frame) has exactly that n, u and v. The table lives in the
pure `aicad.reference`, so the MCP server can serve it; this test keeps it
from drifting."""
import pytest

from aicad import Box, Cylinder, Datum, Extrude, Loft, Part, Revolve, Shell, Sketch, build, deg, mm
from aicad.kernel.frames import Frame
from aicad.reference import DEFAULT_FRAMES

AXES = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}


def _box(part, role):
    part.f = Box(40 * mm, 30 * mm, 20 * mm)


def _cylinder(part, role):
    part.f = Cylinder(10 * mm, 20 * mm)


def _rect(part, role):
    part.f = Extrude(Sketch.rect(40 * mm, 30 * mm), 20 * mm)


def _circle(part, role):
    part.f = Extrude(Sketch.circle(10 * mm), 20 * mm)


def _shell(part, role):
    part.base = Box(40 * mm, 30 * mm, 20 * mm)
    opening = part.base.top if role == "inner(front)" else part.base.front  # the inner face asked for stays
    part.f = Shell(opening, 2 * mm)


def _cut(part, role):
    part.base = Box(40 * mm, 30 * mm, 20 * mm)
    part.f = Extrude(Sketch.rect(10 * mm, 8 * mm).on(part.base.top), 5 * mm, cut=True)


def _offset(part, role):
    part.f = Datum.offset(part.origin, 5 * mm)


def _frame(part, role):
    part.f = Datum.frame(normal="+y")


def _axial(axis):
    def make(part, role):
        part.f = Datum.axial(axis)

    return make


def _revolve(part, role):
    # a 10 x 20 profile on the +u side of its v axis, a quarter turn about +z (the frame's v)
    part.axial = Datum.frame(normal="-y")
    profile = Sketch.polygon(points=[(0 * mm, 0 * mm), (10 * mm, 0 * mm), (10 * mm, 20 * mm), (0 * mm, 20 * mm)])
    part.f = Revolve(profile.on(part.axial), angle=90 * deg)


def _loft(part, role):
    part.f = Loft([Sketch.rect(40 * mm, 30 * mm), Sketch.rect(20 * mm, 10 * mm).at(0 * mm, 0 * mm, 20 * mm)])


# the feature column of DEFAULT_FRAMES -> what builds it (as `self.f`)
BUILDERS = {
    "Box": _box, "Cylinder": _cylinder, "Extrude(Sketch.rect)": _rect, "Extrude(Sketch.circle)": _circle,
    "Shell": _shell, "Extrude(cut=True) on a Box's top": _cut, "origin": None,
    "Datum.offset(origin, h)": _offset, 'Datum.frame(normal="+y")': _frame,
    'Revolve(profile on +u, axis v, 90deg) on Datum.frame(normal="-y")': _revolve,
    "Loft(rect, rect above)": _loft,
    **{f'Datum.axial("{axis}")': _axial(axis) for axis in ("+z", "-z", "+x", "-x", "+y", "-y")},
}


def _built(feature: str, role: str):
    make = BUILDERS[feature]

    class Sample(Part):
        def build(self):
            if make is None:
                self.f = Box(10 * mm, 10 * mm, 10 * mm)
            else:
                make(self, role)

    result = build(Sample())
    assert result.built is not None, str(result)
    return result.built


def _frame_of(built, feature: str, role: str) -> Frame:
    part = built.part
    if feature == "origin":
        return built.frame_of(part.origin)
    if role == "—":
        return built.frame_of(part.f)
    if role.startswith("inner("):  # a shell's inner face offset from the base's role
        return built.frame_of(part.f.inner(getattr(part.base, role[6:-1])))
    name, _, key = role.partition("[")
    ref = getattr(part.f, name)
    return built.frame_of(ref[key[:-1]] if key else ref)


@pytest.mark.parametrize("feature, role, n, u, v", DEFAULT_FRAMES, ids=[f"{r[0]} {r[1]}" for r in DEFAULT_FRAMES])
def test_each_row_matches_the_geometry(feature, role, n, u, v):
    assert feature in BUILDERS, f"add a builder for {feature!r}"
    frame = _frame_of(_built(feature, role), feature, role)
    for axis, want in (("n", n), ("u", u), ("v", v)):
        assert getattr(frame, axis) == pytest.approx(AXES[want], abs=1e-9), (axis, want)
