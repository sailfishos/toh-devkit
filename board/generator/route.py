"""Freerouting round trip, split into separate steps (each run in its own process,
saving in between; pcbnew occasionally segfaults when one process does it all).

  route.py BOARD export DSN   write the Specctra DSN for Freerouting
  route.py BOARD import SES   import Freerouting's session
  route.py BOARD clean        drop router copper inside a transplanted MCU block (none on this board)
  route.py BOARD pour         GND pours, stitching vias, prune dangling stubs
"""
import json, os, re, sys
import math
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
P, mode = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(P)

if mode == "export":
    # KiCad exports every rule area as a full keep-out; these only matter for DRC
    # (block clearance, no GND pour on the pogo tongue), so hide
    # them from the router
    # (moved to a drawing layer for the export rather than deleted: deleting zones here
    # makes pcbnew segfault on exit)
    for z in b.Zones():
        if z.GetIsRuleArea() and z.GetZoneName() in ("RPI_BLOCK", "card channel", "pogo tongue"):
            ls = pcbnew.LSET(); ls.AddLayer(pcbnew.Dwgs_User); z.SetLayerSet(ls)
    # router-only keep-outs for the RPi block (not saved, so DRC never sees them): nothing on
    # B.Cu inside the block (RPi keeps a solid GND there) and nothing under an MCU block's body (none on this board)
    # inside its pin ring
    box = json.load(open(os.path.join(HERE, ".work", "block.json")))["copy_box"]
    areas = []
    if box:                                              # (no transplanted block on the Pico 2 variant)
        u = b.FindFootprintByReference("U10").GetPosition()
        ux, uy = pcbnew.ToMM(u.x), pcbnew.ToMM(u.y)
        areas = [(pcbnew.B_Cu, box), (pcbnew.F_Cu, (ux - 2.9, uy - 2.9, ux + 2.9, uy + 2.9)),
                 (pcbnew.B_Cu, (ux - 2.9, uy - 2.9, ux + 2.9, uy + 2.9))]
    # internal cut-outs: the router does not apply the board-edge clearance to them
    m = 0.6
    for (x0, y0, x1, y1) in json.load(open(os.path.join(HERE, ".work", "block.json")))["cutouts"]:
        for L in (pcbnew.F_Cu, pcbnew.B_Cu):
            areas.append((L, (x0 - m, y0 - m, x1 + m, y1 + m)))
    ko = json.load(open(os.path.join(HERE, ".work", "block.json"))).get("bcu_keepout")
    if ko:                                               # no router signal on the main board's B.Cu
        areas.append((pcbnew.B_Cu, tuple(ko)))
    tk = json.load(open(os.path.join(HERE, ".work", "block.json"))).get("tongue_keepout")
    if tk:                                               # the pogo tongue is laid by hand: no router there
        areas += [(pcbnew.F_Cu, tuple(tk)), (pcbnew.B_Cu, tuple(tk))]
    for layer, (x0, y0, x1, y1) in areas:
        k = pcbnew.ZONE(b); k.SetIsRuleArea(True); k.SetLayer(layer)
        k.SetDoNotAllowTracks(True); k.SetDoNotAllowVias(True); k.SetDoNotAllowPads(False)
        k.SetDoNotAllowZoneFills(False); k.SetDoNotAllowFootprints(False)
        ol = k.Outline(); ol.NewOutline()
        for (x, y) in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
            ol.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
        b.Add(k)
    print("export", pcbnew.ExportSpecctraDSN(b, sys.argv[3]))
    dsn = open(sys.argv[3]).read()
    # Power class keeps 0.2 mm; signals stay at 0.15 mm so they can escape the 0.4 mm-pitch QFN
    dsn = re.sub(r"(\(class Power[\s\S]*?\(clearance )150\)", r"\g<1>200)", dsn)
    # 45-degree steps only (review: traces at odd angles); Freerouting's own setting
    dsn = dsn.replace("(structure", "(structure\n    (snap_angle fortyfive_degree)", 1)
    open(sys.argv[3], "w").write(dsn)

elif mode == "import":
    ok = pcbnew.ImportSpecctraSES(b, sys.argv[3])
    print("import", ok)
    if not ok:                                           # e.g. a footprint without a library name in the session
        sys.exit("SES import failed: the router's copper didn't reach the board")
    pcbnew.SaveBoard(P, b)

elif mode == "clean":
    # inside a transplanted MCU block (none on this board) only its locked copper and pours belong
    box = json.load(open(os.path.join(HERE, ".work", "block.json")))["copy_box"] or (0, 0, -1, -1)   # none: nothing inside

    def inside(p):
        x, y = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
        return box[0] + 0.5 <= x <= box[2] - 0.5 and box[1] + 0.5 <= y <= box[3] - 0.5

    rm = [t for t in b.GetTracks() if not t.IsLocked()
          and t.GetNetname() in ("+3V3", "+1V1", "GND", "/VREG_LX", "/VREG_AVDD")
          and inside(t.GetStart()) and inside(t.GetEnd())]
    for t in rm:
        b.Delete(t)
    print("removed router copper inside block:", len(rm))
    pcbnew.SaveBoard(P, b)

