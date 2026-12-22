"""Animations, round two (plan item 14, the chair's finding 10): `animate` writes GIF, WebP, MP4 and WebM; a GIF's
frames decode to what was drawn (one palette, each frame only where it changed); a camera turns about z or moves from
view to view at one scale; each frame says its pose; a param swept builds a frame each; and the refusals."""
import shutil
from io import BytesIO

import numpy as np
import pytest
from PIL import Image, ImageSequence

from aicad import build, deg
from aicad.errors import AicadError
from aicad.kernel import animate as A
from aicad.kernel.animate import animate, camera_path, parse_sweep
from tests.mech.test_linkage import FourBar

FFMPEG = A.ffmpeg() is not None


@pytest.fixture(scope="module")
def four_bar():
    return build(FourBar())


def test_a_gif_decodes_to_its_frames(four_bar):
    (out,) = animate(four_bar, "crank_motion", views=("top",), size=(160, 120), frames=4)
    assert out.format == "gif" and out.frames == 6 and out.gif == out.data
    im = Image.open(BytesIO(out.data))
    frames = [f.convert("RGB") for f in ImageSequence.Iterator(im)]
    assert len(frames) == 6
    assert frames[0].tobytes() != frames[1].tobytes()  # it moves
    assert frames[1].tobytes() == frames[5].tobytes()  # out and back: frame 1 is shown again on the way back


def test_webp_and_the_videos(four_bar):
    (webp,) = animate(four_bar, "crank_motion", views=("top",), size=(160, 120), frames=3, fmt="webp")
    im = Image.open(BytesIO(webp.data))
    assert im.format == "WEBP" and im.n_frames == 4
    if not FFMPEG:
        pytest.skip("no ffmpeg here")
    for fmt, magic in (("mp4", b"ftyp"), ("webm", b"\x1a\x45\xdf\xa3")):
        (got,) = animate(four_bar, "crank_motion", views=("top",), size=(161, 121), frames=3, fmt=fmt)
        assert magic in got.data[:16] and got.format == fmt  # an odd size is padded to even for yuv420p


def test_the_same_build_gives_the_same_video(four_bar):
    if not FFMPEG:
        pytest.skip("no ffmpeg here")
    a, = animate(four_bar, "crank_motion", views=("top",), size=(120, 90), frames=3, fmt="mp4")
    b, = animate(four_bar, "crank_motion", views=("top",), size=(120, 90), frames=3, fmt="mp4")
    assert a.data == b.data


def test_no_encoder_is_said(four_bar, monkeypatch):
    monkeypatch.setattr(A, "ffmpeg", lambda: None)
    with pytest.raises(AicadError, match="needs ffmpeg") as err:
        animate(four_bar, "crank_motion", views=("top",), size=(80, 60), frames=2, fmt="mp4")
    assert err.value.code == "needs-encoder" and "gif or webp" in str(err.value)


def test_an_orbit_turns_the_build_as_built(four_bar):
    (out,) = animate(four_bar, None, views=("iso",), size=(160, 120), frames=4, camera="orbit")
    assert out.camera == "orbit" and out.motions == () and out.frames == 6
    frames = [f.convert("RGB").tobytes() for f in ImageSequence.Iterator(Image.open(BytesIO(out.data)))]
    assert len(set(frames)) == 6  # every stop of the turn a new picture


def test_a_camera_path_is_one_animation(four_bar):
    got = animate(four_bar, "crank_motion", views=("iso", "front"), size=(160, 120), frames=4,
                  camera="iso,front,top")
    assert len(got) == 1 and got[0].view == "iso,front,top" and got[0].camera == "iso,front,top"


def test_each_frame_says_its_pose(four_bar, monkeypatch):
    said = []
    real = A._draw_view

    def spy(scene, *args, **kw):
        said.append(scene.caption)
        return real(scene, *args, **kw)

    monkeypatch.setattr(A, "_draw_view", spy)
    (out,) = animate(four_bar, "crank_motion", views=("top",), size=(80, 60), frames=3)
    assert said == ["crank_motion -20.0deg", "crank_motion 10.0deg", "crank_motion 40.0deg"]  # and 10 again, going back
    back = [np.asarray(f.convert("RGB")) for f in ImageSequence.Iterator(Image.open(BytesIO(out.data)))]
    assert len(back) == 4 and (back[3] == back[1]).all() and (back[0] != back[1]).any()


def test_a_param_sweep_draws_a_build_a_frame():
    builds = [(v, build(FourBar(crank=v * deg))) for v in (-20.0, 10.0, 40.0)]
    (out,) = animate(builds[0][1], None, views=("top",), size=(120, 90), sweep=("crank", "deg", builds))
    assert out.frames == 4 and out.motions == (("crank", -20.0, 40.0, "deg"),)


@pytest.mark.parametrize("call, words", [
    (lambda r: animate(r, "crank_motion", fmt="avi"), "format must be one of gif, webp, mp4, webm"),
    (lambda r: animate(r, None), "or a camera"),
    (lambda r: animate(r, None, camera="front"), "two or more views"),
    (lambda r: animate(r, None, camera="iso,sideways"), "unknown view 'sideways'"),
    (lambda r: animate(r, "crank_motion", field="stress"), "a rigid move solves no field"),
])
def test_refusals(four_bar, call, words):
    with pytest.raises(AicadError, match=words):
        call(four_bar)


def test_parse_sweep():
    assert parse_sweep("travel=-2.4mm:2.4mm") == ("travel", -2.4, 2.4, "mm")
    assert parse_sweep(" n = 1:5") == ("n", 1.0, 5.0, "")
    for bad in ("travel=1mm", "travel=1mm:2deg", "=1:2", "travel=a:b"):
        with pytest.raises(AicadError, match="NAME=LOW:HIGH"):
            parse_sweep(bad)


def test_camera_path_names():
    assert camera_path(None) is None and camera_path("orbit") == ["orbit"]
    assert camera_path("iso, top") == ["iso", "top"]


@pytest.mark.skipif(shutil.which("ffmpeg") is None and not FFMPEG, reason="no ffmpeg")
def test_the_chair_sized_video_is_smaller_than_its_gif(four_bar):
    gif, = animate(four_bar, "crank_motion", views=("iso",), size=(400, 300), frames=8)
    mp4, = animate(four_bar, "crank_motion", views=("iso",), size=(400, 300), frames=8, fmt="mp4")
    assert len(mp4.data) < len(gif.data)
