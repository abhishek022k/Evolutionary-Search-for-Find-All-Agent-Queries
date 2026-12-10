# Midterm Implementation Plan

**Course:** CS 839, Next Generation Data Systems (UW-Madison, Fall 2026). Instructor: Tianyu Li.
**Team:** Abhishek Sharma, Arnav Anurag Agarwal, Siddharth Barjatya.
**Project:** [Name TBD] Evolutionary Search for "Find All" Agent Queries (formerly PondFish).
**Written:** Wed Nov 4, 2026. **Presentation:** Thu Nov 5.
**Revision 2:** section extent rule, dual-family ground truth, revised population and budget numbers.

---

## 0. Reality check before anything else

The design doc's midterm plan was written for a Mon Nov 2 start. It is now Wednesday Nov 4, the project directory holds only the handoff files, and the presentation is Thursday. That means roughly one working day plus Thursday morning, not four days.

Two consequences shape this whole plan:

1. **The ground-truth labeling run is the critical path and has to start tonight.** Everything downstream waits on it, and it is the one job that runs unattended while we sleep.
2. **Scope is cut harder than the doc's version.** One question, one collection, three search branches, one plot that matters. The sampling branch is dropped from the midterm entirely, not kept as a stretch goal.

Teammates have pieces built elsewhere. Section 10 lists the exact integration points so those pieces can be dropped in rather than rebuilt.

---

## 1. What the midterm has to show

**Goal:** the evolutionary search loop runs end to end on one real "find all" question, and beats its own generation 0 (plain hybrid search) at the same judgment budget.

**Secondary result:** unreachable mass, meaning how much relevant material the starting queries never reach at all. Cheap to compute once labels exist, and a finding on its own.

**Success criteria (what has to be true by Thursday morning):**

- The loop runs end to end on the real collection, not a mock.
- One clear plot: recall vs. judgments, generation 0 vs. evolution, with the exhaustive-review cost drawn as a reference line.
- One unreachable-mass number.
- Three or four concrete examples of how queries changed across generations and what each one found.
- A label-quality number (cross-model agreement plus the hand-check result).
- A clear endterm plan.

**If Wednesday afternoon goes badly,** the fallback is the measurement story: unreachable mass plus a diagnosis of why evolution stalled. That is honest and still interesting. It is not the goal.

---

## 2. What is live and what is stale

The handoff documents contain three generations of design. A lot of what is in them is no longer what we are building. This section exists so nobody implements a dead idea.

### Dead for the midterm and the endterm

| Idea | Status | Why |
|---|---|---|
| Capture-recapture estimation (Chapman, Schnabel, Chao) | Dropped | This was PondFish v1's core. Probes turned out to be "just hybrid search" (professor's words) and did not drive exploration. The whole estimator family went with it. |
| Measurement probes, exploration/measurement split, probe independence | Dropped | Same reason. There are no probes in the current design. |
| Probe design experiments, probe families, probe bias | Dropped | Belonged to v1 only. |
| Judge-noise correction of estimates | Deferred, and much smaller | The estimate it was correcting no longer exists. What survives is "does a real LLM judge change recall," an endterm item. |
| The name "PondFish" | Dead | The pond metaphor was capture-recapture. Name is still open. |
| Promise-scored importance sampling, Horvitz-Thompson weighting, map navigation, region priors | Out of the midterm | v2 machinery. The professor was skeptical that sampling over a weak embedding helps at all. The endterm tests it as one ablation. |
| Multi-hop questions, second collection, open-web stage 2 | Endterm | Generality claims come later. |

### Live for the midterm

- The problem framing: "find all" queries, the middle path between cheap search and exhaustive per-file review.
- Evolutionary query search: a population of queries, novelty fitness, LLM breeding each generation.
- Search branches with different blind spots, plus amplification from confirmed finds.
- The ledger with four document states and the never-judge-twice rule.
- The simulated judge (ground-truth lookup) with one judgment as the unit of cost.
- Unreachable mass as a measurement.
- Budget discipline: under $300 for the whole project.

### Live but endterm only

Sampling branch and random immigrants, lineage tracking, the final validation sample and rule-of-three bound, the iterative-rewriting baseline, the agent baseline, all ablations, the real LLM judge, quality-diversity niches, explicit per-operator mutations, more branches, a second collection, multi-hop.

