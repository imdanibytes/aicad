"""The inch standards' tables (fasteners spec §2.1), each row in inches as the standard gives it and each table citing
the pages it was read from (read 2026-11-22 through plain web fetches; a value no page gave sits on a `typical`
source that says so). Generated once from the reading's notes, then kept by hand. Pure Python."""
from aicad.core.sources import Source
from aicad.fastener.table import INCH, StandardTable

# the nominal lengths inch screws are sold in (in): 1/8in steps to 1in, 1/4in to 4in, 1/2in to 6in, then whole
# inches to 12 (typical: the stockists' usual steps, Bolt Depot's length charts; ASME B18.3 lists none per size)
LENGTHS = (0.125, 0.1875, 0.25, 0.3125, 0.375, 0.5, 0.625, 0.75, 0.875, 1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 2.75,
           3.0, 3.25, 3.5, 3.75, 4.0, 4.5, 5.0, 5.5, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0)
LENGTHS_MM = tuple(round(v * INCH, 4) for v in LENGTHS)

_UNIFIED_SRC = Source('Unified Thread Standard (Wikipedia)', 'all rows, all columns', 'public', url='https://en.wikipedia.org/wiki/Unified_Thread_Standard',
    note='read 2026-11-22')
UNIFIED = StandardTable('ASME B1.1', 'Unified inch screw threads (UNC/UNF)', ('d', 'unc', 'unf'), {
    '#0': (0.06, None, 80.0),
    '#1': (0.073, 64.0, 72.0),
    '#2': (0.086, 56.0, 64.0),
    '#3': (0.099, 48.0, 56.0),
    '#4': (0.112, 40.0, 48.0),
    '#5': (0.125, 40.0, 44.0),
    '#6': (0.138, 32.0, 40.0),
    '#8': (0.164, 32.0, 36.0),
    '#10': (0.19, 24.0, 32.0),
    '#12': (0.216, 24.0, 28.0),
    '1/4': (0.25, 20.0, 28.0),
    '5/16': (0.3125, 18.0, 24.0),
    '3/8': (0.375, 16.0, 24.0),
    '7/16': (0.4375, 14.0, 20.0),
    '1/2': (0.5, 13.0, 20.0),
    '9/16': (0.5625, 12.0, 18.0),
    '5/8': (0.625, 11.0, 18.0),
    '3/4': (0.75, 10.0, 16.0),
    '7/8': (0.875, 9.0, 14.0),
    '1': (1.0, 8.0, 12.0),
    '1-1/8': (1.125, 7.0, 12.0),
    '1-1/4': (1.25, 7.0, 12.0),
    '1-3/8': (1.375, 6.0, 12.0),
    '1-1/2': (1.5, 6.0, 12.0),
}, _UNIFIED_SRC, inch=True, counts=('unc', 'unf'),
    notes='d = basic major diameter (#n: 0.060 + 0.013 n). #0 has no UNC (null). Threads per inch stored as floats.')

_CLEARANCE_SRC = Source('from memory (no page read: the web-fetch budget ran out before a clearance-hole page loaded)', 'all rows', 'typical', url='',
    note='2026-11-22. #0-#12: the common machinist close-fit / free-fit drill chart (#52/#50, #48/#46, #43/#41, #37/#35, #32/#30, #30/#29, #27/#25, #18/#16, #9/#7, #2/#1), put in close/normal; loose null. 1/4-7/16: close d+1/64, normal d+1/32, loose d+1/16; 1/2 up: close d+1/32, normal d+1/16, loose d+1/8 (rounded to 3 places). Believed to match ASME B18.2.8 for 1/4-1 normal/close; loose over 7/8 and all of 1-1/8 up are least certain.')
