// Endterm deck. Academic defaults: white slides, navy + blue + one alert colour, Arial,
// action titles, one exhibit per slide, body >= 20 pt, references, Q&A appendix.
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
const HEX = { navy: "1F4E79", blue: "2E75B6", orange: "C55A11", grey: "7F7F7F", light: "BDD7EE", ink: "1A1A1A" };

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "PokéSearch endterm";
pres.author = "Abhishek Sharma, Arnav Anurag Agarwal, Siddharth Barjatya";
const C = pres.SchemeColor;
const W = 13.333, M = 0.6;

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
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.35, w: W - 2 * M, h: 1.05,
      fontSize: 26, bold: true, color: C.text2, valign: "top", align: "left", margin: 0 }, text: "" } },
    { text: { text: "PokéSearch · CS 839 endterm", options: { x: M, y: 7.0, w: 6, h: 0.3,
      fontSize: 12, color: C.accent3, margin: 0, isTextBox: true } } },
  ],
  slideNumber: { x: W - M - 0.6, y: 7.0, w: 0.6, h: 0.3, fontSize: 12, color: HEX.grey, align: "right" },
});

// ---------- helpers ----------
const LEFT = { x: M, y: 1.65, w: 7.2, h: 5.1 };          // exhibit
const RIGHT = { x: 8.15, y: 1.65, w: W - 8.15 - M, h: 5.1 }; // interpretation

function content(section, title, speaker, notes) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  s.addNotes(`${speaker}\n\n${notes}`);
  return s;
}
function bullets(s, items, box, size = 20) {
  s.addText(items.map((t, i) => {
    const runs = typeof t === "string" ? { text: t } : t;
    return { text: runs.text, options: { bullet: true, breakLine: i < items.length - 1,
      bold: !!runs.bold, color: runs.color || C.text1, paraSpaceAfter: 12 } };
  }), { ...box, fontSize: size, valign: "top", margin: 0, isTextBox: true, objectName: "bullets" });
}
function source(s, text) {
  s.addText(text, { x: M, y: 6.55, w: W - 2 * M, h: 0.4, fontSize: 12, color: C.accent3,
    margin: 0, valign: "bottom", isTextBox: true, objectName: "source" });
}
const AXIS = {
  catAxisLabelColor: HEX.ink, valAxisLabelColor: HEX.grey, catAxisLabelFontSize: 16,
  valAxisLabelFontSize: 14, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
  dataLabelFontFace: "+mn-lt", dataLabelFontSize: 18, dataLabelColor: HEX.ink,
  valGridLine: { color: "D9D9D9", size: 0.5 }, catGridLine: { style: "none" },
  titleFontFace: "+mn-lt", titleFontSize: 16, titleColor: HEX.grey,
};

// ---------- 1. title ----------
pres.addSection({ title: "Setup" });
{
  const s = pres.addSlide({ masterName: "TITLE", sectionTitle: "Setup" });
  s.addText("PokéSearch: what drives recall when every match counts", { placeholder: "title" });
  s.addText("Evolutionary search for \"find all\" queries · endterm", { placeholder: "body" });
  s.addText("Abhishek Sharma · Arnav Anurag Agarwal · Siddharth Barjatya", {
    x: M, y: 5.2, w: W - 2 * M, h: 0.45, fontSize: 20, color: C.text1, margin: 0, isTextBox: true });
  s.addText("CS 839 · Next Generation Systems · University of Wisconsin-Madison · December 2026", {
    x: M, y: 5.7, w: W - 2 * M, h: 0.4, fontSize: 16, color: C.accent3, margin: 0, isTextBox: true });
  s.addNotes("Arnav · 15 s\n\nSame project, same title as the midterm. Today: what the five open questions from November turned into.");
}

