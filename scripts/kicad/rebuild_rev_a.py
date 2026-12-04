"""Rebuild the fixed Rev A layout from the supplied schematic and libraries.

Run with KiCad 10 Python and a new destination directory as the sole argument.
The geometry below is specific to Rev A. Generated item UUIDs may change.
"""

from pathlib import Path
import math, re, shutil, subprocess, sys, tempfile, xml.etree.ElementTree as ET
import pcbnew as k

if len(sys.argv) != 2 or not __debug__:
    raise SystemExit("Usage: KiCad python rebuild_rev_a.py NEW_DIRECTORY")
src = Path(__file__).resolve().parents[2] / "hardware" / "zigbee_from_schematic"
out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=False)
name = "Zigbee_From_Schematic"
for fn in [
    name + ".kicad_sch",
    name + ".kicad_pro",
    "Controller.kicad_sym",
    "sym-lib-table",
    "fp-lib-table",
]:
    shutil.copy2(src / fn, out / fn)
for folder in ["Controller.pretty", "Connector_Controller.pretty", "Models.3dshapes"]:
    shutil.copytree(src / folder, out / folder)
cli = Path(sys.executable).with_name(
    "kicad-cli.exe" if sys.platform == "win32" else "kicad-cli"
)
if not cli.is_file():
    cli = "kicad-cli"


def call(*args):
    subprocess.run([cli, *args], cwd=out, check=True)


def wr(p, s):
    Path(p).write_text(s, encoding="utf8", newline="\n")


call(
    "sch",
    "export",
    "netlist",
    "--format",
    "kicadxml",
    "-o",
    "connectivity.xml",
    name + ".kicad_sch",
)
xml = ET.parse(out / "connectivity.xml")
with tempfile.TemporaryDirectory() as temp:
    fresh = Path(temp) / "empty.kicad_pcb"
    empty = k.NewBoard(str(fresh))
    assert k.SaveBoard(str(fresh), empty, True)
    blank = fresh.read_text(encoding="utf8")
comps = {e.get("ref"): e for e in xml.findall("components/comp")}
nets = {
    e.get("name"): {(a.get("ref"), a.get("pin")): a for a in e.findall("node")}
    for e in xml.findall("nets/net")
}
pinmap = {key: (n, node) for n, nodes in nets.items() for key, node in nodes.items()}
F, B, S, T = k.F_Cu, k.B_Cu, k.F_SilkS, k.B_SilkS
mm = lambda a: round(a * 1e6)


def v(x, y):
    return k.VECTOR2I(mm(x + 100), mm(y + 70))


def xy(pt):
    return (round(pt.x / 1e6 - 100, 6), round(pt.y / 1e6 - 70, 6))


def wh(x, y):
    return k.VECTOR2I(mm(x), mm(y))


def pos(r, x, y, a, side=None):
    f = fs[r]
    if side is not None and f.GetLayer() != side:
        f.Flip(f.GetPosition(), k.FLIP_DIRECTION_TOP_BOTTOM)
    f.SetOrientationDegrees(a)
    f.SetPosition(v(x, y))


def pad(s):
    r, n = s.split(".")
    return next(p for p in fs[r].Pads() if p.GetNumber() == n)


def pt(s):
    return xy(pad(s).GetPosition()) if isinstance(s, str) else s


def net(s):
    return pad(s).GetNetname() if "." in s and s[0] in "UJCRDQ" else s


def via(n, x, y, wide=False):
    t = k.PCB_VIA(b)
    t.SetPosition(v(x, y))
    t.SetLayerPair(F, B)
    t.SetWidth(mm(0.8 if wide else 0.65))
    t.SetDrill(mm(0.4 if wide else 0.3))
    t.SetNet(b.FindNet(net(n)))
    b.Add(t)
    return (x, y)


def tr(layer, width, *points, n=None):
    pins = [net(i) for i in points if isinstance(i, str)]
    n = net(n) if n else pins[0]
    assert all(q == n for q in pins), (points, pins, n)
    for p, q in zip(points, points[1:]):
        x, y = pt(p)
        X, Y = pt(q)
        if abs(X - x) + abs(Y - y) < 1e-6:
            continue
        if min(abs(X - x), abs(Y - y), abs(abs(X - x) - abs(Y - y))) > 1e-5:
            print("angle", n, p, q, pt(p), pt(q))
        t = k.PCB_TRACK(b)
        t.SetLayer(layer)
        t.SetStart(v(x, y))
        t.SetEnd(v(X, Y))
        t.SetWidth(mm(width))
        t.SetNet(b.FindNet(n))
        b.Add(t)