CLEARANCE = StandardTable('ASME B18.2.8', 'Clearance holes for inch bolts and screws', ('close', 'normal', 'loose'), {
    '#0': (0.0635, 0.07, None),
    '#1': (0.076, 0.081, None),
    '#2': (0.089, 0.096, None),
    '#3': (0.104, 0.11, None),
    '#4': (0.116, 0.1285, None),
    '#5': (0.1285, 0.136, None),
    '#6': (0.144, 0.1495, None),
    '#8': (0.1695, 0.177, None),
    '#10': (0.196, 0.201, None),
    '#12': (0.221, 0.228, None),
    '1/4': (0.266, 0.281, 0.297),
    '5/16': (0.328, 0.344, 0.359),
    '3/8': (0.391, 0.406, 0.422),
    '7/16': (0.453, 0.469, 0.484),
    '1/2': (0.531, 0.562, 0.625),
    '9/16': (0.594, 0.625, 0.688),
    '5/8': (0.656, 0.688, 0.75),
    '3/4': (0.781, 0.812, 0.875),
    '7/8': (0.906, 0.938, 1.0),
    '1': (1.031, 1.062, 1.125),
    '1-1/8': (1.156, 1.188, 1.25),
    '1-1/4': (1.281, 1.312, 1.375),
    '1-3/8': (1.406, 1.438, 1.5),
    '1-1/2': (1.531, 1.562, 1.625),
}, _CLEARANCE_SRC, inch=True,
    notes="1/4 and 3/8 read from AMESweb's clearance hole chart (https://amesweb.info/screws/Clearance-Hole-Chart.aspx, read 2026-10-25 for aicad's camera screws: close d + 1/64, normal d + 1/32, loose d + 3/64 to 7/16in); the rest FROM MEMORY, source kind 'typical'; verify against ASME B18.2.8 StandardTable 1 (or Machinery's Handbook) before treating as standard. Small-size loose fit left null.")

_SHCS_SRC = Source('AFT Fasteners: socket cap screws dimensions (ASME B18.3-2003)', 'all rows, A max, H max, J, T min', 'maker', url='https://www.aftfasteners.com/socket-cap-screws-dimensions-and-mechanical-properties/',
    note='read 2026-11-22; also Blue Devil alloy & stainless socket cap screws catalog page (ASME B18.3-1998): all rows, cross-check (maker, https://cdn2.shopify.com/s/files/1/0056/7856/3437/files/Socketscapalloy.pdf) read 2026-11-22; identical to AFT on every value')
SHCS = StandardTable('ASME B18.3 SHCS', 'Hexagon socket head cap screws, inch', ('A', 'H', 'J', 'T'), {
    '#0': (0.096, 0.06, 0.05, 0.025),
    '#1': (0.118, 0.073, 0.0625, 0.031),
    '#2': (0.14, 0.086, 0.0781, 0.038),
    '#3': (0.161, 0.099, 0.0781, 0.044),
    '#4': (0.183, 0.112, 0.0938, 0.051),
    '#5': (0.205, 0.125, 0.0938, 0.057),
    '#6': (0.226, 0.138, 0.1094, 0.064),
    '#8': (0.27, 0.164, 0.1406, 0.077),
    '#10': (0.312, 0.19, 0.1562, 0.09),
    '1/4': (0.375, 0.25, 0.1875, 0.12),
    '5/16': (0.469, 0.312, 0.25, 0.151),
    '3/8': (0.5625, 0.375, 0.3125, 0.182),  # A 1.5 D (the page prints 0.562)
    '7/16': (0.656, 0.438, 0.375, 0.213),
    '1/2': (0.75, 0.5, 0.375, 0.245),
    '5/8': (0.938, 0.625, 0.5, 0.307),
    '3/4': (1.125, 0.75, 0.625, 0.37),
    '7/8': (1.312, 0.875, 0.75, 0.432),
    '1': (1.5, 1.0, 0.75, 0.495),
    '1-1/4': (1.875, 1.25, 0.875, 0.62),
    '1-1/2': (2.25, 1.5, 1.0, 0.745),
}, _SHCS_SRC, inch=True,
    notes='J for #0 is 0.050 (not a fraction). Neither page lists #12, 9/16, 1-1/8 or 1-3/8 (they are omitted, not null). Spot-check 1/4: A 0.375, H 0.250, J 3/16 OK.')

_BHCS_SRC = Source('AFT Fasteners: socket cap screws dimensions, button head table', 'all rows, A max, H max, J nom, T min', 'maker', url='https://www.aftfasteners.com/socket-cap-screws-dimensions-and-mechanical-properties/',
    note='read 2026-11-22; single source, not cross-checked')