**The iterative-rewriting baseline is the single most important endterm item.** Without it we cannot claim that evolution specifically matters rather than just "an LLM rewrote the queries." Too expensive to build by Thursday, so for the midterm we say so openly on the slide and in the Q&A.

---

## 3. Scope decisions

| Keep | Simplify | Cut from midterm |
|---|---|---|
| One question, one collection | ~5,400 filings (2020), or a uniform random 3,000 if time forces it | Two-step question, second collection |
| Ground truth from two model families plus a hand-checked sample | One breeding prompt covering all mutation types | Separate mutation operators, hindsight operator |
| Simulated judge (ground-truth lookup, one judgment = one unit of cost) | Elites = top 2 per branch | Full quality-diversity niches |
| Branches: BM25, embeddings (HNSW), exact phrase | Amplify: more-like-this by vector and by distinctive words only | Entity index, metadata filters, link following, second embedding, SPLADE/ColBERT |
| Generation 0 vs. later-generation comparison | Exhaustive cost shown as a reference line from the labeling run | Iterative-rewriting baseline, agent baseline, ablations |
| Unreachable mass | | Sampling branch, immigrants, lineage, validation bound, real LLM judge |

---

## 4. Dataset, sections, and question

**Dataset:** EDGAR-CORPUS on Hugging Face. 10-K filings already split into items, so no scraping and no parsing of raw EDGAR. Use 2020 filings. EDGAR-CORPUS runs through 2020, which is why we are not on recent filings; scraping with `edgartools` was considered and rejected as too risky on this timeline.

**Selection rule:** keep every 2020 filing with non-empty target sections. That is roughly 5,400. **Do not filter on section richness.** Richness correlates with company size, and filtering on it deletes the short, sparse, oddly-worded filings that are exactly the hard tail this method is supposed to surface. Filtering on richness would remove the hard cases from our own benchmark and make unreachable mass look smaller than it is. If wall-clock time forces a cut, take a **uniform random** 3,000 and say "random sample of 3,000" in the writeup.

### The section extent rule (this one is a correctness constraint, not a preference)

**Whatever text the ground-truth labeler reads must be exactly the text the search index contains.** Not a superset, not a subset.

If the labeler reads Items 1 + 1A + 7 but the index holds only Item 1A, then some filings are relevant because of evidence no query can ever retrieve, and those filings land in "unreachable mass." We would be reporting a preprocessing artifact as the project's novel finding. The reverse mismatch produces spurious rejections of documents search correctly found.

Implementation: `config.yaml` holds one field, `sections`, read by both the labeler and the chunker. Never two separate lists in two scripts.

### Which sections, and how we avoid committing tonight

Label the **widest** set, Items 1 + 1A + 7, and have the labeler tag which section the evidence came from. Then the label set for any narrower config is derivable offline with zero extra API calls: a filing is relevant under config C if and only if its evidence sections intersect C.

Why Items 1 + 1A + 7 and not the doc's 1A + 7: for a supplier-dependence question the canonical disclosure locations are Item 1 (Business, "we rely on a single source for..."), Item 1A (Risk Factors), and the concentration footnote in Item 8. Item 7 (MD&A) is a weaker source for that question than Item 1 is. Dropping Item 1 would have omitted the section most likely to state the fact plainly.

**Full filings are out, and for the right reason.** It is not a context-window limit: current cheap models have 1M-token windows and a full 10-K is 60K to 200K tokens. It is a cost cliff. Haiku 5.5 jumps from $0.10 to $0.50 per million input tokens above 100K-token prompts, and full filings routinely cross that line, which puts full-corpus labeling in the $200+ range on any provider. Attention dilution is the secondary reason: asking a supplier question against 150K tokens of accounting policy is a worse task than asking it against the 25K tokens where the answer lives.

**Before committing, measure.** Count tokens on a random 50 filings for each candidate section set. Five minutes of work, and it replaces this entire argument with a number.

**Chunking must carry section tags.** Embed every chunk once with its section label, then build the index filtered to the chosen config. That way the offline-derivation trick works on the retrieval side too, and switching config does not mean re-embedding.

### Candidate questions

- **A:** "Filings that disclose dependence on a single supplier or manufacturer located in China or Taiwan."
- **B:** "Filings reporting that COVID-19 forced a temporary closure of their own manufacturing facilities."
- **C:** one more, chosen tonight, as insurance.