elif mode == "pour":
    import importlib.util
    spec = importlib.util.spec_from_file_location("zones", os.path.join(HERE, "zones.py"))
    zm = importlib.util.module_from_spec(spec); spec.loader.exec_module(zm)
    zm.add_front_pour(b)
    print("stitching vias", zm.stitch(b, pitch=6.0), "island vias", zm.bridge_islands(b))
    pcbnew.SaveBoard(P, b)

elif mode == "prune":
    # drop track stubs left dangling (copied fan-out the router chose not to use)
    removed = 0
    for _ in range(6):
        b.BuildConnectivity()
        conn = b.GetConnectivity()
        dang = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and conn.TestTrackEndpointDangling(t, False)]
        if not dang:
            break
        for t in dang:
            b.Delete(t)
        removed += len(dang)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    # GND tracks the router laid before the pours existed (every GND pad gets a real connection
    # first). Once the pours are filled, any chain of them is removed if the pours make it redundant:
    # removing it leaves no new unconnected item. The pads then reach the pour through their thermal
    # spokes only, as intended (a track into the pad would bypass the relief), and no long bottom
    # tracks are left on the ground layer. Needed ones outside the fill are listed by
    # route_report.py, for a human to move inside it.
    def unconnected():
        b.BuildConnectivity()
        return b.GetConnectivity().GetUnconnectedCount(False)

    base = unconnected()
    gt = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetname() == "GND" and not t.IsLocked()]
    key = lambda v: (v.x // 1000, v.y // 1000)          # 1 um grid
    # split them into runs between junctions (GND pads, vias, branch points), so a redundant
    # detour can go while the rest of the net's tracks stay
    gcu_all = [q for fp in b.GetFootprints() for q in fp.Pads() if q.GetNetname() == "GND"]
    gcu_all += [v for v in b.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetname() == "GND"]
    at = {}
    for t in gt:
        for p in (t.GetStart(), t.GetEnd()):
            at.setdefault(key(p), []).append(t)
    def is_node(k, p):
        return len(at[k]) != 2 or any(q.HitTest(p, 0) for q in gcu_all)
    seen, runs = set(), []
    for t in gt:
        if id(t) in seen:
            continue
        run, todo = [], [t]
        while todo:                                      # grow through non-junction points
            u = todo.pop()
            if id(u) in seen:
                continue
            seen.add(id(u)); run.append(u)
            for p in (u.GetStart(), u.GetEnd()):
                if not is_node(key(p), p):
                    todo += [w for w in at[key(p)] if id(w) not in seen]
        runs.append(run)
    chains = {i: r for i, r in enumerate(runs)}
    def inside_fill(t):                                  # every point of the track (5 samples) in the GND fill on its layer
        fills = [z.GetFilledPolysList(t.GetLayer()) for z in b.Zones() if not z.GetIsRuleArea()
                 and z.GetNetname() == "GND" and z.IsOnLayer(t.GetLayer())]
        s, e = t.GetStart(), t.GetEnd()
        pts = [pcbnew.VECTOR2I(int(s.x + (e.x - s.x) * k / 4), int(s.y + (e.y - s.y) * k / 4)) for k in range(5)]
        gcu = [q for fp in b.GetFootprints() for q in fp.Pads() if q.GetNetname() == "GND" and q.IsOnLayer(t.GetLayer())]
        gcu += [v for v in b.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetname() == "GND"]
        return all(any(f.Contains(p) for f in fills) or any(q.HitTest(p, 0) for q in gcu) for p in pts)   # fill, or a GND pad / via

    gpads = [q for fp in b.GetFootprints() for q in fp.Pads() if q.GetNetname() == "GND"]

    def on_pad(t):                                       # a pad's own escape on its layer: keep (and its thermal spokes)
        return any(q.IsOnLayer(t.GetLayer()) and q.HitTest(p, 0) for q in gpads for p in (t.GetStart(), t.GetEnd()))

    def save(ts):                                        # copies: a deleted track's points don't survive it
        return [(pcbnew.VECTOR2I(t.GetStart().x, t.GetStart().y), pcbnew.VECTOR2I(t.GetEnd().x, t.GetEnd().y),
                 t.GetWidth(), t.GetLayer(), t.GetNetCode(), t.IsLocked()) for t in ts]

    n_gnd = 0
    uid = {id(t): t.m_Uuid.AsString() for t in gt}       # a chain's track may already be gone (another chain's dangling stub):
    gone = set()                                         # touching its wrapper then crashes pcbnew
    for chain in sorted(chains.values(), key=len, reverse=True):
        # every chain is tried, pad escapes and links inside the fill too (a GND track
        # into a pad crosses its thermal relief, a second path besides the spokes); one the pour can't
        # replace is put back by the connectivity check below
        chain = [t for t in chain if uid[id(t)] not in gone]
        if not chain:
            continue
        saved = save(chain)
        gone.update(uid[id(t)] for t in chain)
        for t in chain:
            b.Delete(t)
        for _ in range(6):                               # stubs this leaves dangling go in the same trial
            b.BuildConnectivity()
            conn = b.GetConnectivity()
            dang = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and not t.IsLocked()
                    and t.GetNetname() == "GND" and conn.TestTrackEndpointDangling(t, False) and not on_pad(t)]
            if not dang:
                break
            saved += save(dang)
            gone.update(t.m_Uuid.AsString() for t in dang)
            for t in dang:
                b.Delete(t)
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        if unconnected() > base:                         # needed after all: put it back
            for (s, e, w, L, nc, lk) in saved:
                t = pcbnew.PCB_TRACK(b); t.SetStart(s); t.SetEnd(e); t.SetWidth(w); t.SetLayer(L); t.SetNetCode(nc); t.SetLocked(lk); b.Add(t)
        else:
            n_gnd += len(saved)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    print("redundant router GND tracks removed:", n_gnd, "of", len(gt))
    # Dead-end stubs into a pour :
    # GND / +3V3 runs from a pad or via that end in nothing but the pour (RPi's IOVDD and
    # decoupling-cap stubs into their +3V3 plane, router leftovers), and +3V3 pin-to-pin links on one
    # footprint that are duplicated elsewhere (RPi's inner bridge between U10 pins 53 / 54). Both
    # pours connect pads solid, so these carry nothing the pour doesn't. The regulator's nets are not
    # touched, and each goes only if nothing becomes unconnected (the tongue's GND runs into the
    # main board's pour stay: the tongue has no pour of its own).
    def runs_of(net):
        ts = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetname() == net]
        ends = {}
        for t in ts:
            for p in (t.GetStart(), t.GetEnd()):
                ends.setdefault((key(p), t.GetLayer()), []).append(t)
        npads = [q for fp in b.GetFootprints() for q in fp.Pads() if q.GetNetname() == net]
        nvias = [v for v in b.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetname() == net]

        def kind(p, t):
            if any(q.IsOnLayer(t.GetLayer()) and q.HitTest(p, 0) for q in npads):
                return "pad"
            if any(v.HitTest(p, 0) for v in nvias):
                return "via"
            n = len(ends[(key(p), t.GetLayer())])
            if n == 1:                                   # a T onto another track's middle isn't free
                mine = {key(t.GetStart()), key(t.GetEnd())}
                return "tee" if any(u is not t and u.GetLayer() == t.GetLayer() and u.HitTest(p, 0)
                                    and not ({key(u.GetStart()), key(u.GetEnd())} & mine) for u in ts) else "free"
            return "mid" if n == 2 else "branch"
        seen, out = set(), []
        for t in ts:
            if id(t) in seen:
                continue
            run, todo, ek = [], [t], []
            while todo:
                u = todo.pop()
                if id(u) in seen:
                    continue
                seen.add(id(u)); run.append(u)
                for p in (u.GetStart(), u.GetEnd()):
                    k = kind(p, u)
                    if k == "mid":
                        todo += [w for w in ends[(key(p), u.GetLayer())] if id(w) not in seen]
                    else:
                        ek.append((k, p))
            out.append((run, ek, npads))
        return out

    n_stub = 0
    for net in ("GND", "+3V3"):
        for run, ek, npads in runs_of(net):
            ks = [k for k, _ in ek]
            if "branch" in ks or "tee" in ks:
                continue
            stub = "free" in ks                          # ends in nothing but the pour: only the pour can carry it
            pp = [q for k, p in ek if k == "pad" for q in npads if q.IsOnLayer(run[0].GetLayer()) and q.HitTest(p, 0)]
            bridge = (net == "+3V3" and ks == ["pad", "pad"] and len({q.GetNumber() for q in pp}) == 2
                      and len({q.GetParentFootprint().GetReference() for q in pp}) == 1)
            if not (stub or bridge):
                continue
            saved = save(run)
            for t in run:
                b.Delete(t)
            pcbnew.ZONE_FILLER(b).Fill(b.Zones())
            if unconnected() > base:
                for (s_, e_, w_, L_, nc_, lk_) in saved:
                    t = pcbnew.PCB_TRACK(b); t.SetStart(s_); t.SetEnd(e_); t.SetWidth(w_); t.SetLayer(L_); t.SetNetCode(nc_)
                    t.SetLocked(lk_); b.Add(t)
                print("  kept (needed):", net, [k for k, _ in ek], f"({pcbnew.ToMM(saved[0][0].x) - 100:.2f}, {pcbnew.ToMM(saved[0][0].y) - 100:.2f})")
            else:
                n_stub += 1
                print("  removed:", net, [k for k, _ in ek], f"{sum(pcbnew.ToMM((e_ - s_).EuclideanNorm()) for s_, e_, *_ in saved):.2f} mm at "
                      f"({pcbnew.ToMM(saved[0][0].x) - 100:.2f}, {pcbnew.ToMM(saved[0][0].y) - 100:.2f})")
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    print("dead-end stubs into a pour removed:", n_stub)
    # Router duplicates: a track with the same two ends as another of the same net and layer, at least as wide (2026-12-07:
    # Freerouting laid a 0.15 mm RUN segment over the 0.2 mm one between SW2's two RUN pads). It carries nothing.
    _trk = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"]
    n_dup, _gone = 0, set()
    for t in _trk:
        if t.IsLocked():
            continue
        if any(u is not t and id(u) not in _gone and u.GetNetCode() == t.GetNetCode() and u.GetLayer() == t.GetLayer()
               and u.GetWidth() >= t.GetWidth() and {key(t.GetStart()), key(t.GetEnd())} == {key(u.GetStart()), key(u.GetEnd())}
               for u in _trk):
            _gone.add(id(t)); b.Delete(t); n_dup += 1
    print("router tracks duplicating a wider one removed:", n_dup)
    # Router paths a hand-laid one already makes (2026-12-08, review: "that's already connected by the track on the right":
    # Freerouting ran a second +3V3 path from L1 / C8 down to the Qwiic connector beside the hand-laid one). Any run of
    # router tracks only (unlocked; the generator locks its own) on a net other than GND goes if nothing becomes unconnected.
    n_par = 0
    _nets = sorted({t.GetNetname() for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and not t.IsLocked()} - {"GND"})
    for net in _nets:
        for run, ek, npads in runs_of(net):
            if any(u.IsLocked() for u in run):
                continue
            saved = save(run)
            for u in run:
                b.Delete(u)
            b.BuildConnectivity()
            if unconnected() > base:
                for (s_, e_, w_, L_, nc_, lk_) in saved:
                    u = pcbnew.PCB_TRACK(b); u.SetStart(s_); u.SetEnd(e_); u.SetWidth(w_); u.SetLayer(L_); u.SetNetCode(nc_)
                    u.SetLocked(lk_); b.Add(u)
            else:
                n_par += 1
                print("  removed (a hand path already connects it):", net, f"{sum(pcbnew.ToMM((e_ - s_).EuclideanNorm()) for s_, e_, *_ in saved):.2f} mm at "
                      f"({pcbnew.ToMM(saved[0][0].x) - 100:.2f}, {pcbnew.ToMM(saved[0][0].y) - 100:.2f})")
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    print("router runs a hand-laid path already makes, removed:", n_par)
    # Track ends that land on a small pad (< 2 mm) off its centre are moved to the centre, so the
    # track runs straight into the pad . A transplanted MCU block's own copper would
    # be left alone (VENDOR, vblocks); this board has none, so the sets below are empty in effect.
    VENDOR = {"+3V3", "GND", "+1V1", "/VREG_LX", "/VREG_AVDD", "/XIN", "/XOUT", "/XTAL_R", "/USB_DP_CHIP",
              "/USB_DM_CHIP", "/VDD_CORE", "/CORE_SW", "/CORE_FB", "/CORE_EN", "/RST_N", "/VDD25", "/XI", "/XO", "+5V"}
    vblocks = [z for z in b.Zones() if z.GetIsRuleArea() and "BLOCK" in z.GetZoneName()]

    def vendor(t):
        return (t.IsLocked() and t.GetNetname() in VENDOR
                and all(any(z.Outline().Contains(p) for z in vblocks) for p in (t.GetStart(), t.GetEnd())))

    allpads = [q for fp in b.GetFootprints() for q in fp.Pads() if q.GetNetCode() > 0]
    small = [q for q in allpads if max(q.GetSize().x, q.GetSize().y) < pcbnew.FromMM(2.0)]
    obstacles = [t for t in b.GetTracks()] + allpads
    sclr = pcbnew.FromMM(0.2)

    def seg_clear(p1, p2, w, net, layer, skip):
        n = max(2, int(math.hypot(p2.x - p1.x, p2.y - p1.y) / pcbnew.FromMM(0.05)))
        pts = [pcbnew.VECTOR2I(int(p1.x + (p2.x - p1.x) * k / n), int(p1.y + (p2.y - p1.y) * k / n)) for k in range(n + 1)]
        return not any(o is not skip and o.GetNetCode() != net and o.IsOnLayer(layer)
                       and any(o.HitTest(p, sclr + w // 2) for p in pts) for o in obstacles)

    n_snap = 0
    for t in [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and not vendor(t)]:
        for end in ("start", "end"):
            p_ = t.GetStart() if end == "start" else t.GetEnd()
            o_ = t.GetEnd() if end == "start" else t.GetStart()
            p, o = pcbnew.VECTOR2I(p_.x, p_.y), pcbnew.VECTOR2I(o_.x, o_.y)   # copies: moving a track moves its points
            for q in small:
                if q.GetNetCode() != t.GetNetCode() or not q.IsOnLayer(t.GetLayer()) or not q.HitTest(p, 0):
                    continue
                c = q.GetPosition()
                if p == c or q.HitTest(o, 0):
                    break                                # at the centre already, or a pad-to-pad link inside the pad
                # every track ending at that point moves with it (the router often ends two there)
                group = [u for u in b.GetTracks() if u.GetClass() == "PCB_TRACK" and u.GetNetCode() == t.GetNetCode()
                         and u.GetLayer() == t.GetLayer() and p in (u.GetStart(), u.GetEnd())]
                if any(vendor(u) for u in group):
                    break
                far = [u.GetEnd() if u.GetStart() == p else u.GetStart() for u in group]
                if not all(q.HitTest(f, 0) or seg_clear(f, c, u.GetWidth(), u.GetNetCode(), u.GetLayer(), u)
                           for u, f in zip(group, far)):
                    break
                for u in group:
                    if u.GetStart() == p:
                        u.SetStart(c)
                    else:
                        u.SetEnd(c)
                n_snap += 1
                break
    print("off-centre pad entries moved to the pad centre:", n_snap)
    # 90-degree (and sharper) corners -> 45-degree chamfers, for every track outside the copied
    # vendor block (stays as published). A chamfer cuts the corner by up
    # to 0.4 mm along each leg and is kept only if it clears other nets' copper.
    blocks = [z for z in b.Zones() if z.GetIsRuleArea() and "BLOCK" in z.GetZoneName()]
    others = [t for t in b.GetTracks()] + [q for fp in b.GetFootprints() for q in fp.Pads()]
    clr = pcbnew.FromMM(0.2)                             # the power netclass clearance: safe for both
    clr_pad = pcbnew.FromMM(0.5)

    def clear(p1, p2, w, net, layer):
        n = max(2, int(math.hypot(p2.x - p1.x, p2.y - p1.y) / pcbnew.FromMM(0.05)))
        pts = [pcbnew.VECTOR2I(int(p1.x + (p2.x - p1.x) * k / n), int(p1.y + (p2.y - p1.y) * k / n)) for k in range(n + 1)]
        for o in others:
            if o.GetNetCode() == net or not o.IsOnLayer(layer):
                continue
            c_ = clr_pad if o.GetClass() == "PAD" else clr   # pads: leave room for their thermal spokes
            if any(o.HitTest(p, c_ + w // 2) for p in pts):
                return False
        return True

    n_ch = 0
    for _ in range(3):
        ends = {}
        for t in b.GetTracks():
            if t.GetClass() == "PCB_TRACK":
                for p in (t.GetStart(), t.GetEnd()):
                    ends.setdefault((p.x, p.y, t.GetLayer(), t.GetNetCode()), []).append(t)
        vias = {(v.GetPosition().x, v.GetPosition().y) for v in b.GetTracks() if v.GetClass() == "PCB_VIA"}
        done = 0
        for (x, y, L, net), ts in ends.items():
            if len(ts) != 2 or (x, y) in vias:
                continue
            c = pcbnew.VECTOR2I(x, y)
            if all(t.IsLocked() for t in ts) and any(z.Outline().Contains(c) for z in blocks):
                continue                                 # the vendor's own copper (router tracks inside the block box are fair game)
            if any(q.GetNetCode() == net and q.IsOnLayer(L) and q.HitTest(c, 0) for fp in b.GetFootprints() for q in fp.Pads()):
                continue                                 # a corner on a pad is a pad entry
            far = [t.GetEnd() if t.GetStart() == c else t.GetStart() for t in ts]
            if any(t.GetStart() != c and t.GetEnd() != c for t in ts):
                continue
            v1, v2 = [(f.x - x, f.y - y) for f in far]
            l1, l2 = math.hypot(*v1), math.hypot(*v2)
            if l1 == 0 or l2 == 0 or (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2) < -0.05:
                continue                                 # wider than ~93 degrees (a 45-degree bend is 135): leave it
            leg = min(pcbnew.FromMM(0.4), 0.45 * l1, 0.45 * l2)
            p1 = pcbnew.VECTOR2I(int(x + v1[0] / l1 * leg), int(y + v1[1] / l1 * leg))
            p2 = pcbnew.VECTOR2I(int(x + v2[0] / l2 * leg), int(y + v2[1] / l2 * leg))
            w = min(t.GetWidth() for t in ts)
            if not clear(p1, p2, w, net, L):
                continue
            for t, p in zip(ts, (p1, p2)):
                if t.GetStart() == c:
                    t.SetStart(p)
                else:
                    t.SetEnd(p)
            n_ = pcbnew.PCB_TRACK(b); n_.SetStart(p1); n_.SetEnd(p2); n_.SetWidth(w); n_.SetLayer(L)
            n_.SetNetCode(net); n_.SetLocked(ts[0].IsLocked()); b.Add(n_)
            others.append(n_)
            done += 1
        n_ch += done
        if not done:
            break
    print("90-degree corners chamfered:", n_ch)
    # Head-on pad entries (straight into the pad, not at an angle): a track meeting a small pad's centre at 45 degrees
    # off a straight leg is re-laid so its last stretch runs straight into the pad. Either the bend
    # moves back along the leg (the entry carries on in the leg's direction), or the leg grows and the
    # entry turns square to it; the first that clears other nets by 0.2 mm is kept. Vendor copy aside.
    def unit(v):
        L_ = math.hypot(v.x, v.y)
        return (v.x / L_, v.y / L_), L_

    def P_(x, y):
        return pcbnew.VECTOR2I(int(round(x)), int(round(y)))

    n_head = 0
    obstacles[:] = [t for t in b.GetTracks()] + allpads   # as the earlier passes left them
    for q in small:
        if q.GetShape() == pcbnew.PAD_SHAPE_CIRCLE:
            continue                                     # every direction into a round pad is head on
        c = pcbnew.VECTOR2I(q.GetPosition().x, q.GetPosition().y)
        tr = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetCode() == q.GetNetCode()]
        ts = [t for t in tr if q.IsOnLayer(t.GetLayer()) and c in (t.GetStart(), t.GetEnd())]
        if len(ts) != 1 or vendor(ts[0]):
            continue
        t = ts[0]; L = t.GetLayer(); net = t.GetNetCode(); w = t.GetWidth()
        p = pcbnew.VECTOR2I(*((t.GetStart().x, t.GetStart().y) if t.GetEnd() == c else (t.GetEnd().x, t.GetEnd().y)))
        D = c - p
        if abs(abs(D.x) - abs(D.y)) > 2000 or D.x == 0:
            continue                                     # not a 45-degree entry
        if any(v.GetClass() == "PCB_VIA" and v.HitTest(p, 0) for v in b.GetTracks()) or q.HitTest(p, 0):
            continue
        legs = [u for u in tr if u is not t and u.GetLayer() == L and p in (u.GetStart(), u.GetEnd())]
        if len(legs) != 1 or vendor(legs[0]):
            continue
        leg = legs[0]; a_ = pcbnew.VECTOR2I(*((leg.GetStart().x, leg.GetStart().y) if leg.GetEnd() == p else (leg.GetEnd().x, leg.GetEnd().y)))
        (ux, uy), llen = unit(p - a_)
        if abs(ux) > 1e-6 and abs(uy) > 1e-6:
            continue                                     # the leg isn't straight along an axis
        d = abs(D.x)
        if D.x * ux + D.y * uy <= 0:
            continue
        wx, wy = (D.x - d * ux) / d, (D.y - d * uy) / d   # the diagonal's part square to the leg
        bb = q.GetBoundingBox()
        half = lambda ax, ay: (bb.GetWidth() if abs(ax) > 0.5 else bb.GetHeight()) / 2
        done_ = False
        for mode in ("back", "longer"):
            if mode == "back":                           # entry carries on along the leg
                Lent = half(ux, uy) + pcbnew.FromMM(0.25)
                if llen < Lent + pcbnew.FromMM(0.05):
                    continue
                P1 = P_(p.x - ux * Lent, p.y - uy * Lent)
                Q = P_(c.x - ux * Lent, c.y - uy * Lent)
                new = [(P1, Q), (Q, c)]
            else:                                        # the leg grows, entry square to it
                Lent = half(wx, wy) + pcbnew.FromMM(0.25)
                if d < Lent + pcbnew.FromMM(0.05):
                    continue
                P1 = P_(p.x + ux * Lent, p.y + uy * Lent)
                Q = P_(c.x - wx * Lent, c.y - wy * Lent)
                new = [(p, P1), (P1, Q), (Q, c)]
            if all(seg_clear(s_, e_, w, net, L, t) and seg_clear(s_, e_, w, net, L, leg) for s_, e_ in new[:-1]) \
                    and seg_clear(new[-1][0], c, w, net, L, t):
                if leg.GetEnd() == p:                    # the leg now ends at the new bend
                    leg.SetEnd(P1)
                else:
                    leg.SetStart(P1)
                t.SetStart(new[-2][0]); t.SetEnd(new[-2][1])
                n_ = pcbnew.PCB_TRACK(b); n_.SetStart(Q); n_.SetEnd(c); n_.SetWidth(w); n_.SetLayer(L); n_.SetNetCode(net)
                n_.SetLocked(t.IsLocked()); b.Add(n_); obstacles.append(n_)
                n_head += 1; done_ = True
                break
    print("45-degree pad entries made head-on:", n_head)
    # References beside their parts (labels far from their components get confused; turn
    # them like the component so they point at it) and off the vias (DRC can't see silk over tented
    # vias). Every silkscreen reference turns with its part and goes right next to it: the long sides
    # first, then the ends, sliding up to 1 mm along a side. It must clear pads and other silkscreen by
    # 0.15 mm, vias by 0.1 mm, stay 0.5 mm inside the board and out from under the socket body (hidden
    # there), and sit closer to its own part than to any other (so it can't read as a neighbour's).
    # An MCU block's references (none here) stay on the fab layer. route_report.py lists what couldn't go.
    def gap_(a, c):
        dx = max(c.GetLeft() - a.GetRight(), a.GetLeft() - c.GetRight(), 0)
        dy = max(c.GetTop() - a.GetBottom(), a.GetTop() - c.GetBottom(), 0)
        return math.hypot(dx, dy)
    def grown(item, layer, by):
        ps = pcbnew.SHAPE_POLY_SET()
        item.TransformShapeToPolygon(ps, layer, pcbnew.FromMM(by), pcbnew.FromMM(0.01), pcbnew.ERROR_OUTSIDE)
        return ps

    board_in = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(board_in, False)
    board_in.Inflate(-pcbnew.FromMM(0.5), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, pcbnew.FromMM(0.01))   # the DRC's silk-to-edge rule
    sock = b.FindFootprintByReference("J1")
    hidden = pcbnew.SHAPE_POLY_SET(sock.GetCourtyard(pcbnew.F_CrtYd)) if sock else pcbnew.SHAPE_POLY_SET()
    vias_ = [v for v in b.GetTracks() if v.GetClass() == "PCB_VIA"]
    n_silk, n_fail = 0, []
    for fp in b.GetFootprints():
        r = fp.Reference()
        ref = fp.GetReference()
        if not r.IsVisible() or r.GetLayer() not in (pcbnew.F_SilkS, pcbnew.B_SilkS) or ref in ("J1",) or fp.IsBoardOnly():
            continue
        L = r.GetLayer(); cu = pcbnew.F_Cu if L == pcbnew.F_SilkS else pcbnew.B_Cu
        near = fp.GetBoundingBox(False); near.Inflate(pcbnew.FromMM(5.0))
        obst = pcbnew.SHAPE_POLY_SET()
        for f2 in b.GetFootprints():
            for q in f2.Pads():
                if q.IsOnLayer(cu) and near.Intersects(q.GetBoundingBox()):
                    obst.BooleanAdd(grown(q, cu, 0.15))
            for it in list(f2.GraphicalItems()) + [f2.Reference(), f2.Value()]:
                if f2.GetReference() == ref and it.GetClass() == "PCB_FIELD":
                    continue                             # the label itself (SWIG hands out a new proxy each time)
                if it.GetLayer() == L and (not hasattr(it, "IsVisible") or it.IsVisible()) and near.Intersects(it.GetBoundingBox()):
                    obst.BooleanAdd(grown(it, L, 0.15))
        for d in b.Drawings():
            if d.GetLayer() == L and near.Intersects(d.GetBoundingBox()):
                obst.BooleanAdd(grown(d, L, 0.15))
        for v in vias_:
            if near.Contains(v.GetPosition()):
                obst.BooleanAdd(grown(v, cu, 0.1))
        if L == pcbnew.F_SilkS and hidden.OutlineCount():
            obst.BooleanAdd(hidden)
        bb = fp.GetBoundingBox(False)                   # the part's pads and outline, no text
        others = [f2.GetBoundingBox(False) for f2 in b.GetFootprints() if f2.GetReference() != ref and not f2.IsBoardOnly()
                  and f2.GetReference() not in ("J1", "COVER1") and (f2.GetLayer() == fp.GetLayer())
                  and near.Intersects(f2.GetBoundingBox(False))]
        part = pcbnew.SHAPE_POLY_SET()                  # its own outline and pads, as placed
        for it in fp.GraphicalItems():
            if it.GetLayer() == L:
                part.BooleanAdd(grown(it, L, 0.15))
        for q in fp.Pads():
            if q.IsOnLayer(cu):
                part.BooleanAdd(grown(q, cu, 0.15))
        done_ = False
        p0, a0 = pcbnew.VECTOR2I(r.GetPosition().x, r.GetPosition().y), r.GetTextAngleDegrees()
        for rot in (fp.GetOrientationDegrees() % 180, (fp.GetOrientationDegrees() + 90) % 180):   # with the part; else across
            if done_:
                break
            r.SetTextAngleDegrees(rot)
            r.SetPosition(fp.GetPosition())
            tb = r.GetBoundingBox(); hw, hh = tb.GetWidth() / 2, tb.GetHeight() / 2
            g = pcbnew.FromMM(0.2)
            cx, cy = bb.GetCenter().x, bb.GetCenter().y
            long_horiz = bb.GetWidth() >= bb.GetHeight()
            sides = {"top": (cx, bb.GetTop() - g - hh, "x"), "bottom": (cx, bb.GetBottom() + g + hh, "x"),
                     "left": (bb.GetLeft() - g - hw, cy, "y"), "right": (bb.GetRight() + g + hw, cy, "y")}
            order = ["top", "bottom", "left", "right"] if long_horiz else ["left", "right", "top", "bottom"]
            for side in order:
                x0_, y0_, ax = sides[side]
                for sh in (0, 0.5, -0.5, 1.0, -1.0, 1.5, -1.5, 2.0, -2.0):
                    d_ = pcbnew.FromMM(sh)
                    for out in (0, 0.25, 0.5, 0.75, 1.0):   # a little further out if the part's own silk is in the way
                        o_ = pcbnew.FromMM(out) * (1 if side in ("bottom", "right") else -1)
                        pos = pcbnew.VECTOR2I(int(x0_ + (d_ if ax == "x" else 0) + (o_ if ax == "y" else 0)),
                                              int(y0_ + (d_ if ax == "y" else 0) + (o_ if ax == "x" else 0)))
                        r.SetPosition(pos)
                        ps = grown(r, L, 0)
                        t_ = pcbnew.SHAPE_POLY_SET(ps); t_.BooleanIntersection(obst)
                        if t_.OutlineCount():
                            continue
                        t_ = pcbnew.SHAPE_POLY_SET(ps); t_.BooleanIntersection(part)
                        if t_.OutlineCount():
                            continue
                        o2 = pcbnew.SHAPE_POLY_SET(ps); o2.BooleanSubtract(board_in)
                        if o2.OutlineCount():
                            continue
                        tbx = r.GetBoundingBox(); own = gap_(tbx, bb)
                        if any(gap_(tbx, o3) <= own + pcbnew.FromMM(0.1) for o3 in others):
                            continue                         # nearer (or as near) to another part
                        done_ = True; break
                    if done_:
                        break
                if done_:
                    break
        if done_:
            n_silk += 1
        else:
            r.SetPosition(p0); r.SetTextAngleDegrees(a0); n_fail.append(ref)
    print("references placed beside their parts:", n_silk, "; no room:", " ".join(sorted(n_fail)) or "none")
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    # GND vias the final fill left connected on one layer only
    nv = 0
    for _ in range(3):
        fills = {L: [z.GetFilledPolysList(L) for z in b.Zones() if not z.GetIsRuleArea()
                     and z.GetNetname() == "GND" and z.IsOnLayer(L)] for L in (pcbnew.F_Cu, pcbnew.B_Cu)}
        ends = {L: [p for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetname() == "GND"
                    and t.GetLayer() == L for p in (t.GetStart(), t.GetEnd())] for L in fills}

        def touches(v, L):
            return any(f.Contains(v.GetPosition()) for f in fills[L]) or any(e == v.GetPosition() for e in ends[L])

        # (includes RPi's locked stitching vias: one the routing fenced off from its F.Cu copper
        # stitches nothing and only trips DRC)
        dv = [v for v in b.GetTracks() if v.GetClass() == "PCB_VIA"
              and v.GetNetname() == "GND" and not all(touches(v, L) for L in fills)]
        if not dv:
            break
        for v in dv:
            print("  GND via on one layer only, removed: (%.2f, %.2f)%s" % (pcbnew.ToMM(v.GetPosition().x) - 100,
                  pcbnew.ToMM(v.GetPosition().y) - 100, " (RPi block)" if v.IsLocked() else ""))
            b.Delete(v)
        nv += len(dv)
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    print("pruned dangling stubs:", removed, "dangling GND vias:", nv)
    # router GND vias left bare by the GND clean-up (no track on them, just pour to pour) that sit under
    # silkscreen (no silk over vias): out, unless that leaves something unconnected
    import importlib.util
    spec = importlib.util.spec_from_file_location("zones", os.path.join(HERE, "zones.py"))
    zm = importlib.util.module_from_spec(spec); spec.loader.exec_module(zm)
    zm._silk_areas(b, margin=0.3)
    at_ = {key(p) for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" for p in (t.GetStart(), t.GetEnd())}

    def unconnected():
        b.BuildConnectivity(); return b.GetConnectivity().GetUnconnectedCount(True)
    base, n_sv = unconnected(), 0
    for v in [v for v in b.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetname() == "GND" and not v.IsLocked()
              and key(v.GetPosition()) not in at_
              and zm._on_silk(pcbnew.ToMM(v.GetPosition().x), pcbnew.ToMM(v.GetPosition().y))]:
        pos = pcbnew.VECTOR2I(v.GetPosition()); b.Remove(v)
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        if unconnected() > base:
            b.Add(v); v.SetPosition(pos); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        else:
            n_sv += 1
    print("bare GND vias under silkscreen removed:", n_sv)
    pcbnew.SaveBoard(P, b)
