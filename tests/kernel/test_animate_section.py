"""W2 (#51): `render --animate` takes `--section`, every frame cut at the one plane, and `--ghost` draws parts
translucent (stills too), so a mechanism in a housing is seen working: a block sliding inside a closed housing is
hidden in the plain animation and seen in the cut and the ghosted one; a body no frame moves is cut once; the
refusals."""
import json
from io import BytesIO
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageSequence

from aicad import Assembly, Box, Part, Shell, build, mm
from aicad.errors import AicadError
from aicad.kernel import render_scene as RS
from aicad.kernel.animate import animate
from aicad.kernel.render import render
from aicad.kits import mech
from aicad.replies import animation_file, render_file


class Housing(Part):
    """A closed box but for its bottom: from above nothing inside shows."""

    colour = "#808080"

    def build(self):
        self.body = Box(100 * mm, 60 * mm, 40 * mm)
        self.hollow = Shell(self.body.bottom, 3 * mm)


class Block(Part):
    colour = "#00C000"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 20 * mm)


class Rig(Assembly):
    """The block slides 50mm inside the housing."""

    def build(self):
        self.housing = Housing()
        self.block = Block()
        self.port("travel", mech.Slide(self.block, along="+x", range=(-25 * mm, 25 * mm), at=0 * mm))


SECTION = {"plane": "xz", "offset": 0.0}


@pytest.fixture(scope="module")
def rig():
    return build(Rig())


def _frames(anim) -> list:
    """Each frame's pixels (a lossless WebP's: every frame whole)."""
    return [np.asarray(f.convert("RGB")).astype(int) for f in ImageSequence.Iterator(Image.open(BytesIO(anim.data)))]


def _green(picture: np.ndarray) -> np.ndarray:
    """The pixels that show the block: green well over red and blue (shaded, or under a ghost's grey), the axes'
    triad in the bottom-left corner left out (its y is green)."""
    r, g, b = picture[..., 0], picture[..., 1], picture[..., 2]
    out = (g > 90) & (g > r + 50) & (g > b + 50)
    out[-60:, :60] = False
    return out


def _centre_x(mask: np.ndarray) -> float:
    return float(np.nonzero(mask)[1].mean())


def test_the_plain_animation_hides_the_block(rig):
    (plain,) = animate(rig, "travel", views=("iso",), size=(240, 180), frames=3, fmt="webp")
    assert not any(_green(f).any() for f in _frames(plain))


def test_a_cut_animation_shows_the_block_moving(rig):
    (cut,) = animate(rig, "travel", views=("iso",), size=(240, 180), frames=3, section=SECTION, fmt="webp")
    frames = _frames(cut)
    assert len(frames) == 4 and all(_green(f).sum() > 50 for f in frames)
    assert abs(_centre_x(_green(frames[2])) - _centre_x(_green(frames[0]))) > 20  # it slides


def test_a_ghosted_animation_shows_the_block_through_the_housing(rig):
    (ghosted,) = animate(rig, "travel", views=("iso",), size=(240, 180), frames=3, ghost=["housing"], fmt="webp")
    frames = _frames(ghosted)
    assert all(_green(f).sum() > 100 for f in frames)
    assert abs(_centre_x(_green(frames[2])) - _centre_x(_green(frames[0]))) > 20


def test_a_ghosted_still(rig):
    (plain,) = render(rig, views=("iso",), size=(240, 180))
    (ghosted,) = render(rig, views=("iso",), size=(240, 180), ghost="rig.housing")  # a full path too
    see = lambda v: np.asarray(Image.open(BytesIO(v.png)).convert("RGB")).astype(int)  # noqa: E731
    assert not _green(see(plain)).any() and _green(see(ghosted)).sum() > 100
    # the ghost is see-through, not gone: its grey still tints what it covers
    (bare,) = render(rig, views=("iso",), size=(240, 180), part="rig.block")
    assert see(bare)[_green(see(ghosted))].mean() != pytest.approx(see(ghosted)[_green(see(ghosted))].mean(), abs=1)


