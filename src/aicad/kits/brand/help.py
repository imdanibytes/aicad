"""`aicad help brand`: the brand kit's page (`aicad.kits.brand`), Graphite's values read from the kit's own `GRAPHITE`.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.kits.brand import GRAPHITE, Brand


def _brand_lines(b: Brand) -> list[str]:
    nominal, tol = b.reveal
    return [
        f"  palette      {b.palette_text()}",
        f"  safety       {', '.join(b.safety)} (exempt from the palette)",
        f"  bends        inside radius {b.bend_radius:g}t on every bend of a visible sheet part",
        f"  reveal       {nominal:g}mm ± {tol:g}mm round each declared door",
        f"  show faces   {', '.join(name for name, _ in b.show)}: no fastener head; service face {b.service[0]}",
        f"  window       at least {b.window_share:.0%} of its door's face",
    ]


def brand_text() -> str:
    """`aicad help brand`."""
    return "\n".join([
        "aicad help brand: a product's design language as data, and a check that holds a product to it",
        "",
        "    from aicad.kits import brand",
        "    def checks(self):",
        "        yield brand.style_ok(self, brand.GRAPHITE,",
        "                             reveals=[brand.reveal(self.door, self.shell)],",
        "                             windows=[brand.window(self.door.glass, self.door)])",
        "",
        "brand.Brand(name, palette={role: colour}, safety=(colours...), bend_radius=2, reveal=(3*mm, 0.75*mm),",
        "show=(\"front\", \"top\", \"left\", \"right\"), service=\"back\", window_share=0.5): the language. Colours are",
        "aicad.colour's forms (\"#RRGGBB\", \"#RGB\", a CSS name, or a name and its value \"graphite #2E3135\"), compared",
        "by value: \"#2e3135\" and \"graphite #2E3135\" are one colour. bend_radius is a multiple of the sheet's",
        "thickness. show and service are face names (front -y, back +y, left -x, right +x, top +z, bottom -z, as",
        "aicad render's views) or outward directions, in the product's own frame.",
        "",
        f"brand.GRAPHITE, {GRAPHITE.name} (the enclosure spec §2): the house style.",
        *_brand_lines(GRAPHITE),
        "",
        "brand.style_ok(product, brand, reveals=, windows=, exterior=, exempt=, safety=) judges five rules; a",
        "failure lists each fault with the part and the fix, its code the first failing rule's:",
        "  brand-colour    every visible part's colour is the palette's, or a safety colour on a part of safety= (the",
        "                  safety devices: an emergency stop's head, its legend disc; bolts and rivets are",
        "                  judged as fasteners). Visible: on a grid of sight lines along each face's normal over the",
        "                  product's box (at most 96 a side, 1mm apart at the least), the first body a line meets,",
        "                  unless a neighbouring line meets a body more than two steps nearer (a line through a",
        "                  reveal or a slot sees nothing). A part inside the shell is never met. exterior= holds",
        "                  parts visible whatever the lines say; exempt= takes parts out of this rule.",
        "  brand-fastener  no screw head (the connection graph's screws, the head where its clearance hole puts it)",
        "                  and no bolt or rivet part's head faces within 45deg of a show face's normal while its axis",
        "                  is open to the outside: drive it from inside (into a clinch nut from behind), or move it to",
        "                  the service face.",
        "  brand-reveal    brand.reveal(door, frame): the door's outer edge faces on each side, each to the faces of",
        "                  the frame that face it across the gap; two faces: gap()'s reading. Each within nominal ±",
        "                  tol (inclusive).",
        "  brand-bend      each bend of a visible sheet part (process = \"sheet\") at bend_radius x its thickness,",
        "                  read from its flat pattern (a hem's fold is its own).",
        "  brand-window    brand.window(glass, door): the glass seen through the door (its largest face square to",
        "                  the door's thinnest axis, less what the door covers along that axis), at least",
        "                  window_share (or share=) of the door's outline across that axis.",
        "",
        "The check reads parts' colours, so a colour is part of what the check cache keys it on.",
    ])
