// Endterm deck, told as one story in five acts: midterm recap -> new datasets ->
// evolving the loop -> the rewriter -> lessons. Academic defaults: white slides,
// navy + blue + one alert colour, Arial, action titles, one exhibit per slide,
// a progress bar of acts on every content slide, references, appendix.
const pptxgen = require("pptxgenjs");
const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");

const OUT = process.argv[2] || "endterm.pptx";
const THEME = {
  name: "PokeSearch Endterm",
  headFontFace: "Arial",
  bodyFontFace: "Arial",
  colors: {
    dk1: "1A1A1A", lt1: "FFFFFF", dk2: "1F4E79", lt2: "EEF3F8",
    accent1: "2E75B6", accent2: "C55A11", accent3: "7F7F7F", accent4: "BDD7EE",
    accent5: "A6A6A6", accent6: "1F4E79", hlink: "2E75B6", folHlink: "1F4E79",
  },
};
const HEX = { navy: "1F4E79", blue: "2E75B6", orange: "C55A11", grey: "7F7F7F", light: "BDD7EE", ink: "1A1A1A", tint: "EEF3F8" };

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "PokéSearch endterm";
pres.author = "Abhishek Sharma, Arnav Anurag Agarwal, Siddharth Barjatya";
const C = pres.SchemeColor;
const W = 13.333, M = 0.6;
const ACTS = ["Midterm", "New datasets", "Evolving the loop", "The rewriter", "Lessons"];

// ---------- layouts ----------
pres.defineSlideMaster({
  title: "TITLE",
  background: { color: C.background1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 2.0, w: W - 2 * M, h: 1.5,
      fontSize: 40, bold: true, color: C.text2, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: M, y: 3.65, w: W - 2 * M, h: 0.8,
      fontSize: 24, color: C.text1, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.background1 },
  margin: [0.4, M, 0.7, M],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.62, w: W - 2 * M, h: 1.0,
      fontSize: 26, bold: true, color: C.text2, valign: "top", align: "left", margin: 0 }, text: "" } },
    { text: { text: "PokéSearch · CS 839 endterm", options: { x: M, y: 7.0, w: 6, h: 0.3,
      fontSize: 12, color: C.accent3, margin: 0, isTextBox: true } } },
  ],
  slideNumber: { x: W - M - 0.6, y: 7.0, w: 0.6, h: 0.3, fontSize: 12, color: HEX.grey, align: "right" },
});

// ---------- helpers ----------
const TOP = 1.8;
const LEFT = { x: M, y: TOP, w: 7.2, h: 4.75 };              // exhibit
const RIGHT = { x: 8.15, y: TOP, w: W - 8.15 - M, h: 4.75 };  // interpretation

function progress(s, act) {
  // Where we are in the story: the current act in navy bold, the rest muted.
  const runs = [];
  ACTS.forEach((a, i) => {
    if (i) runs.push({ text: "   ›   ", options: { color: HEX.grey } });
    runs.push({ text: `${i + 1}  ${a}`, options: i === act ? { bold: true, color: HEX.navy } : { color: HEX.grey } });
  });
  s.addText(runs, { x: M, y: 0.18, w: W - 2 * M, h: 0.32, fontSize: 13, margin: 0, valign: "middle",
    isTextBox: true, objectName: "progress" });
}
const declared = new Set();
function content(act, title, notes) {
  const section = act === null ? "Appendix" : ACTS[act];
  if (!declared.has(section)) { pres.addSection({ title: section }); declared.add(section); }
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  if (act !== null) progress(s, act);
  s.addText(title, { placeholder: "title" });
  s.addNotes(notes);
  return s;
}
function bullets(s, items, box, size = 20) {
  s.addText(items.map((t, i) => {
    const r = typeof t === "string" ? { text: t } : t;
    return { text: r.text, options: { bullet: true, breakLine: i < items.length - 1,
      bold: !!r.bold, color: r.color || C.text1, paraSpaceAfter: 12 } };
  }), { ...box, fontSize: size, valign: "top", margin: 0, isTextBox: true, objectName: "bullets" });
}
function source(s, text) {
  s.addText(text, { x: M, y: 6.55, w: W - 2 * M, h: 0.4, fontSize: 12, color: C.accent3,
    margin: 0, valign: "bottom", isTextBox: true, objectName: "source" });
}
const head = (t) => ({ text: t, options: { bold: true, color: HEX.navy, fontSize: 18 } });
const TABLE = { fontSize: 18, color: HEX.ink, fontFace: "Arial", border: { type: "solid", pt: 0.75, color: "D9D9D9" },
  valign: "middle", margin: 0.08 };
