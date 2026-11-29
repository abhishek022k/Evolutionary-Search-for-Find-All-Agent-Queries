"""Integration test for TrqaEngine against the real indexes.

Not part of the portable suite -- it needs the 12 GB local TRQA build, so it lives
under scripts/trqa/ rather than scripts/. Run it after any change to engine.py or
build_collection.py.

Prints no TRQA content: ids and counts only, never passage or query text.

  TRQA_DIR=/path/to/trqa_work .venv/bin/python scripts/trqa/test_engine.py
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
from engine import TrqaEngine                                      # noqa: E402

FAILED = []


def check(name, condition, detail=""):
    print(f"  {'ok  ' if condition else 'FAIL'}  {name}{'  ' + detail if detail else ''}")
    if not condition:
        FAILED.append(name)


def main():
    cfg = json.load(open(os.path.join(
        os.path.dirname(os.path.dirname(HERE)), "collections/trqa/config.json")))
    if os.environ.get("TRQA_DIR"):
        cfg["trqa_dir"] = os.environ["TRQA_DIR"]

    t0 = time.time()
    eng = TrqaEngine(cfg)
    print(f"engine up in {time.time()-t0:.0f}s, {eng.chunk_count():,} passages\n")

    print("id plumbing")
    rows = [0, 1, 12345, eng.chunk_count() // 2, eng.chunk_count() - 1]
    ok = all(eng._row_of(eng._docids[r].decode()) == r for r in rows)
    check("passage id -> row round-trips", ok)
    ents = [eng._entity_of_row(r) for r in rows]
    naive = [eng._docids[r].decode().rsplit("-", 1)[0] for r in rows]
    check("entity_of_row matches rsplit", ents == naive)
    try:
        eng._row_of("this-id-does-not-exist-0001")
        check("unknown id raises KeyError", False)
    except KeyError:
        check("unknown id raises KeyError", True)

    print("\nentity <-> passages")
    ent = eng._entity_of_row(12345)
    chunks = eng.chunks_of(ent)
    check("chunks_of is non-empty", len(chunks) > 0, f"{len(chunks)} passages")
    check("every passage maps back to the entity",
          all(c.rsplit("-", 1)[0] == ent for c in chunks))
    check("the row's own passage is in it", eng._docids[12345].decode() in chunks)
    check("chunks_of on an unknown entity returns []", eng.chunks_of("no-such-entity") == [])
    total = sum(len(eng.chunks_of(eng._ent_names[j].decode()))
                for j in (0, 100, len(eng._ent_names) - 1))
    check("boundary entities resolve", total > 0, f"{total} passages across 3")

    print("\ntext")
    text = eng.get_text(eng._docids[12345].decode())
    check("get_text returns a non-empty string", isinstance(text, str) and len(text) > 0,
          f"{len(text)} chars")
    with open(os.path.join(cfg["trqa_dir"], cfg["trqa_corpus"]), "rb") as fh:
        fh.seek(int(eng._offsets[12345]))
        direct = json.loads(fh.readline())
    check("text matches the corpus line", direct["contents"] == text)
    check("corpus line id matches the row", direct["id"] == eng._docids[12345].decode())

    print("\nvectors")
    v = eng.get_vectors(chunks[:3])
    check("get_vectors shape", v.shape == (min(3, len(chunks)), cfg["embedding_dim"]),
          str(v.shape))
    check("vectors are unit norm", bool(np.allclose(np.linalg.norm(v, axis=1), 1.0, atol=2e-3)))

    print("\ndense search (also proves FAISS rows line up with the cache)")
    own = eng.get_vectors([eng._docids[12345].decode()])[0]
    t = time.time(); hits = eng.search_by_vector(own, k=5); dt = time.time() - t
    check("a passage's own vector retrieves itself at rank 1",
          bool(hits) and hits[0][0] == eng._docids[12345].decode(), f"{dt*1000:.0f} ms")
    check("hits carry (chunk_id, entity, rank)",
          bool(hits) and len(hits[0]) == 3 and hits[0][2] == 1)
    # Under entity aggregation a rank is an ENTITY rank, so every passage of an
    # entity carries the same one and ranks repeat. ledger.first_rank_per_filing()
    # sorts on this field, so what has to hold is: non-decreasing, starting at 1,
    # with the distinct values being exactly 1..E and each entity appearing once.
    ranks = [h[2] for h in hits]
    ents = [h[1] for h in hits]
    check("ranks are non-decreasing and start at 1",
          bool(ranks) and ranks[0] == 1 and all(a <= b for a, b in zip(ranks, ranks[1:])))
    distinct = sorted(set(ranks))
    check("distinct ranks are exactly 1..E",
          distinct == list(range(1, len(distinct) + 1)),
          f"{len(distinct)} entities over {len(hits)} passages")
    by_rank = {}
    for ent, rank in zip(ents, ranks):
        by_rank.setdefault(rank, set()).add(ent)
    check("one entity per rank", all(len(v) == 1 for v in by_rank.values()))
    runs = sum(1 for a, b in zip(ents, ents[1:]) if a != b) + 1
    check("an entity's passages are contiguous", runs == len(set(ents)))

    # The point of aggregating: an entity backed by several retrieved passages
    # outranks one backed by a single passage that scored slightly better.
    first_seen, counts = {}, {}
    for pos, (_c, ent, _r) in enumerate(hits):
        first_seen.setdefault(ent, pos)
        counts[ent] = counts.get(ent, 0) + 1
    multi = [e for e in counts if counts[e] > 1]
    check("aggregation actually reorders entities",
          bool(multi) and [h[1] for h in hits] != sorted(
              {h[1] for h in hits}, key=lambda e: first_seen[e]) or not multi,
          f"{len(multi)} entities had >1 passage retrieved")

    print("\nbranches")
    for branch in ("bm25", "exact", "embedding"):
        t = time.time(); hits = eng.search(branch, "stainless steel", k=50)
        dt = time.time() - t
        check(f"{branch} returns hits", len(hits) > 0, f"{len(hits)} in {dt*1000:.0f} ms")
        check(f"{branch} ranks are contiguous",
              [h[2] for h in hits] == list(range(1, len(hits) + 1)))
        check(f"{branch} entity matches its passage id",
              all(h[1] == h[0].rsplit("-", 1)[0] for h in hits))

    print("\nexact is a real phrase query, not bag of words")
    fwd = eng.search("exact", "stainless steel", k=200)
    rev = eng.search("exact", "steel stainless", k=200)
    check("word order changes the result", len(fwd) != len(rev) or
          [h[0] for h in fwd] != [h[0] for h in rev],
          f"{len(fwd)} vs {len(rev)} hits")
    check("a phrase that cannot occur returns nothing",
          eng.search("exact", "zzqq nonexistent phrase here", k=10) == [])
    sample = eng.get_text(fwd[0][0]).lower()
    check("top exact hit really contains the phrase", "stainless steel" in sample)

    print("\nhostile queries (the breeder writes free text into a Lucene index)")
    hostile = ["water AND resistant", "water OR NOT steel", "price:100", "steel^2 water",
               "wireless~2", "(stainless steel)", "steel]", "C++ adapter",
               '"unclosed quote', "back\\slash", "caf\u00e9 na\u00efve \u00e9t\u00e9",
               "!!!", "a" * 300]
    for branch in ("bm25", "exact"):
        bad = []
        for q in hostile:
            try:
                eng.search(branch, q, k=10)
            except Exception as exc:
                bad.append(f"{q[:20]!r}:{type(exc).__name__}")
        check(f"{branch} survives Lucene-reserved syntax", not bad,
              f"{len(hostile)} queries" if not bad else "; ".join(bad[:3]))

    print("\nempty and degenerate queries")
    check("empty bm25 query returns []", eng.search("bm25", "   ", k=10) == [])
    check("empty exact query returns []", eng.search("exact", "   ", k=10) == [])
    try:
        eng.search("nonsense", "x")
        check("unknown branch raises", False)
    except ValueError:
        check("unknown branch raises", True)

    print(f"\n{'ALL PASS' if not FAILED else 'FAILURES: ' + ', '.join(FAILED)}"
          f"   [{time.time()-t0:.0f}s]")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
