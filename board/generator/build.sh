#!/usr/bin/env bash
# Regenerate the TOH KiCad project from design.py.
#
#   ./build.sh            schematic + library + PCB + autoroute + touch-up + outputs
#   ./build.sh sch        schematic + library only (ERC + netlist check)
#
# WARNING: a full build (or sch / place) OVERWRITES ../toh_pico2_dev2.kicad_sch and .kicad_pcb.
# It reproduces the board in this repository; if you have edited the KiCad files by hand since,
# port those edits into design.py / gen_*.py first, or use only `./build.sh outputs`
# (docs/HARDWARE.md, "Changing the board").
#
# Requirements (see docs/HARDWARE.md, "Changing the board"):
#   KICAD_APP        KiCad 10 app bundle   (macOS; default /Applications/KiCad/KiCad.app)
#   On Linux instead (or use build-docker.sh, which sets all of this up): KICAD_CLI (kicad-cli, default: on PATH), KICAD_PYTHON (a python3
#   that can import pcbnew, default python3) and KICAD_SHARE (KiCad's stock libraries, e.g. /usr/share/kicad)
#   JAVA             Java 25+ runtime      (default: java on PATH)
#   FREEROUTING_JAR  Freerouting 2.4.x jar (required for the PCB step)
#   TRIES            autoroute attempts until DRC is clean (default 8)
set -euo pipefail

GEN="$(cd "$(dirname "$0")" && pwd)"
P="$(cd "$GEN/.." && pwd)"
WORK="$GEN/.work"; mkdir -p "$WORK"
KICAD_APP="${KICAD_APP:-/Applications/KiCad/KiCad.app}"
if [ -d "$KICAD_APP" ]; then                                          # macOS app bundle
  CLI="${KICAD_CLI:-$KICAD_APP/Contents/MacOS/kicad-cli}"
  KPY="${KICAD_PYTHON:-$KICAD_APP/Contents/Frameworks/Python.framework/Versions/Current/bin/python3}"
  [ -x "$KPY" ] || KPY="$(ls "$KICAD_APP"/Contents/Frameworks/Python.framework/Versions/*/bin/python3 | head -1)"
else                                                                     # Linux and others
  CLI="${KICAD_CLI:-$(command -v kicad-cli)}"
  KPY="${KICAD_PYTHON:-python3}"
  : "${KICAD_SHARE:?set KICAD_SHARE to the KiCad stock library folder, e.g. /usr/share/kicad}"
  export KICAD_SHARE
fi
JAVA="${JAVA:-java}"
export KICAD_APP
quiet() { "$@" 2>&1 | (grep -v -E "Fontconfig|stdpbase" || true); }

build_sch() {
  python3 "$GEN/gen_lib.py" "$P/lib"
  python3 "$GEN/gen_sch.py" "$P"
  quiet "$CLI" sch upgrade --force "$P/toh_pico2_dev2.kicad_sch"
  quiet "$CLI" sch erc --severity-all -o "$WORK/erc.rpt" "$P/toh_pico2_dev2.kicad_sch" | grep -E "violations"
  quiet "$CLI" sch export netlist --format kicadsexpr -o "$WORK/net.net" "$P/toh_pico2_dev2.kicad_sch"
  python3 "$GEN/netcheck.py" "$WORK/net.net"
}

# one pcbnew step in its own process; retried if pcbnew crashes (board restored first)
step() {
  local b="$P/toh_pico2_dev2.kicad_pcb"
  for n in 1 2 3; do
    cp "$b" "$WORK/step_backup.kicad_pcb"
    if "$KPY" "$GEN/route.py" "$b" "$@" > "$WORK/step.log" 2>&1; then
      grep -v -E "Fontconfig|stdpbase|Debug:|memory leak" "$WORK/step.log" | grep -v '^$' || true
      return 0
    fi
    echo "  step '$1' crashed (try $n), retrying"; cp "$WORK/step_backup.kicad_pcb" "$b"
  done
  return 1
}

