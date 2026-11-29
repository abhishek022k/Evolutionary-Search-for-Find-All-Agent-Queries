# TRQA — are stratified random immigrants viable? No.

Run 2026-11-29. Free: k-means over the existing embeddings, plus replay of
finished campaign logs. No LLM, no spend. **No TRQA content here.**

## Why we asked

Every campaign converges. 20 of 20 hit an exhausted generation and **31.6% of all
judgments are spent after the last generation that found anything**; yield per 100
judged falls 3.88, 3.44, 1.65, 1.18, 0.46, 0.45, 0.22, then 0.00 from generation 7.
Random immigrants are the standard answer. Uniform immigrants are hopeless here --
about 22 relevant entities among 476,790 is **0.005 finds per 100** -- so the
question is whether a label-free partition of the collection can do better.

`scripts/trqa/build_kmeans.py` builds spherical k-means partitions over the 3.28M
passage vectors (label-free; cells come from the embedding, never the key) and
assigns each entity by majority vote over its own passages.

## Relevant entities concentrate, strongly

`scripts/trqa/analyse_kmeans.py`, oracle view -- cells ranked using the key, which
bounds what is available to any sampler:

```
k=40    cover-half: 1.0 cells, 3.0% of collection   (random null: 5.2 cells, 20.6%)
k=256   cover-half: 1.3 cells, 0.8% of collection   (random null: 9.4 cells,  7.0%)
k=1024  cover-half: 2.2 cells, 0.4% of collection   (random null:10.8 cells,  1.7%)
k=4096  cover-half: 3.7 cells, 0.2% of collection   (random null:11.2 cells,  0.5%)
```

Half of a query's answer set sits in a single cell covering 3% of the collection.
The signal is real and far above the null.

## But a campaign cannot exploit it

A split-half estimate -- hide a random half of the relevant entities, rank cells on
the other half -- suggested up to **1.015 finds/100** (k=4096, top-1 cell).

**That estimate is optimistic and should not be used.** It assumes the entities a
campaign has found are a *random* half. They are not: they are the ones retrieval
reaches easily, and the misses are missing precisely because they sit where the
queries do not reach.

`scripts/trqa/immigrant_replay.py` does the honest version. For each finished
campaign it ranks cells on the entities actually found by generation 3, then
measures yield on the relevant entities the campaign **never** found, over the
entities it never judged:

```
config           yield/100   median   % of misses in targeted cells
k=40   top-1        0.034     0.020            92.6%
k=256  top-3        0.053     0.037            79.6%
k=1024 top-3        0.167     0.076            56.0%
k=4096 top-1        0.142     0.000             4.2%
k=4096 top-3        0.195     0.000             8.3%
k=4096 top-10       0.195     0.086            34.0%
```

The best setting reaches **0.195 finds per 100**. The split-half estimate was **7x
too high**.

### The squeeze

Coarse cells capture nearly all the misses (92.6% at k=40) but are so large that
yield collapses. Fine cells concentrate yield but contain almost none of the
misses (4.2% at k=4096 top-1). No setting escapes it, because **the misses do not
live near the finds** -- that is the semantic gap seen from the other side, and it
is exactly what defeats "sample near what you found".

## Verdict

**No immigrants on TRQA.** At 0.195 finds per 100 an immigrant is beaten by every
retrieval branch (bm25 1.96, embedding 1.61, exact 1.18, amplify 2.08) and by what
branches still deliver at generation 4 (0.46). It only beats the dead tail from
generation 7 on, which is ~50 judgments per campaign; at 0.195 that is 0.1 extra
finds, about **+0.4 recall points**. Not worth the implementation or the budget.

The 31.6% post-convergence waste is real and still needs an answer. It is not this
one.

## The generalisable finding, which is worth reporting

This **contradicts Lane B's PubMed result**, where 2-5 of 40 k-means cells hold
half the embedding's misses and the richest cell beats uniform by 6-20x. Both
measurements are correct; the collections differ in answer-set density:

| | relevant per question | collection | density |
|---|---:|---:|---:|
| PubMed | 451 - 1,840 | 72,297 | 0.6% - 2.5% |
| TRQA | ~22 | 476,790 | **0.005%** |

PubMed is 130-550x denser. Stratified immigrants need a cell to hold enough
relevant documents to pay for the irrelevant ones drawn alongside them, so the
strategy scales with density and **falls apart below roughly 0.01%**. That is a
limitation of the method worth stating in the report, and it is a sharper claim
than either collection could support alone.

Reproduce:
`scripts/trqa/build_kmeans.py --k 40 256 1024 4096`
`scripts/trqa/analyse_kmeans.py --k 4096 --top-cells 1`
`scripts/trqa/immigrant_replay.py --runs bakeoff_sonnet_n10 bakeoff2_sonnet_n10 --k 4096 --top-cells 3`

Caveat: the replay has only 8 campaigns with misses left, because 12 of 20 found
everything. The direction is consistent across all six configurations, but the
sample is small and the headline number should be quoted as "~0.2 finds per 100",
not to three decimals.

---

## Follow-up: is it identification, or density? (2026-11-29)

Three further strategies were measured on the same replay, to find out whether a
cleverer way of *choosing* cells could rescue immigrants. The decisive number is
the **oracle ceiling**: target the cells that actually contain the misses, which
no real sampler can beat.

```
strategy                    mean/100   median
oracle cells top-3             0.725    0.516   <- ceiling for cell-based immigrants
oracle cat x cells             0.741    0.527
category (from finds)          0.232    0.066
oracle category                0.232    0.066
far from finds (cold cells)    0.001    0.000
branches: bm25 1.96  embedding 1.61  exact 1.18  amplify 2.08
```

**1. The ceiling is below the weakest branch.** With perfect knowledge of which
cells hold the misses, an immigrant still earns 0.725 per 100 against `exact`'s
1.18. No identification scheme can fix that -- near, far, metadata-guided or
LLM-guided. This closes the whole family, not one method.

**2. Sampling *away* from the finds is the worst option, not the best.** The
misses are not near the finds, which suggested inverting the rule; measured, cold
cells yield **0.001 per 100**, below even uniform. The misses sit in moderately
warm cells, not cold ones.

**3. Metadata identification is perfect and still does not help.** Product
category inferred from the entities a campaign has found is *identical* to the
oracle category on every campaign -- 0.232 vs 0.232 -- so there is no
identification problem whatsoever. Yield is low because categories hold ~3,794
entities (median) against ~22 relevant. Intersecting category with embedding
cells (0.741) is no better than cells alone.

### Conclusion

**The obstacle is density, not identification.** About 22 relevant entities among
476,790 is too sparse for any region we can define to pay for the irrelevant
entities drawn alongside. This is the mechanism behind the PubMed contrast above,
and it is what should be reported: not "immigrants did not work for us", but
"stratified immigrants are bounded by answer-set density, and below ~0.01% the
bound sits under the retrieval branches they would displace".