**Label for all candidates in the same pass.** The filing text dominates the token cost, so asking for three questions in one call costs barely more than one. This converts the biggest schedule risk ("pick the right question tonight and hope prevalence lands in band") into "label everything, pick the winner Wednesday morning with prevalence numbers in hand."

**Prevalence target:** 1 to 5 percent, so roughly 55 to 270 of 5,400. Too low and the recall curve is noise. Too high and search is trivially easy.

**Four screening tests beyond prevalence:**

1. **Not solvable by one grep pattern.** Run a single BM25 query per candidate against the index. If one query recovers 90% of the recall, the evolutionary method has nothing to do and the result is uninteresting. We want a concept expressed many different ways.
2. **Evidence localized in the chosen sections.** Check the `evidence_sections` distribution from the labeling run.
3. **Decidable from the text alone.** No external knowledge. "Depends on a chipmaker disrupted by the April 2024 earthquake" needs you to know which chipmakers were disrupted; that is the multi-hop case, deferred.
4. **Stable under re-reading.** If one of us labels 20 filings today and again tomorrow and disagrees with ourselves, the criterion is too fuzzy. Fix the rubric, not the labels.

### Leakage rules, non-negotiable

- Generation-0 queries are written for every candidate question before anyone looks at a single label, saved to a timestamped file so the claim is checkable, and shared unchanged across every arm.
- Nothing hard-coded may use knowledge of the answers. Not the queries, not the branch weights, not the stopping rule.
- The question wording given to the breeding LLM is the question wording, never a description of the answer set.

---

## 5. Ground truth protocol

LLM labels are a **silver standard**, not a gold standard. Human labels are gold. This is the vocabulary that lets us write an honest methods section and preempt the obvious question.

### The pipeline

| Stage | Who | Scope | Output | Rough cost |
|---|---|---|---|---|
| 1. Annotator A | `claude-haiku-5-5`, effort `medium` | All filings, all candidate questions | Grade 0 to 3, `evidence_sections`, quoted span | ~$14 |
| 2. Annotator B | A Gemini Flash-Lite class model | Same, independent prompt run | Same schema | ~$15 to 35 |
| 3. Tiebreak | `claude-opus-5-5`, effort `high` | Only filings where A and B disagree | Binary plus reason | ~$20 |
| 4. Human validation | Us | Stratified sample, see below | Gold labels on ~130 filings | Free, ~2 hours |

Total roughly $50 to $70. Against a $300 budget that is the best money in the project, because this is the measuring instrument for every number we report.

### Why two different model families

Not for cost. For **independence from the system under test.** Our query breeder is Claude Opus. If ground truth were also Claude, a sharp reviewer can say the search system and the measuring instrument share a training distribution, so of course they agree on what counts as relevant. Two families remove that criticism, and cross-family agreement is a far stronger validity claim than any single model's self-consistency.

This is also the real research standard, approximated: dual independent annotation with disagreement adjudication is what systematic reviews do, and we are using models as the two annotators with a human-checked sample on top.

### Graded 0 to 3, not binary

Matches UMBRELA, the open reproduction of the Bing relevance assessor used in the TREC 2024 RAG track, which uses graded zero-shot labels. A grade also gives us a tunable threshold we can set from the validation sample instead of guessing.

### The human validation sample (and the part that is easy to skip)

Sample roughly:

- **50 agreed-positive** filings. Verify against the quoted span, which takes about 30 seconds each rather than reading 25K tokens.
- **50 agreed-negative** filings. These must be **read properly**, because there is no quote to check and this is the only way to catch false negatives. This is the elusion test from e-discovery, and it is exactly the failure in the ACEDS case in our handoff notes: a tool reported 100% recall from its own discards while a blinded sample measured 64%.
- **30 disputes** that the Opus tiebreak resolved, to check the tiebreaker.

