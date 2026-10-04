# Conventions: a printed case for a Raspberry Pi 4 Model B

Date: 2026-10-04
Purpose: the held-out task `pi_case`'s research: how a case for a Raspberry Pi 4 Model B is conventionally made, with the board's own numbers from its mechanical drawing, so the reference's must-haves rest on sources and not on memory. Never shown to an agent.

Method: the Raspberry Pi 4 Model B mechanical drawing and datasheet (Raspberry Pi Ltd), read as PDFs; the USB-IF A-plug form-factor document; the Raspberry Pi forums and news pages; published thermal tests of Pi 4 cases (Jeff Geerling, Martin Rowan); enclosure-cooling guides; and section 6 of `docs/superpowers/research/2026-10-01-construction-conventions.md` (printed electronics enclosures) for the general case rules. Positions not dimensioned on the drawing are marked **(read off the drawing's scale)**. Claims backed by only one source are marked **(single source)**.

Coordinates used below: the board seen from the top, components up, with the long edge carrying USB-C and the two micro-HDMI at the bottom (y = 0) and the short edge with no ports at the left (x = 0); the four-USB and Ethernet edge is then at x = 85.

---

## The board (from the mechanical drawing and datasheet)

| What | Value | Source |
|---|---|---|
| Board outline | 85 × 56mm, corner radius 3.0mm | mechanical drawing |
| Board thickness | 1.4mm **(single source)** | Raspberry Pi forums, t=338111 |
| Mounting holes | four, 2.7mm across, on a 58 × 49mm rectangle; hole centres 3.5mm in from the left edge and from both long edges: (3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5) | mechanical drawing |
| Pad round each hole (keep-out for a standoff) | 6mm across | mechanical drawing |
| Hole size for screws | M2.5 (2.7mm holes) | mechanical drawing; housing-electronics numbers |
| USB-C power | on the bottom long edge, centre at x = 3.5 + 7.7 = 11.2mm; 3.2mm tall above the board | mechanical drawing |
| micro-HDMI 0 | bottom edge, centre at x = 11.2 + 14.8 = 26.0mm; 3.0mm tall | mechanical drawing |
| micro-HDMI 1 | bottom edge, centre at x = 26.0 + 13.5 = 39.5mm; 3.0mm tall | mechanical drawing |
| 3.5mm A/V jack | bottom edge, just left of the right-hand hole, about x = 54mm **(read off the drawing's scale)**; 6.0mm tall | mechanical drawing |
| USB-A ports | two stacked pairs on the right short edge, centres at y = 9.0mm and y = 27.0mm; 16.0mm tall | mechanical drawing |
| Ethernet (RJ45) | right short edge, centre at y = 45.75mm; 13.5mm tall | mechanical drawing |
| USB and Ethernet overhang | the jacks stand about 2mm past the 85mm edge **(read off the drawing's scale)** | mechanical drawing |
| 40-pin GPIO header | along the top long edge, centre 3.5mm in from it and 32.5mm from the left edge; 8.5mm tall | mechanical drawing |
| SoC (the main heat source) | centre 25.75mm right of the left holes' centreline (x = 3.5), so x ≈ 29.25mm from the left edge, and 32.5mm from the bottom edge; 2.4mm tall | mechanical drawing |
| microSD socket | on the underside, at the left short edge (the edge opposite the USB and Ethernet), about central on that edge | Raspberry Pi forums t=250172; raspberryvi.org board description **(position along the edge: single source)** |
| microSD card | 11 × 15 × 1.0mm (SD Association format) | https://en.wikipedia.org/wiki/SD_card |
| Underside protrusions | the jacks' plastic locating tabs stand 2.5 to 2.6mm below the board; the overall height from them to the top of the Ethernet jack is about 18mm **(single source)** | Raspberry Pi forums, t=338111 |
| Power | a 5V 3A USB-C supply | datasheet §4.1 |
| Ambient range | 0 to 50°C recommended; the governor throttles so the CPU never exceeds 85°C; continuous load "may need" further cooling | datasheet §5.6 |

---

## Conventional structure

- **A base (tub) and a lid**, both printed, with the board as its own part screwed to **four standoffs on its 58 × 49mm hole pattern**, M2.5 screws into heat-set inserts or self-tapping holes in the standoffs (R §6).
- **Openings on two faces:** one long wall carries USB-C, both micro-HDMI and (optionally) the A/V jack; the far short wall carries the four USB-A and the Ethernet jack. Each opening is cut round its plug's envelope and lines up with the socket's axis (R §6; mechanical drawing).
- **The microSD slot reached from outside:** an opening in the short wall opposite the USB and Ethernet, at the board's underside, so the card can be pulled with the case shut. The official case has one ("access to the microSD card"), and its fan accessory exhausts air through it.
- **Vents** for a board that runs all day: inlets low, outlets high, so air rises past the board by convection; or a fan. The official case without a fan has no vents and throttles.
- **A lid** located by a lip and held by screws, so it opens with a screwdriver (R §6).
- **Feet or a flat base** for a shelf; the board's underside clear of the floor of the case.

## Choices and decision rules

- **Board fixing:** heat-set M2.5 inserts in the standoffs when the board comes out more than a few times; self-tapping M2.5 holes otherwise (R §6).
- **Lid fixing:** screws through the lid into inserts in corner bosses (housing-electronics: about 7 to 7.5mm bosses for M2.5 inserts), or screws from underneath through the base into the lid. Snaps open without a screwdriver; this user asked for one.
- **Cooling** for "running all day":
  - passive: vent slots low on the walls or in the floor, and slots in the lid above the SoC; the warm air leaves at the top (inlet low, outlet high);
  - active: a small fan in the lid blowing onto a heatsink on the SoC, with inlets elsewhere. The official fan draws air in over the USB and Ethernet connectors and out through the microSD slot.
  - Tests of unvented plastic cases show 84 to 88°C and throttling under load; metal, fanned or ventilated designs stayed at 48 to 73°C without throttling (Geerling; Rowan).
- **Port openings and assembly:** the USB and Ethernet jacks stand past the board's edge, so the board cannot drop straight into a tub whose wall is drilled with closed holes in front of them. Either the openings in the base are open at the top (U-shaped, closed by the lid), or the wall is split at the board's height.
- **Opening size:** to the plug, not the socket. USB-A plugs' overmolds may be up to 16 × 8mm (USB 2.0 figure 6-9); an RJ45 plug's body is 11.68mm wide (ISO 8877), with its latch on one face; micro-HDMI is a 6.4 × 2.8mm Type D plug whose cable overmolds vary, and two must fit side by side 13.5mm apart.

## Rules of thumb

- Walls 2mm or more and uniform; 0.5mm clearance round the board (R §6).
- Standoffs at least 3mm tall: the jacks' locating tabs reach 2.5 to 2.6mm below the board **(single source)**. Standoff outside diameter at most the 6mm pad round each hole.
- Inside height: the USB-A jacks stand 16.0mm above the board, so the lid's underside must be above 16mm plus the board's top; the GPIO header is 8.5mm (mechanical drawing).
- Connector cutout: connector body + 0.3 to 0.5mm per side for FDM (R §6, Hubs says 1mm). The socket's mouth within about 1mm of the outside, or the outside counterbored, so the plug seats (R §6; housing-electronics).
- Insertion depths: USB-A plug contacts need at least 11.75mm of engagement length (USB 2.0 figure 6-9); USB-C about 6.65mm (aicad's catalog, typical).
- Vent slots about 2mm wide on 2mm webs (R §6), pointed at the top where they stand in an upright wall (designing-for-fdm).
- M2.5 heat-set insert hole from the insert's datasheet: about 3.6 to 4.1mm across depending on the maker, blind and deeper than the insert (insertguide.com: confirm on the insert's datasheet).

## Common beginner mistakes

- Openings sized to the socket, not the plug, so cables with chunky overmolds do not reach their seat; micro-HDMI cables are the usual victims, and owners shave their plugs to fit two side by side (forums t=305936, t=393550).
- Ports recessed behind a thick wall, so the plug cannot seat (R §6).
- Standoffs not on the 58 × 49mm pattern, or too short for the underside tabs.
- No vents: a sealed plastic case throttles under load (Geerling: 84°C; Rowan: 88°C, throttled to 428MHz).
- No way to the microSD card without opening the case.
- A lid that hits the USB jacks (16mm) or a HAT on the header.
- Closed holes in a one-piece wall in front of jacks that stand past the board's edge, so the board cannot go in.

## Checklist

- [ ] The board is its own part, 85 × 56 × 1.4mm, on four standoffs whose centres are within 0.2mm of the 58 × 49mm hole pattern (3.5mm from the edges), each 3mm or more tall and at most 6mm across.
- [ ] There is an opening, cut by the plug's envelope and centred within 0.3mm on the socket's axis, for USB-C (x = 11.2mm), micro-HDMI 0 (x = 26.0mm), micro-HDMI 1 (x = 39.5mm), the two USB-A pairs (y = 9.0 and 27.0mm) and Ethernet (y = 45.75mm).
- [ ] Each socket's mouth is within about 1mm of the outer face, or the outside is counterbored, so each plug seats.
- [ ] The two micro-HDMI openings let two plug overmolds sit side by side (13.5mm apart).
- [ ] An opening in the short wall opposite the USB and Ethernet, at the board's underside, lets the microSD card be removed with the lid on.
- [ ] Vents: inlet slots low (floor or low on the walls) and outlet slots high (the lid, over the SoC), about 2mm slots on 2mm webs; or a fan with inlets.
- [ ] The lid has a locating lip and is held by screws into inserts or self-tapping bosses.
- [ ] The lid clears the USB-A jacks (16.0mm above the board) and the GPIO header (8.5mm); the board keeps 0.5mm from the inner walls.
- [ ] Walls are 2mm or more and uniform.
- [ ] The board can be put in: no jack passes through a closed hole on the way in.

## How people ask

| How people ask | What they mean | Convention to apply |
|---|---|---|
| "my HDMI cable won't go in all the way with the case on", "plug too fat for the case" | opening sized to the socket, or the port recessed | openings cut by the plug envelope; mouth within about 1mm (forums t=305936, t=393550) |
| "Pi keeps throttling in its case", "case runs hot" | no airflow | vents low and high, or a fan (Geerling; Rowan; Raspberry Pi news) |
| "can I change the SD card without taking it apart" | microSD access | an opening at the card's edge (official case product page) |
| "case that opens with a screwdriver", "lid keeps popping off" | screwed lid | lip plus screws into inserts (R §6) |
| "screw holes don't line up" | standoffs off the pattern | 58 × 49mm from the drawing |

## Sources

- Raspberry Pi 4 Model B mechanical drawing, RP-008343-DS: https://datasheets.raspberrypi.com/rpi4/raspberry-pi-4-mechanical-drawing.pdf
- Raspberry Pi 4 Model B datasheet, release 1.1 (March 2024), §3 mechanical, §4.1 power, §5.6 thermals: https://datasheets.raspberrypi.com/rpi4/raspberry-pi-4-datasheet.pdf
- Raspberry Pi forums, "Raspberry 4B height" (board thickness, underside tabs): https://forums.raspberrypi.com/viewtopic.php?t=338111
- Raspberry Pi forums, "PI 4 microsd slot location?": https://forums.raspberrypi.com/viewtopic.php?t=250172
- Raspberry Pi board description (port and microSD locations): http://www.raspberryvi.org/pages/guides/board-description.html
- Raspberry Pi 4 Case product page (cut-outs, microSD access): https://www.raspberrypi.com/products/raspberry-pi-4-case/
- Raspberry Pi news, "New product: Raspberry Pi 4 Case Fan" (airflow path, 80°C throttle point): https://www.raspberrypi.com/news/new-raspberry-pi-4-case-fan/
- Jeff Geerling, "The best way to keep your cool running a Raspberry Pi 4": https://www.jeffgeerling.com/blog/2019/best-way-keep-your-cool-running-raspberry-pi-4/
- Martin Rowan, "Raspberry Pi 4 Cases, Temperature and CPU Throttling Under Load": https://www.martinrowan.co.uk/2019/09/raspberry-pi-4-cases-temperature-and-cpu-throttling-under-load/
- USB-IF, "USB 'A' Plug Form Factor" rev 1.0, appendix A (USB 2.0 figure 6-9: plug 12.00 × 4.50mm, overmold at most 16 × 8mm, 11.75mm minimum): https://www.usb.org/sites/default/files/CCWG_A_Plug_Form_Factor_Guideline_Revision_1.0_.pdf
- ISO 8877 (the 8P8C modular connector; plug body 11.68mm wide), via https://en.wikipedia.org/wiki/Modular_connector
- HDMI Type D (micro) connector, 6.4 × 2.8mm: https://en.wikipedia.org/wiki/HDMI
- Raspberry Pi forums, "Micro HDMI tight fit" (plugs shaved to fit side by side): https://forums.raspberrypi.com/viewtopic.php?t=305936
- Raspberry Pi forums, "Fixed Pi 500+ Micro HDMI Loose Connection (Case Too Thick)": https://forums.raspberrypi.com/viewtopic.php?t=393550
- Bud Industries, "Basics of Enclosure Cooling" (vent low and high): https://www.budind.com/blog/2012/08/basics-of-enclosure-cooling-white-paper/
- Dra Metal, "Enclosure Cooling and Ventilation Design" (inlet low, outlet high): https://drametal.com/blog/enclosure-cooling-ventilation-design/
- M2.5 heat-set insert dimensions (example hole range, datasheet first): https://insertguide.com/m2-5-heat-set-insert-dimensions-reference-for-3d-printed-parts/
- SD card (microSD 11 × 15 × 1.0mm, SD Association): https://en.wikipedia.org/wiki/SD_card
- Hubs, "Enclosure design for 3D printing" (via R §6): https://www.hubs.com/knowledge-base/enclosure-design-3d-printing-step-step-guide/
- `docs/superpowers/research/2026-10-01-construction-conventions.md` §6 (printed electronics enclosures), cited as R §6.