// ---------- 2. where we were ----------
{
  const s = content("Setup", "In November we listed five claims we could not make, and three are now settled",
    "Arnav · 45 s",
    "This is our own limits slide from the midterm. Scale and silver labels are settled. The third, whether an LLM rewriter would match us, is settled too, against us: it matched, and on PubMed it beat us. We spend most of today on that one. The judge and the stopping rule are still open; we come back to them at the end.");
  const head = (t) => ({ text: t, options: { bold: true, color: HEX.navy, fontSize: 18 } });
  const st = (t, color) => ({ text: t, options: { bold: true, color } });
  s.addTable([
    [head("Midterm limit"), head("Endterm"), head("Status")],
    ["Scale: 1 question, 3,000 filings", "61 questions over 3 collections", st("Settled", HEX.navy)],
    ["Silver labels from one cheap LLM", "PubMed: NLM's MeSH indexing; TRQA: benchmark qrels", st("Settled", HEX.navy)],
    ["Machinery vs. model: a rewriter might match us", "It matched us, and beat us on PubMed", st("Settled, against us", HEX.orange)],
    ["A perfect judge", "Every number here is still oracle-judged", st("Open", HEX.grey)],
    ["No stopping signal", "Still none", st("Open", HEX.grey)],
  ], { x: M, y: 1.75, w: W - 2 * M, colW: [4.4, 5.3, 2.433], fontSize: 18, color: HEX.ink, fontFace: "Arial",
       border: { type: "solid", pt: 0.75, color: "D9D9D9" }, rowH: 0.62, valign: "middle", margin: 0.08 });
  source(s, "Source: our midterm deck, slide 10 (5 November 2026). SEC labels are still the LLM answer key.");
}

// ---------- 3. the deciding test ----------
{
  const s = content("Setup", "The deciding test removes the population, fitness and selection, and keeps everything else",
    "Arnav · 45 s",
    "Left is our loop from the midterm. Right is Lane A's rewriter: one LLM call per round writes three queries from the full history of every query so far and what it found. No population, no novelty fitness, no survivors. Search and amplify are the same code. Same generation-0 queries, seeds, budget and model, and the rewriter gets exactly as many LLM calls as evolution used. We called this the experiment that decides whether the machinery earns its keep.");
  const box = (x, y, w, label, removed) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 0.62, rectRadius: 0.08,
      fill: { color: removed ? "FFFFFF" : HEX.light }, line: { color: removed ? HEX.grey : HEX.blue, width: 1, dashType: removed ? "dash" : "solid" },
      objectName: "step " + label });
    s.addText(label, { x, y, w, h: 0.62, fontSize: 18, align: "center", valign: "middle", margin: 0,
      color: removed ? HEX.grey : HEX.ink, strike: removed ? "sngStrike" : undefined, isTextBox: true });
  };
  s.addText("Evolutionary loop (midterm)", { x: M, y: 1.65, w: 5.6, h: 0.45, fontSize: 20, bold: true, color: C.text2, margin: 0, isTextBox: true });
  ["1  Breed a population", "2  Search", "3  Amplify", "4  Score novelty", "5  Select survivors"]
    .forEach((t, i) => box(M, 2.25 + i * 0.75, 5.6, t, i === 0 || i >= 3));
  s.addText("Rewriter (Lane A)", { x: 7.1, y: 1.65, w: 5.6, h: 0.45, fontSize: 20, bold: true, color: C.text2, margin: 0, isTextBox: true });
  ["1  One LLM call writes 3 queries from the full history", "2  Search", "3  Amplify"]
    .forEach((t, i) => box(7.1, 2.25 + i * 0.75, 5.6, t, false));
  s.addText("Matched: generation-0 queries, seeds, budget, model and number of LLM calls", {
    x: 7.1, y: 4.65, w: 5.6, h: 0.8, fontSize: 18, color: C.text1, margin: 0, isTextBox: true });
  s.addText("\"Why first: it is the one experiment that decides whether any of this machinery earns its keep.\"", {
    x: M, y: 6.05, w: W - 2 * M, h: 0.5, fontSize: 20, italic: true, color: C.text2, margin: 0, isTextBox: true });
  source(s, "Quote: our midterm deck, slide 11. Dashed boxes: steps the rewriter does not have.");
}

