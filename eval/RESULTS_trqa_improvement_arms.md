# TRQA — five improvement arms, one that worked

Run 2026-11-29. 20 queries, Sonnet, oracle judge, paired sign tests. $8.38 total.
**No TRQA content here.**

Prompted by Arnav's Lane A result (`person-a-rewriter-baselines`), which found on
PubMed that **"the lead is batch size, not selection"** -- a rewriter writing 3
queries per call ties or beats evolution on all 4 questions, and evolution spends
45% of its search judgments deepening survivors against the rewriter's 91% on
fresh queries.

## Scoreboard

| arm | change | result |
|---|---|---|
| A | `elites_per_branch=0` (no survivors) | **null**, -0.0155 at k=400 (2 wins, 7 losses) |
| **E** | fuse the population's rankings at gen 0 | **+0.0738 at k=100, 12-1, p=0.0034** |
| **F** | fuse at every generation | **+0.0796 at k=400; beats E at k=400, 10-2, p=0.0386** |
| C | free branch choice + yield feedback | null for recall; informative about behaviour |
| B | population 12 (fused, equal judgments) | **null**, +0.0375 at k=100 (11-5, p=0.21) |

Adopted: `fuse_population="all"`.

## The one that worked: fused judgment allocation

The default spends a generation's allowance round-robin -- each query judges its
own top `judge_depth` unjudged entities -- so an entity that four of six queries
all rank highly gets no more priority than one a single query likes. RRF does the
opposite: it fuses rankings and judges the agreement. That was exactly where we
still lost. At k=100, which is generation 0 before any breeding, RRF scored
0.3940 against our 0.3336 **using two rankings against our six**. From k=200 on
we were already level, so the remaining deficit was an allocation problem at the
opening, not a breeding problem.