BHCS = StandardTable('ASME B18.3 BHCS', 'Hexagon socket button head cap screws, inch', ('A', 'H', 'J', 'T'), {
    '#4': (0.213, 0.059, 0.0625, 0.035),
    '#6': (0.262, 0.073, 0.0781, 0.044),
    '#8': (0.312, 0.087, 0.0938, 0.052),
    '#10': (0.361, 0.101, 0.125, 0.07),
    '1/4': (0.437, 0.132, 0.1562, 0.087),
    '5/16': (0.547, 0.166, 0.1875, 0.105),
    '3/8': (0.656, 0.199, 0.2188, 0.122),
    '1/2': (0.875, 0.265, 0.3125, 0.175),
    '5/8': (1.0, 0.331, 0.375, 0.21),
}, _BHCS_SRC, inch=True,
    notes='No #5, #12 or 7/16 in the standard series (none on the page).')

_FHCS_SRC = Source('fasten.it: ASME B18.3 StandardTable 2A, hexagon and spline flat countersunk head cap screws, inch', 'all rows: A = dk max theoretical sharp, H = k max, J = S nom, T = t min', 'public', url='https://www.fasten.it/en/norms/norm/asme_b18.3_table_2a',
    note="read 2026-11-22; page prints #5 k as '0.90' (typo, read 0.090); page notes the norm edition is cancelled; also AFT Fasteners: socket cap screws dimensions, flat head table: #4 to 3/4 cross-check (A sharp max, H ref, J, T) (maker, https://www.aftfasteners.com/socket-cap-screws-dimensions-and-mechanical-properties/) read 2026-11-22; agrees with fasten.it on every #4-3/4 value")
FHCS = StandardTable('ASME B18.3 FHCS', 'Hexagon socket flat countersunk (82 deg) head cap screws, inch', ('A', 'H', 'J', 'T'), {
    '#0': (0.138, 0.044, 0.035, 0.025),
    '#1': (0.168, 0.054, 0.05, 0.031),
    '#2': (0.197, 0.064, 0.05, 0.038),
    '#3': (0.226, 0.073, 0.0625, 0.044),
    '#4': (0.255, 0.083, 0.0625, 0.055),
    '#5': (0.281, 0.09, 0.0781, 0.061),
    '#6': (0.307, 0.097, 0.0781, 0.066),
    '#8': (0.359, 0.112, 0.0938, 0.076),
    '#10': (0.411, 0.127, 0.125, 0.087),
    '1/4': (0.531, 0.161, 0.1562, 0.111),
    '5/16': (0.656, 0.198, 0.1875, 0.135),
    '3/8': (0.781, 0.234, 0.2188, 0.159),
    '7/16': (0.844, 0.234, 0.25, 0.159),
    '1/2': (0.938, 0.251, 0.3125, 0.172),
    '5/8': (1.188, 0.324, 0.375, 0.22),
    '3/4': (1.438, 0.396, 0.5, 0.22),
    '7/8': (1.688, 0.468, 0.5625, 0.248),
    '1': (1.938, 0.54, 0.625, 0.297),
    '1-1/8': (2.188, 0.611, 0.75, 0.325),
    '1-1/4': (2.438, 0.683, 0.875, 0.358),
    '1-3/8': (2.688, 0.755, 0.875, 0.402),
    '1-1/2': (2.938, 0.827, 1.0, 0.435),
}, _FHCS_SRC, inch=True,
    notes='H is the reference head height (fasten.it labels it k max). 7/16 shares head height with 3/8 and 3/4 shares T with 5/8, as both pages print.')