def test_a_ghost_and_a_section_together(rig):
    (both,) = animate(rig, "travel", views=("iso",), size=(200, 150), frames=2, section=SECTION, ghost=["housing"],
                     fmt="webp")
    assert all(_green(f).sum() > 50 for f in _frames(both))


def test_a_body_no_frame_moves_is_cut_once(rig, monkeypatch):
    cuts = []
    real = RS._mesh

    def spy(shape, deflection, half=None, path=""):
        if half is not None:
            cuts.append(path)
        return real(shape, deflection, half, path)

    monkeypatch.setattr(RS, "_mesh", spy)
    animate(rig, "travel", views=("iso",), size=(120, 90), frames=4, section=SECTION)
    assert cuts.count("rig.housing") == 1 and cuts.count("rig.block") == 4


def test_a_body_off_the_plane_is_not_cut(rig, monkeypatch):
    cuts = []
    real = RS._mesh
    monkeypatch.setattr(RS, "_mesh", lambda s, d, half=None, path="": (cuts.append(path) if half is not None else None)
                        or real(s, d, half, path))
    # xy at z=30: through the housing's walls, over the block (z 0..20); the view from above keeps the lower half
    (view,) = render(rig, views=("front",), size=(120, 90), section={"plane": "xy", "offset": 30.0})
    assert cuts == ["rig.housing"]


def test_the_cut_scene_keeps_only_the_kept_side(rig):
    # every frame's drawn points lie on the kept side of the plane (the view's side removed)
    from aicad.kernel.animate import frame_bodies
    from aicad.kernel.measure.at_pose import HeldBodies
    from aicad.mechanism import motion_named

    motion = motion_named(rig.built.part, "travel", what="test", code="x")
    held = HeldBodies(rig.built)
    for t in (0.0, 0.4, 1.0):
        bodies = frame_bodies(rig.built, [motion], t, held)
        for plus in (True, False):
            scene = RS._scene(bodies, set(), (1, 5.0, plus), False)
            y = scene.vertices[:, 1]
            assert (y <= 5.0 + 1e-6).all() if plus else (y >= 5.0 - 1e-6).all()


@pytest.mark.parametrize("ghost, why", [
    (["nope"], "ghost 'nope'"),
    (["travel"], "ghost 'travel'"),  # a motion port, not a part
    ([""], "part paths"),
])
def test_bad_ghosts_are_refused(rig, ghost, why):
    with pytest.raises(AicadError, match=why) as err:
        render(rig, views=("iso",), size=(80, 60), ghost=ghost)
    assert err.value.code == "bad-render-args"
    with pytest.raises(AicadError, match=why):
        animate(rig, "travel", views=("iso",), size=(80, 60), frames=2, ghost=ghost)


def test_a_ghost_outside_the_part_rendered_is_refused(rig):
    with pytest.raises(AicadError, match="no body of it is drawn here") as err:
        render(rig, part="rig.block", views=("iso",), size=(80, 60), ghost=["housing"])
    assert err.value.code == "bad-render-args"


def test_ghost_and_print_pose_are_refused(rig):
    with pytest.raises(AicadError, match="ghost and print_pose don't combine"):
        render(rig, part="rig.block", views=("iso",), print_pose=True, ghost=["block"])


def test_a_section_that_misses_is_refused_in_an_animation(rig):
    with pytest.raises(AicadError, match="misses every body") as err:
        animate(rig, "travel", views=("iso",), size=(80, 60), frames=2, section={"plane": "xy", "offset": 90.0})
    assert err.value.code == "bad-render-args"


RIG_FILE = """from aicad import Assembly, Box, Part, Shell, mm
from aicad.kits import mech

class Housing(Part):
    def build(self):
        self.body = Box(100 * mm, 60 * mm, 40 * mm)
        self.hollow = Shell(self.body.bottom, 3 * mm)


class Block(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 20 * mm)


class Rig(Assembly):
    def build(self):
        self.housing = Housing()
        self.block = Block()
        self.port("travel", mech.Slide(self.block, along="+x", range=(-25 * mm, 25 * mm), at=0 * mm))


__main_part__ = Rig
"""


