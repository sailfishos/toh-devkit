import pcbnew
from pcbnew import FromMM as MM
BX0, BY0, BX1, BY1 = 100.0, 100.0, 174.0, 257.0   # phone outline (pours are clipped to the board edge)
def add_front_pour(board):
    import json, os
    for L in (pcbnew.F_Cu, pcbnew.B_Cu):
        if not any(zz.GetLayer() == L and zz.GetNetname() == "GND" and not zz.GetIsRuleArea() for zz in board.Zones()):
            _pour(board, L)
    add_block_pours(board, gnd=True)


def add_block_pours(board, gnd):
    """A transplanted MCU block's pours (none on this board: block.json lists none).
    gnd=False: the non-GND ones (created before routing); gnd=True: the GND ones."""
    import json, os
    info = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".work", "block.json")))
    if not gnd and info["plane_3v3"]:                    # (no transplanted block on the Pico 2 variant)
        x0, y0, x1, y1 = info["plane_3v3"]
        zp = _zone(board, "+3V3", pcbnew.F_Cu, 1, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 0.15, 0.15, pcbnew.ZONE_CONNECTION_FULL)
        zp.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)   # drop fragments the routing cut off
    for bz in info["block_zones"]:
        if (bz["net"] == "GND") == gnd:
            _zone(board, bz["net"], board.GetLayerID(bz["layer"]), bz["prio"], bz["pts"], bz["minw"], bz["clr"],
                  bz["conn"], bz["gap"], bz["spoke"])


def _zone(board, net, layer, prio, pts, minw, clr, conn, gap=0.4, spoke=0.4):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer); z.SetNet(board.FindNet(net)); z.SetAssignedPriority(prio)
    z.SetLocalClearance(MM(clr)); z.SetMinThickness(MM(minw)); z.SetPadConnection(conn)
    z.SetThermalReliefGap(MM(gap)); z.SetThermalReliefSpokeWidth(MM(spoke))
    ol = z.Outline(); ol.NewOutline()
    for (x, y) in pts:
        ol.Append(MM(x), MM(y))
    board.Add(z)
    return z


def _pour(board, layer):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(board.FindNet("GND"))
    z.SetLocalClearance(MM(0.3))
    z.SetMinThickness(MM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.4))
    z.SetThermalReliefSpokeWidth(MM(0.4))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    ol = z.Outline(); ol.NewOutline(); m = 0.4
    for (x, y) in [(BX0 + m, BY0 + m), (BX1 - m, BY0 + m), (BX1 - m, BY1 - m), (BX0 + m, BY1 - m)]:
        ol.Append(MM(x), MM(y))
    board.Add(z)


def stitch(board, pitch=4.0, r_clear=0.75):
    """GND stitching vias wherever a via fits fully inside both filled GND pours."""
    import math
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    gnd = board.FindNet("GND")
    # the two board-wide GND pours only (priority 0), not the small block pours
    polys = [z.GetFilledPolysList(z.GetLayer()) for z in board.Zones()
             if z.GetNetname() == "GND" and not z.GetIsRuleArea() and z.GetAssignedPriority() == 0]
    n = 0
    occ = _occupied(board)
    y = BY0 + 2.0
    while y < BY1 - 1.5:
        x = BX0 + 2.0
        while x < BX1 - 1.5:
            pts = [(x, y)] + [(x + r_clear * math.cos(a * math.pi / 4), y + r_clear * math.sin(a * math.pi / 4)) for a in range(8)]
            if _free(occ, x, y) and all(all(p.Contains(pcbnew.VECTOR2I(MM(px), MM(py))) for (px, py) in pts) for p in polys):
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
                v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3)); v.SetNet(gnd)
                board.Add(v); n += 1
            x += pitch
        y += pitch
    filler.Fill(board.Zones())
    return n


def _occupied(board):
    _silk_areas(board)
    _novia_areas(board)
    pts = []
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            pts.append((pcbnew.ToMM(t.GetPosition().x), pcbnew.ToMM(t.GetPosition().y), pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) / 2))
    for p in board.GetPads():
        bb = p.GetBoundingBox()
        r = max(pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight())) / 2
        pts.append((pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y), r))
    return pts


def _free(occ, x, y, r=0.3, gap=0.35):
    return all((x - ox) ** 2 + (y - oy) ** 2 >= (r + orr + gap) ** 2 for (ox, oy, orr) in occ) and not _on_silk(x, y) \
        and not any(x0 - r <= x <= x1 + r and y0 - r <= y <= y1 + r for (x0, y0, x1, y1) in _NOVIA)