_SSS_SRC = Source('torqbolt: ASME B18.3 hexagon and spline socket set screws', 'all rows: J hex socket, T = T_H min, C cup point max', 'public', url='https://torqbolt.com/asme-b18-3-hexagon-and-spline-socket-set-screws-dimensions-standards-specifications',
    note='read 2026-11-22; also gives T_S (short screws) min: #0 .026, #1 .035, #2 .040, #3 .040, #4 .045, #5/#6 .055, #8/#10 .080, 1/4 up = T_H, 1 none; also AFT Fasteners: socket set screws dimensions: 1/4 to 1 cross-check of J, T, C (maker, https://www.aftfasteners.com/socket-set-screws-dimensions-mechanical-properties/) read 2026-11-22; agrees; Brighton-Best: hexagon socket set screw cup point (ASME B18.3): #0 to 1 J cross-check (maker, https://www.brightonbest.com/download/pds/Hexagon_Socket_Set_Screw_Cup_Point_2019.pdf) read 2026-11-22; J agrees; its T and C columns were not legible to the fetch')
SSS = StandardTable('ASME B18.3 SSS', 'Hexagon socket set screws, inch', ('J', 'T', 'C'), {
    '#0': (0.028, 0.05, 0.033),
    '#1': (0.035, 0.06, 0.04),
    '#2': (0.035, 0.06, 0.047),
    '#3': (0.05, 0.07, 0.054),
    '#4': (0.05, 0.07, 0.061),
    '#5': (0.0625, 0.08, 0.067),
    '#6': (0.0625, 0.08, 0.074),
    '#8': (0.0781, 0.09, 0.087),
    '#10': (0.0938, 0.1, 0.102),
    '1/4': (0.125, 0.125, 0.132),
    '5/16': (0.1562, 0.156, 0.172),
    '3/8': (0.1875, 0.188, 0.212),
    '7/16': (0.2188, 0.219, 0.252),
    '1/2': (0.25, 0.25, 0.291),
    '5/8': (0.3125, 0.312, 0.371),
    '3/4': (0.375, 0.375, 0.45),
    '7/8': (0.5, 0.5, 0.53),
    '1': (0.5625, 0.562, 0.609),
}, _SSS_SRC, inch=True,
    notes='T is T_H, the minimum key engagement for longer screws; short set screws have less (T_S, see source note). No 9/16 row.')

_HEX_CAP_SRC = Source('Blue Devil hex cap screw grade 5/8 catalog page (ASME B18.2.1-1996)', 'all rows but 1-3/8: F basic/max, H basic/max, thread lengths', 'maker', url='https://cdn2.shopify.com/s/files/1/0056/7856/3437/files/CapScrewgr5-8.pdf',
    note="read 2026-11-22; the fetch rendered 1-1/2 H basic as '1-5/16', clearly a misread of 15/16 (max 0.974); also Engineering ToolBox: US hex bolts, inches: F for 5/16 to 1-1/2 cross-check, and 1-3/8 F 2-1/16 (public, https://engineeringtoolbox.com/hex-bolts-inches-d_2051.html) read 2026-11-22; agrees")
HEX_CAP = StandardTable('ASME B18.2.1', 'Hex cap screws (finished hex bolts), inch', ('F', 'H'), {
    '1/4': (0.438, 0.163),
    '5/16': (0.5, 0.211),
    '3/8': (0.562, 0.243),
    '7/16': (0.625, 0.291),
    '1/2': (0.75, 0.323),
    '9/16': (0.812, 0.371),
    '5/8': (0.938, 0.403),
    '3/4': (1.125, 0.483),
    '7/8': (1.312, 0.563),
    '1': (1.5, 0.627),
    '1-1/8': (1.688, 0.718),
    '1-1/4': (1.875, 0.813),
    '1-3/8': (2.062, 0.878),
    '1-1/2': (2.25, 0.974),
}, _HEX_CAP_SRC, inch=True,
    notes="F is width across flats basic = max; H is head height MAX (basic: 1/4 5/32, 5/16 13/64, 3/8 15/64, 7/16 9/32, 1/2 5/16, 9/16 23/64, 5/8 25/64, 3/4 15/32, 7/8 35/64, 1 39/64, 1-1/8 11/16, 1-1/4 25/32, 1-3/8 27/32, 1-1/2 15/16). 1-3/8 H max 0.878 is FROM MEMORY (basic 27/32), no page read gave it. Thread length LT = 2D + 1/4 in for L <= 6 in, 2D + 1/2 in for L > 6 in (the maker page's LT columns follow this exactly: 1/4 0.750/1.000 ... 1-1/2 3.250/3.500).")