// ---------- 4. scale ----------
{
  const s = content("Setup", "61 questions over three collections, with answer densities from 0.005% to 4.3%",
    "Arnav · 45 s",
    "This one slide settles scale and silver labels. TRQA is a find-all benchmark with 50 held-out questions and answer sets of 4 to 50 entities. PubMed is 72,297 MEDLINE abstracts and 10 questions, labelled by NLM's own MeSH indexing, so labels cost us nothing. SEC is the midterm collection. Densities span an 860-fold range, which matters later.");
  const head = (t) => ({ text: t, options: { bold: true, color: HEX.navy, fontSize: 18 } });
  s.addTable([
    [head("Collection"), head("Documents"), head("Questions"), head("Answer density"), head("Budget (judgments)"), head("Labels")],
    ["TRQA", "Entities (≈6.9 passages each)", "50", "0.005%", "1,000", "Benchmark qrels"],
    ["PubMed", "72,297 abstracts", "10", "0.6-2.8%", "4,000", "MeSH indexing (NLM)"],
    ["SEC", "3,000 10-K filings", "1", "4.3%", "1,000", "LLM answer key"],
  ], { x: M, y: 1.85, w: W - 2 * M, colW: [1.5, 3.1, 1.5, 1.9, 2.1, 2.033], fontSize: 18, color: HEX.ink, fontFace: "Arial",
       border: { type: "solid", pt: 0.75, color: "D9D9D9" }, rowH: 0.75, valign: "middle", margin: 0.08 });
  s.addText("Same rule everywhere: one judgment = one document read by an oracle judge; recall against the full answer key.", {
    x: M, y: 5.2, w: W - 2 * M, h: 0.8, fontSize: 20, color: C.text1, margin: 0, isTextBox: true });
  source(s, "TRQA: arXiv:2603.18516 (SIGIR 2026). MeSH: U.S. National Library of Medicine. SEC filings: EDGAR-CORPUS (Loukas et al., 2021).");
}

// ---------- 5. iterating beats static ----------
{
  const s = content("Setup", "Iterating beats static retrieval on all three collections",
    "Arnav · 1 min",
    "Recall points gained over static RRF: the same generation-0 queries fused once and judged top-down, no iteration. TRQA +9.57 at 400 of 1,000 entities, 50 questions, p 0.0006; at the full 1,000 it is +5.61, p 0.087. PubMed +10.9 at 4,000, ahead in all 30 question-seed pairs. SEC +3.9 at 1,000, 8 of 10 seeds. Same shape as the midterm's curve: static fusion is fine early, iteration pulls ahead.");
  s.addChart(pres.charts.BAR, [{ name: "Recall gain over RRF", labels: [
      ["TRQA", "@400 of 1,000"], ["PubMed", "@4,000"], ["SEC", "@1,000"]].map((l) => l.join("\n")),
    values: [9.57, 10.9, 3.9] }], {
    ...LEFT, barDir: "col", chartColors: [HEX.navy], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "+0.0", valAxisMinVal: 0, valAxisMaxVal: 14, valAxisMajorUnit: 2,
    showTitle: true, title: "Recall points over static RRF", showLegend: false, ...AXIS });
  bullets(s, [
    "TRQA: 50 questions, p = 0.0006",
    "PubMed: [+7.4, +14.6], 30 of 30 pairs, p = 0.002",
    "SEC: [+1.9, +5.8], 8 of 10 seeds, p = 0.014",
    { text: "Every claim from here on is about how to iterate", bold: true, color: C.text2 },
  ], RIGHT);
  source(s, "RRF: Cormack, Clarke and Büttcher (2009). Intervals: paired bootstrap; p: exact sign-flip test.");
}

// ---------- 6. the turn ----------
pres.addSection({ title: "The turn" });
{
  const s = content("The turn", "A single rewriter matches or beats the evolutionary loop at equal LLM calls",
    "Abhishek · 1.5 min",
    "Rewriter minus evolution at the full budget. PubMed +2.1, interval +0.8 to +3.5, p 0.004 over 10 questions: we lose. SEC +0.6, interval -2.7 to +4.0: a tie. TRQA, 25 campaigns: a null at every budget, all p at least 0.42. And the ablations had already pointed here. We removed the scaffolding one piece at a time and nothing changed; then we removed all of it at once, and nothing changed.");
  s.addChart(pres.charts.BAR, [{ name: "Rewriter minus evolution", labels: [
      "PubMed\n[+0.8, +3.5]", "SEC\n[-2.7, +4.0]", "TRQA\nn = 25"], values: [2.1, 0.6, -0.5] }], {
    ...LEFT, barDir: "col", chartColors: [HEX.orange, HEX.grey, HEX.grey], invertedColors: [HEX.grey],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "+0.0;-0.0",
    valAxisMinVal: -2, valAxisMaxVal: 4, valAxisMajorUnit: 1,
    showTitle: true, title: "Recall points, rewriter minus evolution, full budget", showLegend: false, ...AXIS });
  bullets(s, [
    { text: "PubMed: p = 0.004, the rewriter wins", bold: true, color: HEX.orange },
    "Removed one at a time with no effect: novelty fitness, survivors, population 12, history in the prompt (twice), random immigrants, random sampling",
  ], RIGHT);
  source(s, "Rewriter: Lane A. PubMed 10 questions x 3 seeds (Haiku); SEC 10 seeds; TRQA 25 campaigns.");
}

