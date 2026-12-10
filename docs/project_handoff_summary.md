# Project Handoff: From PondFish to Evolutionary "Find All" Search

This file summarizes a long working conversation between a CS 839 student team and an AI assistant. It records the reasoning, rejected ideas, prior-work findings, professor feedback, and design decisions that sit *behind* the project documents. It is meant to bring a new agent up to speed quickly.

**Companion files the user will provide separately (not repeated here):**

1. The original proposal: "PondFish: Capture-Recapture Stopping for LLM Search Agents" (v1)
2. The v2 writeup: "PondFish v2: Discover, Amplify, Estimate"
3. The current design doc: "[Name TBD]: Evolutionary Search for 'Find All' Agent Queries" (v3)
4. The midterm plan (Nov 2 to Nov 5) and endterm plan (Nov 6 to Dec 9)

Read those for the formal content. This file explains how the team got there and what was learned along the way.

---

## 1. Course and team context

- **Course:** CS 839, Next Generation Data Systems, UW-Madison, Fall 2026. Instructor: Tianyu Li.
- **Course arc:** cloud-native data systems, then vector and retrieval systems, then agentic search, agent memory, and data agents. Opening framing: the BAIR blog "Intelligence is Free, Now What?" (data systems *for*, *of*, and *by* agents). The CIDR 2026 paper "Supporting Our AI Overlords: Redesigning Data Systems to be Agent-First" (https://arxiv.org/pdf/2509.00997) is a recurring reference.
- **Team:** 3 students, all using Claude Code for implementation.
- **Key dates:** proposal due Oct 8 (submitted as PondFish v1); midterm check-in and presentation Thursday Nov 5, 2026; final hand-in Dec 9.
- **Budget:** the team asked to keep total spending **under $300** (cheap models, fewer ablations if needed).
- **Professor's interests (inferred from feedback):** likes the "find all" problem and the "middle path" framing; wants exploration that genuinely reaches untouched regions; skeptical of random sampling when embeddings are weak; suggested LLM-driven evolutionary query generation.

### User preferences for writing and collaboration

- Wants plain-language explanations with concrete examples and analogies before technical detail.
- Often asks to **discuss before editing**. If they say "before you make edits, let's discuss," do not touch the doc yet.
- For project documents: **student voice, not expert-scientist voice, and no em dashes.**
- Likes comparison tables, honest novelty checks ("has this been done?"), and explicit "what's new vs. what exists."
- Pushes back on vague claims; expects corrections to be stated plainly when the assistant was wrong.
- Project name is currently **open** (PondFish no longer fits the evolutionary design).

---

## 2. How the project was chosen

### 2.1 The brainstorm (earlier in the conversation, before compaction)

The team brainstormed ideas across six directions and kept them in a "living document" Claude Doc. IDs used throughout:

- **R1 to R4:** agentic retrieval
- **M1 to M7:** agent memory as derived data
- **C1 to C3:** agent memory as context management
- **W1, W2:** agents as a query workload
- **S1, S2:** substrate of agents
- **O1:** semantic operators

### 2.2 Shortlisting outcomes and the reasons behind them

Each direction was checked against the question "is this already done or obvious engineering?" Key outcomes:

| Idea | Outcome | Why |
|---|---|---|
| R2 statistical stopping for "find all" | **Chosen (became PondFish)** | Problem named as open by DeepSearchQA and Context-1; only heuristic agent stopping exists |
| R1 coverage-aware swarm retrieval | Kept as infrastructure, later dropped as a standalone | Core already done: Context-1 (client-side exclusion of seen chunks), Diverge/DivRAG (rerank away from previously retrieved docs), knowledge-aware iterative retrieval for multi-agent systems, MMR |
| R3 retrieval-fidelity dial | Fallback | Incremental to SearchAgent-X |
| R4 trajectory-adaptive indexing | Dropped | Needs a workload with heavy path reuse |
| M7 prioritized sweeping over a shared step graph | Strong memory pick | Distinct from Trellis (MCTS within one session tree), AWM (text recipes, no values), MemQ (credit through memory-construction DAG), REMEMBERER (per-entry Q-values) |
| M1 lineage-based memory invalidation | Second memory pick, weakened | EA-Graph (https://arxiv.org/pdf/2608.04278) already anchors coding-agent claims to artifacts and withdraws them on drift; Invalidation Contracts (https://arxiv.org/pdf/2609.00243) |
| M6 prospective memory as DB triggers | Dropped | Event-driven agents via DB triggers are standard practice (AWS agent guidance, Postgres NOTIFY connectors, Tableau Pulse) |
| M3 memory physical-design advisor | Mostly dropped | MemOS (https://arxiv.org/pdf/2507.03724) already does access-driven tiering |
| C1 interrogable handoffs | Strong context pick (sharpened) | Real cost problem: a Claude Code issue (https://github.com/anthropics/claude-code/issues/87106) describes resuming subagents replaying 650K to 960K token transcripts |
| W1 database hints for SQL agents | Dropped | Value matching ships in Databricks Genie and Snowflake Cortex Analyst; LAST-CQ (https://arxiv.org/pdf/2609.12746) found richer feedback barely beats retrying |
| W2 shared execution across parallel SQL attempts | Weak | Classic multi-query optimization on a new workload; Adaptive-Consistency already stops sampling early on the LLM side |
| S1, S2 (branch checking and semantic merge) | Direction dropped | FaDE and Mahif already solve what-if evaluation; S2 was a thin synthesis |
| O1 reuse across refined semantic predicates | Direction dropped | SemWeave already introduces "Semantic Common Expressions" |

### 2.3 R2 vs. R1 + R2 vs. ProvAgent

- The team briefly considered combining R1 (coverage-aware retrieval) with R2 (stopping). The combination was written up, but the team decided **R2 alone was the better project**: cleaner question, less engineering, and R1's novelty was weak.
- A teammate proposed **ProvAgent** (lineage-aware provenance and "surgical rollback" for scientific discovery agents). It was compared to R2:
  - ProvAgent had a stronger databases-course fit but was oversized and crowded. Related work found: EA-Graph, PACMI, MemTX, a 2026 provenance survey that already defines "Invalidate" and "Depend-on" relations (https://arxiv.org/html/2606.04990v4), execution-lineage work (https://arxiv.org/pdf/2605.06365).
  - Domain knowledge (TCGA, ChEMBL) was unnecessary; the method is domain-agnostic and business data like BIRD or TPC-H works better.
  - A **trajectory-repair** reframing was explored (fix an agent's run by re-running only steps that depend on a bad record). That space is crowded: Dependency-Guided Rollback Repair (https://arxiv.org/pdf/2608.10502), DeFA (https://arxiv.org/pdf/2610.01256), AgentTether (https://arxiv.org/pdf/2607.06273), SymTrace (https://arxiv.org/pdf/2608.25920), DriftGuard (open source), durable execution such as Inngest.
  - Insight from that discussion: **checkpoints (e.g., LangGraph) give rewind, not trace.** They record what the state was, not which parts each step used. The proposed ProvAgent angle was exact database lineage plus "taint tracking" of derived values through checkpointed contexts.
  - **Decision:** Pond (R2) chosen; ProvAgent kept as a possible future idea. Mixing them was judged too different, except for one small borrowed piece: an auditable, provenance-backed completeness report.

---

## 3. PondFish v1: the deep reasoning

### 3.1 The problem

"Find all" questions (every filing mentioning a risk, every paper on a topic) are common in legal, finance, and research work. Agents stop in three ways: a **fixed budget**, the **model's own judgment**, or a **heuristic controller** (e.g., RAAC, https://arxiv.org/pdf/2608.15191, uses coverage and novelty signals). None estimates **how many answers exist**. The assistant initially wrote that agents "stop by gut feel"; the user correctly challenged this and it was revised.

Evidence used: DeepSearchQA (https://arxiv.org/abs/2601.20975) reports premature stopping and hedging, and calls dynamic stopping criteria perhaps the most critical capability. Context-1 (https://trychroma.com/research/context-1) explicitly excludes breadth queries.

### 3.2 The core idea (capture-recapture)

Ecologists estimate fish in a pond by tagging a first catch, then checking how many tagged fish appear in a second catch. If helper A finds 40 relevant documents, helper B finds 35, and 25 overlap, the estimated total is about 40 x 35 / 25 = 56.

### 3.3 How companies handle "find all" today

- **Entity discovery APIs** (Exa Websets, Parallel FindAll): the **user picks a count**; they generate candidates and verify each against criteria. Websets stops if it can't find the requested count within a search limit of 50x the requested size. FindAll lets you raise the match limit or rerun with an exclude list. None tells you how many matches exist.
- **Harvey Vault / Hebbia:** exhaustive review (one row per document, one column per question), up to about 10,000 files. Harvey's own docs say normal Q&A threads may miss matches.
- **E-discovery (Relativity aiR for Review):** AI review plus statistical validation (recall, precision, elusion). The ACEDS "Elusion Illusion" blog describes a tool reporting 100% recall from its own discards while a blinded sample measured 64%. This became a core lesson: **estimates built from a system's own outputs are dangerously optimistic.**

### 3.4 Prior work found (novelty was weaker than first claimed)

- **Capture-recapture for literature-search completeness** has existed since about 1996; Kastner et al. (2009, Journal of Clinical Epidemiology) proposed it as a stopping rule for systematic-review searches.
- **TAR stopping rules** are mature: Lewis et al. (https://arxiv.org/pdf/2108.12746), Chao's estimator, point-process methods, and 2026 ranker-sampler fusion work. All assume screening a ranked list.
- The assistant's original claim of "first statistically grounded stopping rule" was too strong and was corrected. The defensible novelty: **agents can design their own independent "nets" on demand**, plus handling correlated searches and noisy LLM judges inside a live loop.

### 3.5 Probes, independence, and the exploration/measurement split

- **Helpers explore** (find items); **probes measure** (estimate only). A probe gets only the original question, never sees the team's results, and searches in a deliberately different way.
- Helpers' finds form the "marked" set. **Helper-vs-helper overlap is not used for estimation** because helpers are correlated and adaptive.
- Core condition: a probe's chance of catching an item must not depend on whether the item is already marked.
- When a probe finds new items, they are added to results and used as hints to **redirect the helpers**, but the probe itself is discarded. Analogy used: an inspector reports problems; workers fix them; the next inspection uses a new inspector.

### 3.6 Estimators discussed

- **Chapman** (single probe): (M+1)(C+1)/(R+1) - 1.
- **Schnabel** (several probes while the marked set grows): N is about sum(C x M) / sum(R).
- **Chao** (heterogeneity check): a lower bound S + f1^2 / (2 f2), where f1 and f2 count items caught by exactly one or two probes.
- **Bootstrap** over probes for a confidence range; decisions use the **pessimistic** end of the range.

### 3.7 The dynamic loop (stop, continue, redirect)

- **Stop:** pessimistic recall at or above the target (e.g., 90%), a minimum number of rounds, and two probe families agree.
- **Continue:** items are missing, but helpers still have good yield.
- **Redirect:** items are missing, and helpers keep re-finding known items, or probes find things helpers can't reach.
- Pitfalls named: **optional stopping** (checking repeatedly makes early stopping by luck too likely; fixed by using the pessimistic bound plus minimum rounds) and **targeted searches breaking independence** (fixed by the exploration/measurement split).

### 3.8 Multi-hop "find all"

Example used repeatedly: "Find all companies whose 10-Ks say they depend on a chipmaker disrupted by the April 2024 Taiwan earthquake."

- Direct HNSW fails: the answers (10-K filings) never mention the earthquake.
- **Every hop is its own pond**: hop 1 finds bridge entities (chipmakers), hop 2 finds companies per chipmaker.
- **Per-hop probes** get the bridge entity but not the team's results. **End-to-end probes** run the whole chain from scratch to measure overall completeness, including missed bridges.
- A missed bridge is the most expensive miss, because it loses its whole pond. Hop-1 gaps get extra budget.
- Entity resolution is needed ("Apple" vs. "Apple Inc.").

### 3.9 Redirect mechanics with HNSW

- HNSW can search from **any vector**, so a probe's new find can be used as a seed ("more like this").
- Other mechanisms: cluster-targeted search, vocabulary rewrite from missed items, switching search family, link and entity expansion, plus a skip-seen filter during redirect.
- When no seed exists yet: explore unvisited clusters near the topic, or run more probes.

### 3.10 Scope decisions

- Capture-recapture assumes a **finite, closed** population, so it fits bounded collections better than the open web.
- The open web is the most compelling application but hard to validate (no ground truth, correlated engines, no random page sampling, duplicate pages).
- The resulting **two-stage plan**: validate on large bounded collections (BrowseComp-Plus, PubMed with MeSH, patents with CPC codes, SEC filings), then demonstrate on web benchmarks with verified answer sets (DeepSearchQA, WideSearch), counting unique answers rather than pages.
- **HNSW clarification** (the user asked whether HNSW already narrows the search): HNSW finds the nearest items to *one* query. Relevant items sit in several separate clusters, and nothing in HNSW says how many clusters you never reached. Asking for a much larger top-k doesn't fix it either (judging cost, no natural cutoff).
- Recommended search backends for v1: BM25 plus exact FAISS search up to about 1M documents, HNSW or IVF beyond (IVF clusters double as a map).
- Probe families that complement HNSW: entity index lookup, candidate enumeration with verification, ColBERT, SPLADE, exact phrase and regex, link following, LLM memory listing, HyDE, exact dense search, and different web engines. Rule: never use the metadata that defines ground truth as a probe.

---

## 4. Professor feedback, round 1 (after the proposal)

- **Liked:** the problem statement, and the "middle path" framing: cheap search where users accept whatever the agent returns, vs. exhaustive per-file review (law firms) at great cost. The goal is to find a path in between that's affordable yet yields high recall and quality.
- **Critique:** the probe solution is "just hybrid search." It doesn't drive helpers into untouched regions. BM25 and hybrid search can't fix HNSW's problem of relevant clusters being unreachable.
- **Assistant's assessment:** fair. Probes only *measured*; exploration was accidental (redirect only happened after a probe happened to stumble into a blind spot).

---

## 5. Alternatives explored after round 1

### 5.1 Option A: learned sweep (continuous active learning)

- **Idea:** train a tiny classifier (e.g., logistic regression on existing embeddings) from LLM yes/no judgments, score every document each round, have the LLM read the top-scored ones plus an exploration share, and estimate with stratified sampling.
- **Analogy used:** an airport X-ray scanner scores every bag; officers open only flagged bags plus random ones; the scanner learns from what officers find.
- **Clarifications:** it is not "exhaustive search with a cheaper LLM" (nothing *reads* every document; scoring is a matrix multiply). It is not ColBERT (no query; it learns a per-question decision boundary during the task). The closest relatives are **Rocchio relevance feedback (1971)**, **CAL / S-CAL** from e-discovery, and **BAGEL** (2026; propagates LLM scores across a corpus with Gaussian processes).
- **Per-question retraining** is cheap (fitting about 768 weights takes seconds), and cold start can begin from the query embedding.
- **Why it was dropped:** the user argued, correctly, that a cheap classifier can't capture complex multi-step criteria (relevance that depends on facts in *other* documents). Savings vanish on exactly the hard tasks. A known CAL weakness is also relevant: recall tends to plateau around 80 to 90% after reviewing 30 to 40% of a collection.

### 5.2 Option B: map-guided navigation

Cluster the collection hierarchically, write cheap LLM summaries per node, and let the LLM navigate the map: drill into promising branches, sample pruned ones. Related work: RAPTOR, GraphRAG global search, LATTICE (not verified in detail). It kept LLM-level understanding and made untouched regions explicit. It later became one "discover" strategy in v2.

### 5.3 Option C: proxy cascades with guarantees

LOTUS approximate filters and SUPG (cheap proxy score plus LLM checks on a sample with a recall guarantee). These are well established in database literature, so they are a **baseline**, not the contribution.

---

## 6. Research frontier and multi-strategy search (findings that shaped v2 and v3)

### 6.1 Graph-index (HNSW) frontier

- **Out-of-distribution queries:** when queries differ from documents (as short agent questions differ from long passages), true neighbors scatter. Work includes RoarGraph (https://arxiv.org/html/2408.08933, query-guided edges), CDMG, CORAL (https://arxiv.org/html/2610.11230), and NGFix/RFix (https://arxiv.org/pdf/2510.22316, detect and repair hard regions). Even RoarGraph left more than 30% of nodes isolated on one benchmark.
- **Filtered search:** ACORN, Filtered-DiskANN, Curator (https://arxiv.org/pdf/2601.01291, partition-based for low selectivity), RNSG (https://arxiv.org/pdf/2603.12913, range filters).
- **Query hardness measures** (e.g., Steiner-hardness).
- **Key distinction:** these fix the **index gap** (HNSW failing to return a query's true nearest neighbors; typically 95%+ recall already). The project's real problem is the **semantic gap**: relevant documents that are not near *any* query written. Index research helps only at the margins.

### 6.2 Cross-seeding is not standard hybrid search

- Standard hybrid search runs BM25 and dense search separately on the same query and merges the lists (e.g., reciprocal rank fusion in Context-1).
- Using one method's results as seeds for another is a different pattern. **LADR** (Lexically-Accelerated Dense Retrieval, SIGIR 2023, https://arxiv.org/pdf/2307.16779) uses BM25 seeds and then explores a document-proximity graph. It's a cited building block; the project's difference is seeding only from *judged-relevant* finds, aiming at find-all recall, and tracking yield.

### 6.3 Multi-strategy agent search (prior art)

- Decompose and search iteratively: Context-1, deep research agents.
- Multiple tools: Context-1 (hybrid search plus regex), RISE (BM25 workspace plus grep and file reads).
- LLM vocabulary enrichment validated against corpus statistics: SIRA (https://arxiv.org/html/2605.06647v2).
- Budget awareness: BATS (https://arxiv.org/html/2511.17006v2, pursue or pivot based on remaining budget); BCAS (https://arxiv.org/pdf/2603.08877, diminishing returns after about three searches).
- A cost-aware evidence paper (https://arxiv.org/pdf/2606.02245) names **estimating evidence sufficiency** as a central bottleneck, which is essentially the project's estimation problem.
- **Gap:** all of these target answer accuracy in QA, not recall over a full answer set. Strategy choice is left to LLM judgment rather than measured yield, and nothing estimates what's left.

---

## 7. PondFish v2 (Discover, Amplify, Estimate): reasoning not fully in the doc

### 7.1 Three kinds of strategies

| Type | Examples | Reaches clusters no query touches? |
|---|---|---|
| Query-bound | HNSW, BM25, hybrid, SPLADE, ColBERT | No |
| Seed-bound | Cross-feeding: seed search, vocabulary transfer, link following | Only from somewhere already touched |
| Query-independent | Random sampling, map navigation, candidate enumeration | Yes, every region has a chance |

Conclusion: adding more query-bound strategies has diminishing returns. **Cross-feeding is an amplifier, not a discoverer.**

### 7.2 Heterogeneity (the "uniform distribution" critique)

- The professor noted real data isn't uniform. Precisely: capture-recapture assumes **equal catchability**. In search, easy documents are found by every method and hard ones by none, so overlap looks large and estimates come out too low.
- **Fixes discussed:**
  1. **Design-based sampling:** the data never needs to be uniform; *our sampling* has known probabilities, so estimates are valid however skewed the data is.
  2. **Importance sampling with Horvitz-Thompson weighting:** sample promising areas more and weight each hit by 1/(draw probability). This is the same idea SUPG uses.
  3. **Stratification:** regions and score bands make documents more alike within each stratum.
  4. **Heterogeneity-robust estimators** for search-based overlaps: Chao's lower bound, and multiple-systems estimation with three or more sources (used for estimating war casualties from overlapping lists).

### 7.3 Prior-guided sampling (answers "it's hard to randomly sample a good document")

- Sampling has two jobs. **Finding** needs hits; **bounding** doesn't (zero hits is informative).
- Pure random is bad at finding: 70 relevant among 20,000 (0.35%) means 300 random samples contain about 1.
- **Promise score** per unjudged document: BM25 score, embedding similarity to queries, max similarity to any found relevant document (updated each round), and an LLM prior per region from one cheap call over region descriptions.
- **Defensive importance sampling:** about 80% of samples drawn proportional to promise, about 20% uniform.
- With a decent score (top 10% holding 55 of 70), the same 300 samples yield about 6 to 7 hits instead of 1.

### 7.4 When a region counts as nearly empty

- Never fully ignore a region; down-weight it to a floor.
- **Rule of three:** n zero-hit samples means about 95% confidence that the rate is below 3/n. Samples across rounds add up when the region hasn't changed.
- For an 18,000-document cold region: 100 samples bound the missing count at 540, 300 at 180, 1,000 at 54, 3,000 at 18.
- **Allocation rule:** each round, sample where the upper bound on missing items is largest; a region whose bound has shrunk stops getting samples on its own.
- Pool many small cold clusters into one stratum. Small regions are often cheaper to read fully than to clear.
- Inside cold regions, use **score bands** (sample higher bands more, never zero). Ranking alone gives no bound; random alone wastes samples.
- An "**exclusion by explicit assumption**" option for obviously off-topic regions, stated in the final report.
- Cost: 3,000 snippet judgments is about 1.5M tokens, cents to about a dollar with a small model.

### 7.5 Regions don't have to be embeddings

- **Validity** needs three things: each item in exactly one region, regions can be counted, and random draws have known probabilities.
- **Efficiency** needs similar items grouped together.
- Alternatives to embedding clusters: metadata, SQL `GROUP BY` buckets, link communities, code directories, BM25 score bands, and entity lists (for the open web, sample from candidate lists or report lower bounds).
- Map navigation only needs a text description of each region.

### 7.6 The honest limit

Short of reading everything, a tiny cluster can still be missed: 20 relevant among 20,000 cold documents with 300 samples has roughly a 74% chance of zero hits. The claim is "we know how much we might be missing and spend efficiently to shrink it," not "we find everything."

### 7.7 Novelty assessment

Integration novelty (query-independent discovery, amplification, calibrated estimates, budget by measured yield). A clearly new and valuable empirical piece is **measuring query-unreachable relevant mass** in real collections.

---

## 8. Professor feedback, round 2 (on v2)

- **Critique:** if the embedding that regions are built on isn't good enough for HNSW to reach all relevant clusters, random sampling over those regions won't help either. Sampling is weak at finding rare items.
- **Suggestion:** keep search and amplify; make it an **evolutionary algorithm** where the LLM generates each generation of searches from the previous generation's results. "We can't change the embedding, but we can change the query."
- **Student's position:** sampling from regions untouched by search can still help. If a sample hit is relevant, it improves the next generation's queries.
- **Outcome:** the professor is skeptical but approved keeping sampling as **one branch** that also influences the next generation, and approved the POC.

### 8.1 Assistant's view on this debate

- The professor is right about efficiency and rare items: with 15 relevant among 18,000 untouched, 300 samples expect about 0.25 hits.
- The student is right that evolution **can only move from where it has been** (a local-optimum risk). Sample hits act as **random immigrants**, the standard evolutionary-algorithm fix for getting stuck.
- Sampling also has a second job evolution can't do: a final **validation sample** to bound what's missing (as e-discovery does).
- The POC should settle it with an ablation: evolution only vs. evolution plus sampling, at equal budget, with lineage tracking.

---

## 9. The evolutionary design (v3): reasoning beyond the doc

### 9.1 Making evolution explore rather than converge

- **Fitness = new relevant documents per cost** (novelty search). Re-finding known documents scores zero.
- **Quality-diversity (MAP-Elites idea):** keep the best query per niche (per branch, and per area where finds landed).
- **LLM mutation operators:** rephrase with new vocabulary, generalize or specialize, switch branch, combine two successful queries, and **hindsight** ("what query would have found this document directly?").
- **Random immigrants** from the sampling branch.
- **Stop on saturation**, then run a final validation sample.

### 9.2 Sub-regions: sampling spaces vs. search branches

The assistant first proposed six sub-region types. The user noticed that most are really **search strategies**, and the final split became:

- **Sampling spaces:**
  - the **never-retrieved pool** (never in any query's top 2,000);
  - the **near-miss tail** (best rank 51 to 2,000 across all queries);
  - both split by the **original embedding clusters**.
- **Search branches:** metadata groups, a second embedding model (costly to build), and weak keyword signals (also usable as an optional sampling split).
- **Skipped for the POC:** document structure (long vs. short filings, tables vs. prose).

The user's reasoning, which the assistant confirmed: original embedding clusters are fine for splitting the sampling pools. A weak embedding hurts efficiency, not validity, and splitting spreads samples over the whole map. If a sample hit is relevant, the LLM can reach it with the same embedding, by writing a query in its wording or searching with its vector. **Caveat:** reaching one document doesn't guarantee reaching its group if the embedding doesn't cluster relevant documents together.

Clarifications given along the way:
- **Weak keyword signals:** group documents by how many words from an LLM-written list of loosely related words they contain (none, 1 to 2, 3 or more). Not ColBERT.
- **Document structure:** group by properties of the document itself (length; prose vs. tables vs. exhibits).
- **Near-miss computation:** retrieve deeper than you judge (e.g., top 2,000; retrieval is cheap, only judging costs); record each unjudged document's best rank across all queries and branches; recompute every generation; sampling probability falls off with best rank.

### 9.3 Grep vs. BM25 (discussed, intentionally kept out of the doc)

Both are lexical. Grep is exact-pattern matching with no ranking, and is **complete** for its literal pattern. BM25 ranks by term weighting (rare words count more, length normalization) and allows partial matches. For diversity, count them as one family with two modes.

### 9.4 Strategy portfolio (diverse by mechanism)

- **Search:** exact match (grep, phrase, proximity), BM25, dense (HNSW), entity and metadata index; optionally ColBERT or SPLADE.
- **Amplify:** more-like-this by vector (or neighbor-list walk), more-like-this by words (TF-IDF distinctive terms into BM25 or grep), link and entity following.
- **Discover:** map navigation, promise-guided sampling, candidate enumeration.
- **Optional:** LLM memory listing (cheap, biased toward famous entities).
- **Ordering decided:** search, then amplify, then discover and sample (only from documents still unjudged after amplification), then amplify again (from sample hits), then estimate, then decide. Amplified finds shrink the next round's pool but don't bias the current estimate.

### 9.5 The ledger and exclusion rules

- **States:** found, rejected, sampled (with draw probability), seen-unjudged (with best rank), untouched.
- **Judging:** never judge twice.
- **Search:** retrieve normally and judge the top 50 *unjudged*. Keep overlap counts: re-finding known relevant documents means on topic but exhausted; re-finding nothing and finding nothing means off topic.
- **Sampling:** only from seen-unjudged and untouched documents.
- **LLM view:** summaries rather than ID lists. A few found examples and their wording, rejected-but-close examples with reasons, and the latest immigrants.
- **Entity-level exclusion:** once a company is confirmed relevant, skip its other chunks (valid when relevance is a property of the entity).
- **Rejections are final**, except low-confidence ones, which can get a second opinion from a stronger model.

---

## 10. POC practicalities and decisions

- **Dataset switch for the midterm:** use **EDGAR-CORPUS** (Hugging Face; 10-Ks pre-split into items, through 2020) instead of scraping with `edgartools`, which is risky in 3 days. Pick a 2020-appropriate question (single supplier in China or Taiwan; COVID-19 manufacturing closures). Aim for 1 to 5% prevalence.
- **Ground truth:** a cheap LLM labels every filing once (Item 1A sections are long, about 10K+ tokens; about 3,000 filings is roughly 30 to 40M tokens, about $5 to 40), plus a hand spot-check. Use the regular API with parallel requests, not the batch API.
- **Simulated judge:** ground-truth lookup, one judgment equals one unit of cost (standard in TAR simulations). A real LLM judge comes in the endterm.
- **No leakage:** generation-0 queries are written before looking at labels and shared across arms; nothing hard-coded may use knowledge of the answers.
- **Libraries:**
  - search: `bm25s`, `sentence-transformers`, FAISS (HNSW, k-means, neighbor access);
  - regions and maps: BERTopic (cluster keyword labels);
  - statistics: `statsmodels` (confidence intervals);
  - caching: `diskcache` or SQLite.
- **Midterm scope (agreed):** evolution working end to end on one question, plus the built-in generation-0 comparison (generation 0 *is* the hybrid baseline), plus unreachable mass. Sampling is a stretch goal.
- **Most important endterm addition:** an **iterative-rewriting baseline** (LLM rewrites queries round after round with no population, novelty fitness, or diversity), to show evolution itself matters.

---

## 11. Open questions and risks for the next agent

1. **Project name:** still open.
2. **Does evolution beat simple iterative rewriting?** Not yet tested; this is the key threat to the method's novelty.
3. **Does sampling help?** Answer it with lineage (the share of final finds tracing back to immigrants).
4. **Unreachable mass:** how large is it in real collections? It's a publishable measurement by itself.
5. **Real judge noise:** effect on recall and on the validation bound.
6. **Multi-hop and second collection:** needed for generality claims.
7. **Novelty framing:** be careful. Iterative query rewriting, decomposition, multiple tools, and budget awareness are all done. The claim is evolution with novelty fitness and diversity for find-all retrieval, with immigrants, a validation bound, and measured unreachable mass.
8. **Budget discipline:** stay under $300 total.

---

## 12. Glossary

- **Find all / breadth query:** a question whose answer is a full set of matching items.
- **Capture-recapture:** estimating a population size from overlap between independent samples.
- **Heterogeneity:** unequal catchability across items; it makes naive capture-recapture underestimate.
- **Design-based estimation:** validity comes from known sampling probabilities, not from data assumptions.
- **Horvitz-Thompson weighting:** each sampled hit counts as 1/(its draw probability) items.
- **Defensive importance sampling:** mostly guided sampling plus a uniform safety share.
- **Rule of three:** zero hits in n random samples gives about a 95% upper bound of 3/n on the rate.
- **Unreachable mass:** relevant items no query-based strategy returns, even at large depth.
- **Near-miss tail:** unjudged items ranked just past the judging cutoff (e.g., 51 to 2,000).
- **Novelty search:** fitness rewards finding new items, not re-finding known ones.
- **Quality-diversity / MAP-Elites:** keep the best solution per niche to preserve diversity.
- **Random immigrants:** injecting outside individuals into an evolutionary population to escape local optima.
- **Elusion test:** e-discovery validation sampling of discarded documents.
- **Index gap vs. semantic gap:** ANN failing to return true neighbors vs. relevant items not near any query.
- **Amplify / cross-feed:** using finds from one strategy as seeds or vocabulary for others.

---

## 13. Reference list (URLs that came up)

- CIDR 2026 "Supporting Our AI Overlords": https://arxiv.org/pdf/2509.00997
- DeepSearchQA: https://arxiv.org/abs/2601.20975
- Chroma Context-1: https://trychroma.com/research/context-1
- Lewis et al., certified TAR stopping: https://arxiv.org/pdf/2108.12746
- RAAC (deep research agent stagnation control): https://arxiv.org/pdf/2608.15191
- Diverge / DivRAG: https://arxiv.org/html/2602.00238v1
- ACEDS "The Elusion Illusion": https://aceds.org/the-elusion-illusion-and-the-ai-revolution-aceds-blog/
- LADR: https://arxiv.org/pdf/2307.16779
- BATS (budget-aware tool use): https://arxiv.org/html/2511.17006v2
- BCAS (budget-constrained agentic search): https://arxiv.org/pdf/2603.08877
- SIRA: https://arxiv.org/html/2605.06647v2
- Cost-aware evidence selection: https://arxiv.org/pdf/2606.02245
- CAL scalability (S-CAL): https://dl.acm.org/doi/10.1145/2983323.2983776
- BAGEL (GP active learning with LLM relevance): https://pith.science/paper/2604.17906
- RoarGraph: https://arxiv.org/html/2408.08933
- NGFix / RFix: https://arxiv.org/pdf/2510.22316
- Curator: https://arxiv.org/pdf/2601.01291
- RNSG: https://arxiv.org/pdf/2603.12913
- CORAL: https://arxiv.org/html/2610.11230
- Trellis (Experience Graphs): https://arxiv.org/pdf/2606.29823
- MemQ: https://arxiv.org/html/2605.08374
- EA-Graph: https://arxiv.org/pdf/2608.04278
- Invalidation Contracts: https://arxiv.org/pdf/2609.00243
- MemOS: https://arxiv.org/pdf/2507.03724
- LAST-CQ: https://arxiv.org/pdf/2609.12746
- SIRIUS-SQL: https://arxiv.org/pdf/2606.01246
- FaDE: https://doi.org/10.1145/3736229.3736254
- Mahif: https://arxiv.org/pdf/2203.12860
- S-Bus: https://arxiv.org/pdf/2605.17076
- SemWeave: https://dl.acm.org/doi/10.1145/3788853.3801593
- Claude Code subagent resume cost issue: https://github.com/anthropics/claude-code/issues/87106
- FM-Bench: https://arxiv.org/pdf/2608.18423
- Slipstream: https://arxiv.org/pdf/2605.08580
- Provenance survey (agent traces to trust): https://arxiv.org/html/2606.04990v4
- Execution lineage for agent work: https://arxiv.org/pdf/2605.06365
- Dependency-Guided Rollback Repair: https://arxiv.org/pdf/2608.10502
- DeFA: https://arxiv.org/pdf/2610.01256
- AgentTether: https://arxiv.org/pdf/2607.06273
- SymTrace (Repair or Resample?): https://arxiv.org/pdf/2608.25920
- Exa Websets docs: https://exa.ai/docs/websets/api/how-it-works
- Parallel FindAll docs: https://docs.parallel.ai/findall-api
