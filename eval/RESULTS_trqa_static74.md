# static-74: do 74 queries beat 12, or do EVOLVED 74 beat 12?

`scripts/trqa/static74.py`, `run_id` none (a fusion, not a campaign). 10 of the
frozen main50 ids. **$0.6974 over 60 calls, 0 breeder fallbacks.**
**No TRQA content here.**

## The control, and why it was owed

`RESULTS_trqa_archive_fusion.md` is the largest gain in the project: fuse every
query a campaign ever wrote (~74) instead of the 12 alive, and recall rises +12.27
at k=100 over the full loop, free. But those 74 queries were produced **by** the
loop — bred from judged feedback, selected by fitness, seeded from elites. So the
headline had an untested alternative explanation: **more queries, not better ones.**

If an LLM writing the same number of queries with no judge feedback fuses just as
well, then breeding, fitness, elite selection and the whole loop add nothing over
asking for more queries — Arnav's PubMed result (*"the lead is batch size, not
selection"*) arriving here after all. Arm B in `RESULTS_trqa_improvement_arms.md`
tested more queries per round *inside* the loop, with feedback. Different question.

**The ablation removes exactly one thing.** Same model, same prompt builder, same
TRQA branch guidance, same mechanism note, same call count (6), and per campaign the
same query count as that campaign's own archive. Withheld: elites, dropped queries,
found and rejected excerpts, per-branch yield, progress — every channel carrying a
judge outcome. The model still sees what it has already written, because the real
breeder does too (`tried`, for dedup) and that carries no label information.
Generation 0 is reused as written: those 12 were composed before any label was seen.

Scoring is identical on both sides — `engine.search` at `search_k`,
`first_rank_per_filing`, RRF k0=60 over entities, judged top-down.

## Result

```
 budget  static-74 blind  archive fusion  evolution     diff  wins  loss  ties   sign p
    100            42.24           56.32      37.90   +14.07     9     0     1   0.0039
    200            58.35           71.83      60.51   +13.48     9     1     0   0.0215
    400            74.86           82.43      74.50    +7.57     7     2     1   0.1797
    600            84.34           87.40      83.63    +3.06     4     3     3   1.0000
    800            87.99           89.57      88.49    +1.58     4     2     4   0.6875
   1000            90.38           91.99      91.12    +1.61     3     1     6   0.6250
```

`diff` is **archive fusion minus static-74**, both fusing a comparable number of
queries and judged the same way.

**The evolved queries win, and not narrowly: +14.07 at k=100 on a 9-0 split
(p=0.0039) and +13.48 at k=200 (9-1, p=0.0215).** The alternative explanation is
dead in the early budget.

**static-74 wrote MORE queries than it was up against** — mean 66.8 against the
archive's 61.1 — so the count was tilted in the control's favour and it still lost.

The gap closes to +1.61 by k=1,000, which is the same saturation every comparison in
this lane runs into: TRQA answer sets are 4-50 entities and 1,000 judgments is far
past what most queries need.

## The second reading, which is about allocation rather than queries

static-74 **beats the live evolutionary loop at k=100**: 42.24 against 37.90. A
blind 67-query fusion is better than what the campaign actually does with its first
100 judgments.

Both facts are true and they fit together:

- the loop's queries are **good** — far better than blind ones at matched count;
- the loop **spends its early budget before most of them exist**, on a 12-query
  consensus, and a blind fusion of 67 queries beats that.

That is `RESULTS_trqa_archive_fusion.md`'s finding arriving from a third direction,
and it is now the cleanest statement of what this project found: *the evolutionary
search writes better queries than one-shot prompting, and the loop's own allocation
was wasting them.*

## Caveats

- **n=10.** The MDE here is ~14 recall points, registered before the run. The k=100
  and k=200 rows clear it; everything from k=400 on does not, and the convergence at
  k=1,000 should be read as "no evidence either way", not as a null.
- One collection, one breeder model, one prompt family.
- static-74's calls are cheaper than a campaign's ($0.6974 against $0.9355 for the
  paired campaign) because its prompts carry no excerpts or yields. It is not a
  cost-matched arm, and was never meant to be: the claim under test is about query
  quality at matched count.