// ---------- 7. archive fusion ----------
{
  const s = content("The turn", "Letting every query ever written vote on what to judge is the largest single gain",
    "Abhishek · 1.5 min",
    "A TRQA run writes a median of 74 queries and lets 12 vote on what gets judged. Archive fusion lets all of them vote, from results already retrieved: no extra API calls. On TRQA's 50 campaigns it adds 12.3 points at 100 entities and 2.7 at 1,000; that is a replay, and the live run on 10 campaigns held the direction. On SEC, live: +10.1 at 100, all 10 seeds, +1.6 at 1,000. Sonnet with archive fusion reaches 87.3% on SEC, the best SEC number in the project, against 85.9% for the midterm's Sonnet and 82.6% for Opus.");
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
    { text: "SEC with Sonnet: 87.3%, vs. 85.9% (midterm Sonnet)", bold: true, color: C.text2 },
  ], RIGHT);
  source(s, "TRQA numbers are a replay over 50 campaigns; live check on 10 campaigns held the direction. SEC: 10 seeds (Haiku), 5 seeds (Sonnet).");
}

// ---------- 8. both generators ----------
{
  const s = content("The turn", "Archive fusion lifts both generators, and on PubMed the rewriter's better queries show up live",
    "Abhishek · 1 min",
    "Same lever on Arnav's rewriter, on TRQA: +3.66 at 600 entities, 6 of 6, p 0.031. So the gain does not depend on which method writes the queries. Second fact: give both arms' queries the same fusion, and the rewriter's queries are better: +6.13 at 400 on TRQA, +4.0 at 4,000 on PubMed, p 0.002 both times. On TRQA that edge does not survive live, the arms tie at 1,000. On PubMed with Sonnet it does: rewriter plus archive is the best arm, 89.6%. Caveat: 4 questions, one seed, and those runs also carried a longer prompt history.");
  s.addChart(pres.charts.BAR, [{ name: "PubMed recall at 4,000, Sonnet", labels: [
      "Evolution", "Evolution\n+ archive", "Rewriter", "Rewriter\n+ archive"], values: [86.6, 87.4, 88.3, 89.6] }], {
    ...LEFT, barDir: "col", chartColors: [HEX.light, HEX.light, HEX.light, HEX.navy], showValue: true,
    dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", valAxisMinVal: 80, valAxisMaxVal: 92, valAxisMajorUnit: 2,
    showTitle: true, title: "PubMed recall (%) at 4,000, Sonnet, mean of 4 questions", showLegend: false, ...AXIS });
  bullets(s, [
    "TRQA: archive lifts the rewriter +3.66 at 600 (6-0, p = 0.031)",
    "Same fusion, rewriter's queries better: TRQA +6.13, PubMed +4.0 (p = 0.002)",
    { text: "Live on PubMed, rewriter + archive is best", bold: true, color: C.text2 },
  ], RIGHT);
  source(s, "PubMed arms: seed 2020, 4 questions (one-seed direction, p floor 0.125); rewriter + archive runs also had a longer prompt history.");
}

// ---------- 9. reach, not density ----------
pres.addSection({ title: "Why, and how sure" });
{
  const s = content("Why, and how sure", "Generation-0 reach, not answer density, predicts which lever pays",
    "Sid · 1.5 min",
    "Reach is the share of the answer set that some generation-0 query already retrieves. On TRQA and SEC it is about 98%: the answers are already in reach, the job is ordering them, and nearly every extra find evolution makes was re-ranked, not discovered. That is where archive fusion pays most. PubMed's first queries reach only 57 to 87%; four in five extra finds are new territory, so writing better queries matters, and fusion alone can even cost recall late. SEC is our densest collection, 860 times denser than TRQA, and it behaves like TRQA. So density is not the variable; reach is.");
  const head = (t) => ({ text: t, options: { bold: true, color: HEX.navy, fontSize: 18 } });
  const hl = (t) => ({ text: t, options: { bold: true, color: HEX.navy } });
  s.addTable([
    [head("Collection"), head("Answer density"), head("Generation-0 reach"), head("Extra finds already in reach"), head("Archive fusion")],
    ["TRQA", "0.005%", hl("97.8%"), "99%", "+12.3 at 100, +2.7 at 1,000"],
    ["SEC", "4.3%", hl("98%"), "95%", "+10.1 at 100, +1.6 at 1,000"],
    ["PubMed", "0.6-2.8%", { text: "57-87%", options: { bold: true, color: HEX.orange } }, "21%", "Haiku −1.5 at 4,000; Sonnet +0.9"],
  ], { x: M, y: 1.85, w: W - 2 * M, colW: [1.6, 2.0, 2.4, 2.4, 3.733], fontSize: 18, color: HEX.ink, fontFace: "Arial",
       border: { type: "solid", pt: 0.75, color: "D9D9D9" }, rowH: 0.75, valign: "middle", margin: 0.08 });
  s.addText("SEC is the densest collection and behaves like TRQA, the sparsest.", {
    x: M, y: 5.25, w: W - 2 * M, h: 0.5, fontSize: 20, bold: true, color: C.text2, margin: 0, isTextBox: true });
  source(s, "Reach: share of the answer set in some generation-0 query's top 2,000. Already in reach: extra finds over RRF that generation 0 had retrieved.");
}

