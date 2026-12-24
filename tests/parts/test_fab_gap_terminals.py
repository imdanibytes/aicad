"""Fab gaps 2026-11-07: a board's barrel jack takes its plug, a device's unpublished screw terminal a ferrule by the
core, so those cable ends are terminated in the BOM and the wiring table rather than gaps lines."""
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad.kits.wiring.cable_catalogue import TERMINALS, cable, CABLES
from aicad.kits.wiring.cables import socket_default
from aicad.kits.cnc.board_data import MKS_DLC32
from aicad.kits.wiring.device_sockets import socket


def test_the_dlc32s_barrel_jack_takes_a_55_by_21_plug():
    port = next(p for p in MKS_DLC32.ports if p.name == "dc_in")
    assert port.socket == "DC_JACK_55_21"
    got, why = socket_default(socket("DC_JACK_55_21"), cable("CF9_4X05"))
    assert got is TERMINALS["DC_PLUG_55_21"] and "mate" in why
    assert got.rating == 5.0 and got.rating_source.kind == "typical"


def test_a_device_block_takes_the_ferrule_of_the_core():
    got, why = socket_default(socket("DEVICE_BLOCK"), cable("CF9_4X05"))
    assert got is TERMINALS["FERRULE_05"] and why == "chosen by its core"


@settings(max_examples=60)
@given(st.sampled_from(sorted(CABLES)))
def test_fuzz_a_device_block_never_takes_a_ferrule_its_core_does_not_fit(name):
    spec = cable(name)
    got, why = socket_default(socket("DEVICE_BLOCK"), spec)
    if got is None:
        assert "give terminals=" in why
    else:
        assert got.form == "ferrule" and got.wire[0] - 1e-9 <= spec.mm2.value <= got.wire[1] + 1e-9


def test_a_soldered_plug_needs_no_crimp_contact():
    plug = TERMINALS["DC_PLUG_55_21"]
    assert plug.form == "plug" and not plug.per_core and not plug.crimp_contacts()
