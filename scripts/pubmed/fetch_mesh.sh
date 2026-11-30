#!/bin/bash
# Fetch the NLM MeSH descriptor file the PubMed answer key needs.
#
# MeSH 2026, because the pubmed26 baseline is indexed with it: under 2025, 1,135
# abstracts carried 103 descriptors (e.g. "Gulf of America", "Bacillota") the key
# could not see. Rebuilt under 2026 on 2026-11-29, the four keys and every label
# file came out byte-identical, so no earlier number moves.
#
#   desc2026.gz  17 MB  every descriptor: name, tree numbers, PharmacologicalAction,
#                       entry terms. NLM publishes 2026 as XML only (no .bin files).
#
# READ THIS BEFORE "FIXING" THE URL. nlmpubs.nlm.nih.gov serves a 16 KB HTML page
# with HTTP 200 for any path that does not exist -- it does NOT 404. So a wrong URL
# silently yields an HTML file named desc2026.gz; the gzip check below catches it.
# MESH_FILES/ holds the current year; once 2027 lands, 2026 moves to 2026/.
set -e
DIR="${PUBMED_DIR:-collections/pubmed}/mesh"
OUT="$DIR/desc2026.gz"
WANT=ccd4d0d33bebfd4c836a59e7dd0c635b1d4e20c4f5a6abc55e2eb0ba4c8716dd   # the file the labels were verified with
mkdir -p "$DIR"
if ! gzip -t "$OUT" 2>/dev/null; then
  for base in MESH_FILES 2026; do
    echo "fetching $base/xmlmesh/desc2026.gz"
    curl -sS -L --max-time 600 -o "$OUT" "https://nlmpubs.nlm.nih.gov/projects/mesh/$base/xmlmesh/desc2026.gz"
    gzip -t "$OUT" 2>/dev/null && break
    rm -f "$OUT"
  done
  [ -s "$OUT" ] || { echo "ERROR: no desc2026.gz at either path. Browse" \
    "https://nlmpubs.nlm.nih.gov/projects/mesh/ and find it." >&2; exit 1; }
fi
GOT="$(shasum -a 256 "$OUT" | cut -d' ' -f1)"
if [ "$GOT" != "$WANT" ]; then
  echo "WARNING: $OUT is not the file the labels were verified with (NLM reissued it)." >&2
  echo "         Rebuild into a scratch PUBMED_DIR and cmp the label files before use." >&2
fi
echo "done. Sanity check: 'Anti-Bacterial Agents' should be D27.505.954.122.085"
gzip -dc "$OUT" | grep -m1 -o "D27.505.954.122.085" || true
