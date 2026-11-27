"""Tidy the router's tracks the way a reviewer does by hand (as in the hand touch-up of 2026-11-26): corners
cut with long 45-degree diagonals instead of 0.4 mm chamfers, short jogs and L-shaped detours pulled straight,
every track still entering its pads straight. (The generator's own hand-laid tracks carry that touch-up already,
in gen_pcb.py's HAND_CH and routes, and are left alone.)

Each run of track (one net, one layer, one width, between pads, vias and junctions) is pulled taut like a
rubber band, using straight and 45-degree pieces only:
- the run keeps its ends; at a pad it leaves in the direction it left before (axis-aligned), straight for
  at least the pad's half length plus PAD_STUB, so pad entries stay head on;
- a shortcut is taken only where it keeps the clearance the run had there, up to CLR_WANT (rule 1: more
  than the minimum where there's room), never under CLR_MIN, and stays off the board edge and out of
  rule areas that forbid tracks;
- a shortcut strays at most MAX_DEV from the track it replaces, turns at most 45 degrees where it meets the
  next, and mustn't cut a piece of pour off from its vias (checked by refilling);
- runs are walked from one end, always taking the farthest point a two-piece shortcut reaches; shortest runs
  first, and the passes repeat until nothing changes (a track can follow its neighbour once that has moved).
Vias, pads and footprints stay where they are, so nothing changes electrically; the pours are refilled
at the end. Run it on the routed board, after route.py's pour and prune steps:

  touchup.py BOARD          (KiCad's python)
"""
import math
import os
import sys
import pcbnew

CLR_WANT = 0.5       # mm: what a shortcut keeps from other nets' copper, if the run had that much
CLR_MIN = 0.2        # mm: never less than this (the power netclass)
PAD_STUB = 0.5       # mm past the pad's edge before a track may turn (hand-laid ones are 0.5-1 mm)
CLR_PAD = 0.95       # mm: from a pour net's pad (thermal gap 0.4 + pour clearance 0.3 + a spoke's reach), or what the run had there
STEP = 0.1           # mm between the candidate points along a run
MIN_SEG = 0.05       # mm: shorter pieces are merged away
MAX_DEV = 6.0        # mm: a shortcut strays at most this far from the track it replaces (corners cut, not
                     # new routes: the largest hand cuts are about 6 mm)
MAX_CUT = 99.0       # mm: the largest corner cut (the diagonal's run along one axis) at an L-shaped corner
MAX_Z = 99.0         # mm: the same where the diagonal replaces a jog between two parallel legs (a Z)
UNDER_PART = 60.0    # mm^2: runs entirely under a part with a courtyard smaller than this stay as laid
                     # (deliberate under-body routing, e.g. a regulator's enable tie)

# Any of the above can be overridden for tuning: TOUCHUP_<NAME>=value (e.g. TOUCHUP_MAX_CUT=4).
for _name in ("CLR_WANT", "CLR_MIN", "PAD_STUB", "CLR_PAD", "MAX_DEV", "MAX_CUT", "MAX_Z", "UNDER_PART"):
    if os.environ.get("TOUCHUP_" + _name):
        globals()[_name] = float(os.environ["TOUCHUP_" + _name])

MM = pcbnew.FromMM
V = pcbnew.VECTOR2I


def octi(a, b):
    """Two-piece straight / 45-degree paths from a to b (one piece when a and b line up)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    if dx == 0 or dy == 0 or abs(abs(dx) - abs(dy)) <= 2:
        return [[a, b]]
    m = min(abs(dx), abs(dy))
    sx, sy = (1 if dx > 0 else -1), (1 if dy > 0 else -1)
    d1 = (a[0] + sx * m, a[1] + sy * m)            # diagonal first
    d2 = (b[0] - sx * m, b[1] - sy * m)            # straight first
    return [[a, d1, b], [a, d2, b]]


def plen(pts):
    return sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(pts, pts[1:]))


def direction(p, q):
    """Unit axis / diagonal direction from p to q, or None if p->q isn't straight or 45 degrees."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    if dx == 0 and dy == 0:
        return None
    if dx == 0 or dy == 0 or abs(abs(dx) - abs(dy)) <= 2:
        return ((dx > 0) - (dx < 0), (dy > 0) - (dy < 0))
    return None


