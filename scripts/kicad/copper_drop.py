"""Estimate DC drop in the Rev A load paths from saved copper fills.

Use KiCad 10 Python with NumPy, SciPy and Shapely 2. The grid pitch is in mm.
This calculation is specific to Rev A, round drills, 35 um copper, 20 um via
plating, 1.6 mm PCB and ideal component terminals. Switch and connector
losses, thermal feedback and transient behavior are outside this model.
Outputs follow J3, J4, J5 order. Resistance matrices are in milliohms.
"""

import sys, math, collections
import pcbnew as k
from shapely.geometry import Polygon
from shapely.ops import unary_union
import numpy as np, shapely
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from scipy.sparse.csgraph import connected_components

if len(sys.argv) != 3 or not __debug__ or not (float(sys.argv[2]) > 0):
    raise SystemExit("Usage: KiCad python copper_drop.py BOARD.kicad_pcb GRID_MM")
print("Mesh pitch (mm)", sys.argv[2], "| terminals J3, J4, J5 | matrices in milliohms")
b = k.LoadBoard(sys.argv[1])
F, B = k.F_Cu, k.B_Cu


def xy(p):
    return (round(p.x / 1e6 - 100, 6), round(p.y / 1e6 - 70, 6))


def ring(r):
    return [xy(r.CPoint(i)) for i in range(r.PointCount())]


def polys(s):
    return [
        Polygon(
            ring(s.COutline(i)), [ring(s.CHole(i, j)) for j in range(s.HoleCount(i))]
        ).buffer(0)
        for i in range(s.OutlineCount())
    ]


def area(t, l):
    s = k.SHAPE_POLY_SET()
    t.TransformShapeToPolygon(s, l, 0, 3000, k.ERROR_INSIDE)
    return unary_union(polys(s))


copper = {}
pads = {}
holes = []
vias = []
netvias = collections.defaultdict(list)
for l in [F, B]:
    elems = collections.defaultdict(list)
    pads[l] = {}
    for z in b.Zones():
        if z.GetIsRuleArea() or not z.IsOnLayer(l):
            continue
        elems[z.GetNetname()] += polys(z.GetFilledPolysList(l))
    for f in b.GetFootprints():
        for p in f.Pads():
            if not p.IsOnLayer(l):
                continue
            g = area(p, l)
            n = p.GetNetname()
            ref = f.GetReference() + "." + p.GetNumber()
            drill = p.GetDrillSize().x / 1e6
            if drill and l == F:
                x, y = xy(p.GetPosition())
                holes.append((x, y, drill, n, ref))
            if not n:
                continue
            elems[n].append(g)
            pads[l][ref] = pads[l].get(ref, Polygon()).union(g)
    for t in b.GetTracks():
        if not t.IsOnLayer(l):
            continue
        n = t.GetNetname()
        g = area(t, l)
        elems[n].append(g)
        if t.GetClass() == "PCB_VIA" and l == F:
            x, y = xy(t.GetPosition())
            d = t.GetDrillValue() / 1e6
            holes.append((x, y, d, n, ""))
            vias.append((x, y, d, n))
            netvias[n].append((x, y))
    copper[l] = {n: unary_union(gs) for n, gs in elems.items()}
h = float(sys.argv[2])
# Square grid of sheet resistors, 35 um Cu. Pads and barrel circumferences are equipotential terminals.
rho = 1.724e-5
gs = 0.035 / rho