def test_the_cli_animates_a_section_and_a_ghost(tmp_path, monkeypatch, capsys):
    from aicad.cli import main

    (tmp_path / "parts").mkdir()
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (tmp_path / "parts" / "rig.py").write_text(RIG_FILE)
    monkeypatch.chdir(tmp_path)
    code = main(["render", "parts/rig.py", "--animate", "travel", "--frames", "2", "--views", "iso", "--size",
                 "80x60", "--section", "xz", "--ghost", "housing", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert code == 0, out
    (shown,) = out["animations"]
    assert shown["path"].endswith("rig-animate-iso-section-xz-ghost.gif") and Path(shown["path"]).exists()
    code = main(["render", "parts/rig.py", "--views", "iso", "--size", "80x60", "--ghost", "housing,block", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and out["views"][0]["path"].endswith("rig-iso-ghost.png")
    code = main(["render", "parts/rig.py", "--views", "iso", "--size", "80x60", "--ghost", "lid", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert code != 0 and out["error"]["code"] == "bad-render-args" and "ghost 'lid'" in out["error"]["message"]


def test_the_files_say_section_and_ghost():
    assert animation_file("rig", "iso", "gif", None, SECTION) == "rig-animate-iso-section-xz.gif"
    assert animation_file("rig", "iso", "webp", "orbit", {"plane": "xy", "offset": -5.0, "flip": True}, True) == \
        "rig-animate-iso-orbit-section-xy-m5mm-flip-ghost.webp"
    assert animation_file("rig", "iso", "gif", "iso,top") == "rig-animate-iso-top.gif"
    assert render_file("rig", "front", None, ghost=True) == "rig-front-ghost.png"
    assert render_file("rig", "front", SECTION, ghost=True) == "rig-front-section-xz-ghost.png"


def test_a_still_camera_draws_each_pose_once_and_keeps_no_scene(rig, monkeypatch):
    """#191: the way back shows the pictures drawn on the way out, and one pose's scene is held at a time."""
    import weakref

    from aicad.kernel import animate as A

    drawn, alive, most = [], [], []
    make, draw = A._scene, A._draw_view

    def scene(*args, **kwargs):
        made = make(*args, **kwargs)
        alive.append(weakref.ref(made))
        most.append(sum(ref() is not None for ref in alive))
        return made

    monkeypatch.setattr(A, "_scene", scene)
    monkeypatch.setattr(A, "_draw_view", lambda s, *a, **k: drawn.append(s.caption) or draw(s, *a, **k))
    (out,) = animate(rig, "travel", views=("iso",), size=(120, 90), frames=5, fmt="webp")
    assert out.frames == 8 and len(drawn) == 5 and max(most) <= 2
    frames = _frames(out)
    assert all((frames[k] == frames[8 - k]).all() for k in range(1, 4)) and (frames[0] != frames[4]).any()


def test_a_ghost_or_highlight_below_the_part_shown_needs_no_full_path():
    """#267: `--part machine --ghost rig.housing`: from the root first, else from the part rendered."""

    class Machine(Assembly):
        def build(self):
            self.rig = Rig()

    class Hall(Assembly):
        def build(self):
            self.machine = Machine()

    hall = build(Hall())
    for given in ({"ghost": ["{}housing"]}, {"highlight": ["{}block.body.top"]}):
        def view(prefix, given=given):
            asked = {k: [p.format(prefix) for p in v] for k, v in given.items()}
            return render(hall, part="hall.machine", views=("top",), size=(120, 90), **asked)[0].png

        assert view("rig.") == view("machine.rig.") == view("hall.machine.rig.")
    with pytest.raises(AicadError, match="ghost 'rig.nope'"):
        render(hall, part="hall.machine", views=("top",), size=(80, 60), ghost=["rig.nope"])