_HEX_NUT_SRC = Source('Blue Devil finished hex nuts catalog page (ANSI/ASME B18.2.2)', 'all rows: F basic/max, H basic/max', 'maker', url='https://cdn2.shopify.com/s/files/1/0056/7856/3437/files/Nutsfingr2galvss.pdf',
    note='read 2026-11-22')
HEX_NUT = StandardTable('ASME B18.2.2 hex nut', 'Hex nuts (finished), inch', ('F', 'H'), {
    '1/4': (7/16, 7/32),
    '5/16': (1/2, 17/64),
    '3/8': (9/16, 21/64),
    '7/16': (11/16, 3/8),
    '1/2': (3/4, 7/16),
    '9/16': (7/8, 31/64),
    '5/8': (15/16, 35/64),
    '3/4': (1 + 1/8, 41/64),
    '7/8': (1 + 5/16, 3/4),
    '1': (1 + 1/2, 55/64),
    '1-1/8': (1 + 11/16, 31/32),
    '1-1/4': (1 + 7/8, 1 + 1/16),
    '1-3/8': (2 + 1/16, 1 + 11/64),
    '1-1/2': (2 + 1/4, 1 + 9/32),
}, _HEX_NUT_SRC, inch=True,
    notes='the basic F and H (the page gives basic and max; a model takes the basic size)')

_JAM_NUT_SRC = Source('Blue Devil hex jam nuts catalog page (ANSI/ASME B18.2.2-1987)', 'all rows: F basic/max, H basic/max', 'maker', url='https://cdn2.shopify.com/s/files/1/0056/7856/3437/files/Nutsjam.pdf?2514',
    note='read 2026-11-22')
JAM_NUT = StandardTable('ASME B18.2.2 jam nut', 'Hex jam nuts, inch', ('F', 'H'), {
    '1/4': (7/16, 5/32),
    '5/16': (1/2, 3/16),
    '3/8': (9/16, 7/32),
    '7/16': (11/16, 1/4),
    '1/2': (3/4, 5/16),
    '9/16': (7/8, 5/16),
    '5/8': (15/16, 3/8),
    '3/4': (1 + 1/8, 27/64),
    '7/8': (1 + 5/16, 31/64),
    '1': (1 + 1/2, 35/64),
    '1-1/8': (1 + 11/16, 39/64),
    '1-1/4': (1 + 7/8, 23/32),
    '1-3/8': (2 + 1/16, 25/32),
    '1-1/2': (2 + 1/4, 27/32),
}, _JAM_NUT_SRC, inch=True,
    notes='the basic F and H')

_MS_NUT_SRC = Source('torqbolt: ANSI B18.6.3 square and hexagon machine screw nuts', 'all rows: F basic/max, H max', 'public', url='https://torqbolt.com/asme-b18-6-3-square-and-hexagon-machine-screw-nuts-dimensions-standards-specifications',
    note='read 2026-11-22; one table covers square and hex nuts (same F and H)')
MS_NUT = StandardTable('ASME B18.6.3 nut', 'Hex machine screw nuts', ('F', 'H'), {
    '#0': (5/32, 3/64),
    '#1': (5/32, 3/64),
    '#2': (3/16, 1/16),
    '#3': (3/16, 1/16),
    '#4': (1/4, 3/32),
    '#5': (5/16, 7/64),
    '#6': (5/16, 7/64),
    '#8': (11/32, 1/8),
    '#10': (3/8, 1/8),
    '#12': (7/16, 5/32),
    '1/4': (7/16, 3/16),
    '5/16': (9/16, 7/32),
    '3/8': (5/8, 1/4),
}, _MS_NUT_SRC, inch=True,
    notes="the basic F and H (now in ASME B18.2.2 as hex machine screw nuts); the page gives max heights, the basic ones are the standard's nominal (#6: 5/16 x 7/64)")

