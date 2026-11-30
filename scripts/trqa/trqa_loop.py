"""TRQA's own prompts and loop behaviour, kept out of the shared files.

Everything here used to live in `breeder.py` and `evolve.py`. It was gated behind
config flags and verified not to change the SEC prompt, but Lane A and Lane B run
paid campaigns off those files, and "the gate is probably right" is not a good
enough guarantee to hand someone mid-ablation. So the TRQA-specific behaviour is
subclassed here instead, and the only trace left in shared code is one no-op hook,
`LLMBreeder.prompt_for`.

Three things differ from the shared loop.

1. **The exact branch is described honestly.** The shared guide says exact is
   COMPLETE with no cutoff. True on SEC, which scans every chunk; false here,
   where it is a Lucene PhraseQuery cut at k. The four phrases TRQA's config
   originally offered as examples are 72-97.6% truncated: "water resistant"
   matches 83,045 passages and we see 2,000.

2. **Generation 0 gets its own prompt.** The shared one asks for queries aimed at
   what "the queries above would not reach"; at generation 0 there are none, so
   the model is asked to differ from an empty set.

3. **A query that finds nothing loses its slot.** See `TrqaEvolutionRun`.
"""
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

from breeder import (BRANCH_GUIDE as SHARED_BRANCH_GUIDE, LLMBreeder,
                     StubBreeder, build_prompt)                     # noqa: E402
from evolve import EvolutionRun, first_rank_per_filing             # noqa: E402
from ledger import FOUND, REJECTED                                 # noqa: E402

EXACT_CAP = 2000
RRF_K = 60          # same constant engine.py aggregates passages with

BRANCH_GUIDE = """\
bm25       Ranks by word overlap, rare words weighted higher. Good for unusual or
           technical vocabulary. Blind to paraphrase. Write 4-12 content words, no
           punctuation or operators.

embedding  Ranks by meaning, so it finds paraphrases that share no words. Blind to
           rare specific tokens, which get averaged away inside {chunk}.
           Write a natural sentence or phrase describing the situation.

exact      Literal substring match on whole words. It is RANKED AND CUT at the first
           {cap:,} {docs}, so a phrase occurring more widely than that returns only an
           arbitrary slice of its matches: "water resistant" occurs in 83,045 {docs}
           and we would see 2.4% of them.
           It wins on phrases SPECIFIC enough that fewer than {cap:,} {docs} contain
           them, two to four words, for example {exact_examples}.
           It FAILS both on generic phrases {authors} reuse everywhere, which get
           truncated, and on long sentences, which never recur verbatim.
           Never write a full sentence for this branch."""


def _w(words):
    return {**words, "DOCS": words["docs"].upper(), "cap": EXACT_CAP}


def branch_guide(words):
    return BRANCH_GUIDE.format(**_w(words))


def mechanism_note(words, fused):
    """How the queries will actually be consumed. Written for THIS loop.

    We never tell the breeder how its output is used. Arnav's rewriter does, and
    outperforms evolution at equal LLM calls on PubMed, so it is worth testing --
    but his wording ("repeating a query continues further down its ranking") is
    FALSE here once judgments follow the pooled consensus rather than each query's
    own depth. Copying it would repeat the mistake the branch guide already made,
    where `exact` was described as COMPLETE with no cutoff and that steered our
    weakest branch straight into its failure mode.

    So this states what is actually true, including the part that cuts against
    writing six similar queries: under RRF pooling an entity ranked ~50th by all
    six scores 6/(60+50) = 0.055 and beats one ranked 1st by a single query at
    1/(60+1) = 0.016, so agreement wins -- but six near-identical queries agree
    trivially and surface nothing the others would not have.
    """
    w = {**words, "DOCS": words["docs"].upper()}
    if fused:
        return (
            f"HOW YOUR QUERIES ARE USED: we run all of them, pool their rankings, and "
            f"judge the {w['docs']} the whole set ranks highest between them. Agreement "
            f"counts for more than a single strong vote -- a {w['doc']} that several "
            f"queries each rank moderately high is judged before one that only one query "
            f"ranks first. But near-identical queries agree trivially and surface nothing "
            f"new, so the pool only gains when a query lifts relevant {w['docs']} the "
            f"others rank too low to reach. Anything already judged is skipped, so "
            f"re-reaching {w['docs']} we have confirmed is worth nothing.\n")
    return (
        f"HOW YOUR QUERIES ARE USED: we run each one and judge the top {w['docs']} in "
        f"its own results that nobody has judged yet. Anything already judged is "
        f"skipped, so re-reaching {w['docs']} we have confirmed is worth nothing, and a "
        f"query that keeps its slot continues further down its own ranking.\n")