def solve(net, contacts):
    edges = []
    ix = 0
    ports = {}
    contacts = {a: list(b) for a, b in contacts.items()}

    def node(key):
        nonlocal ix
        if key not in ports:
            ports[key] = ix
            ix += 1
        return ports[key]

    for lay in [F, B]:
        geom = copper[lay][net]
        lo, bt, hi, tp = geom.bounds
        xs = np.arange(lo - h, hi + 2 * h, h)
        ys = np.arange(bt - h, tp + 2 * h, h)
        ok = shapely.contains_xy(geom, xs[None, :], ys[:, None])
        idx = np.full(ok.shape, -1, int)
        for x, y, d, n, ref in holes:
            if n != net:
                continue
            xx = np.where(abs(xs - x) < d / 2 + 2 * h)[0]
            yy = np.where(abs(ys - y) < d / 2 + 2 * h)[0]
            sel = np.ix_(yy, xx)
            rad = np.hypot(xs[xx][None, :] - x, ys[yy][:, None] - y)
            contact = ref if ref else (x, y)
            label = (contact, lay)
            id = node(label)
            idx[sel] = np.where(rad <= d / 2 + h * 0.9, id, idx[sel])
            ok[sel] &= rad >= d / 2
            if lay == B:
                edges.append(
                    (
                        np.array([node((contact, F))]),
                        np.array([id]),
                        math.pi * d * 0.02 / (rho * 1.6),
                    )
                )
        if lay == F:
            for terminal, refs in contacts.items():
                for ref in refs:
                    if ref.startswith("J"):
                        continue
                    g = pads[F][ref]
                    aa, bb, cc, dd = g.bounds
                    xx = np.where((xs >= aa) & (xs <= cc))[0]
                    yy = np.where((ys >= bb) & (ys <= dd))[0]
                    sel = np.ix_(yy, xx)
                    idx[sel] = np.where(
                        shapely.contains_xy(g, xs[xx][None, :], ys[yy][:, None]),
                        node(terminal),
                        idx[sel],
                    )
        idx[~ok] = -1
        free = ok & (idx < 0)
        num = free.sum()
        idx[free] = np.arange(ix, ix + num)
        ix += num
        for a, b0 in [(idx[1:], idx[:-1]), (idx[:, 1:], idx[:, :-1])]:
            connected = (a >= 0) & (b0 >= 0) & (a != b0)
            edges.append((a[connected], b0[connected], gs))
    # A terminal wire enters the top of its plated hole. The barrel connects front to rear.
    for t, refs in contacts.items():
        if refs[0].startswith("J"):
            ports[t] = ports[(refs[0], F)]
    a = np.concatenate([i for i, j, g in edges])
    b0 = np.concatenate([j for i, j, g in edges])
    g = np.concatenate([np.full(i.size, z) for i, j, z in edges])
    mat = coo_matrix(
        (np.r_[g, g, -g, -g], (np.r_[a, b0, a, b0], np.r_[a, b0, b0, a])),
        shape=(ix, ix),
    ).tocsr()
    labels = connected_components(mat, directed=False)[1]
    root = ports[next(iter(contacts))]
    assert all(labels[ports[t]] == labels[root] for t in contacts)
    keep = (labels == labels[root]) & (np.arange(ix) != root)
    i = np.zeros((ix, len(contacts) - 1))
    for j, t in enumerate(list(contacts)[1:]):
        i[ports[t], j] = 1
    v = np.zeros_like(i)
    v[keep] = spsolve(mat[keep][:, keep], i[keep]).reshape(-1, len(contacts) - 1)
    z = v[[ports[t] for t in list(contacts)[1:]]] * 1000
    print(net, ix, "nodes", z.round(4), flush=True)
    return z


a = solve("+12V", dict(input=["J1.1"], one=["J3.1"], two=["J4.1"], rgb=["Q3.3"]))
g = solve(
    "GND",
    dict(
        input=["J1.2"],
        one=["Q1.1", "Q1.2", "Q1.3"],
        two=["Q2.1", "Q2.2", "Q2.3"],
        rgb=["J5.3"],
    ),
)
d = np.diag(
    [
        solve(
            "Net-(J3-Pin_2)", {"out": ["J3.2"], "q": ["Q1.5", "Q1.6", "Q1.7", "Q1.8"]}
        )[0, 0],
        solve(
            "Net-(J4-Pin_2)", {"out": ["J4.2"], "q": ["Q2.5", "Q2.6", "Q2.7", "Q2.8"]}
        )[0, 0],
        solve("/ARGB_12V_SW", {"out": ["J5.1"], "q": ["Q3.2"]})[0, 0],
    ]
)

I = np.array([3, 3, 1])
drop = (a + g + d) @ I
print("A", I, "mV", drop.round(2), "mW", round(I @ drop, 2))