const AXIS = {
  catAxisLabelColor: HEX.ink, valAxisLabelColor: HEX.grey, catAxisLabelFontSize: 16,
  valAxisLabelFontSize: 14, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
  dataLabelFontFace: "+mn-lt", dataLabelFontSize: 18, dataLabelColor: HEX.ink,
  valGridLine: { color: "D9D9D9", size: 0.5 }, catGridLine: { style: "none" },
  titleFontFace: "+mn-lt", titleFontSize: 16, titleColor: HEX.grey,
};
function card(s, x, y, w, h, heading, items, headColor = HEX.navy, size = 18) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08,
    fill: { color: HEX.tint }, line: { color: HEX.tint }, objectName: "card " + heading });
  s.addText([{ text: heading, options: { bold: true, color: headColor, breakLine: true, paraSpaceAfter: 8, fontSize: size + 2 } },
    ...items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1, paraSpaceAfter: 6 } }))],
  { x: x + 0.2, y: y + 0.15, w: w - 0.4, h: h - 0.3, fontSize: size, color: C.text1, valign: "top", margin: 0, isTextBox: true });
}

// =========================================================================
// 1  Title
pres.addSection({ title: ACTS[0] }); declared.add(ACTS[0]);
{
  const s = pres.addSlide({ masterName: "TITLE", sectionTitle: ACTS[0] });
  s.addText("PokéSearch: what drives recall when every match counts", { placeholder: "title" });
  s.addText("Evolutionary search for \"find all\" queries · endterm", { placeholder: "body" });
  s.addText("Abhishek Sharma · Arnav Anurag Agarwal · Siddharth Barjatya", {
    x: M, y: 5.2, w: W - 2 * M, h: 0.45, fontSize: 20, color: C.text1, margin: 0, isTextBox: true });
  s.addText("CS 839 · Next Generation Systems · University of Wisconsin-Madison · December 2026", {
    x: M, y: 5.7, w: W - 2 * M, h: 0.4, fontSize: 16, color: C.accent3, margin: 0, isTextBox: true });
  s.addNotes("15 s. Same project and title as the midterm. Today is the story of what happened after it, in five steps: the progress bar at the top of every slide shows where we are.");
}

// =========================================================================
// ACT 1: MIDTERM RECAP
// 2  Recap
{
  const s = content(0, "At the midterm, evolution beat every static baseline on one SEC question",
    "1 min. Recap, fast: they saw it. Find-all queries need every matching document, and every miss is silent. Our loop: an LLM writes a population of queries across exact-phrase, BM25 and embedding search; each query's top results are judged; finds seed more search; queries are scored on new finds and the best survive. On 3,000 SEC filings, one question, 1,000 judgments, Sonnet found 85.9% against 78.3% for the best static baseline, and 9 of 10 runs beat every baseline. And we ended with five things we could not claim yet. The rest of the talk is what we did about them.");
  s.addChart(pres.charts.BAR, [{ name: "Recall at 1,000 judgments", labels: [
      "Exact phrase", "Embeddings", "BM25", "Hybrid (RRF)", "PokéSearch, Haiku", "PokéSearch, Sonnet"],
    values: [7.8, 74.4, 78.3, 78.3, 82.9, 85.9] }], {
    ...LEFT, barDir: "bar", chartColors: [HEX.light, HEX.light, HEX.light, HEX.light, HEX.navy, HEX.navy],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", valAxisMinVal: 0, valAxisMaxVal: 100,
    valAxisMajorUnit: 20, showTitle: true, title: "Midterm: SEC recall (%) at 1,000 judgments", showLegend: false, ...AXIS });
  bullets(s, [
    "One question, 3,000 SEC filings, 1,000 judgments",
    "9 of 10 runs beat every static baseline",
    { text: "Five open limits: scale, silver labels, machinery vs. model, a perfect judge, no stopping signal", bold: true, color: C.text2 },
  ], RIGHT);
  source(s, "Source: our midterm deck, slides 7 and 10 (5 November 2026).");
}

// =========================================================================
// ACT 2: NEW DATASETS
// 3  The search for datasets
{
  const s = content(1, "We needed collections with complete answer keys, and most candidates failed that test",
    "1 min. Two midterm limits, scale and silver labels, are a data problem, so after the midterm we went looking for collections. A find-all collection needs the complete set of relevant documents per question, or recall cannot be measured. Most candidates failed: too sparse, synthetic, judged only on the top 5 to 15 pooled results, as TREC-COVID was, or cross-language. Two passed. TRQA, a benchmark built for exactly our problem. And PubMed: NLM's indexers tag every MEDLINE abstract with MeSH subject headings, so an answer key costs nothing. We even found the TREC-COVID flaw inside our own first MeSH key, narrower headings left out, and fixing it grew the antibacterials answer set from 1,225 to 1,841.");
  card(s, M, TOP, 5.6, 2.7, "Rejected", [
    "BRIGHT, ObliQA, BEIR/TREC-COVID, NeuCLIR",
    "Too sparse, synthetic, pooled to depth 5-15 (TREC-COVID), or cross-language",
  ], HEX.grey);
  card(s, 6.5, TOP, W - 6.5 - M, 2.7, "Chosen", [
    "TRQA: a find-all benchmark, 50 held-out questions",
    "PubMed: answer key from NLM's MeSH indexing, at $0",
    "SEC: kept from the midterm",
  ]);
  s.addText("We fixed the same pooling flaw in our own MeSH key: antibacterials 1,225 → 1,841 relevant.", {
    x: M, y: TOP + 3.0, w: W - 2 * M, h: 0.5, fontSize: 20, color: C.text1, margin: 0, isTextBox: true });
  source(s, "TRQA: arXiv:2603.18516 (SIGIR 2026). MeSH: U.S. National Library of Medicine.");
}