route_once() {
  quiet "$KPY" "$GEN/gen_pcb.py" "$P" "$WORK/net.net"
  step export "$WORK/board.dsn" || return 1
  rm -f "$WORK/board.ses"
  (cd "$WORK" && "$JAVA" -Djava.awt.headless=true -jar "$FREEROUTING_JAR" --gui.enabled=false \
      -de "$WORK/board.dsn" -do "$WORK/board.ses" -mp 60 > "$WORK/freerouting.log" 2>&1)
  for st in "import $WORK/board.ses" clean pour prune; do step $st || return 1; done
  # the reviewer's touch-up: corners cut with long 45-degree diagonals, jogs pulled straight (touchup.py)
  cp "$P/toh_pico2_dev2.kicad_pcb" "$WORK/before_touchup.kicad_pcb"           # for tuning touchup.py without a re-route
  quiet "$KPY" "$GEN/touchup.py" "$P/toh_pico2_dev2.kicad_pcb" | grep -v -E "Debug:|memory leak" || return 1
  quiet "$CLI" pcb drc --schematic-parity --severity-all -o "$WORK/drc.rpt" "$P/toh_pico2_dev2.kicad_pcb" | grep -E "^Found"
}

drc_clean() {   # "Footprint errors" = schematic-parity issues
  grep -q "Found 0 DRC violations" "$WORK/drc.rpt" && grep -q "Found 0 unconnected pads" "$WORK/drc.rpt" \
    && grep -q "Found 0 Footprint errors" "$WORK/drc.rpt"
}