Report cross-model agreement (Cohen's kappa) and the elusion rate as numbers on a backup slide.

**Oversample the unreachable set specifically.** A ground-truth false positive is, by construction, a document no sensible query retrieves, so it lands in an untouched region and gets counted as unreachable mass. Worse, false positives are more likely on unusual, atypical documents, which are exactly the ones in untouched regions. The bias runs in the worst possible direction: it inflates the one number that is our novel contribution. If we put "N% of relevant filings are unreachable" on a slide, we must have hand-checked a sample of those specific filings.

### Write the rubric before labeling anything

"Discloses dependence on a single supplier" is fuzzy. Does a sole-source agreement for one non-critical component count? Does "a limited number of suppliers" count? Does a risk factor saying "if our suppliers were disrupted" count when no actual concentration is claimed?

Write inclusion criteria, exclusion criteria, five worked yes examples and five worked no examples, **before** any API call goes out. The rubric goes verbatim into both annotator prompts, into the tiebreak prompt, and into the appendix, and it is what the humans use for validation. This is what makes kappa high enough to defend, and it is the single thing most likely to burn us if skipped.

### Known objection to have an answer for

There is a paper titled "Don't Use LLMs to Make Relevance Judgments." If anyone in the room knows the IR literature, that is the objection. Our answer is the system-ranking argument (LLM labels preserve the ordering of retrieval systems even where per-document agreement is imperfect, which is what UMBRELA validated against TREC Deep Learning qrels 2019 to 2023), plus our own cross-family agreement and elusion numbers.

---

## 6. Shared interfaces

Freeze these first so three people can work in parallel without waiting on each other.

```
search(branch, query, k=2000) -> list of (chunk_id, filing_id, section, rank)
judge(filing_id)              -> True/False, increments the judgment counter
```

**Ledger**, one row per filing, exactly one state each:

| State | Meaning | Stored with it |
|---|---|---|
| `found` | Judged relevant | Which query found it, which generation, which branch |
| `rejected` | Judged not relevant | Same, plus the reason |
| `seen_unjudged` | Returned by some query, never judged | Best rank across all queries so far |
| `untouched` | Never retrieved, never judged | Nothing |

**Budget unit:** one judgment equals one new filing checked. LLM breeding tokens are tracked and reported separately, never mixed into the judgment count. Every arm gets the same judgment budget and the same generation-0 queries, which is what makes the comparison fair.

**Judging rule:** never judge the same filing twice. Every lookup goes through a cache.

**Repo layout:**

```
data/        downloaded corpus, labels (per annotator), cached embeddings
index/       bm25 index, faiss index, id maps, section tags
search.py    the three branches behind one search() signature
ledger.py    states, best-rank tracking, budget accounting
judge.py     simulated judge (ground-truth lookup) + cache
label.py     annotator runs, tiebreak, agreement stats
evolve.py    generation loop, fitness, elites, breeding prompt, amplify
eval/        recall curves, unreachable mass, label quality, plot scripts
config.yaml  sections, question, budgets, population, depth, model ids
```

Every figure is regenerated by a script from saved run logs, so numbers can be refreshed Thursday morning without rerunning anything.

---

## 7. The algorithm, exactly as the midterm builds it

### Branches (three, that is all)

| Branch | Input to output | Blind spot it covers |
|---|---|---|
| Exact phrase | Pattern to every filing containing it | Specific names and phrasings; complete for its literal pattern |
| BM25 | Query to filings ranked by keyword overlap | Unusual and rare terms |
| Embeddings (HNSW) | Query to nearest filings by meaning | Paraphrases |

Grep and BM25 are both lexical and count as one family in two modes. Do not claim them as two independent sources of diversity.

### Amplify (two moves, from confirmed finds only)

- **By meaning:** take a found filing's vector, pull its nearest neighbors.
- **By words:** pull distinctive terms (TF-IDF) out of found filings, turn them into new BM25 or phrase queries.

Amplify runs on judged-relevant finds only, never on everything retrieved.

### Population, depth, and budget (revised, and this matters more than it looks)

Generations available are `budget / (population_size × judgments_per_query)`. With the doc's defaults (population 10, judge top 50) and a 1,000-judgment budget, that is **two generations**, which cannot demonstrate anything.

Raising the budget does not fix it. With ~5,400 filings, exhaustive review is 5,400 judgments, and the cost story only stays interesting at 10 to 20 percent of that. The budget regime that makes the result meaningful is the same one that starves the generation count.

| Parameter | Doc's value | Midterm value |
|---|---|---|
| Population size | ~10 | **6** |
| Judge depth per query | top 50 unjudged | **top 25 unjudged** |
| Retrieval depth | top 2,000 | top 2,000 (unchanged, retrieval is free) |
| Budgets | 300 / 600 / 1,000 | **500 / 1,000 / 1,500** |
| Elites kept | top 2 to 3 per branch | **top 2 per branch** |
| Resulting generations | 2 | **~7** |

Query overlap works in our favor: later queries in a generation hit fewer unjudged documents, so effective spend per generation runs below `population × depth` and we will likely get a bit more than seven. The tradeoff to accept is that novelty fitness gets noisier when estimated from 25 judgments per query.

**For the endterm, fix this at the root with a bigger corpus.** EDGAR-CORPUS has many years beyond 2020. At 30,000 filings a 3,000-judgment budget is 10 percent of exhaustive and allows 20 generations. Small corpus is the binding constraint on how deep evolution can go, and it belongs in limitations.

### One generation, step by step

1. Run every query in the population. Retrieve the top 2,000 per query and judge the top 25 **unjudged** results per query.
2. Amplify from the new finds.
3. Score each query by **new relevant filings found per judgment spent**. A query that only re-finds known filings scores zero. This is novelty fitness and it is what pushes the population outward instead of letting it converge.
4. Keep the elites: top 2 per branch.
5. The LLM breeds the next generation from the elites, the newest finds and their wording, and a few rejected-but-close examples with reasons so it stops breeding in that direction. One prompt covers all the mutation types (rephrase with new vocabulary, generalize, specialize, switch branch, combine two successful queries).
6. Log every query with its parent, generation, branch, and new finds.

**What the LLM sees:** summaries, not ID lists. A few found examples and their actual wording, a few rejected-but-close examples with reasons, the newest finds highlighted. Never the labels, never the count of what is left.

**Stopping:** run to a fixed judgment budget rather than to saturation. Fixed budgets make the recall-vs-judgments plot directly comparable across arms, and a saturation rule is one more thing to debug. The principled saturation rule is an endterm item.

**Entity-level exclusion:** once a company is confirmed relevant, skip its other chunks for this question. Valid because relevance is a property of the company, not of one passage.

### The breeder model, and why it is a control rather than a choice

The handoff doc said "a small LLM for breeding." The midterm uses `claude-opus-5-5` for one narrow reason: there is a Wednesday go/no-go with at most a two-hour debug window, and if evolution fails to beat generation 0 we need "the breeder was too weak" to not be in the hypothesis space. At roughly 54 breeding calls for the whole midterm, that costs about $6.50. It is not a budget decision.

**The real constraint is that the breeder must be held identical across every LLM-using arm.** The highest-priority endterm baseline is iterative rewriting, which also uses an LLM to write queries. If evolution breeds with Opus and iterative rewriting rewrites with something cheaper, we have not compared evolution against rewriting, we have compared two models, and the novelty claim evaporates.

**What SOTA actually does, for the endterm:** AlphaEvolve uses an ensemble weighted toward the cheap model, Gemini Flash for high-throughput breadth and Gemini Pro for a smaller number of refinement passes on survivors. FunSearch got its results from a modest model plus enormous sampling volume. The leverage comes from candidate volume and a good fitness function, not from a frontier model authoring each candidate. So the endterm runs a breeder ablation (Haiku vs. Sonnet vs. Opus at fixed everything else) and expects the cheap-breeder result to be the better paper, because a method that needs frontier calls every generation eats the cost advantage we are claiming. An AlphaEvolve-style split (cheap breeder for most mutations, strong model occasionally on elites only) is worth trying and gives us a citeable precedent.

---

## 8. What we measure

| Measurement | Definition | What it is for |
|---|---|---|
| **Recall vs. judgments** | Fraction of all relevant filings found as a function of judgments spent, for generation 0 and for evolution | The headline plot |
| **Unreachable mass** | Relevant filings that no generation-0 query returns in its top 1,000, across all three branches | The problem measurement, and how much evolution recovers from it |
| **Hits per 100 judgments, per branch** | New finds per judgment, broken out by branch | Shows which branch is pulling weight |
| **Exhaustive-review cost** | Tokens and dollars from the labeling run itself | The reference line: what reading everything actually costs |
| **Label quality** | Cross-family kappa, elusion rate, hand-check disagreement | Defends every number above |
| **Evidence-section distribution** | Where in the filing the evidence for relevant filings actually sits | Justifies the section choice, and is a small finding on its own |
| **Qualitative query trace** | Generation 0 queries vs. late-generation queries, and what each found | The slide that makes the method legible |

Run 2 to 3 seeds per budget if there is time. If not, write "single run" on the slide rather than implying stability we did not measure.

**Midterm recall is an upper bound.** The judge is a ground-truth lookup, so it is perfect. A real LLM judge can only do worse. Say that rather than waiting to be asked.

---

## 9. Compressed schedule

Hour 0 is now. Times are rough; the ordering is what matters.

### Block 0, tonight. This is the block that cannot slip.

- **All, 20 minutes:** freeze the interfaces in section 6, create the repo skeleton and `config.yaml` with the single `sections` field.
- **Download EDGAR-CORPUS, filter to 2020, keep everything with non-empty Items 1 / 1A / 7.** No richness filter.
- **Count tokens on 50 random filings** for each candidate section set. Five minutes, settles the cost question.
- **Write the labeling rubric** with inclusion and exclusion criteria and five worked examples each way, for all candidate questions.
- **Start both annotator runs.** Haiku and Gemini, all filings, all candidate questions batched into one call each, graded 0 to 3 with `evidence_sections` and a quoted span. Regular APIs with parallel requests, not batch endpoints: batch is half price but asynchronous and we cannot wait on a queue.
- **Write 5 to 8 generation-0 queries per candidate question** across the three branches, before looking at any label. Timestamped file.
- **Start chunking and embedding** (about 300 words per chunk, small sentence-transformers model), with section tags on every chunk.
- **Draft the breeding prompt and a mock `search()`** so the evolution loop can be developed before the real indexes exist.

Then sleep. Both long jobs run unattended.

### Block 1, Wednesday morning

- Both annotator runs finish. **Compute prevalence for every question × section config** from the `evidence_sections` tags, offline, no new API calls. Pick the winner.
- Run the Opus tiebreak on disagreements for the chosen question.
- Start the human validation sample (50 positives by quote, 50 negatives read fully, 30 disputes). Split three ways.
- Build the BM25 index, the FAISS HNSW index, and the exact-phrase branch, filtered to the chosen section config.
- Implement `search()` returning the top 2,000 with ranks, the ledger, and the simulated judge with its cost counter.
- **Run generation 0 end to end.** This is the baseline and it gives unreachable mass for free.
- Write the evaluation script: recall vs. judgments, unreachable mass, label quality.

**Noon checkpoint:** generation 0 has run on real data and unreachable mass has a number. If not, cut to a random 3,000 filings and drop the exact-phrase branch.

### Block 2, Wednesday afternoon

- Wire the evolution loop to the real `search()`.
- Full runs at 500 / 1,000 / 1,500 judgments, 2 to 3 seeds each if time allows.
- **Go/no-go at roughly 15:00:** if evolution is not beating generation 0, debug for at most two hours, then switch to presenting the measurements and a diagnosis honestly. Do not spend the evening chasing it.
- Final plots, consistent colors and labels across every figure.

### Block 3, Wednesday evening

- Qualitative examples: generation-0 queries vs. late-generation queries and what each found.
- Full slide draft and one run-through.

### Thursday morning

- Freeze numbers, regenerate every figure from saved logs, polish, rehearse twice, check timing.

---

## 10. Who does what, and where existing pieces plug in

| Person | Owns | Plugs in at | Midterm deliverable |
|---|---|---|---|
| **A: Data and ground truth** | Dataset selection, rubric, both annotator runs, tiebreak, validation sample, generation-0 queries, evaluation scripts, plots | A labels file keyed by `filing_id` with grade, `evidence_sections` and quote; a frozen generation-0 query file | Labeled collection, prevalence table, label-quality numbers, recall curves, unreachable mass |
| **B: Retrieval and infrastructure** | Chunking with section tags, embeddings, BM25 and FAISS indexes, `search()`, ledger, simulated judge, budget accounting | The exact `search()` and `judge()` signatures in section 6 | Working search across all three branches, generation-0 run |
| **C: Evolution** | Breeding prompt, generation loop, novelty fitness, elite selection, amplify, logging | Consumes only `search()` and `judge()`, so it develops against the mock until Block 1 finishes | Working loop with per-generation logs and qualitative examples |

**Before writing any code, do a 15-minute inventory:** each person says what they already have that fits one of these boxes. Anything matching an interface gets used. Anything that exists but does not match gets wrapped, not rewritten, unless wrapping is slower.

---

## 11. LLM usage and cost

| Job | Model | Effort | Why |
|---|---|---|---|
| Annotator A, all filings | `claude-haiku-5-5` | `medium` | Cheapest current Claude. $0.10 / $0.50 per million tokens under 100K-token prompts. |
| Annotator B, all filings | Gemini Flash-Lite class | default | Second family, for independence from the system under test. Verify current pricing on Google's own page. |
| Tiebreak on disagreements only | `claude-opus-5-5` | `high` | Small volume, and it decides the contested labels. |
| Breeding queries | `claude-opus-5-5` | default | Held constant across every LLM-using arm. See section 7. |

**Cost.** Items 1 + 1A + 7 run roughly 25K tokens per filing, so 5,400 filings is about 135M input tokens per annotator. Haiku is about $14. The Gemini annotator lands somewhere in $15 to $35 depending on which Flash-Lite tier is current. Tiebreak on a few hundred disputes is about $20. Breeding across all midterm runs is about $6.50. **Midterm total: roughly $55 to $75.** That leaves well over $200 for the endterm, where the real LLM judge, ablations, and multiple seeds actually cost something.

Switching the annotators to a cheaper provider is not worth doing. The cheap tier across all providers sits at roughly $0.05 to $0.25 per million input tokens, so Haiku at $0.10 is already mid-band and a swap would save three to seven dollars in exchange for an hour of SDK integration. An hour of our time this week is worth far more than that.

**API details worth getting right so we do not lose an hour to a 400 error:**

- Use the official `anthropic` Python SDK, not raw HTTP.
- Do not pass `budget_tokens`. It is removed on current models and returns a 400. Use `output_config: {"effort": ...}`.
- Haiku 5.5 defaults to `medium` effort. We want `medium` here, not `low`: this is the measuring instrument, so let it think. Thinking tokens bill as output at $0.50 per million, so even 1,000 thinking tokens per call adds under $3.
- `max_tokens` around 1024 for labeling, since the output carries a grade, evidence sections, and a quote per question.
- Use structured outputs (`output_config.format`) or a tool with `strict: true` so labels parse cleanly instead of needing regex cleanup over thousands of responses.
- Cache the rubric and system prompt prefix so repeated calls get a cache read.
- Bounded thread pool, retry on 429, and log every raw response to disk so a crash does not mean relabeling.

---

## 12. Risks and fallbacks

| Risk | Fallback |
|---|---|
| **Labeling does not finish overnight** (the big one) | Cut to a uniform random 3,000. Drop Item 7 and label Items 1 + 1A only. Either roughly halves the run and neither invalidates the experiment. |
| Prevalence outside 1 to 5 percent for every candidate question | We labeled three questions and every section config in one pass, so the fallback is already in hand. If all three miss, widen or narrow the rubric and relabel only the chosen question. |
| The two annotators disagree a lot (low kappa) | The rubric is too vague. Tighten it and relabel, which is cheap. Report the first-pass kappa anyway, it is honest and informative. |
| Embedding job too slow | Smaller model, fewer chunks per filing, or a GPU if anyone has one. |
| Evolution does not beat generation 0 by Wednesday afternoon | Present unreachable mass, the partial curves, and a diagnosis. Say plainly what did not work. |
| Too few generations fit in the budget | Already addressed by the population and depth numbers in section 7. If it still bites, drop population to 4. |
| Integration bugs between the three parts | The mock `search()` keeps C unblocked. Interfaces frozen tonight, integration test at the noon checkpoint. |
| Labels wrong on the hand check | Report the number. Recall is relative to silver labels, and the real-judge experiment is already an endterm item. |

---

## 13. Slide plan

| # | Slide | Content | Owner |
|---|---|---|---|
| 1 | Title and team | Project name (TBD), members | B |
| 2 | Problem | "Find all" search. Cheap search misses things, reading everything is expensive, we want the middle path | A |
| 3 | How we got here | v1 capture-recapture, v2 discover/amplify/estimate, professor's feedback, evolutionary search | C |
| 4 | Method | Generation loop diagram, novelty fitness, branches, amplify | C |
| 5 | System | Branches, ledger, simulated judge, budget accounting | B |
| 6 | Setup | Dataset, section choice, question, ground-truth protocol, prevalence, budget | A |
| 7 | Result 1 | Unreachable mass from generation 0 | A |
| 8 | Result 2 | Recall vs. judgments, generation 0 vs. evolution, with the exhaustive cost line | A |
| 9 | Qualitative | How queries changed across generations and what they found | C |
| 10 | Open question | The sampling debate, our plan to settle it, why it is not in the midterm | C |
| 11 | Next steps | Endterm plan summary | B |
| 12 | Backup | Label quality (kappa, elusion), cost breakdown, design choices, failure cases | All |

### Questions to have answers ready for

- **"Isn't this just query rewriting?"** The iterative-rewriting baseline is the endterm's highest-priority item, precisely because this is the right question. For now we can describe what the population, the novelty fitness, and the per-branch elites do that a single rewriting chain does not.
- **"Why not just read everything?"** Point at the cost line. It comes from our own labeling run, so it is measured, not estimated.
- **"Is the judge realistic?"** Simulated for now, which means midterm recall is an upper bound. A real LLM judge is an endterm item.
- **"How do you know your ground truth is any good?"** Two independent model families, Opus tiebreak on disputes, a hand-checked stratified sample including discards, kappa and elusion reported.
- **"Isn't using an LLM for relevance judgments discredited?"** Name the objection, then give the system-ranking argument plus our own numbers.
- **"Is the comparison fair?"** Same generation-0 queries, same judgment budget, same breeder model across arms, breeding tokens reported separately.
- **"Why did you drop capture-recapture?"** The probes turned out to be hybrid search under another name, and they measured without exploring. That was the round-1 feedback and we took it.
- **"Does the embedding limit you?"** Yes, and that is the open question. We cannot change the embedding, but we can change the query, which is the premise of the design.
- **"Why only 5,400 filings?"** Honest answer: timeline. Corpus size is also what constrains generation count, and the endterm uses more EDGAR years.

---

## 14. Endterm, in one paragraph

Nov 6 to Dec 9. Highest priority is evidence that the method is good: the iterative-rewriting baseline, a ReAct-style agent baseline, and ablations on novelty fitness, diversity, and amplify, all with the breeder model held constant. Second is the sampling question the professor and we disagree about: add the sampling branch over the near-miss tail and the never-retrieved pool, track lineage (what share of final finds trace back to a sample hit), and let that number settle it either way. Third is a stronger algorithm: quality-diversity niches, explicit mutation operators including hindsight, budget allocation by measured yield, more branches, a principled saturation rule, and a breeder-model ablation expecting the cheap breeder to hold up. Fourth is realism: a real LLM judge (deliberately weaker and cheaper than ground truth, so judge noise becomes a real measurement) and multiple seeds with reported variance. Fifth is generality: a larger corpus so deeper evolution fits in budget, more questions, a multi-hop question, and a second collection (PubMed with MeSH tags, or patents with CPC codes).

---

## Appendix: provenance of claims in this plan

So nobody asserts something in the presentation that no one verified.

**From the team's own documents and the professor:** the problem framing and middle-path argument, the evolutionary design, novelty fitness, quality-diversity, random immigrants, the branch and amplify taxonomy, the ledger states, the simulated judge, unreachable mass, the near-miss tail and never-retrieved pool, the $300 budget, EDGAR-CORPUS, both candidate questions, the A/B/C role split, and the elusion lesson from the ACEDS case.

**Verified by search this week, cite with care:** UMBRELA and its GPT-4o graded-label protocol (arXiv 2406.06519), its TREC 2024 RAG adoption, its portability to other models (arXiv 2507.09483), the existence of the "Don't Use LLMs to Make Relevance Judgments" counterpoint, AlphaEvolve's Flash-plus-Pro ensemble (secondary sources only, check the DeepMind paper), and current cheap-tier API pricing (third-party aggregators disagree, check official pages).

**Added during planning and not yet checked against the literature:** the section extent rule, the evidence-section tagging trick for deriving narrower configs, the population and depth arithmetic, the ground-truth-false-positive bias on unreachable mass, and the breeder-as-control argument. These are reasoning, not citations. They are probably right but they are ours, so present them as design decisions rather than established practice.
