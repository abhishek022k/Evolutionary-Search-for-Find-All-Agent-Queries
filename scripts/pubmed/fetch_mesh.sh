#!/bin/bash
# Fetch the two NLM MeSH files the PubMed answer key needs.
#
# READ THIS BEFORE "FIXING" THE URLs. nlmpubs.nlm.nih.gov serves a 16 KB HTML
# page with HTTP 200 for any path that does not exist -- it does NOT 404. So a
# wrong URL silently yields an HTML file named mtrees2025.bin, and the first
# sign of trouble is zero descriptors parsed. The paths below were found by
# walking the directory listings and are correct as of 2026-11-26.
#
#   mtrees2025.bin  2.7 MB   "Descriptor Name;TreeNumber", one per line
#   d2025.bin        30 MB   full descriptor records, including "PA = " lines
#
# 2026 is not published yet. 2025 is correct for our 2016-2018 papers.
set -e
DIR="${PUBMED_DIR:-collections/pubmed}/mesh"
BASE="https://nlmpubs.nlm.nih.gov/projects/mesh/2025"
mkdir -p "$DIR"
for f in "meshtrees/mtrees2025.bin" "asciimesh/d2025.bin"; do
  out="$DIR/$(basename "$f")"
  [ -s "$out" ] && { echo "have $out"; continue; }
  echo "fetching $f"
  curl -sS -L --max-time 300 -o "$out" "$BASE/$f"
  # the HTML-instead-of-data trap
  if file -b "$out" | grep -qi html; then
    echo "ERROR: $out is HTML, not data. The path moved again -- browse" >&2
    echo "       $BASE/ and find the new location." >&2
    rm -f "$out"; exit 1
  fi
  echo "  ok: $(wc -l < "$out") lines"
done
echo "done. Sanity check: 'Anti-Bacterial Agents' should be D27.505.954.122.085"
grep -m1 "Anti-Bacterial Agents;" "$DIR/mtrees2025.bin" || true