// 4  Collections
{
  const s = content(1, "61 questions over three collections, with answer densities from 0.005% to 4.3%",
    "45 s. The result: 61 questions instead of one. Densities span an 860-fold range, from TRQA's handful of answers per question to SEC's 4.3%. Same rules everywhere: one judgment is one document read by the judge, and recall is measured against the full key.");
  s.addTable([
    [head("Collection"), head("Documents"), head("Questions"), head("Answer density"), head("Budget (judgments)"), head("Labels")],
    ["TRQA", "Entities (≈6.9 passages each)", "50", "0.005%", "1,000", "Benchmark qrels"],
    ["PubMed", "72,297 abstracts", "10", "0.6-2.8%", "4,000", "MeSH indexing (NLM)"],
    ["SEC", "3,000 10-K filings", "1", "4.3%", "1,000", "LLM answer key"],
  ], { ...TABLE, x: M, y: TOP + 0.1, w: W - 2 * M, colW: [1.5, 3.1, 1.5, 1.9, 2.1, 2.033], rowH: 0.75 });
  s.addText("Same rule everywhere: one judgment = one document read by an oracle judge; recall against the full answer key.", {
    x: M, y: 5.3, w: W - 2 * M, h: 0.8, fontSize: 20, color: C.text1, margin: 0, isTextBox: true });
  source(s, "SEC filings: EDGAR-CORPUS (Loukas et al., 2021). SEC labels are still the midterm's LLM answer key.");
}

// 5  Iterating beats static
{
  const s = content(1, "On all three collections, iterating beats static retrieval",
    "1 min. First check at scale: does the midterm result hold? Yes. Gain over static RRF, the same first queries fused once and judged top-down. TRQA +9.57 at 400 of 1,000 entities over 50 questions, p 0.0006; at the full 1,000 it is +5.61, p 0.087. PubMed +10.9 at 4,000, ahead in all 30 question-seed pairs. SEC +3.9 at 1,000, 8 of 10 seeds. So the question for the rest of the term was how to iterate.");
  s.addChart(pres.charts.BAR, [{ name: "Recall gain over RRF", labels: [
      "TRQA\n@400 of 1,000", "PubMed\n@4,000", "SEC\n@1,000"], values: [9.57, 10.9, 3.9] }], {
    ...LEFT, barDir: "col", chartColors: [HEX.navy], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "+0.0", valAxisMinVal: 0, valAxisMaxVal: 14, valAxisMajorUnit: 2,
    showTitle: true, title: "Recall points over static RRF", showLegend: false, ...AXIS });
  bullets(s, [
    "TRQA: 50 questions, p = 0.0006",
    "PubMed: [+7.4, +14.6], 30 of 30 pairs, p = 0.002",
    "SEC: [+1.9, +5.8], 8 of 10 seeds, p = 0.014",
    { text: "The open question became how to iterate", bold: true, color: C.text2 },
  ], RIGHT);
  source(s, "RRF: Cormack, Clarke and Büttcher (2009). Intervals: paired bootstrap; p: exact sign-flip test.");
}