_NOVIA = []     # rule areas that forbid vias (the Pico's soldering zones), as boxes in mm


def _novia_areas(board):
    global _NOVIA
    _NOVIA = []
    for zz in board.Zones():
        if zz.GetIsRuleArea() and zz.GetDoNotAllowVias():
            bb = zz.GetBoundingBox()
            _NOVIA.append((pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())))


_SILK = []


def _silk_areas(board, margin=0.4):
    """Silkscreen on both sides, grown by a via's radius plus a gap (no silkscreen over
    vias; DRC can't see it on tented vias). Stitching and island vias stay out of it."""
    global _SILK
    _SILK = []
    items = []
    for fp in board.GetFootprints():
        items += [(it, L) for it in list(fp.GraphicalItems()) + [fp.Reference(), fp.Value()]
                  for L in (pcbnew.F_SilkS, pcbnew.B_SilkS) if it.GetLayer() == L and (not hasattr(it, "IsVisible") or it.IsVisible())]
    items += [(d, d.GetLayer()) for d in board.Drawings() if d.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS)]
    for it, L in items:
        ps = pcbnew.SHAPE_POLY_SET()
        it.TransformShapeToPolygon(ps, L, MM(margin), MM(0.01), pcbnew.ERROR_OUTSIDE)
        _SILK.append((it.GetBoundingBox(), ps))


def _on_silk(x, y):
    p = pcbnew.VECTOR2I(MM(x), MM(y))
    return any(bb.Inflate(MM(0.5)).Contains(p) and ps.Contains(p) for bb, ps in _SILK)


def bridge_islands(board, r_clear=0.65, step=0.25):
    """Put one GND via into every secondary pour island (on either layer) that has room,
    landing in the other layer's pour, so no island depends on a single pad. Slivers (under 4 mm2,
    or under ~1.2 mm wide on average) get none: an island connected to nothing is dropped by the fill."""
    import math
    filler = pcbnew.ZONE_FILLER(board)
    gnd = board.FindNet("GND")
    added = 0
    for _ in range(3):
        filler.Fill(board.Zones())
        zs = [z for z in board.Zones() if z.GetNetname() == "GND" and not z.GetIsRuleArea() and z.GetAssignedPriority() == 0]
        fills = {z.GetLayer(): z.GetFilledPolysList(z.GetLayer()) for z in zs}
        new = 0
        occ = _occupied(board)
        for L, fp in fills.items():
            other = [p for k, p in fills.items() if k != L]
            areas = [(fp.Outline(i).Area(), i) for i in range(fp.OutlineCount())]
            main = max(areas)[1]
            gv = [v.GetPosition() for v in board.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetname() == "GND"]
            for ar, i in areas:
                if i == main:
                    continue
                ol = fp.Outline(i)
                if any(ol.PointInside(p) for p in gv):
                    continue                             # tied down already (each round used to add another)
                per = sum(ol.Segment(k).Length() for k in range(ol.SegmentCount()))
                if pcbnew.ToMM(pcbnew.ToMM(ar)) < 4.0 or 2 * pcbnew.ToMM(pcbnew.ToMM(ar)) / max(pcbnew.ToMM(per), 1e-6) < 1.2:
                    continue                             # a sliver (< 4 mm2, or under ~1.2 mm wide): not worth a via; the fill drops it
                bb = ol.BBox()
                x0, y0 = pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY())
                x1, y1 = x0 + pcbnew.ToMM(bb.GetWidth()), y0 + pcbnew.ToMM(bb.GetHeight())
                done = False
                y = y0
                while y <= y1 and not done:
                    x = x0
                    while x <= x1 and not done:
                        pts = [(x, y)] + [(x + r_clear * math.cos(a * math.pi / 4), y + r_clear * math.sin(a * math.pi / 4)) for a in range(8)]
                        V = [pcbnew.VECTOR2I(MM(px), MM(py)) for (px, py) in pts]
                        if _free(occ, x, y) and all(ol.PointInside(v) for v in V) and any(all(p.Contains(v) for v in V) for p in other):
                            via = pcbnew.PCB_VIA(board)
                            via.SetPosition(V[0]); via.SetWidth(MM(0.6)); via.SetDrill(MM(0.3)); via.SetNet(gnd)
                            board.Add(via); new += 1; done = True
                            occ.append((x, y, 0.3))
                        x += step
                    y += step
        added += new
        if not new:
            break
    filler.Fill(board.Zones())
    return added