_NYLOC_SRC = Source('Fastenal nylon insert lock nut NE spec sheet (ASME B18.16.6)', '1/4 to 1-1/2: F max, H max', 'maker', url='https://www.jmesales.com/content/docs/Fastenal/NYLK.NE.N2.Z.05.pdf',
    note='read 2026-11-22; also CQ NE locknuts spec: 1/4 to 1-1/2 cross-check (maker, https://www.fastenersplus.com/cdn/shop/files/CQ-NE-Locknuts-Spec.pdf) read 2026-11-22; agrees (no 1-3/8 row); fasten.it: ASME B18.16.6: 1/4 to 1 cross-check of F max (B max) and H min (D min) (public, https://www.fasten.it/norms/norm/asme_b18.16.6) read 2026-11-22; agrees; Albany County Fasteners: US nylon inserted hex lock nut size chart: #4 to #10 (single values, read as max) (maker, https://www.albanycountyfasteners.com/media/12/71/f4/1754864043/us-nylon-inserted-hex-lock-nut-size-chart.pdf) read 2026-11-22; not stated as max or which standard; its #12 row duplicated the 1/4 row (0.439/0.328) so #12 is left out')
NYLOC = StandardTable('ASME B18.16.6', 'Nylon insert lock nuts, inch', ('F', 'H'), {
    '#4': (0.251, 0.153),
    '#6': (0.313, 0.188),
    '#8': (0.345, 0.239),
    '#10': (0.376, 0.249),
    '1/4': (0.439, 0.328),
    '5/16': (0.502, 0.359),
    '3/8': (0.564, 0.468),
    '7/16': (0.627, 0.468),
    '1/2': (0.752, 0.609),
    '9/16': (0.877, 0.656),
    '5/8': (0.94, 0.765),
    '3/4': (1.064, 0.89),
    '7/8': (1.252, 0.999),
    '1': (1.44, 1.078),
    '1-1/8': (1.627, 1.203),
    '1-1/4': (1.815, 1.422),
    '1-3/8': (2.008, 1.609),
    '1-1/2': (2.197, 1.64),
}, _NYLOC_SRC, inch=True,
    notes='F is width across flats MAX as the standard tables print it: from 3/4 up the lock-nut F is smaller than the plain hex nut (1.064 vs 1.125, i.e. 1-1/16, 1-1/4, 1-7/16 ...), all three 1/4-1 sources agree. H is overall height max. #4-#10 from one chart only.')

_PAN_SRC = Source('AFT Fasteners pan head machine screw dimensions brochure (PDF)', 'all rows: A max, H1 max (recessed head height), Phillips driver size', 'maker', url='https://www.aftfasteners.com/content/Brochures/Pan%20Head%20Machine%20Screw%20Dimensions%20_%20AFT%20Fasteners.pdf',
    note='read 2026-11-22; the slotted & Phillips table gives H (slotted, e.g. #6 0.082) and H1 (recessed, #6 0.097); H here is H1; also Spaenaur Catalog 14 p.R10 inch head dimension chart (ASME B18.6.3-2013): pan A max cross-check (maker, https://cdn.shopify.com/s/files/1/0791/0201/7855/files/Screws-Head-Dimensions-Chart-Inch-R9-to-R10_db3c39ab-cee8-4aa3-8f06-d5af0463ea6e.pdf) read 2026-11-22; A agrees; its pan H is the slotted height')
PAN = StandardTable('ASME B18.6.3 pan', 'Type I cross recessed (Phillips) pan head machine screws', ('A', 'H', 'recess'), {
    '#2': (0.167, 0.062, 1.0),
    '#3': (0.193, 0.071, 1.0),
    '#4': (0.219, 0.08, 1.0),
    '#5': (0.245, 0.089, 2.0),
    '#6': (0.27, 0.097, 2.0),
    '#8': (0.322, 0.115, 2.0),
    '#10': (0.373, 0.133, 2.0),
    '#12': (0.425, 0.151, 3.0),
    '1/4': (0.492, 0.175, 3.0),
    '5/16': (0.615, 0.218, 4.0),
    '3/8': (0.74, 0.261, 4.0),
}, _PAN_SRC, inch=True, counts=('recess',),
    notes="Phillips pan heads are taller than slotted (H1 vs H). The page does not print 'max' explicitly over A and H1; the first of each pair was read as max.")