def build_gen0_prompt(context, words):
    """The opening population. A different job from breeding, so a different prompt.

    The shared prompt asks for queries aimed at what "the queries above would not
    reach", and for a rationale naming what each reaches "that the previous queries
    did not". At generation 0 both point at nothing.

    This matters: the first 125-175 judgments of every campaign are spent on
    generation 0, and it is where this lane loses to the baseline -- 0.174 recall at
    a budget of 100 entities against RRF's 0.251. The job is COVERAGE, not novelty
    against an empty set.
    """
    w = _w(words)
    quota = context.get("branch_quota") or {}
    n = sum(quota.values())
    parts = [f"QUESTION WE ARE TRYING TO ANSWER EXHAUSTIVELY:\n{context['question']}\n",
             "SEARCH BRANCHES:\n" + branch_guide(words) + "\n"]
    if context.get("explain_mechanism"):
        parts.append(mechanism_note(words, context.get("fused", True)))
    if context.get("seeded"):
        lines = [f"  [{b}] the question text, verbatim" for b in context["seeded"]]
        parts.append("ALREADY BEING ISSUED, so do not restate the question:\n"
                     + "\n".join(lines) + "\n")
    if context.get("free_branch"):
        # free_branch_choice: the model owns the mix, including dropping a branch.
        # Worth testing because `exact` takes ~34% of queries whether or not a quota
        # asks it to, while earning 1.18 finds per 100 against bm25's 1.96. Under
        # fusion a branch no longer burns a fixed share of the budget -- it
        # contributes a ranking to the consensus -- so the question is whether its
        # vote helps or adds noise.
        head = (f"Write exactly {n} opening queries. The branch mix is entirely "
                f"yours: use any combination, including none of a branch, if you "
                f"judge it will not reach these {w['docs']}.\n\n")
    else:
        want = ", ".join(f"{c} for {b}" for b, c in quota.items() if c)
        head = (f"Write exactly {n} opening queries, using exactly this branch mix: "
                f"{want}.\n\n")
    parts.append(
        head +
        f"This question bundles SEVERAL CONSTRAINTS. A {w['doc']} is relevant only if\n"
        f"it satisfies all of them, but a query expressing all of them at once\n"
        f"retrieves almost nothing, and {n} paraphrases of the whole question all\n"
        f"retrieve the same {w['docs']}.\n\n"
        f"So pull the question apart first. Name its separate constraints, then aim\n"
        f"each query at a DIFFERENT constraint or a different pair of them, in the\n"
        f"vocabulary {w['authors']} would actually use. Two queries that would return\n"
        f"the same {w['docs']} are worth one slot, not two.\n\n"
        f"Each needs a one-line rationale naming which constraints it targets.")
    return "\n".join(parts)