// ---------- 10. the control ----------
{
  const s = content("Why, and how sure", "Evolved queries beat the same number of blind queries by 14 points",
    "Sid · 45 s",
    "The obvious objection to archive fusion: maybe it is just more queries. Static-74 writes the same number of queries per campaign with every judge signal withheld: same model, same prompts, same call count. Fused identically, the evolved queries win by 14.07 at 100 entities, 9 campaigns to 0, p 0.0039, even though the blind arm fused more queries, 66.8 against 61.1. And blind-74 beats the live loop at 100, 42.2 against 37.9: the queries were good, the loop's early allocation wasted them. That is how we found the allocation defect a third time.");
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
    "Blind-74 beats the live loop at 100 (42.2 vs. 37.9): the loop's allocation wasted good queries",
  ], RIGHT);
  source(s, "Static-74: same model, prompts and call count as the loop, with every judge-derived signal withheld.");
}

// ---------- 11. methodology ----------
{
  const s = content("Why, and how sure", "Free replays overpromised on TRQA and held on PubMed",
    "Sid · 45 s",
    "A replay re-scores logged runs with a different rule and costs nothing, so we used them heavily. On TRQA they overpromised: the adaptive generation-0 rule predicted +6.15 and delivered -0.21 live; the rewriter's better queries, +6.13 under fusion, tied live at 1,000. On PubMed two replays held: fusion on Haiku predicted +2.1 at 250 and -1.5 at 4,000, and live fusion delivered +2.0 and -1.6; archive fusion with Sonnet predicted +0.6 and delivered +0.9. Our reading: the TRQA replays let every query vote from the first judgment and modelled no amplify step, which no live run can match; the PubMed replays only used queries already written at each point. Worth a slide in a systems class: a free simulator is only as good as what it leaves out.");
  const head = (t) => ({ text: t, options: { bold: true, color: HEX.navy, fontSize: 18 } });
  s.addTable([
    [head("Change"), head("Replay predicted"), head("Live result")],
    ["TRQA: adaptive generation 0", "+6.15 at 100", { text: "−0.21", options: { bold: true, color: HEX.orange } }],
    ["TRQA: rewriter's queries, same fusion", "+6.13 at 400", { text: "Tie at 1,000", options: { bold: true, color: HEX.orange } }],
    ["PubMed: fusion (Haiku)", "+2.1 at 250, −1.5 at 4,000", { text: "+2.0, −1.6", options: { bold: true, color: HEX.navy } }],
    ["PubMed: archive fusion (Sonnet)", "+0.6 at 4,000", { text: "+0.9", options: { bold: true, color: HEX.navy } }],
  ], { x: M, y: 1.75, w: 7.3, colW: [3.0, 2.3, 2.0], fontSize: 18, color: HEX.ink, fontFace: "Arial",
       border: { type: "solid", pt: 0.75, color: "D9D9D9" }, rowH: 0.72, valign: "middle", margin: 0.08 });
  bullets(s, [
    "TRQA replays let every query vote from judgment 1 and skipped amplify",
    "PubMed replays used only the queries written so far",
    { text: "Trust a replay only as far as a live run can match it", bold: true, color: C.text2 },
  ], RIGHT);
  source(s, "Recall points over the comparison arm. Live runs: TRQA 10 and 25 campaigns; PubMed 10 questions x 3 seeds (Haiku), 4 questions (Sonnet).");
}