outputs() {
  # board-only COVER1 footprint carrying the 3D-printable cover (../mech/cover.py), hidden by default
  quiet "$KPY" "$GEN/add_cover.py" "$P/toh_pico2_dev2.kicad_pcb"
  # every real part must have a resolvable 3D model (catches lost/missing library models)
  "$KPY" "$GEN/check_3d.py" "$P/toh_pico2_dev2.kicad_pcb" 2>&1 | grep -v -E "Fontconfig|stdpbase|Debug:|memory leak"
  [ "${PIPESTATUS[0]}" -eq 0 ] || { echo "aborting: fix the 3D models first" >&2; exit 1; }
  # output/common: what both kit variants share (the same board). output/<variant>: what depends on whether
  # the Pico 2 (U1) is fitted: the JLC order files, BOM, placement file, renders.
  local O="$P/output" C="$P/output/common"
  rm -rf "$O"; mkdir -p "$C/gerbers"
  cd "$P"
  quiet "$CLI" sch export pdf -o "$C/toh_pico2_dev2_schematic.pdf" toh_pico2_dev2.kicad_sch
  quiet "$CLI" sch erc --severity-all -o "$C/erc_report.txt" toh_pico2_dev2.kicad_sch
  quiet "$CLI" pcb drc --schematic-parity --severity-all -o "$C/drc_report.txt" toh_pico2_dev2.kicad_pcb
  # routing review aid: supply widths, vias, ESD order on the phone lines, GND pour pieces
  quiet "$KPY" "$GEN/route_report.py" "$P/toh_pico2_dev2.kicad_pcb" "$C/route_report.md"
  quiet "$CLI" pcb export gerbers --layers F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts \
      -o "$C/gerbers/" toh_pico2_dev2.kicad_pcb
  quiet "$CLI" pcb export drill --format excellon --excellon-separate-th --generate-map --map-format pdf \
      -o "$C/gerbers/" toh_pico2_dev2.kicad_pcb
  (cd "$C" && zip -qj toh_pico2_dev2_gerbers.zip gerbers/*)
  quiet "$CLI" pcb export pdf --layers F.Cu,F.Silkscreen,F.Fab,Edge.Cuts --mode-single \
      -o "$C/toh_pico2_dev2_assembly_front.pdf" toh_pico2_dev2.kicad_pcb
  # machine-readable board information for tools and AI agents (board.json)
  quiet "$KPY" "$GEN/gen_boardinfo.py" "$P/toh_pico2_dev2.kicad_pcb" "$P/board.json"
  # the whole board's parts list and positions (U1 included); split per variant below
  quiet "$CLI" sch export bom --fields 'Reference,Value,Footprint,MPN,Manufacturer,LCSC Part #,${QUANTITY}' \
      --labels 'Refs,Value,Footprint,MPN,Manufacturer,LCSC Part #,Qty' --group-by Value,Footprint --ref-range-delimiter "" \
      --exclude-dnp -o "$WORK/bom_all.csv" toh_pico2_dev2.kicad_sch
  quiet "$CLI" pcb export pos --format csv --units mm --side front --smd-only -o "$WORK/pos_front.csv" toh_pico2_dev2.kicad_pcb
  quiet "$CLI" pcb export pos --format csv --units mm --side both -o "$WORK/pos_all.csv" toh_pico2_dev2.kicad_pcb
  # board files for the renders, per variant (without-pico2 hides U1's 3D model: the bare pads show), each
  # also with the cover, solid and see-through
  local R="$WORK/render"; rm -rf "$R"; mkdir -p "$R"; ln -sfn "$P/lib" "$R/lib"; ln -sfn "$P/mech" "$R/mech"
  python3 "$GEN/variant_boards.py" "$P/toh_pico2_dev2.kicad_pcb" "$R"
  local v V r n c
  for v in with-pico2 without-pico2; do
    V="$O/$v"; mkdir -p "$V/renders"
    # JLC assembly: BOM + CPL from design.py's LCSC table, and the gerbers: all one order needs
    python3 "$GEN/jlc.py" "$WORK/pos_all.csv" "$V/toh_pico2_dev2" "$v"
    cp "$C/toh_pico2_dev2_gerbers.zip" "$V/"
    # KiCad's own BOM and placement file (without-pico2: U1 left out)
    python3 "$GEN/variant_lists.py" "$v" "$WORK/bom_all.csv" "$WORK/pos_front.csv" "$V"
    for r in "front --side top" "back --side bottom" "3d_iso --rotate -45,0,-30 --perspective --zoom 0.9"; do
      set -- $r; n=$1; shift
      quiet "$CLI" pcb render -o "$V/renders/$n.png" "$@" -w 2000 -h 1700 --quality high --use-board-stackup-colors --background opaque "$R/$v.kicad_pcb" >/dev/null
    done
    for c in solid xray; do
      quiet "$CLI" pcb render -o "$V/renders/cover_$c.png" --rotate -45,0,-30 --perspective --zoom 0.4 -w 2000 -h 1700 --quality high --use-board-stackup-colors --background opaque "$R/${v}_cover_$c.kicad_pcb" >/dev/null
    done
  done
}

if [ "${1:-}" = "outputs" ]; then
  # outputs adds the cover footprint to the board; if a later step fails, put the board back as it was
  cp "$P/toh_pico2_dev2.kicad_pcb" "$WORK/outputs_backup.kicad_pcb"
  trap 'cp "$WORK/outputs_backup.kicad_pcb" "$P/toh_pico2_dev2.kicad_pcb"; echo "outputs failed: the board file is as it was" >&2' EXIT
  outputs
  trap - EXIT
  echo "outputs written to $P/output"; exit 0
fi
build_sch
[ "${1:-}" = "sch" ] && exit 0
if [ "${1:-}" = "place" ]; then
  quiet "$KPY" "$GEN/gen_pcb.py" "$P" "$WORK/net.net"
  # a quick look for clashes with the hand-laid tracks (before routing, unconnected items are expected)
  quiet "$CLI" pcb drc --severity-error -o "$WORK/place_drc.rpt" "$P/toh_pico2_dev2.kicad_pcb" >/dev/null
  echo "placed (unrouted: the routed board was replaced). DRC errors, see $WORK/place_drc.rpt:"
  grep -E "^\[(shorting_items|clearance|solder_mask_bridge|courtyards_overlap)" "$WORK/place_drc.rpt" | sort | uniq -c || echo "  no shorts, clearance or courtyard errors"
  exit 0
fi
: "${FREEROUTING_JAR:?set FREEROUTING_JAR to the Freerouting 2.4.x jar}"
best=999999
for i in $(seq 1 "${TRIES:-8}"); do
  echo "== route attempt $i"
  route_once
  if drc_clean; then echo "DRC clean"; outputs; echo "outputs written to $P/output"; exit 0; fi
  score=$(( $(grep -oE "Found [0-9]+ DRC violations" "$WORK/drc.rpt" | grep -oE "[0-9]+") + 10 * $(grep -oE "Found [0-9]+ unconnected pads" "$WORK/drc.rpt" | grep -oE "[0-9]+") \
          + 10 * $(grep -oE "Found [0-9]+ Footprint errors" "$WORK/drc.rpt" | head -1 | grep -oE "[0-9]+") ))   # parity errors count too
  if [ "$score" -lt "$best" ]; then best=$score; cp "$P/toh_pico2_dev2.kicad_pcb" "$WORK/best.kicad_pcb"; cp "$WORK/drc.rpt" "$WORK/best_drc.rpt"; fi
done
cp "$WORK/best.kicad_pcb" "$P/toh_pico2_dev2.kicad_pcb"
echo "no DRC-clean route after ${TRIES:-8} attempts; kept the best one (score $best), see $WORK/best_drc.rpt" >&2
exit 1