// =========================================================================
// ACT 3: EVOLVING THE LOOP
// 6  Scoreboard
{
  const s = content(2, "We tried 17 changes to the loop; most did nothing, and most of the wins changed what gets judged",
    "1.5 min. Then we went to work on the loop itself, on all three collections. Seventeen changes. The left column is what helped: a stronger breeder model, and four changes to which documents get judged: fusing the population's rankings, fusing only for the first 500 judgments, a bigger population with a fixed budget per generation, and archive fusion. The middle column did nothing, and it holds most of the evolutionary machinery: novelty fitness, survivors, population size on PubMed, history in the prompt, immigrants. The right column hurt. The pattern we noticed: what moved recall was the allocation of judgments, not the evolution.");
  const col = (x, w, heading, color, items) => card(s, x, TOP, w, 4.55, heading, items, color, 16);
  const cw = (W - 2 * M - 0.5) / 3;
  col(M, cw, "Helped (6)", HEX.navy, [
    "Sonnet breeder (TRQA, 12-1)",
    "Fusing the population's rankings (TRQA)",
    "Fused opening, first 500 (PubMed, +1.5)",
    "Population 12 + fixed schedule (TRQA, 14-0)",
    "Archive fusion (TRQA, SEC)",
    "Scoring entities by fused passages (TRQA, +4.6)",
  ]);
  col(M + cw + 0.25, cw, "No effect (8)", HEX.grey, [
    "Novelty fitness off",
    "No survivors",
    "Population 12 (PubMed)",
    "History in the prompt (twice)",
    "Random immigrants (TRQA)",
    "Adaptive generation 0 (TRQA)",
    "Question seeding, elite tiebreak (TRQA)",
  ]);
  col(M + 2 * (cw + 0.25), cw, "Hurt (3)", HEX.orange, [
    "Judging fresh queries deeper (PubMed)",
    "Rethink on stall (PubMed)",
    "Random sampling of the pool (TRQA)",
  ]);
  source(s, "Each change against the default loop at equal budget. Details in LANE_C.md and eval/RESULTS_endterm_stage1.md.");
}

// 7  The clue
{
  const s = content(2, "On TRQA and SEC the first queries already reach the answers, so judging order matters most",
    "1 min. Why would allocation matter more than evolution? Look at where evolution's extra finds come from. On TRQA and SEC, the generation-0 queries already retrieve about 98% of the answers somewhere in their top 2,000. Nearly every extra find evolution makes over static fusion was already in that reach, just ranked too low: 99% on TRQA, 95% on SEC. Breeding was mostly re-ranking. PubMed is different, and we come back to it: only 21%.");
  s.addChart(pres.charts.BAR, [{ name: "Extra finds already in reach", labels: ["TRQA", "SEC", "PubMed"], values: [99, 95, 21] }], {
    ...LEFT, barDir: "col", chartColors: [HEX.navy, HEX.navy, HEX.orange], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0\"%\"", valAxisMinVal: 0, valAxisMaxVal: 100, valAxisMajorUnit: 20,
    showTitle: true, title: "Evolution's extra finds already in generation 0's reach (%)", showLegend: false, ...AXIS });
  bullets(s, [
    "Generation 0 reaches 97.8% (TRQA) and 98% (SEC) of the answers",
    "Breeding mostly re-ranked documents already in reach",
    { text: "So the lever is the order of judging", bold: true, color: C.text2 },
  ], RIGHT);
  source(s, "Reach: share of the answer set in some generation-0 query's top 2,000. Extra finds: relevant documents evolution found that static RRF did not.");
}

// 8  Archive fusion
{
  const s = content(2, "Archive fusion, letting every query vote, became our best change to the loop",
    "1.5 min. A TRQA run writes a median of 74 queries and lets only the 12 alive at a time vote on what gets judged. Archive fusion lets every query ever written vote, from results already retrieved, so it costs no API calls. TRQA, 50 campaigns: +12.3 at 100 entities, +2.7 at 1,000; that is a replay, and a live run on 10 campaigns held the direction. SEC, live: +10.1 at 100 over all 10 seeds, +1.6 at 1,000. With Sonnet it reaches 87.3% on SEC, our best SEC number, against 85.9% for the midterm's Sonnet. A control rules out 'just more queries': appendix A1.");
  s.addChart(pres.charts.BAR, [
    { name: "Evolution", labels: ["100", "400", "1,000"], values: [35.12, 68.83, 86.33] },
    { name: "Evolution + archive fusion", labels: ["100", "400", "1,000"], values: [47.39, 76.10, 89.02] }], {
    ...LEFT, barDir: "col", barGrouping: "clustered", chartColors: [HEX.light, HEX.navy], showValue: true,
    dataLabelPosition: "outEnd", dataLabelFormatCode: "0", valAxisMinVal: 0, valAxisMaxVal: 100, valAxisMajorUnit: 20,
    showTitle: true, title: "TRQA recall (%) by judgments spent, 50 campaigns (replay)", showLegend: true,
    legendPos: "b", legendFontSize: 16, legendFontFace: "+mn-lt", ...AXIS });
  bullets(s, [
    "~74 queries written, 12 vote; now all vote, at no API cost",
    "TRQA: +12.3 at 100, +2.7 at 1,000",
    "SEC live: +10.1 at 100, +1.6 at 1,000",
    { text: "SEC with Sonnet: 87.3%, vs. 85.9% at the midterm", bold: true, color: C.text2 },
  ], RIGHT);
  source(s, "TRQA: replay over 50 campaigns; live check on 10 held the direction. SEC: 10 seeds (Haiku), 5 seeds (Sonnet).");
}