def build_breed_prompt(context, n, words):
    """The shared breeding prompt, with TRQA's exact guidance and two extra signals.

    `found`, `budget_left` and `missed_excerpts` were all being passed into the
    shared prompt builder and silently ignored. The branch rates are the useful
    half: the model picks a branch for every query it writes, but saw only
    per-query counts and had to infer which branch was paying. On TRQA the spread
    is wide -- bm25 1.96, embedding 1.61, exact 1.18 finds per 100.
    """
    w = _w(words)
    base = build_prompt(context, n, words)
    # Swap the shared (SEC-shaped) branch guide for the honest one. Replace the exact
    # rendered string rather than slicing: the guide contains blank lines, so looking
    # for the next "\n\n" cuts it off after the first branch.
    shared = SHARED_BRANCH_GUIDE.format(**{**words, "DOCS": words["docs"].upper()})
    if shared not in base:
        raise AssertionError("shared branch guide not found in prompt; breeder.py "
                             "BRANCH_GUIDE changed shape, update trqa_loop.py")
    base = base.replace(shared, branch_guide(words), 1)

    extra = []
    if context.get("explain_mechanism"):
        extra.append(mechanism_note(words, context.get("fused", True)))
    if context.get("branch_yield"):
        lines = []
        for branch, (found, spent) in sorted(context["branch_yield"].items()):
            rate = (100.0 * found / spent) if spent else 0.0
            lines.append(f"  {branch:<10} {rate:5.2f} new per 100 judged "
                         f"({found} found in {spent} judgments)")
        extra.append("HOW EACH BRANCH HAS PAID OFF SO FAR IN THIS CAMPAIGN:\n"
                     + "\n".join(lines)
                     + "\nYou choose the branch for each query. Spend where it pays.\n")
    if context.get("progress"):
        pr = context["progress"]
        extra.append(f"PROGRESS: {pr['found']} relevant {w['docs']} found so far. "
                     f"{pr['budget_left']} of {pr['budget']} judgments remain.\n")
    if context.get("free_branch"):
        # The shared prompt says "Spread them across branches", which nudges towards
        # using all three. Supersede it so the model can concentrate or drop one.
        extra.append("BRANCH MIX IS YOURS. Ignore any earlier suggestion to spread "
                     "queries across branches: use whatever mix the yields above "
                     "justify, including none of a branch.")
    elif context.get("branch_quota"):
        quota = context["branch_quota"]
        want = ", ".join(f"{c} for {b}" for b, c in quota.items() if c)
        extra.append(f"Use exactly this branch mix: {want}.")
    if not extra:
        return base
    return base + "\n\n" + "\n".join(extra)


class TrqaBreeder(LLMBreeder):
    """LLMBreeder with TRQA's prompts. Only `prompt_for` differs."""

    def prompt_for(self, context, n):
        if context.get("gen0"):
            return build_gen0_prompt(context, self.words)
        return build_breed_prompt(context, n, self.words)


def make_trqa_breeder(cfg, cost, stub=False):
    if stub:
        return StubBreeder()
    return TrqaBreeder(cfg["breeder_model"], cost, words=cfg.get("corpus") or {})