_FLAT_SRC = Source('AFT Fasteners: 82 degree flat head machine screws', 'all rows: A max, H max, Phillips driver', 'maker', url='https://www.aftfasteners.com/82-degree-flat-head-machine-screws-dimensions-specifications/',
    note='read 2026-11-22; also Spaenaur Catalog 14 p.R10 inch head dimension chart (ASME B18.6.3-2013): A and H cross-check (maker, https://cdn.shopify.com/s/files/1/0791/0201/7855/files/Screws-Head-Dimensions-Chart-Inch-R9-to-R10_db3c39ab-cee8-4aa3-8f06-d5af0463ea6e.pdf) read 2026-11-22; agrees except #8 A printed 0.287 (typo for 0.312)')
FLAT = StandardTable('ASME B18.6.3 flat', '82 deg flat countersunk head machine screws (Phillips)', ('A', 'H', 'recess'), {
    '#2': (0.162, 0.051, 1.0),
    '#3': (0.187, 0.059, 1.0),
    '#4': (0.212, 0.067, 1.0),
    '#5': (0.237, 0.075, 2.0),
    '#6': (0.262, 0.083, 2.0),
    '#8': (0.312, 0.1, 2.0),
    '#10': (0.362, 0.116, 2.0),
    '#12': (0.412, 0.132, 3.0),
    '1/4': (0.477, 0.153, 3.0),
    '5/16': (0.597, 0.191, 4.0),
    '3/8': (0.717, 0.23, 4.0),
}, _FLAT_SRC, inch=True, counts=('recess',),
    notes="CAUTION on A: both pages print A max = 0.262 for #6, but H 0.083 with an 82 deg cone needs a sharp diameter near 0.279 ((0.279-0.138)/2/tan41 = 0.081). The same Spaenaur chart gives the OVAL head (same countersunk geometry) A max 0.172/0.199/0.225/0.252/0.279/0.332/0.385/0.438/0.507/0.635/0.762 for #2..3/8. So 0.262 etc. is very likely the edge-rounded/absolute value and the oval column the theoretical sharp max. For a countersink cone use the sharp values (see 'ASME B18.6.3 oval' A); this is an inference, not printed on a flat-head page.")

_OVAL_SRC = Source('Spaenaur Catalog 14 p.R10 inch head dimension chart (ASME B18.6.3-2013)', 'A max and overall head height max', 'maker', url='https://cdn.shopify.com/s/files/1/0791/0201/7855/files/Screws-Head-Dimensions-Chart-Inch-R9-to-R10_db3c39ab-cee8-4aa3-8f06-d5af0463ea6e.pdf',
    note='read 2026-11-22; also AFT Fasteners: oval head machine screws: H (side height max), total height, Phillips driver (maker, https://www.aftfasteners.com/oval-head-machine-screws-dimensions-and-specifications/) read 2026-11-22; totals agree with Spaenaur; its A column prints 0.262-series (see flat note); the O column could not be isolated by the fetch')
OVAL = StandardTable('ASME B18.6.3 oval', '82 deg oval countersunk head machine screws (Phillips or slotted)', ('A', 'H', 'O', 'recess'), {
    '#2': (0.172, 0.051, 0.029, 1.0),
    '#3': (0.199, 0.059, 0.033, 1.0),
    '#4': (0.225, 0.067, 0.037, 1.0),
    '#5': (0.252, 0.075, 0.041, 2.0),
    '#6': (0.279, 0.083, 0.045, 2.0),
    '#8': (0.332, 0.1, 0.052, 2.0),
    '#10': (0.385, 0.116, 0.06, 2.0),
    '#12': (0.438, 0.132, 0.068, 3.0),
    '1/4': (0.507, 0.153, 0.079, 3.0),
    '5/16': (0.635, 0.191, 0.099, 4.0),
    '3/8': (0.762, 0.23, 0.117, 4.0),
}, _OVAL_SRC, inch=True, counts=('recess',),
    notes="O (raised/oval height max) is DERIVED: total head height max minus H max (both read): total #2 .080, #3 .092, #4 .104, #5 .116, #6 .128, #8 .152, #10 .176, #12 .200, 1/4 .232, 5/16 .290, 3/8 .347. The standard's own O max column was not read. Spot-check #6: A 0.279, H 0.083, total 0.128 OK.")