def seg_dist(p, a, b):
    """Distance from point p to segment a-b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def deviation(new, old):
    """How far the polyline new strays from the polyline old (sampled every 0.25 mm)."""
    worst = 0
    for p, q in zip(new, new[1:]):
        n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / MM(0.25)))
        for k in range(n + 1):
            x = (p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n)
            worst = max(worst, min(seg_dist(x, a, c) for a, c in zip(old, old[1:])))
    return worst


def gentle(d0, d1):
    """True if turning from direction d0 to d1 is 45 degrees or less (straight / diagonal unit steps)."""
    if d0 is None or d1 is None:
        return False
    return (d0[0] * d1[0] + d0[1] * d1[1]) / (math.hypot(*d0) * math.hypot(*d1)) > 0.7


def run(path):
    b = pcbnew.LoadBoard(path)
    ds = b.GetDesignSettings()
    edge_clr = ds.m_CopperEdgeClearance
    edges = [d.GetEffectiveShape() for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
    keepouts = [z for z in list(b.Zones()) + [z for fp in b.GetFootprints() for z in fp.Zones()]
                if z.GetIsRuleArea() and z.GetDoNotAllowTracks()]
    pads = [q for fp in b.GetFootprints() for q in fp.Pads()]
    vblocks = [z for z in b.Zones() if z.GetIsRuleArea() and "BLOCK" in z.GetZoneName()]

    def vendor(t):                                   # a copied vendor block's own copper stays as published
        return t.IsLocked() and vblocks and all(any(z.Outline().Contains(p) for z in vblocks) for p in (t.GetStart(), t.GetEnd()))

    # obstacles per layer: (bbox, shape, netcode, owner); tracks are kept up to date as runs change
    def bbox(item):
        r = item.GetBoundingBox()
        return (r.GetLeft(), r.GetTop(), r.GetRight(), r.GetBottom())

    # A track that something else of its net joins mid-way (another track's end, a via) is split there, so
    # the joint becomes a run's end and stays put.
    alltr = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"]
    joints = [(t.GetStart(), t.GetLayer(), t.GetNetCode()) for t in alltr] + \
             [(t.GetEnd(), t.GetLayer(), t.GetNetCode()) for t in alltr] + \
             [(v.GetPosition(), L, v.GetNetCode()) for v in b.GetTracks() if v.GetClass() == "PCB_VIA"
              for L in (pcbnew.F_Cu, pcbnew.B_Cu)]
    n_split = 0
    for p, L, net in joints:
        p = V(p.x, p.y)
        for t in [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"]:
            if t.GetNetCode() != net or t.GetLayer() != L or p in (t.GetStart(), t.GetEnd()) or vendor(t):
                continue
            s, e = t.GetStart(), t.GetEnd()
            # on the centre line (within 2 nm)?
            cross = (e.x - s.x) * (p.y - s.y) - (e.y - s.y) * (p.x - s.x)
            ln = math.hypot(e.x - s.x, e.y - s.y)
            dot = (p.x - s.x) * (e.x - s.x) + (p.y - s.y) * (e.y - s.y)
            if ln == 0 or abs(cross) / ln > 2 or dot <= 0 or dot >= ln * ln:
                continue
            u = pcbnew.PCB_TRACK(b); u.SetStart(V(p.x, p.y)); u.SetEnd(V(e.x, e.y)); u.SetWidth(t.GetWidth())
            u.SetLayer(L); u.SetNetCode(net); u.SetLocked(t.IsLocked()); b.Add(u)
            t.SetEnd(V(p.x, p.y))
            n_split += 1
            break

    # pour nets: their pads need room for thermal spokes as well as clearance
    pour_nets = {z.GetNetCode() for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetCode() > 0}
    obst = {L: [] for L in (pcbnew.F_Cu, pcbnew.B_Cu)}
    for L in obst:
        for q in pads:
            if q.IsOnLayer(L):
                obst[L].append((bbox(q), q.GetEffectiveShape(L), q.GetNetCode(),
                                ("pour", q.GetParentFootprint().GetReference(), q.GetNumber()) if q.GetNetCode() in pour_nets else None))
        for t in b.GetTracks():
            if t.IsOnLayer(L):
                obst[L].append((bbox(t), t.GetEffectiveShape(L), t.GetNetCode(), t.m_Uuid.AsString()))
    ko = []
    for z in keepouts:                                  # grown by the widest track's half and CLR_MIN
        o = z.Outline().CloneDropTriangulation()
        o.Inflate(MM(0.5 + CLR_MIN), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.01))
        ko.append((z, o))

    def clearance(seg_pts, w, net, L, skip, want, pad_want=0):
        """(gap, pad gaps): the smallest edge-to-edge gap from the polyline (width w) to other nets' copper,
        capped at want, and per pour-net pad within pad_want, its gap (capped at pad_want)."""
        best, pbest = want, {}
        m = max(want, pad_want)
        for p, q in zip(seg_pts, seg_pts[1:]):
            s = pcbnew.SHAPE_SEGMENT(V(*p), V(*q), w)
            x0, x1 = min(p[0], q[0]) - w - m, max(p[0], q[0]) + w + m
            y0, y1 = min(p[1], q[1]) - w - m, max(p[1], q[1]) + w + m
            for (bx0, by0, bx1, by1), sh, n, owner in obst[L]:
                if n == net and n > 0 or (isinstance(owner, str) and owner in skip) or bx1 < x0 or bx0 > x1 or by1 < y0 or by0 > y1:
                    continue
                c = s.GetClearance(sh)
                best = min(best, c)
                if isinstance(owner, tuple) and c < pad_want:
                    pbest[owner] = min(pbest.get(owner, pad_want), c)
                if best <= 0:
                    return 0, {}
            for e in edges:
                best = min(best, s.GetClearance(e) - (edge_clr - MM(CLR_MIN)))
            n_ = max(2, int(math.hypot(q[0] - p[0], q[1] - p[1]) / MM(0.05)))
            for z, o in ko:
                if z.IsOnLayer(L) and any(o.Contains(V(p[0] + (q[0] - p[0]) * k // n_, p[1] + (q[1] - p[1]) * k // n_))
                                          for k in range(n_ + 1)):
                    return 0, {}
        return best, pbest

    # ---- runs: chains of tracks (one net, layer and width) between nodes
    # The generator's hand-laid tracks (locked, gen_pcb.py) are laid as meant, with their hand-placed corner cuts (HAND_CH):
    # only the router's copper is pulled taut.
    tracks = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and not vendor(t) and not t.IsLocked()]
    vias = {(v.GetPosition().x, v.GetPosition().y) for v in b.GetTracks() if v.GetClass() == "PCB_VIA"}
    ends = {}
    for t in tracks:
        for p in (t.GetStart(), t.GetEnd()):
            ends.setdefault((p.x, p.y, t.GetLayer(), t.GetNetCode()), []).append(t)

    fixed = set()                                     # (x, y, layer, net) points that end runs
    frozen = set()                                    # tracks left exactly as they are
    for t in tracks:
        L, net = t.GetLayer(), t.GetNetCode()
        for (x, y, L2, n2), us in ends.items():
            if L2 != L or n2 != net or t in us:
                continue
            if t.HitTest(V(x, y), 0):                 # touches t's copper, not at its ends (the split took centre-line joints)
                frozen.add(t.m_Uuid.AsString())
                for p in (t.GetStart(), t.GetEnd()):
                    fixed.add((p.x, p.y, L, net))
        for v in b.GetTracks():
            if v.GetClass() == "PCB_VIA" and v.GetNetCode() == net and t.HitTest(v.GetPosition(), 0) \
                    and v.GetPosition() not in (t.GetStart(), t.GetEnd()):
                frozen.add(t.m_Uuid.AsString())
                for p in (t.GetStart(), t.GetEnd()):
                    fixed.add((p.x, p.y, L, net))

    def pad_at(p, L, net):
        for q in pads:
            if q.GetNetCode() == net and q.IsOnLayer(L) and q.HitTest(V(*p), 0):
                return q
        return None

    def is_node(p, L, net):
        ts = ends[(p[0], p[1], L, net)]
        if len(ts) != 2 or (p[0], p[1], L, net) in fixed or (p[0], p[1]) in vias or ts[0].GetWidth() != ts[1].GetWidth() or pad_at(p, L, net):
            return True
        # a track of the same net passing through the point (a tee)
        return any(u.GetNetCode() == net and u.GetLayer() == L and u not in ts and u.HitTest(V(*p), 0) for u in tracks)

    seen, runs = set(), []
    for t in tracks:
        if id(t) in seen:
            continue
        L, net = t.GetLayer(), t.GetNetCode()
        chain, pts = [t], [(t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)]
        seen.add(id(t))
        for side in (1, 0):                           # grow from the end, then from the start
            while True:
                p = pts[-1] if side else pts[0]
                if is_node(p, L, net):
                    break
                nxt = [u for u in ends[(p[0], p[1], L, net)] if id(u) not in seen]
                if not nxt:
                    break
                u = nxt[0]; seen.add(id(u)); chain.append(u)
                o = (u.GetEnd().x, u.GetEnd().y) if (u.GetStart().x, u.GetStart().y) == p else (u.GetStart().x, u.GetStart().y)
                if side:
                    pts.append(o)
                else:
                    pts.insert(0, o)
        runs.append((chain, pts, L, net, t.GetWidth()))

    def anchors(pts, L, net, w, stub=None):
        """The fixed starts a run may have: at a pad, the pad point plus a straight stub out of the pad along an
        axis: the axis the run left in, or, if it left at 45 degrees, either axis of that diagonal (the pad's
        long axis first), `stub` mm past the pad's edge (PAD_STUB by default). A run that leaves the pad at an
        odd angle gets the stub along the angle's main axis, just long enough for the rest to be 45 degrees
        (how such entries are fixed by hand). Elsewhere just the point."""
        stub = PAD_STUB if stub is None else stub
        q = pad_at(pts[0], L, net)
        if not q:
            return [[pts[0]]]                         # (a via, or a joint: see bend_ok)
        d = direction(pts[0], pts[1])
        if d is None:
            dx, dy = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
            if abs(dx) >= abs(dy):
                e, s_ = ((dx > 0) - (dx < 0), 0), abs(dx) - abs(dy)
            else:
                e, s_ = (0, (dy > 0) - (dy < 0)), abs(dy) - abs(dx)
            return [[pts[0], (pts[0][0] + e[0] * s_, pts[0][1] + e[1] * s_)]]
        r = q.GetBoundingBox()
        ds_ = [d] if not (d[0] and d[1]) else \
            sorted([(d[0], 0), (0, d[1])], key=lambda e: -(r.GetWidth() if e[0] else r.GetHeight()))
        out = []
        for e in ds_:
            # how far from the point to the pad's edge along e, then the stub
            to_edge = {(1, 0): r.GetRight() - pts[0][0], (-1, 0): pts[0][0] - r.GetLeft(),
                       (0, 1): r.GetBottom() - pts[0][1], (0, -1): pts[0][1] - r.GetTop()}[e]
            s_ = max(0, to_edge) + MM(stub) + w // 2
            out.append([pts[0], (pts[0][0] + e[0] * s_, pts[0][1] + e[1] * s_)])
        return out

    # small parts' courtyards: runs entirely under one stay as laid
    small_parts = []
    for fp in b.GetFootprints():
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        if cy.OutlineCount() and cy.Area() / 1e12 < UNDER_PART:
            small_parts.append(cy)

    def under_part(pts):
        return any(all(cy.Contains(V(*p)) for p in pts) for cy in small_parts)

    def bend_ok(p, p_next, q, q_next):
        """At a run's end that is a joint with other tracks (not a via, not a pad), the run must leave in the
        direction it left before: no new corner where tracks meet."""
        if (p[0], p[1]) in vias:
            return True
        return direction(p, p_next) == direction(q, q_next)

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.BuildConnectivity()
    base = b.GetConnectivity().GetUnconnectedCount(True)
    n_changed, saved = 0, 0.0
    # shortest runs first: a pair's inner track then pulls in first and the outer one follows it in parallel
    # (TOUCHUP_ORDER=long for the other way round, for comparison)
    order = os.environ.get("TOUCHUP_ORDER", "short")
    for chain, pts, L, net, w in sorted(runs, key=lambda r: plen(r[1]) * (1 if order == "short" else -1)):
        if len(pts) < 3 and not (pad_at(pts[0], L, net) or pad_at(pts[-1], L, net)):
            continue
        if any(t.m_Uuid.AsString() in frozen for t in chain):
            continue
        if under_part(pts):
            continue
        old_len = plen(pts)
        ids = {t.m_Uuid.AsString() for t in chain}
        # the clearance the run has now, per original segment
        seg_clr = [clearance([p, q], w, net, L, ids, MM(CLR_WANT)) for p, q in zip(pts, pts[1:])]
        # and from each pour pad it comes near: a new path keeps at least that much from each (up to CLR_PAD)
        had = clearance(pts, w, net, L, ids, MM(CLR_WANT), MM(CLR_PAD))[1]
        def taut(a, z):
            # candidate points along the run, each with its arc position and the segment it lies on
            cand = []
            for i, (p, q) in enumerate(zip(pts, pts[1:])):
                n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / MM(STEP)))
                for k in range(n):
                    cand.append(((p[0] + (q[0] - p[0]) * k // n, p[1] + (q[1] - p[1]) * k // n), i))
            cand.append((pts[-1], len(pts) - 2))
            # the stubs replace the run's ends: candidates start after a's stub and stop before z's
            start, goal = a[-1], z[0]
            si = 0
            if len(a) == 2:
                si = min(range(len(cand)), key=lambda k: math.hypot(cand[k][0][0] - start[0], cand[k][0][1] - start[1]))
            gi = len(cand) - 1
            if len(z) == 2:
                gi = min(range(len(cand)), key=lambda k: math.hypot(cand[k][0][0] - goal[0], cand[k][0][1] - goal[1]))
            if gi <= si:
                dbg and print("  stubs meet"); return None
            cand = [(start, cand[si][1])] + cand[si + 1:gi] + [(goal, cand[gi][1])]
            new = list(a)
            cur = 0
            ok = True
            while cur < len(cand) - 1:
                here = cand[cur][0]
                for j in range(len(cand) - 1, cur, -1):
                    there = cand[j][0]
                    want = max(MM(CLR_MIN), min(c for c, _ in seg_clr[cand[cur][1]:cand[j][1] + 1]))
                    hit = None
                    for opt in octi(here, there):
                        if len(opt) == 3 and min(plen(opt[:2]), plen(opt[1:])) < MM(MIN_SEG):
                            continue
                        # at the run's two ends the stub's direction carries on or turns 45 degrees, never back
                        if cur == 0 and len(a) == 1 and not bend_ok(pts[0], pts[1], opt[0], opt[1]):
                            continue
                        if j == len(cand) - 1 and len(z) == 1 and not bend_ok(pts[-1], pts[-2], opt[-1], opt[-2]):
                            continue
                        if cur == 0 and len(a) == 2:
                            d0, d1 = direction(a[0], a[1]), direction(opt[0], opt[1])
                            if d1 is None or d0[0] * d1[0] + d0[1] * d1[1] <= 0:
                                continue
                        if j == len(cand) - 1 and len(z) == 2:
                            d0, d1 = direction(z[0], z[1]), direction(opt[-2], opt[-1])
                            if d1 is None or d0[0] * d1[0] + d0[1] * d1[1] <= 0:
                                continue
                        if len(new) >= 2 and not gentle(direction(new[-2], new[-1]), direction(opt[0], opt[1])):
                            continue                  # no right angles where two shortcuts meet
                        if j < len(cand) - 1:         # and it lands where the run can carry on from: no dead ends
                            k = cand[j][1]
                            if not gentle(direction(opt[-2], opt[-1]), direction(pts[k], pts[k + 1])):
                                continue
                        if deviation(opt, pts) > MM(MAX_DEV):
                            continue
                        diag = [abs(q_[0] - p_[0]) for p_, q_ in zip(opt, opt[1:]) if q_[0] != p_[0] and q_[1] != p_[1]]
                        if diag:
                            d1 = direction(pts[cand[cur][1]], pts[cand[cur][1] + 1])
                            d2 = direction(pts[cand[j][1]], pts[cand[j][1] + 1])
                            cap = MAX_Z if d1 == d2 else MAX_CUT
                            if diag[0] > MM(cap):
                                continue
                        g, pg = clearance(opt, w, net, L, ids, want, MM(CLR_PAD))
                        if g >= want and all(c >= had.get(k, MM(CLR_PAD)) for k, c in pg.items()):
                            hit = opt
                            break
                    if hit:
                        new += hit[1:]
                        cur = j
                        break
                else:
                    ok = False
                    break
            if not ok:
                dbg and print("  stuck at", [round(pcbnew.ToMM(v) - 100, 3) for v in cand[cur][0]]); return None
            new += z[1:]
            # merge straight runs and drop zero-length pieces
            out = [new[0]]
            for p in new[1:]:
                if p == out[-1]:
                    continue
                if len(out) >= 2 and direction(out[-2], out[-1]) == direction(out[-1], p):
                    out[-1] = p
                else:
                    out.append(p)
            if plen(out) > old_len - MM(0.05) or any(direction(p, q) is None for p, q in zip(out, out[1:])):
                dbg and print("  not shorter / odd", plen(out) / 1e6, old_len / 1e6); return None   # no shorter, or an odd angle crept in: leave the run alone
            # the stubs must be clear too
            if clearance(out[:2], w, net, L, ids, MM(CLR_MIN))[0] < MM(CLR_MIN) or \
                    clearance(out[-2:], w, net, L, ids, MM(CLR_MIN))[0] < MM(CLR_MIN):
                dbg and print("  stub not clear"); return None
            return out

        dbg = os.environ.get("TOUCHUP_DEBUG") and os.environ["TOUCHUP_DEBUG"] in b.GetNetInfo().GetNetItem(net).GetNetname()
        if dbg:
            print("run", b.GetNetInfo().GetNetItem(net).GetNetname(), pcbnew.LayerName(L), [(round(pcbnew.ToMM(x) - 100, 3), round(pcbnew.ToMM(y) - 100, 3)) for x, y in pts],
                  "anchors", len(anchors(pts, L, net, w)), len(anchors(pts[::-1], L, net, w)))
        outs = [o for a in anchors(pts, L, net, w) for z in anchors(pts[::-1], L, net, w)
                for o in [taut(a, z[::-1])] if o]
        if not outs:                                  # the stubs don't fit: just out of the pad, then turn
            outs = [o for a in anchors(pts, L, net, w, 0) for z in anchors(pts[::-1], L, net, w, 0)
                    for o in [taut(a, z[::-1])] if o]
        if not outs:
            continue
        out = min(outs, key=plen)
        if dbg:
            print("  ->", [(round(pcbnew.ToMM(x) - 100, 3), round(pcbnew.ToMM(y) - 100, 3)) for x, y in out])
        lock = chain[0].IsLocked()

        def lay(path_):
            made = []
            for p, q in zip(path_, path_[1:]):
                t = pcbnew.PCB_TRACK(b); t.SetStart(V(*p)); t.SetEnd(V(*q)); t.SetWidth(w); t.SetLayer(L)
                t.SetNetCode(net); t.SetLocked(lock); b.Add(t)
                made.append(t)
            return made

        for t in chain:
            b.Remove(t)
        made = lay(out)
        # the pours must still hang together (a new track can cut a piece of pour off from its vias)
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        b.BuildConnectivity()
        if b.GetConnectivity().GetUnconnectedCount(True) > base:
            for t in made:
                b.Remove(t)
            lay(pts)
            dbg and print("  undone: it cut the pour")
            continue
        obst[L] = [o for o in obst[L] if o[3] not in ids]
        for t in made:
            obst[L].append((bbox(t), t.GetEffectiveShape(L), net, t.m_Uuid.AsString()))
        n_changed += 1
        saved += pcbnew.ToMM(old_len - plen(out))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(path, b)
    print(f"touch-up: {n_changed} of {len(runs)} runs pulled taut, {saved:.1f} mm shorter")
    return n_changed


if __name__ == "__main__":
    # A track can follow its neighbour only once the neighbour has moved (an outer track round an inner one's
    # corner), so passes repeat until nothing changes, each in its own process (pcbnew can't load a second
    # board in one).
    if sys.argv[2:] == ["--once"]:
        sys.exit(0 if run(sys.argv[1]) else 3)
    import subprocess
    for _ in range(4):
        r = subprocess.run([sys.executable, os.path.abspath(__file__), sys.argv[1], "--once"])
        if r.returncode == 3:
            break
        if r.returncode:
            sys.exit(r.returncode)