// =========================================================================
// ACT 4: THE REWRITER
// 9  The baseline we promised
{
  const s = content(3, "The baseline we promised at the midterm matched the loop, and beat it on PubMed",
    "1 min. Meanwhile Lane A built the baseline we promised in November: same everything, minus the evolution. One LLM call per round writes three queries from the full history of what every past query found. No population, no fitness, no survivors; same search and amplify; same number of LLM calls. Result: on PubMed it beat our loop by 2.1 points, p 0.004 over 10 questions. On SEC and TRQA, a tie. Together with the scoreboard, that told us the machinery was not where the recall came from.");
  const box = (x, y, w, label, removed) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 0.55, rectRadius: 0.08,
      fill: { color: removed ? "FFFFFF" : HEX.light }, line: { color: removed ? HEX.grey : HEX.blue, width: 1, dashType: removed ? "dash" : "solid" },
      objectName: "step " + label });
    s.addText(label, { x, y, w, h: 0.55, fontSize: 18, align: "center", valign: "middle", margin: 0,
      color: removed ? HEX.grey : HEX.ink, strike: removed ? "sngStrike" : undefined, isTextBox: true });
  };
  s.addText("Evolutionary loop", { x: M, y: TOP, w: 3.5, h: 0.4, fontSize: 18, bold: true, color: C.text2, margin: 0, isTextBox: true });
  ["Breed a population", "Search", "Amplify", "Score novelty", "Select survivors"]
    .forEach((t, i) => box(M, TOP + 0.5 + i * 0.68, 3.5, t, i === 0 || i >= 3));
  s.addText("Rewriter (Lane A)", { x: 4.4, y: TOP, w: 3.4, h: 0.4, fontSize: 18, bold: true, color: C.text2, margin: 0, isTextBox: true });
  ["1 call → 3 queries, full history", "Search", "Amplify"].forEach((t, i) => box(4.4, TOP + 0.5 + i * 0.68, 3.4, t, false));
  s.addText("Matched: first queries, seeds, budget, model, LLM calls", {
    x: 4.4, y: TOP + 2.65, w: 3.4, h: 0.8, fontSize: 16, color: C.text1, margin: 0, isTextBox: true });
  bullets(s, [
    { text: "PubMed: +2.1 [+0.8, +3.5], p = 0.004", bold: true, color: HEX.orange },
    "SEC: +0.6 [-2.7, +4.0], a tie",
    "TRQA: a tie at every budget (25 campaigns)",
  ], { x: 8.3, y: TOP, w: W - 8.3 - M, h: 3.5 });
  s.addText("\"It is the one experiment that decides whether any of this machinery earns its keep.\" (midterm, slide 11)", {
    x: M, y: 5.6, w: W - 2 * M, h: 0.6, fontSize: 18, italic: true, color: C.text2, margin: 0, isTextBox: true });
  source(s, "Rewriter minus evolution at the full budget. PubMed: 10 questions x 3 seeds (Haiku); SEC: 10 seeds; TRQA: 25 campaigns.");
}

// 10  Better queries
{
  const s = content(3, "Given the same judging order, the rewriter's queries find more",
    "1 min. Why does it win on PubMed? Take every query each arm wrote, fuse each set the same way and judge top-down. Allocation is now identical, so what is left is the queries. The rewriter's are better: on PubMed the gap grows from 1.4 points at 250 judgments to 5.1 at 2,000, and is 4.0 at 4,000, p 0.002, 27 of 30 pairs. Abhishek found the same on TRQA independently: +6.13 at 400. Writing from the full history, instead of mutating survivors, reaches parts of the answer set the population never gets to. The next slide shows what that looks like.");
  s.addChart(pres.charts.BAR, [{ name: "Rewriter's queries minus evolution's", labels: ["250", "500", "1,000", "2,000", "4,000"],
    values: [1.4, 2.1, 3.8, 5.1, 4.0] }], {
    ...LEFT, barDir: "col", chartColors: [HEX.navy], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "+0.0", valAxisMinVal: 0, valAxisMaxVal: 6, valAxisMajorUnit: 1,
    showTitle: true, title: "PubMed: recall points, rewriter's queries minus evolution's, same fusion", showLegend: false, ...AXIS });
  bullets(s, [
    { text: "PubMed: +4.0 at 4,000, p = 0.002, 27 of 30 pairs", bold: true, color: C.text2 },
    "TRQA: +6.13 at 400, p = 0.0042",
    "Same fusion removes allocation; what is left is the queries",
  ], RIGHT);
  source(s, "Every query each run wrote, fused by RRF and judged top-down. PubMed: Haiku, 10 questions x 3 seeds.");
}