def zone(n, layer, pri, title, pts, th=0.25, gap=0.25):
    z = k.ZONE(b)
    z.SetNet(b.FindNet(net(n)))
    z.SetLayer(layer)
    z.SetAssignedPriority(pri)
    z.SetZoneName(title)
    z.SetLocalClearance(mm(gap))
    z.SetMinThickness(mm(th))
    z.SetPadConnection(k.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(k.ISLAND_REMOVAL_MODE_ALWAYS)
    poly = k.SHAPE_LINE_CHAIN()
    for p in pts:
        poly.Append(v(*p))
    poly.SetClosed(True)
    z.AddPolygon(poly)
    b.Add(z)


def text(layer, t, x, y, a=0, h=0.85, width=0.75, stroke=0.14):
    i = k.PCB_TEXT(b)
    i.SetLayer(layer)
    i.SetText(t)
    i.SetTextSize(wh(width, h))
    i.SetTextThickness(mm(stroke))
    i.SetMirrored(layer == T)
    i.SetTextAngleDegrees(a)
    i.SetPosition(v(x, y))
    b.Add(i)
    return i


def ln(layer, *pts, width=0.15):
    for p, q in zip(pts, pts[1:]):
        i = k.PCB_SHAPE(b)
        i.SetShape(k.SHAPE_T_SEGMENT)
        i.SetStart(v(*p))
        i.SetEnd(v(*q))
        i.SetWidth(mm(width))
        i.SetLayer(layer)
        b.Add(i)


def ref(r, x, y, a=0, show=True):
    f = fs[r]
    i = f.Reference()
    i.SetVisible(show)
    i.SetLayer(S if f.GetLayer() == F else T)
    i.SetMirrored(f.GetLayer() == B)
    i.SetTextSize(wh(0.66, 0.8))
    i.SetTextThickness(mm(0.12))
    i.SetKeepUpright(True)
    i.SetTextAngleDegrees(a)
    i.SetPosition(v(x, y))


pcb = out / (name + ".kicad_pcb")
stack = """(stackup
 (layer "F.SilkS" (type "Top Silk Screen"))
 (layer "F.Paste" (type "Top Solder Paste"))
 (layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
 (layer "F.Cu" (type "copper") (thickness 0.035))
 (layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
 (layer "B.Cu" (type "copper") (thickness 0.035))
 (layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
 (layer "B.Paste" (type "Bottom Solder Paste"))
 (layer "B.SilkS" (type "Bottom Silk Screen"))
 (copper_finish "None") (dielectric_constraints no))"""
wr(pcb, blank.replace("(setup", "(setup\n" + stack))
b = k.LoadBoard(str(pcb))
assert len(b.GetFootprints()) == len(b.GetTracks()) == len(b.Zones()) == 0
b.GetDesignSettings().SetAuxOrigin(v(0, 54))
b.GetDesignSettings().SetGridOrigin(v(0, 0))
tb = k.TITLE_BLOCK()
tb.SetTitle("Zigbee LED controller")
tb.SetCompany("VlasovLabTech")
tb.SetRevision("A")
tb.SetDate("2026-12-04")
tb.SetComment(0, "70 x 54 mm, 2 copper layers, 35 um, FR-4 1.6 mm")
tb.SetComment(1, "12 V input, two PWM channels and switched ARGB")
b.SetTitleBlock(tb)
for n in nets:
    b.Add(k.NETINFO_ITEM(b, n))
fs = {}
hold = []
plug = k.PCB_IO_MGR.FindPlugin(k.PCB_IO_MGR.KICAD_SEXP)
done = set()
for r in [*comps, "H1", "H2", "H3", "H4"]:
    mech = r.startswith("H")
    if mech:
        nickname, fp = "MountingHole", "MountingHole_3.2mm_M3"
    else:
        nickname, fp = comps[r].findtext("footprint").split(":")
    nickname = "Controller" if mech else nickname
    f = plug.FootprintLoad(str(out / (nickname + ".pretty")), fp)
    assert f
    f.SetFPIDAsString(nickname + ":" + fp)
    f.SetReference(r)
    b.Add(f)
    fs[r] = f
    if mech:
        f.SetValue("M3")
        f.SetAttributes(
            f.GetAttributes()
            | k.FP_BOARD_ONLY
            | k.FP_EXCLUDE_FROM_BOM
            | k.FP_EXCLUDE_FROM_POS_FILES
        )
        f.Reference().SetVisible(False)
        continue
    e = comps[r]
    f.SetValue(e.findtext("value"))
    f.SetSheetname("/")
    f.SetSheetfile(name + ".kicad_sch")
    f.SetPath(k.KIID_PATH(e.find("sheetpath").get("tstamps") + e.findtext("tstamps")))
    f.SetDNP(e.find("property[@name='dnp']") is not None)
    for field in e.findall("fields/field"):
        key = field.get("name")
        if key == "Footprint":
            continue
        f.SetField(key, field.text or "")
        f.GetField(key).SetVisible(False)
    for p in f.Pads():
        num = p.GetNumber()
        if not num:
            continue
        n, node = pinmap[r, num]
        p.SetNet(b.FindNet(n))
        p.SetPinFunction(node.get("pinfunction", "").removesuffix("_" + num))
        p.SetPinType(node.get("pintype", ""))

# Rounded outline, unplated holes and screw head clearances.
E = k.Edge_Cuts
for p, q in [
    ((3, 0), (67, 0)),
    ((70, 3), (70, 51)),
    ((67, 54), (3, 54)),
    ((0, 51), (0, 3)),
]:
    ln(E, p, q, width=0.05)
for x, y, a in [(67, 3, -90), (67, 51, 0), (3, 51, 90), (3, 3, 180)]:
    arc = k.PCB_SHAPE(b)
    arc.SetLayer(E)
    arc.SetShape(k.SHAPE_T_ARC)
    arc.SetWidth(mm(0.05))
    arc.SetArcGeometry(
        *(
            v(
                x + 3 * math.cos(math.radians(a + d)),
                y + 3 * math.sin(math.radians(a + d)),
            )
            for d in [0, 45, 90]
        )
    )
    b.Add(arc)
for j, (x, y) in enumerate([(4, 4), (66, 4), (4, 50), (66, 50)], 1):
    r = "H" + str(j)
    pos(r, x, y, 0)
    fs[r].SetLocked(True)
    z = k.ZONE(b)
    z.SetIsRuleArea(True)
    z.SetLayerSet(k.LSET.ExternalCuMask())
    z.SetZoneName("M3 clearance " + r)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowFootprints(False)
    poly = k.SHAPE_LINE_CHAIN()
    for i in range(64):
        a = math.pi * i / 32
        poly.Append(v(x + 3.35 * math.cos(a), y + 3.35 * math.sin(a)))
    poly.SetClosed(True)
    z.AddPolygon(poly)
    b.Add(z)

# Component coordinates in mm from the upper left, with positive Y downwards.
pos("U2", 32, 9.6, 0)
pos("U1", 10.1, 32, 90)
pos("J2", 52, 3.4, 0)
for r, x in [("J4", 21.5), ("J1", 32.5), ("J3", 43.5), ("J5", 53.25)]:
    pos(r, x, 49.65, 0)
for j, y in enumerate((9.3, 13.6, 17.9)):
    pos("J" + str(6 + j), 8.5, y, -90)
    pos("R" + str(4 + j), 14, y, 180)
pos("D1", 11.5, 3.3, 180)
pos("R2", 15.6, 4.55, -90)
pos("R3", 44.7, 8.55, 0)
pos("C1", 38.7, 36.5, 90)
pos("C2", 32.7, 36.5, 90)
for off, q, u, c, r in [(0, 2, 4, 12, 11), (22, 1, 3, 10, 7)]:
    pos("Q" + str(q), 25 + off, 37.55, -90)
    pos("U" + str(u), 24.045 + off, 26.35, -90)
    pos("C" + str(c), 27.15 + off, 26.35, 90)
    pos("C" + str(c + 1), 29.45 + off, 26.35, 90)
    pos("R" + str(r), 23.095 + off, 21.95, -90)
    pos("R" + str(r + 1), 20.55 + off, 21.95, 90)
    pos("R" + str(r + 2), 23.095 + off, 30.9, -90)
    pos("R" + str(r + 3), 20.55 + off, 30.9, 90)
pos("Q3", 56.35, 37.1, -90)
pos("R15", 45.5, 11.5, 0)

pos("C7", 18.4, 2.38, 90)
pos("C8", 20.75, 2.38, 90)
pos("C9", 20.75, 7.05, -90)
pos("R1", 18.4, 7.05, -90)
pos("R16", 11.5, 5.8, 180)
pos("R21", 62.65, 40.2, 0)
pos("C4", 10.35, 42.75, 180)
pos("C6", 14.85, 20.95, 180)
for r in ("J1", "J3", "J4", "J5", "U2"):
    fs[r].SetLocked(True)
pos("C5", 17.8, 39.7, 90)
pos("C3", 35.5, 26.3, 0)
pos("Q4", 59.6, 23.35, 0)
pos("R19", 54.6, 22.4, 0)
pos("R20", 54.6, 24.65, 180)
pos("R18", 61.1, 28, 90)
pos("R17", 56.8, 29.1, 0)

# Power and returns
board = [(0, 0), (70, 0), (70, 54), (0, 54)]
for layer in (F, B):
    zone("GND", layer, 0, "Ground", board, 0.30, 0.25)
zone(
    "+12V",
    F,
    1,
    "12 V distribution",
    [
        (10, 41),
        (13, 38),
        (19, 38),
        (21, 40),
        (28, 40),
        (28, 31),
        (25.7, 28.7),
        (24.55, 28.7),
        (24.55, 26.6),
        (30.5, 26.6),
        (31.9, 25.2),
        (34.1, 25.2),
        (34.1, 30.5),
        (35.1, 31.5),
        (35.1, 35.5),
        (36.1, 36.5),
        (41.4, 36.5),
        (44.05, 39.15),
        (44.05, 53.5),
        (10, 53.5),
    ],
    0.45,
    0.3,
)
zone(
    "+12V",
    F,
    2,
    "12 V to ARGB source and driver",
    [
        (46.55, 26.6),
        (52.2, 26.6),
        (53.9, 28.3),
        (55.95, 28.3),
        (55.95, 33.4),
        (54.3, 35.05),
        (50.45, 35.05),
        (50.45, 29.3),
        (49.8, 28.65),
        (46.55, 28.65),
    ],
    0.4,
    0.3,
)
zone(
    "+12V",
    B,
    1,
    "12 V parallel feed and ARGB bridge",
    [
        (19.5, 51.25),
        (30.4, 51.25),
        (31.6, 50.05),
        (31.6, 48),
        (34, 48),
        (34, 51.25),
        (37.8, 51.25),
        (37.8, 42),
        (43.6, 36.2),
        (49.2, 36.2),
        (50.45, 34.95),
        (50.45, 30.1),
        (54.8, 30.1),
        (54.8, 34.7),
        (45.25, 44.25),
        (45.25, 53.5),
        (19.5, 53.5),
    ],
    0.45,
    0.3,
)
# Extra B.Cu connection from the lower rail to the left terminal.
zone(
    "+12V",
    B,
    2,
    "12 V to PWM 2",
    [(20, 48.3), (23, 48.3), (23, 53.5), (20, 53.5)],
    0.45,
    0.3,
)
for x in [51.1, 52.3, 53.5]:
    for y in [33.50, 34.40]:
        via("+12V", x, y, True)
for x, y in [
    (30.2, 52.35),
    (31.5, 52.35),
    (33.55, 52.35),
    (34.75, 52.35),
    (38.8, 43.4),
    (39.9, 43.4),
    (41, 43.4),
    (42.1, 43.4),
    (20.4, 52.35),
    (22.3, 52.35),
]:
    via("+12V", x, y, True)
for off, q, u, c, r, j in [(0, 2, 4, 12, 11, 4), (22, 1, 3, 10, 7, 3)]:

    def R(i, p):
        return "R%d.%d" % (r + i, p)

    def U(p):
        return "U%d.%d" % (u, p)

    def Q(p):
        return "Q%d.%d" % (q, p)

    tr(F, 0.55, U(4), R(2, 1))
    tr(F, 0.6, R(2, 2), Q(4))
    tr(F, 0.35, R(2, 2), R(3, 1))
    tr(F, 0.3, R(0, 2), U(3))
    tr(F, 0.3, R(0, 2), R(1, 1))
    tr(F, 0.55, U(1), U(2))
    tr(F, 0.6, U(5), (27.15 + off, 27.7), (29.45 + off, 27.7))
    for x, y in [
        (24.32, 23.68),
        (25.25, 23.68),
        (27.15, 23.80),
        (29.45, 23.80),
        (21.75, 29.9),
    ]:
        via("GND", x + off, y)
    for x in [24.365, 25.635, 26.905]:
        via("GND", x + off, 32.95, True)
    for y in [33.8, 34.75]:
        via("GND", 28.035 + off, y, True)
    zone(
        Q(5),
        F,
        4,
        "PWM %d switched return" % q,
        [
            (x + off, y)
            for x, y in [
                (22.0, 35.75),
                (28, 35.75),
                (28, 42.05),
                (26.6, 43.45),
                (26.6, 50.8),
                (26.0, 51.4),
                (24, 51.4),
                (23.4, 50.8),
                (23.4, 43.45),
                (22, 42.05),
            ]
        ],
        0.4,
        0.3,
    )
    zone(
        Q(5),
        B,
        4,
        "PWM %d drain spreader" % q,
        [
            (x + off, y)
            for x, y in [
                (22.7, 41.75),
                (27.3, 41.75),
                (27.3, 44.2),
                (26.5, 45),
                (26.5, 50.85),
                (23.5, 50.85),
                (23.5, 45),
                (22.7, 44.2),
            ]
        ],
        0.4,
        0.3,
    )
    for x in [23.55, 25, 26.45]:
        via(Q(5), x + off, 42.10, True)
zone(
    "Q3.2",
    F,
    4,
    "Switched ARGB supply",
    [
        (52.65, 35.0),
        (59.3, 35.0),
        (59.9, 35.6),
        (59.9, 40.7),
        (58.4, 42.2),
        (56.5, 42.2),
        (54.85, 43.85),
        (54.85, 51.05),
        (51.65, 51.05),
        (51.65, 36.0),
    ],
    0.45,
    0.3,
)
zone(
    "Q3.2",
    B,
    4,
    "ARGB drain spreader",
    [
        (51.8, 39),
        (57.5, 39),
        (57.5, 42.15),
        (54.85, 44.8),
        (54.85, 51.05),
        (51.65, 51.05),
        (51.65, 39.15),
    ],
    0.45,
    0.3,
)
for x in [52.25, 53.45, 54.65, 55.85]:
    via("Q3.2", x, 41.97, True)
for x, y in [
    (30.85, 33.3),
    (34.55, 33.3),
    (36.85, 33.3),
    (40.55, 33.3),
    (38.7, 28.1),
    (38.7, 24.5),
    (36, 47.9),
    (58.75, 48.4),
    (61.56, 47.9),
    (60.25, 47.9),
    (18, 37.3),
    (9, 44.1),
    (12.55, 20.95),
    (7.15, 24.35),
    (7.15, 39.65),
]:
    via("GND", x, y, True)
# Fast local control and data
tr(F, 0.35, "R19.2", "Q4.1")
tr(F, 0.35, "R19.2", "R20.1")
tr(F, 0.4, "Q4.3", "R18.2")
tr(F, 0.4, "R18.1", (60.3, 29.0), (59.5, 29.8), (58.63, 29.8), "Q3.1")
tr(F, 0.4, "R17.2", (57.93, 29.1), (58.63, 29.8))
via("GND", 58.1, 25.65)
tr(F, 0.3, "U2.20", "R15.1")
tr(F, 0.35, "R15.2", (59.5, 11.5), (65.9, 17.9), (65.9, 35.95), "R21.1")
tr(F, 0.35, "R21.1", (61.65, 40.6), (56.75, 45.5), "J5.2")
tr(F, 0.3, "U2.16", (47.78, 16.58), "R19.1")
tr(
    F,
    0.3,
    "U2.18",
    (39.35, 14.04),
    (38.6, 14.79),
    (38.6, 18.5),
    (39.65, 19.55),
    (43.695, 19.55),
    "R7.1",
)
tr(F, 0.3, "U2.19", (31.275, 12.77), "R11.1")
# ESP ground pad vias centred in the mask gaps, outside exposed copper windows
for x in (29.87, 31.12):
    for y in (6.435, 7.685):
        via("GND", x, y)
for x, y in [
    (24.7, 1.34),
    (39.3, 0.85),
    (21.9, 1.34),
    (17.2, 1.34),
    (21.82, 7.59),
    (53.5, 10.65),
]:
    via("GND", x, y)

# Short local ground returns and stitching on both sides of the signal breakouts.
for x, y in [
    (26, 1.25),
    (29, 1.25),
    (32, 1.25),
    (35, 1.25),
    (27.8, 8.9),
    (33.6, 8.9),
    (36.8, 16.5),
    (42.5, 12.7),
    (49.6, 12.55),
    (60.2, 10.3),
    (64.5, 20.5),
    (64.5, 28.5),
    (64.5, 35.5),
    (62.1, 38.25),
    (61.1, 43.6),
    (55.4, 27.1),
    (43.6, 32.95),
    (21.7, 32.95),
    (18.3, 34),
    (2.6, 19.2),
    (9, 21.6),
    (2.1, 30.5),
    (16.65, 36),
    (11.5, 15.4),
    (20.4, 14.6),
    (25.9, 10.7),
    (35, 10.75),
    (37.7, 9.3),
]:
    via("GND", x, y)

# Logic supply and local bypasses.
tr(F, 1.0, "U1.3", (14.85, 23.4), (15.8875, 22.3625), "C6.1")
tr(F, 0.75, "C7.1", "C8.1", (21.5575, 2.61), "U2.2")
tr(F, 0.45, "C7.1", "R1.1")
tr(F, 0.45, "R2.1", (18.2675, 3.55), "C7.1")
tr(F, 0.3, "D1.2", (10.475, 2.5), (11.25, 1.725), (14.7, 1.725), (15.6, 2.625), "R2.1")
tr(F, 0.3, "D1.1", (12.525, 5.775), "R16.1")
tr(F, 0.3, "R16.2", (10.5, 6.5), (11, 7), (13.85, 7), (15.3, 5.55), "R2.2")
tr(F, 0.3, "U2.3", (22.30, 3.88), (20.75, 5.43), "C9.1")
tr(F, 0.3, "C9.1", (20.4375, 6.0125), "R1.2")
# Low voltage spine on the back, directly under the pull-ups.
feed = [via("+3V3", 16.55, y, True) for y in [17.9, 13.6, 9.3]] + [
    via("+3V3", 17.10, 4.55, True)
]
tr(B, 1.2, "U1.3", (16.55, 22.65), *feed[:3], (16.55, 5.1), feed[3])
for i, p in enumerate(feed[:3]):
    tr(F, 0.45, "R%d.1" % (6 - i), p)
tr(F, 0.8, feed[3], via("+3V3", 17.10, 3.4175, True), "C7.1")
tr(B, 0.8, feed[3], (17.1, 3.4175), n="+3V3")
for i in range(3):
    tr(F, 0.3, "J%d.1" % (6 + i), "R%d.2" % (4 + i))
tr(F, 0.3, "R4.2", (13, 9.6), (14.05, 10.65), (20.8, 10.65), (21.22, 10.23), "U2.8")
tr(F, 0.3, "R5.2", (13, 13.3), (14.8, 11.5), "U2.9")
tr(F, 0.6, "U2.2", (36.8, 2.61), via("+3V3", 37.65, 1.76, True))
tr(B, 0.6, (37.65, 1.76), (44.94, 1.76), (50.36, 1.76), "J2.1")
tr(F, 0.4, "R3.1", via("+3V3", 43.7, 7.3))
tr(B, 0.4, (43.7, 7.3), (43.7, 3.0), (44.94, 1.76), n="+3V3")
tr(F, 0.25, "R3.2", (51.93, 8.55), "J2.5")

# Hand finish the six logic nets after the routing trial.
tr(F, 0.25, "U2.25", (48.4, 5.15), (49.19, 5.94), "J2.3")
tr(F, 0.25, "U2.24", (48.8, 6.42), (49.59, 7.21), (53.27, 7.21), "J2.4")
tr(F, 0.25, "U2.3", via("U2.3", 37.45, 3.88))
tr(B, 0.25, (37.45, 3.88), via("U2.3", 42.45, 3.88), n="U2.3")
tr(F, 0.25, (42.45, 3.88), (49.6, 3.88), (50.39, 4.67), (53.27, 4.67), "J2.2")
tr(F, 0.25, "U2.15", via("U2.15", 42.25, 17.85))
tr(B, 0.25, (42.25, 17.85), (51.62, 8.48), "J2.5", n="U2.15")
tr(
    F,
    0.25,
    "R2.2",
    (16.25, 5.55),
    (17.24, 6.54),
    (17.24, 8.79),
    via("R2.2", 17.98, 9.53),
)
tr(B, 0.25, (17.98, 9.53), (21.22, 12.77), via("R2.2", 21.8, 12.77), n="R2.2")
tr(F, 0.25, (21.8, 12.77), "U2.10")
tr(
    F,
    0.25,
    "R6.2",
    (13, 18.25),
    (14.1, 19.35),
    (16.95, 19.35),
    via("R6.2", 20.35, 15.95),
)
tr(B, 0.25, (20.35, 15.95), (21.2, 15.95), via("R6.2", 25.45, 11.7), n="R6.2")
tr(F, 0.25, (25.45, 11.7), (32.95, 11.7), via("R6.2", 36.35, 8.3), n="R6.2")
tr(
    B,
    0.25,
    (36.35, 8.3),
    (36.35, 3.49),
    (36.99, 2.85),
    via("R6.2", 39.15, 2.85),
    n="R6.2",
)
tr(F, 0.25, (39.15, 2.85), (39.39, 2.61), "U2.27")

# Front markings are readable with the board fully populated. The underside repeats terminal assignments.
for r, f in fs.items():
    f.Reference().SetVisible(False)
for r, x, y, a in [
    ("U1", 2.8, 32, 90),
    ("U2", 32, 20.37, 0),
    ("U3", 43.05, 26.35, 0),
    ("U4", 21.05, 26.35, 0),
    ("Q1", 43.23, 37.6, 90),
    ("Q2", 20.85, 37.6, 90),
    ("Q3", 60.85, 35.85, 90),
    ("Q4", 63.45, 23.35, 0),
    ("C1", 41.82, 36.5, 90),
    ("C2", 29.58, 36.5, 90),
    ("C3", 35.5, 23.1, 0),
    ("C4", 10.35, 44.7, 0),
    ("C5", 19.25, 39.7, 90),
    ("C6", 11.7, 21, 0),
    ("C7", 18.4, 4.70, 0),
    ("C8", 20.75, 4.70, 0),
    ("C9", 21.18, 9.36, 0),
    ("C10", 49.15, 23.05, 0),
    ("C11", 51.45, 23.05, 0),
    ("C12", 27.15, 23.05, 0),
    ("C13", 29.45, 23.05, 0),
    ("R1", 18.85, 9.36, 0),
    ("R2", 15.6, 1.25, 0),
    ("R3", 44.7, 7.0, 0),
    ("R4", 14, 10.96, 0),
    ("R5", 14, 15.26, 0),
    ("R6", 14, 19.56, 0),
    ("R7", 46.65, 21.95, 90),
    ("R8", 40.98, 21.95, 90),
    ("R9", 46.65, 30.9, 90),
    ("R10", 41, 30.9, 90),
    ("R11", 24.65, 21.95, 90),
    ("R12", 18.98, 21.95, 90),
    ("R13", 24.65, 30.9, 90),
    ("R14", 19, 30.9, 90),
    ("R15", 45.5, 13, 0),
    ("R16", 8.5, 5.8, 90),
    ("R17", 56.8, 27.6, 0),
    ("R18", 62.7, 28, 90),
    ("R19", 54.6, 20.9, 0),
    ("R20", 54.6, 26.15, 0),
    ("R21", 62.65, 41.9, 0),
    ("D1", 11.5, 1.4, 0),
    ("J2", 53.27, 1.1, 0),
    ("J6", 2.95, 9.3, 0),
    ("J7", 2.95, 13.6, 0),
    ("J8", 2.95, 17.9, 0),
    ("J4", 18.02, 49.65, 90),
    ("J1", 29.05, 49.65, 90),
    ("J3", 40.05, 49.65, 90),
    ("J5", 50.43, 49.65, 90),
]:
    ref(r, x, y, a)
for i, y in enumerate([9.3, 13.6, 17.9]):
    text(S, "B" + str(i + 1), 11.12, y, h=0.9, width=0.7)
text(S, "GND", 5.96, 20.5)
text(S, "DNP", 35.5, 29.5)
for x, t in [(48.78, ["3V3", "TX", "BOOT"]), (58.12, ["EN", "RX", "GND"])]:
    for j, ss in enumerate(t):
        text(S, ss, x, 3.4 + 2.54 * j, h=0.85, width=0.72)
for x, label, pins in [
    (21.5, "PWM 2", ["+", "-"]),
    (32.5, "12 V IN", ["+", "-"]),
    (43.5, "PWM 1", ["+", "-"]),
    (53.25, "ARGB", ["+", "D", "-"]),
]:
    xc = x + 1.75 * (len(pins) - 1)
    text(S, label, xc, 43.28, h=1.13, width=0.99, stroke=0.19)
    for j, pin in enumerate(pins):
        text(S, pin, x + 3.5 * j, 44.94, h=1.20, width=1.20, stroke=0.21)
        text(
            T,
            ("DATA" if pin == "D" else pin),
            x + 3.5 * j,
            52.3,
            h=1.05,
            width=0.9,
            stroke=0.18,
        )
    text(T, label, xc, 46.7, h=1.14, width=1, stroke=0.19)
ln(S, (30.3, 45.67), (30.3, 42.1), (38.2, 42.1), (38.2, 45.67), width=0.23)
text(S, "Zigbee LED", 56.4, 14.75, h=1.7, width=1.5, stroke=0.27)
text(S, "VlasovLabTech   /   Rev A", 56.4, 17.25, h=0.86, width=0.74)
text(S, "3V3", 17.8, 24.35, 90)
for x, y in [(28.38, 35.88), (50.38, 35.88)]:
    ln(S, (x - 0.2, y), (x + 0.2, y), width=0.42)
# Board wiring guide. Coordinates are from the component side, back text is mirrored in KiCad.
text(T, "VlasovLabTech", 34, 14.18, h=2.05, width=1.8, stroke=0.31)
text(
    T,
    "Zigbee LED controller     /     Rev A",
    34,
    18.85,
    h=1.05,
    width=0.9,
    stroke=0.17,
)
ln(T, (19, 20.23), (49, 20.23), width=0.18)
text(T, "12 V DC     /     7 A design target", 34, 22.3, h=1.2, width=1.03, stroke=0.19)
text(
    T,
    "PWM 1 and 2     3 A each     /     switched negative",
    34,
    26.4,
    h=0.88,
    width=0.76,
)
text(T, "ARGB     switched +12 V     /     3.3 V data", 34, 29.02, h=0.88, width=0.76)
for j, y in enumerate([9.3, 13.6, 17.9]):
    text(T, "BTN " + str(j + 1), 12.5, y)
    text(T, "G", 3.85, y)
for x, t in [(48.6, ["3V3", "TX", "BOOT"]), (58.0, ["EN", "RX", "GND"])]:
    for j, ss in enumerate(t):
        text(T, ss, x, 3.4 + 2.54 * j)
for x, y, t in [
    (5.35, 24.35, "GND"),
    (14.85, 24.35, "3V3"),
    (5.35, 39.65, "GND"),
    (14.85, 39.65, "12V"),
]:
    text(T, t, x, y + (2.25 if y < 30 else -2.25))
text(T, "Mini360", 10.1, 32, h=1.25, width=1.05, stroke=0.19)

# Tantalum band marks the positive pad.
for x, y in [(29.52, 40.1), (41.88, 40.1), (32.3, 23.15)]:
    text(S, "+", x, y, h=0.95, width=0.95, stroke=0.17)

b.BuildConnectivity()
assert k.SaveBoard(str(pcb), b, True)
# Carry over per-unit pin membership exported by the schematic, as the KiCad 10 updater does.
byuid = {e.findtext("tstamps"): e for e in comps.values()}


def units(m):
    e = byuid[m[1]]
    data = ""
    for u in e.findall("units/unit"):
        pins = " ".join('"' + i.get("num") + '"' for i in u.findall("pins/pin"))
        data += '(unit (name "' + u.get("name") + '") (pins ' + pins + "))"
    return m[0] + "\n\t\t(units " + data + ")"


s = pcb.read_text(encoding="utf8")
s, n = re.subn(r'\(path "/([0-9a-f-]+)"\)', units, s)
assert n == len(comps)
wr(pcb, s)

call(
    "pcb",
    "drc",
    pcb.name,
    "--schematic-parity",
    "--severity-all",
    "--severity-exclusions",
    "--all-track-errors",
    "--refill-zones",
    "--save-board",
    "--exit-code-violations",
    "-o",
    "DRC.rpt",
)
call(
    "sch",
    "erc",
    name + ".kicad_sch",
    "--severity-all",
    "--severity-exclusions",
    "--exit-code-violations",
    "-o",
    "ERC.rpt",
)
print(pcb)
