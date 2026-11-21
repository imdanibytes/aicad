"""`aicad help growth`: the growth kit's page (`aicad.kits.growth`), its figures read from the kit's own table.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.kits.growth.growth_data import ALUMINIUM_A, PETG_A, PLA_A, STAINLESS_A, STEEL_A, WOOD_ACROSS_A, WOOD_ALONG_A


def growth_text() -> str:
    """`aicad help growth`: free thermal expansion and hot clearances."""
    def fig(a) -> str:
        return f"{a.number * 1e6:g} ({a.band[0] * 1e6:g} to {a.band[1] * 1e6:g})"

    lines = [
        "aicad help growth: free thermal expansion and clearances checked hot (the analysis layer, step P5)",
        "",
        "    from aicad import mm",
        "    from aicad.kits import growth, thermal",
        "    def checks(self):",
        "        yield thermal.network(ambient=30)                  # optional: the parts' temperatures solved",
        "        yield growth.free(anchor=self.frame)               # strain[part], shift[port] from the frame",
        "        yield growth.gap_hot_ok(self.plate.end, self.stop.face, min=0.1 * mm)",
        "",
        "growth.free(anchor=, t_ref=20, network=None): each part's strain α·(T - t_ref) and each port's shift (a vec3",
        "in mm, the model's axes). The anchor is held: a part at its middle, or a port at its point. From it, the",
        "joints between parts (screws, contacts, joint(), press fits, slides) make a tree, each part reached by the",
        "fewest joints; a part grows about the point its path enters it (its screws' middle, the joint's anchor, its",
        "contacts' middle by area), carried by the parts before it. So a port's shift is the sum over its path of",
        "ε·lever: 0 at the anchor, 0 at T = t_ref, linear in every part's ΔT. t_ref is the temperature the model is",
        "drawn at (20°C, ISO 1).",
        "T is the temperature facet, by name: a thermal.network of the same checks() where there is one (its bands",
        "carried), network='name' to pick one of several; else each part's service_temp (25°C where none is).",
        "α (1/K): the part class's expansion = 23e-6 (or (nominal, low, high)), else project.toml's",
        "[materials.<name>] expansion = 23e-6, else the kit's table (aicad.kits.growth.growth_data, each figure",
        "sourced, with a band; docs/superpowers/research/2026-11-15-expansion-data.md). In 1e-6/K:",
        f"  aluminium {fig(ALUMINIUM_A)}, steel {fig(STEEL_A)}, stainless {fig(STAINLESS_A)},",
        f"  PLA {fig(PLA_A)}, PETG {fig(PETG_A)}; wood along its grain {fig(WOOD_ALONG_A)},",
        f"  across it {fig(WOOD_ACROSS_A)} (a wood part's levers split along and across its grain).",
        "A material with no figure (a belt's, the anonymous default) is missing-input naming the key that gives it.",
        "",
        "FREE EXPANSION ONLY: no thermal stress, no bowing. Where two paths meet (a frame of mixed metals bolted all",
        "round) their free growths disagree: that constrained mismatch is not modelled.",
        "",
        "The band: each part's temperature anywhere in its band, independently, and each material's α anywhere in its",
        "band (one α per material); each shift is exact at the ends of that box (it is bilinear), so the band holds",
        "every interior draw.",
        "",
        "growth.gap_hot_ok(a, b, min=): the gap between two ports as drawn (faces, or datum and frame ports' planes,",
        "as gap() takes them; no body is rebuilt hot) plus the two ends' free growth along its normal, the parts both",
        "paths share counted once. Pass when its whole band is at or over min; fail (hot-gap) when all of it is under;",
        "else a pass that warns hot-gap-band (narrow the figures, or allow('hot-gap-band', reason=...)).",
        "growth='name' picks one growth.free of several.",
        "",
        "Analyses: aicad build declares them and runs none; aicad analyse FILE (--facet shift,strain) and aicad build",
        "--only growth run them, each solve kept in .aicad/facets. Another kit reads shift[port] by its name alone.",
        "",
    ]
    return "\n".join(lines)