// 11  Example
{
  const s = content(3, "On antibacterials, almost every round reached a kind of paper no earlier query had",
    "1.5 min. One run, Sonnet rewriter, the antibacterials question: 1,841 relevant abstracts out of 72,297. Round 0 is the plain words, antibiotics, antibacterial. Then the rewriter moves into drug classes and clinical cure, nanoparticles, tuberculosis regimens, veterinary antibiotics, antibiotic residues in milk and honey. Each of those is a pocket of relevant papers the earlier queries did not touch: the midterm's picture of answers sitting in separate pockets, one per vocabulary. It ends at 1,353 found, 73.5%.");
  const q = (t) => ({ text: t, options: { fontSize: 16 } });
  s.addTable([
    [head("Round"), head("Judged"), head("Found"), head("A query written that round (its new finds)")],
    ["0", "175", "124", q("antibiotics (25)")],
    ["2", "472", "304", q("beta-lactamase carbapenem cephalosporin ... clinical cure pneumonia (40)")],
    ["3", "638", "361", q("silver or zinc oxide nanoparticles exhibit bactericidal effect (19)")],
    ["5", "988", "581", q("tuberculosis rifampicin isoniazid bedaquiline linezolid regimen (47)")],
    ["15", "2,192", "993", q("antimicrobial use in food animals and veterinary antibiotics (17)")],
    ["24", "3,230", "1,191", q("detection of antibiotic residues milk honey chromatography sensor (11)")],
    [{ text: "End", options: { bold: true } }, { text: "4,000", options: { bold: true } },
     { text: "1,353", options: { bold: true, color: HEX.navy } }, { text: "73.5% of 1,841 relevant", options: { bold: true, color: HEX.navy, fontSize: 16 } }],
  ], { ...TABLE, x: M, y: TOP, w: W - 2 * M, colW: [1.1, 1.3, 1.3, 8.433], rowH: 0.56 });
  source(s, "Run pubmed_rw150x3c_sonnet_antibacterials_s2020 (Lane A), 3 queries per call, 26 writer calls. Query text shortened.");
}

// 12  Adopted
{
  const s = content(3, "So we adopted the rewriter, and kept our best evolution idea on top",
    "1 min. So we switched. The rewriter is now the base, and we carried our two allocation wins over to it. With a fused opening, 500 judgments of fused judging and then the plain rewriter, it is our best tested PubMed system on Haiku: +1.7 over evolution at 4,000, p 0.002 over 10 questions. With archive fusion on Sonnet it is the best arm we ran on PubMed, 89.6%. Caveat: 4 questions, one seed, and those four runs also carried a longer prompt history. And on TRQA, archive fusion lifts the rewriter by 3.66 at 600, 6 of 6. The two ideas stack.");
  s.addChart(pres.charts.BAR, [{ name: "PubMed recall at 4,000, Sonnet", labels: [
      "Evolution", "Evolution\n+ archive", "Rewriter", "Rewriter\n+ archive"], values: [86.6, 87.4, 88.3, 89.6] }], {
    ...LEFT, barDir: "col", chartColors: [HEX.light, HEX.light, HEX.light, HEX.navy], showValue: true,
    dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", valAxisMinVal: 80, valAxisMaxVal: 92, valAxisMajorUnit: 2,
    showTitle: true, title: "PubMed recall (%) at 4,000, Sonnet, mean of 4 questions", showLegend: false, ...AXIS });
  bullets(s, [
    { text: "Haiku, 10 questions: rewriter + fused opening is +1.7 over evolution (p = 0.002)", bold: true, color: C.text2 },
    "Sonnet: rewriter + archive is the best PubMed arm, 89.6%",
    "TRQA: archive lifts the rewriter +3.66 at 600 (6-0, p = 0.031)",
  ], RIGHT);
  source(s, "Sonnet arms: seed 2020, 4 questions (direction only, p floor 0.125); rewriter + archive runs also had a longer prompt history.");
}

// =========================================================================
// ACT 5: LESSONS
// 13  Reach
{
  const s = content(4, "Generation-0 reach, not answer density, predicts which lever pays",
    "1.5 min. Putting the three collections side by side. Where generation 0 already reaches the answers, TRQA and SEC, the order of judging is the lever: archive fusion pays most. Where it does not, PubMed, the answers sit in places no first query touched; better queries are the lever, and fusion alone even costs recall late on Haiku. SEC is 860 times denser than TRQA and behaves like it, so density is not the variable. Reach is, and it can be measured after generation 0, before the money is spent.");
  const hl = (t, c = HEX.navy) => ({ text: t, options: { bold: true, color: c } });
  s.addTable([
    [head("Collection"), head("Answer density"), head("Generation-0 reach"), head("Extra finds already in reach"), head("Lever that pays")],
    ["TRQA", "0.005%", hl("97.8%"), "99%", "Judging order (archive +12.3 at 100)"],
    ["SEC", "4.3%", hl("98%"), "95%", "Judging order (archive +10.1 at 100)"],
    ["PubMed", "0.6-2.8%", hl("57-87%", HEX.orange), "21%", "Better queries (rewriter +4.0)"],
  ], { ...TABLE, x: M, y: TOP + 0.1, w: W - 2 * M, colW: [1.5, 1.7, 2.0, 2.2, 4.733], rowH: 0.75 });
  s.addText("SEC is the densest collection and behaves like TRQA, the sparsest.", {
    x: M, y: 5.3, w: W - 2 * M, h: 0.5, fontSize: 20, bold: true, color: C.text2, margin: 0, isTextBox: true });
  source(s, "Reach: share of the answer set in some generation-0 query's top 2,000. Archive fusion on PubMed: −1.5 at 4,000 (Haiku replay), +0.9 (Sonnet live).");
}

