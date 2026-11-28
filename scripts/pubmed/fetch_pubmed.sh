#!/bin/bash
# Fetch the four PubMed 2026 baseline files our collection is built from.
#
# These four and no others. The collection is "72,297 MEDLINE abstracts" only
# because it is exactly these files; swap one and every recall number in
# eval/RESULTS_endterm_stage0.md moves. The md5s below are NCBI's own, verified
# byte-identical against Abhi's copy on 2026-11-27 -- so a fresh download here
# and his local copy are the same bytes. No need to pass the data around.
#
# HEADS UP: NCBI publishes the next annual baseline each December and retires
# the previous one. If these URLs start 404ing, the 2027 baseline has landed and
# these exact files are gone -- ask Abhi for his copy, which is kept for that
# reason. Do not silently substitute pubmed27n* files.
set -e
DIR="${PUBMED_DIR:-collections/pubmed}/data"
BASE="https://ftp.ncbi.nlm.nih.gov/pubmed/baseline"
mkdir -p "$DIR"

expected() {
  case "$1" in
    0899) echo 4af22ef6d536bb21cb9b702ebffdeb65 ;;
    0900) echo 00ae4dd3831744c4cdd16adbb03dd55f ;;
    0901) echo 1b86465f57a25546652c958b3d53b214 ;;
    0902) echo c9d7f23a0f3908847557422161068d5b ;;
  esac
}

for n in 0899 0900 0901 0902; do
  f="pubmed26n${n}.xml.gz"
  out="$DIR/$f"
  want="$(expected "$n")"
  if [ -s "$out" ] && [ "$(md5sum < "$out" | cut -d' ' -f1)" = "$want" ]; then
    echo "have $f (md5 ok)"; continue
  fi
  echo "fetching $f (~48 MB)"
  curl -sS -L --max-time 900 -o "$out" "$BASE/$f"
  got="$(md5sum < "$out" | cut -d' ' -f1)"
  if [ "$got" != "$want" ]; then
    echo "ERROR: $f md5 mismatch" >&2
    echo "       expected $want" >&2
    echo "       got      $got" >&2
    echo "       Either the download truncated (re-run) or NCBI reissued the" >&2
    echo "       baseline. Do not proceed -- the answer key depends on these bytes." >&2
    rm -f "$out"; exit 1
  fi
  echo "  ok (md5 verified)"
done

echo
echo "done: $(du -sh "$DIR" | cut -f1) in $DIR"
echo "next: scripts/pubmed/fetch_mesh.sh, then scripts/pubmed/screen.py (~9 min)"