Fusing instead (RRF over every query's entity ranking, same total allowance):

```
budget   control  fuseAll     diff   wins  loss  ties   sign p
   100    0.3336   0.4074  +0.0738     12     1     7   0.0034
   200    0.5232   0.5894  +0.0662     13     4     3   0.0490
   300    0.6369   0.7143  +0.0774     11     3     6   0.0574
   400    0.7268   0.8064  +0.0796     10     4     6   0.1796
```

Against RRF at k=100 the method goes from **-0.0603 (4-10)** to **+0.0135 (7-7)**:
the low-budget deficit is gone.

**Credit assignment.** Fitness is new finds per judgment *per query* and a fused
list has no natural owner, so each judgment is credited to the query that ranked
that entity highest. Novelty fitness and per-branch elites keep working, and a
query earns credit for reaching something first, which is what they measured.

**A prediction that was wrong, recorded because it was made first.** I expected
fusing later generations to help less than fusing generation 0, or to hurt, since
later generations are bred to reach what earlier ones missed and rewarding
agreement works against that diversity. It helped more: +0.0399 at k=400 over
gen0-only fusion (10-2, p=0.0386).

## The 2x2, and a second wrong explanation

Arm C (free branch choice) was null, and I explained it by saying allocation
stops mattering once judgments follow a consensus rather than a per-query quota.
Testing the fourth cell refuted that.

```
cell                       @100     @200     @300     @400
round-robin + quota      0.3336   0.5232   0.6369   0.7268
round-robin + free       0.3523   0.5378   0.6571   0.7434
fusion + quota           0.4074   0.5894   0.7143   0.8064
fusion + free            0.4340   0.6194   0.7438   0.8008
```

Free branch choice is worth about **+0.02 in both modes** (+0.017 mean under
round-robin, +0.021 under fusion), significant in neither. It is positive in 7 of
8 cells, which is suggestive, but the cells are nested budgets from the same runs
and are not independent. Left off as a small unproven effect.

The cell that matters: **fusion replicates in both branch conditions** --
+0.0738 at k=100 under quota, +0.0817 under free choice. The same large effect,
measured twice in different regimes.

## What the model does when it owns the branch mix

```
                    gen0                      generations 1+          used no exact
quota 2/2/2   exact 43, bm25 37, emb 40   bm25 35%, exact 34%, emb 30%     0/20
free choice   bm25 40, emb 40, exact 40   bm25 47%, exact 21%, emb 31%     0/20
```

Told to use exactly 2/2/2 it drifted to 43/37/40; told it could use any mix at
all it produced a perfectly even 40/40/40. **The quota was not merely redundant,
it was adding drift.** Shown the per-branch yields during breeding it reallocated
sensibly (bm25 35% -> 47%, exact 34% -> 21%) but **never dropped `exact` in any
of 20 campaigns**, despite being told it could and shown `exact` earning 1.18
finds per 100 against bm25's 1.96.

## Arnav's result does not transfer, and the reason is structural

Neither form of it moves TRQA: not dropping survivors (arm A), not writing more
queries per round (arm B). The collections differ in answer-set density:

| | relevant per question | collection | density |
|---|---:|---:|---:|
| PubMed | 451 - 1,840 | 72,297 | 0.6% - 2.5% |
| TRQA | ~22 | 476,790 | **0.005%** |

On PubMed a query's ranking stays productive far down, so fresh queries beat
deeper pages. On TRQA a fresh query mostly surfaces entities that are new and
irrelevant, while a query that already proved productive often has more just
below. Both measurements are right; they disagree for a reason.

## Caveat on arm B

Its headline 0.9420 is at budget 800, not 400 -- that is the larger budget buying
recall, not the larger population working. Compared at equal judgments it is a
null. The team has since added `population_size` and `bred_depth` settings
(`42e369e`), so this is worth revisiting through those rather than through a
gen0 quota of 12.

---

## Arm G — the full query history, from Arnav's rewriter prompt (2026-11-29)

Arnav's rewriter passes **every query so far with its yield**, oldest first. Our
shared prompt shows only the *current* generation's elites and dropped queries,
and `dedup_queries` is off, so by generation 5 the breeder cannot see what was
tried in generations 0-3 or how it went. That looked like a candidate cause of
the yield collapse (finds per 100: 3.88, 3.44, 1.65, 1.18, 0.46, 0.45, 0.22, then
0.00 from generation 7).

Tested on top of the adopted config (consensus allocation on), budget 1,000, same
cached gen0, `full_history` the only variable.

```
budget  control     armG     diff   G wins  ctl  ties   sign p
   200   0.5827   0.5856  +0.0029       5    5    10   1.0000
   400   0.7811   0.7970  +0.0159       7    6     7   1.0000
   600   0.8760   0.8640  -0.0120       4    4    12   1.0000
   800   0.9064   0.8930  -0.0134       1    4    15   0.3750
  1000   0.9229   0.9193  -0.0036       3    6    11   0.5078
```

**Null, and expensive**: $1.4963 against the control's $1.1093, 35% more per run,
because the history lengthens every prompt. No benefit, real cost.

Why it works for Arnav and not here, most likely: his rewriter writes **one query
per call** and has no structural memory, so the history list *is* its memory. Our
loop already carries memory differently -- elites persist and are re-run, and the
current generation's elites and dropped queries arrive with their yields. The
history largely repeats what the loop already acts on.

### The control replicated consensus allocation at full budget

```
consensus allocation vs round-robin, budget 1,000
  @200  0.5232 -> 0.5827  +0.0595  wins 13-6  p 0.167
  @400  0.7268 -> 0.7811  +0.0543  wins  8-4  p 0.388
  @600  0.8194 -> 0.8760  +0.0566  wins  8-3  p 0.227
  @800  0.8558 -> 0.9064  +0.0506  wins  9-2  p 0.065
 @1000  0.8980 -> 0.9229  +0.0249  wins  6-1  p 0.125
```

A consistent +0.05 across the curve with the direction never reversing, on top of
the p=0.0034 at k=100 from the budget-400 pair. Third independent replication.

## A naming correction for the report

Two different things in this file both use RRF arithmetic and should not share a
name:

* **RRF baseline** -- static, no learning. One query (the question), two rankings
  (bm25 and dense), fused once, deduped to entities, judged down the list. This
  is the 0.8776 bar.
* **Consensus allocation** -- our full loop (Sonnet gen0, six queries, breeding,
  elites, amplify) where the only change is *how each generation's judgment
  budget is spent*: the six queries' rankings are pooled and we judge what the
  population collectively ranks highest, instead of giving each query its own top
  25.

RRF fuses 2 rankings of 1 query once with no learning; consensus allocation fuses
6 rankings of 6 bred queries every generation inside the loop. Same arithmetic,
different object. Use "consensus allocation", not "fusion", in the write-up.

---

## Arm H — telling the breeder how its queries are used (2026-11-29)

The second thing Arnav's rewriter passes that we do not: an explanation of the
mechanism. His wording is

> "we run it and judge the top {depth} {docs} ... Repeating an earlier query
> exactly continues further down its ranking"

which is **false in our loop** once judgments follow the pooled consensus rather
than each query's own depth. Copying it would repeat the branch-guide mistake,
where `exact` was described as COMPLETE with no cutoff and that steered our
weakest branch into its failure mode. So the note was written for this loop, and
it says the opposite thing when consensus allocation is off.

The substantive content is the part that cuts against the obvious reading. Under
RRF pooling an entity ranked ~50th by all six queries scores 6/(60+50) = 0.055
and beats one ranked 1st by a single query at 1/(60+1) = 0.016, so agreement
wins -- but six near-identical queries agree trivially and surface nothing. The
note states both halves.

```
budget  control     armH     diff   H wins  ctl  ties   sign p
   100   0.4074   0.4074  +0.0000       0    0    20   1.0000
   200   0.5894   0.5954  +0.0060       6    5     9   1.0000
   300   0.7143   0.7069  -0.0074       4    5    11   1.0000
   400   0.8064   0.7960  -0.0104       3    7    10   0.3438
```

**Null.** $0.3971 against the control's $0.3807.

**What this did not test.** k=100 is identical across all 20 queries because gen0
came from the cache, which was built without the note. So only the breeding half
was measured; the gen0 half is untested and would need a fresh gen0 (~$0.55).
Not bought, at 1-for-7 on arms.

## Final tally

| arm | change | result |
|---|---|---|
| A | no elites | null |
| **E/F** | **consensus allocation** | **+0.074 @ k=100, p=0.0034; replicated 3x** |
| C | free branch choice | null |
| C2 | free branch, no consensus | null, and refuted my explanation of C |
| B | population 12 | null |
| G | full query history | null, 35% more expensive |
| H | mechanism explained | null (breeding half only) |

**One improvement in seven arms, $11.39.** The one that worked came from a
diagnosis -- the deficit was at k<=100, that is generation 0 before breeding, and
the thing RRF did that we did not was fuse rankings. The six that failed were all
plausible mechanisms, three of them borrowed from a result that genuinely works
on PubMed.

Worth stating plainly in the report: of the four largest effects measured on
TRQA -- entity aggregation (+4.6 recall points), Sonnet-written gen0 (4x at
k=100), the passage-vs-entity costing error (+4.1 to the baseline) and consensus
allocation (+0.074) -- **none is a property of the evolutionary loop.** Every
loop-specific change tested (elite retention, elite tiebreak, population size,
branch allocation, breeder context) came back null.

---

## Arm I — minimum agreement threshold (2026-11-29)

Agreement predicts relevance almost perfectly. Pooled over 44,000 judgments, hit
rate by how many queries reached an entity: 1 vote 0.05%, 2 0.36%, 3 0.93%,
4 2.13%, 5 6.45%, 6 11.13%, 7 17.00%. So `min_votes` reorders each generation's
fused list to put entities several queries agree on first (qualifying entities in
fused order, then the remainder in fused order -- nothing dropped, since a hard
filter could starve a generation).

```
budget  control     armI     diff   I wins  ctl  ties   sign p
   100   0.4074   0.4172  +0.0098       4    2    14   0.6875
   200   0.5894   0.6045  +0.0151       8    6     6   0.7905
   300   0.7143   0.6892  -0.0251       3    8     9   0.2266
   400   0.8064   0.7800  -0.0264       3    8     9   0.2266
```

**Null to negative.** It worked mechanically -- judgments with >=3 votes went from
82.4% to 99.5% -- but the hit rate *within* that pool **fell from 4.67% to
3.76%**. Forcing more judgments into the high-agreement pool means going deeper
into it, and the marginal >=3-vote entity is worth far less than the average one.

### An error in how the opportunity was sized

The motivating figure, "39.3% of search judgments go to entities with <=2 votes",
was **pooled across three runs including the round-robin one**, where low-vote
judgments were about half of all spending. In the consensus control alone it is
**17.6%**. A statistic from a configuration we had already abandoned was used to
justify an arm against the one we adopted. Consensus allocation had already
captured nearly all of that gain on its own: 82.4% of its judgments were already
>=3 votes before this arm touched anything.

The lesson generalises past this arm: a strong *observational* correlation
between a feature and relevance does not imply headroom, because the existing
mechanism may already be exploiting it.

---

## Arm J1 — front-loaded generation schedule (2026-11-29)

`judge_depth` is inherited from SEC and applied flat: every generation gets
`judge_depth x population` = 150 judgments. Measured on a budget-1,000 consensus
run, that is the wrong shape -- generation 0 pays 7x generation 2, and even its
101-150 band beats anything from generation 2 on.

The marginal comparison cuts both ways, so a single flat depth cannot be right:

```
gen 0 tail (3.20%)  vs  gen 1 head (4.90%)   -> re-breed wins, cut gen 0 short
gen 1 tail (1.80%)  vs  gen 2 head (1.20%)   -> go deeper
gen 2 tail (1.00%)  vs  gen 3 head (0.70%)   -> go deeper
```

Schedule tested: `[100, 200, 200, 150, 150, 150]`.

```
budget     flat       J1     diff   J wins  ctl  ties   sign p
   100   0.4074   0.4074  +0.0000       0    0    20   1.0000
   200   0.5827   0.6255  +0.0427      10    4     6   0.1796
   400   0.7811   0.7970  +0.0159       8    6     6   0.7905
   600   0.8760   0.8700  -0.0060       4    2    14   0.6875
   800   0.9064   0.8955  -0.0109       2    3    15   1.0000
  1000   0.9229   0.9206  -0.0023       3    4    13   1.0000
```

**Null overall, but it decomposes.** The schedule had two halves and they cancel:

* **"Cut generation 0 at 100"** came from measurement. This is the early gain,
  +0.0427 at k=200 (10-4).
* **"Let generations 1-2 run to 200"** came from an extrapolation, flagged as
  untested before the run because every previous run capped at 150. **Now
  measured: that band pays 1.10%**, against the ~1.7% extrapolated, and worse
  than generation 2's head at 1.20%. The second half was wrong.

The refinement is to keep the measured half and drop the extrapolated one:
`[100, 150, 150, ...]`. Untested.

Run was clean -- 20 campaigns, zero breeder fallbacks, $1.0217. An earlier
attempt died partway when the shared Anthropic account ran out of credit and the
loop silently fell back to stub mutations; that partial run is quarantined as
`n20_J_schedule_CONTAMINATED_stub_fallback`. Left alone it would have finished
and written a normal-looking summary measuring the stub breeder.

---

## Combination B + J1-refined + H (2026-11-29)

Nine arms produced one winner and eight nulls, but several nulls were positive at
low budget with respectable paired records -- B (pop 12) 11-5 at k=100, J1
(schedule) 10-4 at k=200. The combination was chosen for a **mechanism**, not
because both were positive:

* **B gives 12 rankings instead of 6**, so the consensus is better supported.
* **B alone wasted that**, because it kept the default allowance of
  `judge_depth x population` = 300 per generation and spent the better consensus
  going deeper into the tail we measured at 1.10-1.16%.
* **J1-refined cuts generations short** (`[100, 150, 150, ...]`), which only pays
  if the shallow part of the ranking can be trusted -- which is what 12 voters
  buys.
* **H** (the mechanism note) costs essentially nothing and becomes more
  informative when the mechanism itself has changed.

So: more voters, judged shallowly, re-bred often -- the opposite of each arm's
individual failure. 10 queries (random seed-0 draw from the 20, chosen before
seeing any outcome), budget 2,000, compared at equal judgments against the
adopted control.

```
budget  control    combo     diff   C wins  ctl  ties   sign p
   100   0.4990   0.5748  +0.0758       6    1     3   0.1250
   200   0.7184   0.8095  +0.0911       5    0     5   0.0625
   400   0.8770   0.9054  +0.0283       3    3     4   1.0000
   600   0.9081   0.9517  +0.0436       3    0     7   0.2500
   800   0.9380   0.9517  +0.0137       2    0     8   0.5000
  1000   0.9567   0.9567  +0.0000       0    0    10   1.0000
```

**Positive at every budget; 19 wins to 4 losses across the curve.** At k=200 it
is 5-0 with 5 ties, so p = 0.0625 -- **the floor the sign test can reach with
n_eff = 5**. That is a power limit, not a weak effect: by paired t-test the same
row is +0.0911 with SE about 0.037, t about 2.5.

At budget 2,000 (no comparator beyond k=1,000) the mean is 0.9833.
Cost $2.0219, 138 calls, zero fallbacks.

**Not adopted yet.** The 10 queries not used here are a genuine holdout this
configuration has never touched; a replication there is worth more than any
further exploration, and is the difference between "we tuned until something
looked good" and a result.

### Holdout replication (2026-11-29)

The configuration was selected using 10 queries; the other 10 had never been run
with it. Budget 1,000, same control.

```
HOLDOUT
budget  control    combo     diff   C wins  ctl  ties   sign p
   100   0.3159   0.4228  +0.1069       8    1     1   0.0391
   200   0.4470   0.6505  +0.2035       9    0     1   0.0039
   400   0.6851   0.7950  +0.1098       6    2     2   0.2891
   600   0.8439   0.8707  +0.0268       5    1     4   0.2188
   800   0.8747   0.9131  +0.0384       4    0     6   0.1250
  1000   0.8891   0.9361  +0.0469       5    0     5   0.0625

POOLED, all 20
   100   0.4074   0.4988  +0.0914      14    2     4   0.0042
   200   0.5827   0.7300  +0.1473      14    0     6   0.0001
   400   0.7811   0.8502  +0.0691       9    5     6   0.4240
   600   0.8760   0.9112  +0.0352       8    1    11   0.0391
   800   0.9064   0.9324  +0.0260       6    0    14   0.0312
  1000   0.9229   0.9464  +0.0235       5    0    15   0.0625
```

**Replicated, and larger out of sample** (+0.2035 at k=200 on the holdout against
+0.0911 on the development set) -- the opposite of what selection noise does.
9-0 at k=200 out of sample, p=0.0039; 14-0 pooled, p=0.0001. Cost $0.9711.

**Adopted.** `gen0_branch_quota` 4/4/4, `generation_allowance [100, 150, ...]`,
`explain_mechanism` on, on top of consensus allocation.

### Query history on top of the combination -- still a null (2026-11-29)

Arm G was null at population 6. The combination raises the population to 12, so
by generation 7 about 84 queries have been tried while the breeder still sees
only the current 12 -- the hidden history doubled, which is a reason the same
feature might matter here when it did not before.

Tested on the holdout 10 at budget 1,000, same cached gen0, history the only
variable.

```
budget    combo    +hist     diff   G wins  combo  ties   sign p
   100   0.4228   0.4228  +0.0000       0      0    10   1.0000
   200   0.6505   0.6435  -0.0071       4      4     2   1.0000
   400   0.7950   0.7952  +0.0002       4      3     3   1.0000
   600   0.8707   0.8688  -0.0019       2      3     5   1.0000
   800   0.9131   0.9425  +0.0294       2      2     6   1.0000
  1000   0.9361   0.9564  +0.0204       1      1     8   1.0000
```

**Null.** Every row is a dead heat. The +0.0204 at k=1,000 rests on a 1-1 paired
record with 8 ties -- one query moved each way. Costs 17% more ($1.1366 against
$0.9711). **Stays off.** The population-scaling argument does not hold.

The run re-confirms the combination against the pre-combination control on the
holdout: +0.1069 at k=100 (8-1, p=0.039) and +0.1964 at k=200 (8-0, p=0.008),
the same magnitude as the first measurement.

### A collision worth recording

The first attempt crashed with `KeyError: 'branch_yield'`. Upstream commit
`78ad580 Add history_in_prompt (off by default)` had added the same feature to
the shared `build_prompt`, using the same context key `history` that this lane's
`full_history` used. Enabling ours triggered theirs, which then required a
`branch_yield` key our config does not always set.

Unfixed and with a different key name, both sections would have rendered and the
run would have completed with a silently duplicated history in every breeding
prompt. It failed loudly only by luck.

Resolved by **deleting this lane's implementation** and using the shared one:
it reaches all three collections, sums each query's yield across generations
rather than printing a line per generation, and adds a per-branch "new relevant
per 100 judged" summary ours lacked.

Second shared-code collision of the day (the first being this lane's TRQA code
inside `breeder.py`). Worth agreeing who owns the prompt builders before the
final runs.