// 14  Conclusions
{
  const s = content(4, "Measure reach first: fix allocation when it is high, write better queries when it is low",
    "1 min. Four takeaways. Iterating beats static retrieval on all three collections. Seventeen changes later, the evolutionary machinery was not the gain: a single rewriter matches or beats it. Archive fusion is the largest free lever and works on either generator. And reach tells you which lever to pull. Still open: every number today is oracle-judged, so the next step is an LLM judge on the winning configuration; and there is no stopping rule: on TRQA, 31.6% of judgments came after the last find. Total spend about $59 over three lanes, above the $50 we planned. Leave this slide up for questions.");
  bullets(s, [
    "Iterating beats static retrieval on all three collections",
    "The rewriter matches or beats the evolutionary loop; we adopted it",
    "Archive fusion is the largest lever, costs no API calls, and lifts both",
    { text: "Reach high: fix allocation. Reach low: write better queries", bold: true, color: C.text2 },
  ], { x: M, y: TOP, w: 7.6, h: 4.3 });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 8.65, y: TOP, w: W - 8.65 - M, h: 2.7, rectRadius: 0.08,
    fill: { color: C.background2 }, line: { color: C.background2 }, objectName: "open questions card" });
  s.addText([
    { text: "Still open", options: { bold: true, color: C.text2, breakLine: true, paraSpaceAfter: 10 } },
    { text: "An LLM judge: every number here is oracle-judged", options: { bullet: true, breakLine: true, paraSpaceAfter: 8 } },
    { text: "A stopping rule: on TRQA, 31.6% of judgments come after the last find", options: { bullet: true } },
  ], { x: 8.85, y: TOP + 0.15, w: W - 8.85 - M - 0.2, h: 2.4, fontSize: 18, color: C.text1, valign: "top", margin: 0, isTextBox: true });
  s.addText("Spend: about $59 over three lanes, above our $50 plan", {
    x: 8.65, y: TOP + 2.9, w: W - 8.65 - M, h: 0.6, fontSize: 16, color: C.text1, margin: 0, isTextBox: true });
  s.addText("github.com/abhishek022k/Evolutionary-Search-for-Find-All-Agent-Queries", {
    x: M, y: 6.25, w: W - 2 * M, h: 0.35, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
    hyperlink: { url: "https://github.com/abhishek022k/Evolutionary-Search-for-Find-All-Agent-Queries" } });
}

// 15  References
{
  const s = content(4, "References", "Not presented. For the handout.");
  const refs = [
    "Cormack, G.V., Clarke, C.L.A. and Büttcher, S. Reciprocal rank fusion outperforms Condorcet and individual rank learning methods. SIGIR 2009.",
    "Lehman, J. and Stanley, K.O. Abandoning objectives: evolution through the search for novelty alone. Evolutionary Computation, 2011.",
    "Loukas, L. et al. EDGAR-CORPUS: billions of tokens make the world go round. ECONLP 2021.",
    "Novikov, A. et al. AlphaEvolve: a coding agent for scientific and algorithmic discovery. arXiv:2506.13131, 2025.",
    "Robertson, S. and Zaragoza, H. The probabilistic relevance framework: BM25 and beyond. Found. Trends Inf. Retr., 2009.",
    "TRQA benchmark. arXiv:2603.18516, SIGIR 2026.",
    "U.S. National Library of Medicine. Medical Subject Headings (MeSH), 2025.",
    "Xiao, S. et al. C-Pack: packed resources for general Chinese embeddings (bge-small-en-v1.5). arXiv:2309.07597, 2023.",
  ];
  s.addText(refs.map((t, i) => ({ text: t, options: { breakLine: i < refs.length - 1, paraSpaceAfter: 8 } })), {
    x: M, y: TOP, w: W - 2 * M, h: 4.9, fontSize: 14, color: C.text1, valign: "top", margin: 0, isTextBox: true });
}

