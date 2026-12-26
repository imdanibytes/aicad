"""`aicad help rf`: the rf kit's page (`aicad.kits.rf`), its figures read from the kit's own tables.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.kits.rf.array import FLOOR_DB, GRID_PHI, GRID_THETA
from aicad.kits.rf.feed import LOSS_TANGENTS
from aicad.kits.rf.patch import MEASURED_RATIO, SUBSTRATES


def rf_text() -> str:
    """`aicad help rf`: the rf kit, its substrates from the kit's table."""
    subs = []
    for name, (er, tc) in SUBSTRATES.items():
        t = "TCεr not given" if tc is None else f"TCεr {tc[0] * 1e6:+g} ppm/K"
        loss = f", tan δ {LOSS_TANGENTS[name][0]:g}" if name in LOSS_TANGENTS else ", tan δ not given"
        subs.append(f"  {name}: εr {er[0]:g}, {t}{loss} ({er[1]})")
    lines = [
        "aicad help rf: antennas from the model (the analysis layer's rf kit, spec §4.1)",
        "",
        "    from aicad import Assembly, deg, mm",
        "    from aicad.kits import rf",
        "",
        "    class Tracker(rf.PatchArray):                  # nx x ny microstrip patches on a ground plane",
        "        freq = 10 * rf.GHz",
        "        band = (9.95 * rf.GHz, 10.05 * rf.GHz)     # what it works over at once (its pulse's band)",
        "        elements = (24, 24)                        # along x, along y",
        "        substrate = \"ro4003c\"                      # its board's material (fr4 by default)",
        "        taper = rf.taylor(-30, nbar=4)             # or rf.uniform, rf.chebyshev(-30), or (along x, along y)",
        "        feed = rf.printed_feed(\"tree\", \"tree\", board=\"ro4003c\", thickness=0.508 * mm)   # its losses",
        "        phase_bits = 6                             # its phase shifters' resolution (None: exact)",
        "",
        "    class Radar(Assembly):",
        "        def checks(self):",
        "            yield rf.pattern(self.tracker, steer=(20 * deg, 0 * deg))",
        "            yield rf.beam_ok(self.tracker, beamwidth=7 * deg, gain=30, sidelobes=-25, pointing=0.5 * deg)",
        "            yield rf.patch(self.tracker)",
        "            yield rf.detune_ok(self.tracker, within=50 * rf.MHz)",
        "",
        "rf.PatchArray is an assembly: its board (a Substrate of its substrate's material, top at z = 0, the ground",
        "plane under it, a mount port underneath) and one PatchPad part per element, each with a feed port at its",
        "centre. Its own frame is the pattern's: elements in its xy-plane, boresight +z, θ from +z, φ from +x. Spacing",
        "is λ/2 at freq unless spacing = (dx, dy) says; the board reaches one spacing past the outer patches unless",
        "margin = says (a length or (along x, along y)). Each patch is sized for freq by the transmission-line model (Balanis §14.2.1: W, εeff, the",
        "fringe ΔL, L) at its substrate's εr in the kit's table, unless patch = (L, W) says. element = 'patch' (the",
        "cavity model's two radiating slots), 'aperture' (an ideal cell, field √cos θ) or 'isotropic'.",
        "",
        "rf.pattern(antenna, steer=(θ, φ), deform=False): the far field, element pattern x array factor. Each element",
        "is driven at its taper's amplitude and the phase −k(x·sinθ₀cosφ₀ + y·sinθ₀sinφ₀) at freq (quantised to",
        "phase_bits), so the beam sits at sin θ₀ = −β/(k·d) at freq and squints off it at the band's ends. It writes",
        "the antenna's facets, each banded over the band's ends:",
        (f"  pattern: dBi over θ {GRID_THETA[0]}..{GRID_THETA[-1]}° x φ {GRID_PHI[0]}..{GRID_PHI[-1]}° "
         f"(steps {GRID_THETA[1] - GRID_THETA[0]}° and {GRID_PHI[1] - GRID_PHI[0]}°), floored {FLOOR_DB:g} dB under "
         "its peak"),
        "  directivity: at the peak, dBi: 4π·P(peak)/∫P dΩ over the front hemisphere, before any loss,",
        "  integrated at a tenth of the beamwidth (0.05 to 0.5°)",
        "  loss: its feed's, dB (below)",
        "  gain: its directivity less its loss, dBi: what a gain limit is held to",
        "  beamwidth: the half-power widths along its x and along its y (cuts through the peak in direction cosines)",
        "  sidelobe: the highest lobe outside the main one (the rectangle between the cuts' first nulls), dB under it",
        "  pointing: the peak's θ, φ",
        "A grating lobe enters visible space when a spacing d is over λ/(1 + |sin θ₀|) at some frequency of the",
        "band, the beam squinted as it is there (a scan off both axes allows a little more): the line warns",
        "rf-grating-lobe. deform=True reads each element's shift[port] (a growth analysis of",
        "the same checks() writes it, by facet name; the rf kit imports nothing of it): each element where it moved",
        "to, driven as designed, so a moved element errs by k·δ·r̂ in every direction (a uniform expansion ε of a",
        "beam steered to θ₀ moves it by about −ε·tan θ₀; random errors of rms δ along the beam lower its peak by",
        "Ruze's exp(−(2πδ/λ)²), one way).",
        "",
        "taper = rf.between(rf.uniform, rf.taylor(-30), likely=rf.taylor(-25)) is a taper not known exactly: all three",
        "are solved (both axes' ends together) and every figure is banded over them.",
        "",
        "feed = says what the antenna loses between its connector and the air. rf.feed_loss(0.5, 1.5) states it in dB,",
        "from and to. rf.printed_feed(along_x, along_y, board=, thickness=, impedance=50, roughness=None) works out its",
        "lines' loss: they run from the array's middle along y, then along x, each 'series' (one line past every",
        "element in turn) or 'tree' (the same length to every element), as microstrip on board (Hammerstad and Jensen",
        "1980: copper and its foil's roughness; the board's tan δ). Its band runs from smooth copper to the roughest",
        "foil. It is the least such a feed loses: the lines go the shortest way, and splitters, mismatch and the",
        "patches' own loss come on top. With no feed, gain is only the directivity, and a rf.beam_ok(gain=) it meets",
        "warns rf-loss-unknown.",
        "",
        "rf.beam_ok(antenna, beamwidth=, coverage=, gain=, sidelobes=, pointing=, pattern=): beamwidth (an angle or",
        "(along x, along y)) is the most a narrow beam's widths may be; coverage the least a wide one's must be; gain",
        "the least dBi, losses and all; sidelobes the most dB under the peak; pointing the most its peak may stray from its steer.",
        "Each across its band: pass when every end meets it, fail (rf-beam) when one is missed at every end, else a",
        "pass that warns rf-beam-band. It reads the rf.pattern of the same checks() (pattern='name' of several).",
        "",
        "rf.patch(antenna, t_ref=20, strain=False): f_res, the patches' resonance by the transmission-line model at",
        "its board's temperature (a thermal.network of the same checks(), else its service temperature), its εr",
        "drifting by TCεr x (T − t_ref); strain=True also reads its board's strain (a growth analysis): every",
        "length x (1 + ε), so f₀/(1 + ε), the slope −f₀ per unit strain. Its band covers the temperature's band and",
        f"the strain's shift from {MEASURED_RATIO[0]:.2f} of the model's to all of it (Yi et al., SPIE 2011 measured",
        "0.73 to 0.79 kHz/µε against a predicted 0.92). rf.detune_ok(antenna, within=50 * rf.MHz): |f_res − freq|",
        "under within across its band: pass, fail (rf-detuned), or a pass that warns rf-detune-band.",
        "",
        "Substrates: [materials.<name>] permittivity = 3.55 and permittivity_tc = 40e-6 and loss_tangent = 0.0027 in",
        "project.toml (with its density) give a material's; else the kit's table:",
        *subs,
        "",
        "Not modelled: mutual coupling between elements, scan blindness, surface waves, a patch fed through a slot, a radome,",
        "any full-wave field (an EM solver's work). Analyses: aicad build declares them and runs none; aicad analyse",
        "FILE runs them (--facet gain, beamwidth, sidelobe, pointing, pattern, f_res); aicad build --only rf runs",
        "the checks.",
    ]
    return "\n".join(lines)
