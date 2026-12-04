import hashlib
import sys

import pcbnew as k


def pt(p):
    return p.x, p.y


def path(poly):
    points = [pt(poly.CPoint(i)) for i in range(poly.PointCount())]
    vertices = []
    for i, current in enumerate(points):
        previous = points[i - 1]
        following = points[(i + 1) % len(points)]
        dx, dy = current[0] - previous[0], current[1] - previous[1]
        ex, ey = following[0] - current[0], following[1] - current[1]
        # Refilling may split a straight edge without changing the copper.
        if dx * ey == dy * ex and dx * ex + dy * ey > 0:
            continue
        vertices.append(current)
    return tuple(sorted(zip(vertices, vertices[1:] + vertices[:1])))


def geom(file):
    b = k.LoadBoard(file)
    parts = sorted(
        (
            f.GetReference(),
            f.GetValue(),
            f.GetFPIDAsString(),
            f.IsDNP(),
            f.GetPath().AsString(),
            pt(f.GetPosition()),
            f.GetOrientationDegrees(),
            f.GetLayer(),
            sorted(
                (
                    p.GetNumber(),
                    p.GetNetname(),
                    pt(p.GetPosition()),
                    pt(p.GetSize()),
                    p.GetOrientationDegrees(),
                )
                for p in f.Pads()
            ),
        )
        for f in b.GetFootprints()
    )
    tracks = sorted(
        (
            i.GetNetname(),
            i.GetLayer(),
            pt(i.GetStart()),
            pt(i.GetEnd()),
            (i.GetWidth(k.F_Cu) if i.GetClass() == "PCB_VIA" else i.GetWidth()),
            i.GetDrillValue() if i.GetClass() == "PCB_VIA" else 0,
        )
        for i in b.GetTracks()
    )
    zones = []
    for z in b.Zones():
        for layer in [k.F_Cu, k.B_Cu]:
            if not z.IsOnLayer(layer):
                continue
            ps = z.Outline() if z.GetIsRuleArea() else z.GetFilledPolysList(layer)
            zones.append(
                (
                    z.GetZoneName(),
                    z.GetNetname(),
                    layer,
                    sorted(
                        (
                            path(ps.COutline(i)),
                            sorted(path(ps.CHole(i, j)) for j in range(ps.HoleCount(i))),
                        )
                        for i in range(ps.OutlineCount())
                    ),
                )
            )
    drawing = sorted(
        (
            i.GetClass(),
            i.GetLayer(),
            (i.GetText(), pt(i.GetPosition()), i.GetTextAngleDegrees())
            if i.GetClass() == "PCB_TEXT"
            else (
                pt(i.GetStart()),
                pt(i.GetEnd()),
                i.GetWidth(),
                pt(i.GetArcMid()) if i.GetShape() == k.SHAPE_T_ARC else (),
            ),
        )
        for i in b.GetDrawings()
    )
    return dict(
        parts=parts,
        routing=tracks,
        filled_zones_and_mounting_keepouts=sorted(zones),
        board_drawings=drawing,
    )


a, b = map(geom, sys.argv[1:3])
for key in a:
    print(
        key,
        len(a[key]),
        a[key] == b[key],
        hashlib.sha256(repr(a[key]).encode()).hexdigest(),
    )
    assert a[key] == b[key]