class TrqaEvolutionRun(EvolutionRun):
    """The shared loop, with the elite tiebreak fixed and two extra prompt signals.

    **The bug.** `select_elites()` already drops queries that spent nothing, with a
    comment saying an exhausted query "would win its branch on the tiebreak and hold
    the slot forever". The zero-YIELD case slips past that guard: a query that still
    has unjudged results to offer does spend judgments, so it stays live, but if it
    finds nothing its fitness is 0. When a whole branch ties at 0 the sort falls
    through to `q.query_id` ascending -- and `g0-` sorts before `g1`, `g2`. In a
    zero-fitness tie the oldest query always wins, so generation-0 queries are
    effectively immortal.

    Measured across the 20 bake-off campaigns: of 69 generations that found nothing
    at all, **86% still had a generation-0 query holding an elite slot**. It is a
    strong candidate for the 31.6% of budget spent after the last productive
    generation.

    **The fix.** When fitness ties, prefer the younger query, so a slot can turn
    over. Same intent as the existing `live` filter, extended from "spent nothing"
    to "found nothing". Deliberately a tiebreak and not a cull: a query that found
    nothing this generation is not necessarily exhausted -- next generation it
    offers its next unjudged results -- so it keeps its slot when nothing younger
    is tied with it.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._branch_stats = {}
        self._budget = self.judge.budget if hasattr(self.judge, "budget") else None
        # fuse_population="archive": every query ever alive keeps its vote. A query's
        # ranking never changes (the index is static), so it is searched once at birth
        # and cached here -- which makes the archive CHEAPER than re-searching the live
        # population every generation, not more expensive.
        self._archive = {}

    # -- fused judgment allocation (config: fuse_population) ----------------

    def run_population(self, population, generation, results):
        """Judge the population's CONSENSUS ranking instead of each query's own top-k.

        Why. The default spends the generation's allowance round-robin: every query
        judges its own top `judge_depth` unjudged entities. An entity that four of
        the six queries all rank highly therefore gets no more priority than one a
        single query likes. RRF does the opposite -- it fuses two rankings and
        judges the agreement -- and that is exactly where we still lose: at k=100,
        which is generation 0 before any breeding, RRF scores 0.3940 against our
        0.3336, with *two* rankings against our six. From k=200 on we are level, so
        the remaining deficit is entirely an allocation problem at the opening, not
        a breeding problem.

        What this does. Fuse every query's entity ranking (RRF, k0=60), then judge
        the top unjudged entities of the fused list, spending the same total
        allowance the round-robin would have spent (`judge_depth` x population).

        Credit assignment. Fitness is new finds per judgment spent *per query*, and
        a fused list has no natural owner, so each judgment is credited to the query
        that ranked that entity highest. Elite selection and novelty fitness keep
        working unchanged; a query earns credit for reaching something first, which
        is what they were measuring anyway.

        `fuse_population`: false (default) | "gen0" | "all" | "archive".

        "archive" fuses every query the campaign has EVER written, not just the
        twelve currently alive. A campaign writes a median of 74 and fuses 12;
        `select_elites` drops the rest and their votes leave the consensus for good.
        It drops them on `novelty` fitness -- new entities found per judgment --
        which collapses 6.89% to 0.59% by generation 5. That collapse is judgment
        ORDER, not query quality: counting rediscovered entities, true precision is
        flat at 12-17% and generation 1+ beats generation 0. Replayed offline over
        50 campaigns this is worth +2.47 to +4.31 over the live population
        (eval/RESULTS_trqa_archive_fusion.md); this is the online form of it.

        Voting is decoupled from survival. `select_elites` is untouched and still
        chooses which queries BREED; the archive only decides where judgments go.
        Archived queries are not in `population`, so they can never be selected as
        elites, but they do get a `results` entry so that credit for an entity only
        they reached has somewhere to land.
        """
        mode = self.cfg.get("fuse_population")
        if not mode or (mode == "gen0" and generation != 0):
            return super().run_population(population, generation, results)

        depth = self.cfg["judge_depth"]
        owner, best_rank = {}, {}
        score = collections.defaultdict(float)
        votes = collections.Counter()

        def blank(query):
            return {"query_id": query.query_id, "branch": query.branch,
                    "query": query.text, "generation": generation,
                    "origin": query.origin, "parents": query.parents,
                    "judgments_spent": 0, "new_found": 0, "found_ids": [],
                    "hits": 0, "filings_reached": 0, "examined": 0,
                    "rediscovered": 0}

        def contribute(query_id, ranks):
            for filing_id, rank in ranks.items():
                score[filing_id] += 1.0 / (RRF_K + rank)
                votes[filing_id] += 1
                if rank < best_rank.get(filing_id, float("inf")):
                    best_rank[filing_id] = rank
                    owner[filing_id] = query_id

        for query in population:
            result = blank(query)
            results[query.query_id] = result
            hits = self.engine.search(query.branch, query.text, self.cfg["search_k"])
            result["hits"] = len(hits)
            ranks = first_rank_per_filing(hits)
            result["filings_reached"] = len(ranks)
            if mode == "archive":
                self._archive[query.query_id] = (query, ranks, len(hits))
            if not hits:
                continue
            self._observe(hits, query.query_id, generation)
            top_all = list(ranks)[:depth]
            result["examined"] = len(top_all)
            result["rediscovered"] = sum(
                1 for f in top_all if self.ledger.state(f) == FOUND)
            contribute(query.query_id, ranks)

        if mode == "archive":
            live = {q.query_id for q in population}
            for qid, (query, ranks, n_hits) in self._archive.items():
                if qid in live or not ranks:
                    continue                 # cached: no re-search, no re-observe
                result = blank(query)
                results[qid] = result
                result["hits"] = n_hits
                result["filings_reached"] = len(ranks)
                top_all = list(ranks)[:depth]
                result["examined"] = len(top_all)
                result["rediscovered"] = sum(
                    1 for f in top_all if self.ledger.state(f) == FOUND)
                contribute(qid, ranks)

        allowance = self._allowance(generation, len(population))
        fused = sorted(score, key=lambda f: -score[f])

        # min_votes: judge entities several queries agree on before any the rest.
        #
        # Measured over 44,000 judgments, how many queries reached an entity predicts
        # relevance almost perfectly: 1 vote 0.05%, 2 0.36%, 3 0.93%, 4 2.13%,
        # 5 6.45%, 6 11.13%, 7 17.00%. Yet 39.3% of search judgments still went to
        # entities with <=2 votes, paying 0.20%, against 8.07% for >=5.
        #
        # Consensus scoring alone does not fix that, because RRF score is not vote
        # count: a 2-vote entity at ranks 1 and 2 scores 1/61 + 1/62 = 0.033 and
        # outranks a 5-vote entity sitting near rank 100 at 5/160 = 0.031.
        #
        # The fallback is deliberate. Requiring agreement can starve a generation --
        # if too few entities qualify we would simply stop spending -- so qualifying
        # entities go first in fused order and the remainder follow, still in fused
        # order. Nothing is skipped, only reordered.
        need = int(self.cfg.get("min_votes") or 0)
        if need > 1:
            fused.sort(key=lambda f: (votes[f] < need, -score[f]))
        # adaptive_gen0: generation 0 ends on EVIDENCE, not on a number.
        #
        # eval/RESULTS_trqa_starvation.md: a fixed cheap generation 0 hands 22% of
        # campaigns zero positives and the breeder writes generation 1 blind. A rule
        # that stops at k positives cannot do that -- if they never arrive it spends
        # the full cap, which is exactly today's behaviour. It reads judgment
        # OUTCOMES, which the ledger already exposes to the loop, never the key for
        # an entity it has not paid to judge.
        adapt = self.cfg.get("adaptive_gen0") or {}
        need_k = int(adapt.get("k") or 0) if generation == 0 else 0
        floor = int(adapt.get("c") or 0) * len(population)
        found_at_start = len(self.ledger.found())

        spent = 0
        for filing_id in fused:
            if spent >= allowance:
                break
            if (need_k and spent >= floor
                    and len(self.ledger.found()) - found_at_start >= need_k):
                break
            # judged means FOUND or REJECTED; the other states are not yet spent
            if self.ledger.state(filing_id) in (FOUND, REJECTED):
                continue
            self._judge_all([filing_id], owner[filing_id], generation, "search",
                            results[owner[filing_id]])
            spent += 1
        return results

    def _allowance(self, generation, size):
        """How many judgments this generation may spend.

        Default is judge_depth x population, flat for every generation. Measured on
        a budget-1,000 consensus run, that is clearly the wrong shape -- hit rate by
        generation and position band:

                     1-50   51-100  101-150
              gen 0  8.80%   5.60%   3.20%
              gen 1  4.90%   1.90%   1.80%
              gen 2  1.20%   1.20%   1.00%
              gen 3  0.70%   0.80%   0.50%
              gen 4+ under 1% everywhere

        Generation 0 pays 7x generation 2, and even its 101-150 band beats anything
        from generation 2 on. But the marginal comparison cuts both ways: gen 0's
        101-150 band (3.20%) is worth LESS than re-breeding into gen 1's head
        (4.90%), while gen 1's tail (1.80%) is worth MORE than gen 2's head (1.20%).
        So generation 0 is currently run too deep and generations 1-2 too shallow,
        and no single judge_depth can be right for both.

        `generation_allowance` is a list indexed by generation; the last entry
        repeats. The extrapolation this encodes -- that gen 1-2 keep paying past 150
        -- is itself untested, since every run so far capped at 150.
        """
        adapt = self.cfg.get("adaptive_gen0")
        if adapt:
            # Generation 0 gets a CAP, not an allowance: the spend loop stops it
            # early once k positives have arrived. Later generations divide whatever
            # is actually left by a fixed shape, recomputed every generation so the
            # amplify step and an early generation-0 stop are both absorbed.
            if generation == 0:
                return int(adapt.get("cap") or 100)
            # Never return 0. The loop only stops when a judgment raises
            # BudgetExhausted; an allowance of 0 spends nothing, raises nothing, and
            # the campaign runs out its max_generations breeding for free -- 33
            # extra paid calls per campaign, caught in the stub smoke.
            w = adapt.get("backload") or []
            i = generation - 1
            if i < len(w):
                return max(1, int(round(self.judge.remaining * w[i] / sum(w[i:]))))
            return max(1, self.judge.remaining)

        sched = self.cfg.get("generation_allowance")
        if not sched:
            return self.cfg["judge_depth"] * size
        return int(sched[min(generation, len(sched) - 1)])

    def select_elites(self, population, results):
        if not self.cfg.get("elite_tiebreak_recent"):
            return super().select_elites(population, results)
        keep = self.cfg.get("elites_per_branch", 1)
        by_branch = {}
        for query in population:
            key = ("_all" if self.cfg.get("elite_mode", "per_branch") == "global"
                   else query.branch)
            by_branch.setdefault(key, []).append(query)
        elites = []
        for branch in sorted(by_branch):
            live = [q for q in by_branch[branch]
                    if results[q.query_id]["judgments_spent"] > 0]
            ranked = sorted(
                live,
                key=lambda q: (-self.fitness(results[q.query_id]),
                               -results[q.query_id]["new_found"],
                               -getattr(q, "born", 0),          # younger first on a tie
                               q.query_id))
            elites.extend(ranked[:keep])
        if self.cfg.get("keep_productive"):
            elites += self._productive(population, results, elites)
        elite_ids = {q.query_id for q in elites}
        return elites, [q for q in population if q.query_id not in elite_ids]

    def build_context(self, elites, dropped, results, found_this_gen):
        context = super().build_context(elites, dropped, results, found_this_gen)
        if self.cfg.get("free_branch_choice"):
            context["free_branch"] = True
        if self.cfg.get("explain_mechanism"):
            context["explain_mechanism"] = True
            context["fused"] = bool(self.cfg.get("fuse_population"))
        if not self.cfg.get("prompt_progress"):
            return context
        for q in list(elites) + list(dropped):
            r = results.get(q.query_id)
            if not r:
                continue
            stat = self._branch_stats.setdefault(q.branch, [0, 0])
            stat[0] += r["new_found"]
            stat[1] += r["judgments_spent"]
        if self._branch_stats:
            context["branch_yield"] = {b: tuple(v) for b, v in self._branch_stats.items()}
        budget = self._budget if self._budget is not None else self.judge.used
        context["progress"] = {"found": len(self.ledger.found()),
                               "budget_left": max(budget - self.judge.used, 0),
                               "budget": budget}
        return context