// ---------- 12. conclusions ----------
pres.addSection({ title: "Conclusions" });
{
  const s = content("Conclusions", "Reach decides which lever pays; the judge and the stopping rule are still open",
    "Sid · 45 s",
    "Four takeaways. Iterating beats static retrieval everywhere. The evolutionary machinery is not where the gain comes from: a single rewriter matches it. Archive fusion is the biggest free lever and works for either generator. Reach tells you which lever to pull. Open: every number today is oracle-judged; the next step is an LLM judge on the winning configuration, reporting believed against actual recall. And we still have no stopping rule: on TRQA, 31.6% of all judgments were spent after the last generation that found anything, and nothing in the run tells it to stop. Total spend about $59 over three lanes, above the $50 we planned. Leave this slide up for questions.");
  bullets(s, [
    "Iterating beats static retrieval on all three collections",
    "A single rewriter matches the evolutionary loop; the machinery is not the gain",
    "Archive fusion is the largest lever, costs no API calls, and lifts both generators",
    { text: "Reach high: fix allocation. Reach low: write better queries", bold: true, color: C.text2 },
  ], { x: M, y: 1.65, w: 7.6, h: 4.5 });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 8.65, y: 1.65, w: W - 8.65 - M, h: 2.7, rectRadius: 0.08,
    fill: { color: C.background2 }, line: { color: C.background2 }, objectName: "open questions card" });
  s.addText([
    { text: "Still open", options: { bold: true, color: C.text2, breakLine: true, paraSpaceAfter: 10 } },
    { text: "An LLM judge: every number here is oracle-judged", options: { bullet: true, breakLine: true, paraSpaceAfter: 8 } },
    { text: "A stopping rule: on TRQA, 31.6% of judgments come after the last find", options: { bullet: true } },
  ], { x: 8.85, y: 1.8, w: W - 8.85 - M - 0.2, h: 2.4, fontSize: 18, color: C.text1, valign: "top", margin: 0, isTextBox: true });
  s.addText("Spend: about $59 over three lanes, above our $50 plan", {
    x: 8.65, y: 4.55, w: W - 8.65 - M, h: 0.6, fontSize: 16, color: C.text1, margin: 0, isTextBox: true });
  s.addText("github.com/abhishek022k/Evolutionary-Search-for-Find-All-Agent-Queries", {
    x: M, y: 6.25, w: W - 2 * M, h: 0.35, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
    hyperlink: { url: "https://github.com/abhishek022k/Evolutionary-Search-for-Find-All-Agent-Queries" } });
}

// ---------- 13. references ----------
{
  const s = content("Conclusions", "References", "Not presented", "Leave for the handout.");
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
    x: M, y: 1.55, w: W - 2 * M, h: 5.2, fontSize: 14, color: C.text1, valign: "top", margin: 0, isTextBox: true });
}

// ---------- appendix: prepared Q&A ----------
pres.addSection({ title: "Appendix" });
const qa = [
  ["Appendix A1: If the rewriter matches it, why keep the population?",
   ["You don't have to", "The contribution is allocation: archive fusion lifts the loop and the rewriter alike",
    "TRQA: +3.66 at 600 on the rewriter (6-0, p = 0.031)"]],
  ["Appendix A2: Is archive fusion just more queries?",
   ["No: static-74 fused more queries (66.8 vs. 61.1) and lost by 14.07 at 100 (9-0, p = 0.0039)",
    "Same model, prompts and call count; only judge feedback withheld"]],
  ["Appendix A3: Are the TRQA archive numbers live?",
   ["The 50-campaign numbers are a replay", "Live: 10 TRQA campaigns held the direction ($0.88)",
    "SEC is live: +10.1 at 100 over 10 seeds (p = 0.002)"]],
  ["Appendix A4: What about the oracle judge?",
   ["Still open; every recall here is an upper bound", "Planned: an LLM judge on the winning configuration only, reporting believed vs. actual recall",
    "In-loop LLM judging for every run would be ~900,000 calls"]],
  ["Appendix A5: Which single system should I deploy?",
   ["High reach (TRQA, SEC): evolution + archive fusion, the cheapest arm in the top tier ($0.088 vs. $0.137 per TRQA campaign)",
    "Low reach (PubMed): the rewriter, with a fused opening (+1.7 over evolution, p = 0.002) or archive fusion"]],
];
qa.forEach(([title, items]) => {
  const s = content("Appendix", title, "Q&A backup", "Use only if asked.");
  bullets(s, items, { x: M, y: 1.65, w: W - 2 * M, h: 4.8 });
});

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