_WASHER_N_SRC = Source('Engineers Edge: flat plain ANSI Type A washer size table', 'all rows: ID, OD, thickness basic', 'public', url='https://engineersedge.com/plain_washers.htm',
    note='read 2026-11-22; rows below 1/4 carry no N/W series in the table (one series); three unlabelled rows above No. 6 (0.078/0.188/0.020, 0.094/0.250/0.020, 0.125/0.312/0.032): only the last is used, as #4, matching the SAE #4 washer (1/8 x 5/16)')
WASHER_N = StandardTable('ASME B18.22.1 N', 'Type A plain washers, narrow series (ASME B18.21.1 / B18.22.1)', ('ID', 'OD', 't'), {
    '#4': (0.125, 0.312, 0.032),
    '#6': (0.156, 0.375, 0.049),
    '#8': (0.188, 0.438, 0.049),
    '#10': (0.219, 0.5, 0.049),
    '#12': (0.25, 0.562, 0.065),
    '1/4': (0.281, 0.625, 0.065),
    '5/16': (0.344, 0.688, 0.065),
    '3/8': (0.406, 0.812, 0.065),
    '7/16': (0.469, 0.922, 0.065),
    '1/2': (0.531, 1.062, 0.095),
    '9/16': (0.594, 1.156, 0.095),
    '5/8': (0.656, 1.312, 0.095),
    '3/4': (0.812, 1.469, 0.134),
    '7/8': (0.938, 1.75, 0.134),
    '1': (1.062, 2.0, 0.134),
    '1-1/8': (1.25, 2.25, 0.134),
    '1-1/4': (1.375, 2.5, 0.165),
    '1-3/8': (1.5, 2.75, 0.165),
    '1-1/2': (1.625, 3.0, 0.165),
}, _WASHER_N_SRC, inch=True,
    notes="Basic dimensions. #4-#12 are the single (unseriesed) rows, repeated in N and W. #2 not given: the table's unlabelled 0.094 x 0.250 x 0.020 row may be it, not used.")

_WASHER_W_SRC = Source('Engineers Edge: flat plain ANSI Type A washer size table', 'all rows: ID, OD, thickness basic', 'public', url='https://engineersedge.com/plain_washers.htm',
    note='read 2026-11-22; rows below 1/4 carry no N/W series in the table (one series); three unlabelled rows above No. 6 (0.078/0.188/0.020, 0.094/0.250/0.020, 0.125/0.312/0.032): only the last is used, as #4, matching the SAE #4 washer (1/8 x 5/16)')
WASHER_W = StandardTable('ASME B18.22.1 W', 'Type A plain washers, wide series (ASME B18.21.1 / B18.22.1)', ('ID', 'OD', 't'), {
    '#4': (0.125, 0.312, 0.032),
    '#6': (0.156, 0.375, 0.049),
    '#8': (0.188, 0.438, 0.049),
    '#10': (0.219, 0.5, 0.049),
    '#12': (0.25, 0.562, 0.065),
    '1/4': (0.312, 0.734, 0.065),
    '5/16': (0.375, 0.875, 0.083),
    '3/8': (0.438, 1.0, 0.083),
    '7/16': (0.5, 1.25, 0.083),
    '1/2': (0.562, 1.375, 0.109),
    '9/16': (0.625, 1.469, 0.109),
    '5/8': (0.688, 1.75, 0.134),
    '3/4': (0.812, 2.0, 0.148),
    '7/8': (0.938, 2.25, 0.165),
    '1': (1.062, 2.5, 0.165),
    '1-1/8': (1.25, 2.75, 0.165),
    '1-1/4': (1.375, 3.0, 0.165),
    '1-3/8': (1.5, 3.25, 0.18),
    '1-1/2': (1.625, 3.5, 0.18),
}, _WASHER_W_SRC, inch=True,
    notes='Basic dimensions. #4-#12 as in N (single series).')