// =========================================================================
// APPENDIX
// A1  Static-74 control
{
  const s = content(null, "Appendix A1: evolved queries beat the same number of blind queries by 14 points",
    "Use if asked whether archive fusion is just more queries. Static-74 writes the same number of queries with every judge signal withheld: same model, prompts and call count. Fused identically, evolved queries win by 14.07 at 100, 9-0, p 0.0039, though the blind arm fused more queries, 66.8 vs 61.1. Blind-74 also beats the live loop at 100, 42.2 vs 37.9: the queries were good, the loop's allocation wasted them.");
  s.addChart(pres.charts.BAR, [
    { name: "74 blind queries, fused", labels: ["100", "400", "1,000"], values: [42.24, 74.86, 90.38] },
    { name: "Evolved queries, fused (archive)", labels: ["100", "400", "1,000"], values: [56.32, 82.43, 91.99] }], {
    ...LEFT, barDir: "col", barGrouping: "clustered", chartColors: [HEX.light, HEX.navy], showValue: true,
    dataLabelPosition: "outEnd", dataLabelFormatCode: "0", valAxisMinVal: 0, valAxisMaxVal: 100, valAxisMajorUnit: 20,
    showTitle: true, title: "TRQA recall (%) by judgments spent, 10 campaigns", showLegend: true,
    legendPos: "b", legendFontSize: 16, legendFontFace: "+mn-lt", ...AXIS });
  bullets(s, [
    { text: "+14.07 at 100, 9-0, p = 0.0039", bold: true, color: C.text2 },
    "Blind arm fused more queries (66.8 vs. 61.1)",
    "Blind-74 beats the live loop at 100 (42.2 vs. 37.9)",
  ], RIGHT);
  source(s, "Static-74: same model, prompts and call count as the loop, with every judge-derived signal withheld.");
}
// A2  Replays
{
  const s = content(null, "Appendix A2: free replays overpromised on TRQA and held on PubMed",
    "Use if asked how much the replays can be trusted. TRQA replays let every query vote from the first judgment and modelled no amplify step; two of their promises did not survive live. PubMed replays used only the queries written so far, and matched live twice.");
  s.addTable([
    [head("Change"), head("Replay predicted"), head("Live result")],
    ["TRQA: adaptive generation 0", "+6.15 at 100", { text: "−0.21", options: { bold: true, color: HEX.orange } }],
    ["TRQA: rewriter's queries, same fusion", "+6.13 at 400", { text: "Tie at 1,000", options: { bold: true, color: HEX.orange } }],
    ["PubMed: fusion (Haiku)", "+2.1 at 250, −1.5 at 4,000", { text: "+2.0, −1.6", options: { bold: true, color: HEX.navy } }],
    ["PubMed: archive fusion (Sonnet)", "+0.6 at 4,000", { text: "+0.9", options: { bold: true, color: HEX.navy } }],
  ], { ...TABLE, x: M, y: TOP, w: 7.3, colW: [3.0, 2.3, 2.0], rowH: 0.72 });
  bullets(s, [
    "TRQA replays let every query vote from judgment 1 and skipped amplify",
    "PubMed replays used only the queries written so far",
    { text: "Trust a replay only as far as a live run can match it", bold: true, color: C.text2 },
  ], RIGHT);
  source(s, "Recall points over the comparison arm.");
}
// A3-A7  Q&A
const qa = [
  ["Appendix A3: if the rewriter matches it, why keep the population?",
   ["You don't have to; we adopted the rewriter", "What carried over is allocation: archive fusion lifts the loop and the rewriter alike",
    "TRQA: +3.66 at 600 on the rewriter (6-0, p = 0.031)"]],
  ["Appendix A4: are the TRQA archive numbers live?",
   ["The 50-campaign numbers are a replay", "Live: 10 TRQA campaigns held the direction ($0.88)",
    "SEC is live: +10.1 at 100 over 10 seeds (p = 0.002)"]],
  ["Appendix A5: what about the oracle judge?",
   ["Still open; every recall here is an upper bound", "Planned: an LLM judge on the winning configuration only, reporting believed vs. actual recall",
    "In-loop LLM judging for every run would be ~900,000 calls"]],
  ["Appendix A6: which system should I deploy?",
   ["High reach (TRQA, SEC): evolution + archive fusion, the cheapest arm in the top tier ($0.088 vs. $0.137 per TRQA campaign)",
    "Low reach (PubMed): the rewriter, with a fused opening (+1.7 over evolution, p = 0.002) or archive fusion"]],
  ["Appendix A7: why does the rewriter write better queries?",
   ["It writes from the full history of every query and what it found", "Our reading: evolution breeds from a few survivors, so new queries stay near old ones",
    "On PubMed only 21% of extra finds were in generation 0's reach: new pockets matter"]],
];
qa.forEach(([title, items]) => {
  const s = content(null, title, "Use only if asked.");
  bullets(s, items, { x: M, y: TOP, w: W - 2 * M, h: 4.6 });
});

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
