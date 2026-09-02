# Addendum: submission-readiness package for "Grounded Narratives"

Prepared 2026-07-12 by the co-author assistant session. Provenance rules used
throughout: every number tagged **[R]** was produced by executing the
independent reimplementation `strbench-repro` in this session (code and
machine-generated tables in the accompanying archive; primary seed 7, seeds
{7, 11, 23, 42, 101}). These characterize the paper's *design*; they are not
the original harness's figures. Every citation below was verified against a
live source in this session; none is from memory alone.

---

## 1. What this package resolves, in terms of the review

C3 (metric validation hardened: multi-error, paraphrase, confusion structure)
— resolved with executed results. C4 (detector credibility: base rates,
recall, multi-seed, the 1,544 coincidence) — resolved with executed results.
C5 (channel and ordering blind spots) — closed by an extended matcher with
executed before/after evidence. M2 (K(G) construct validity) — documentary
crosswalk to FinCEN/FFIEC guidance (SME review still recommended). M3
(single seed) — five seeds executed. M4 (same-day ordering) — closed under
the extended matcher. C1/C2 (model arms, LLM-extractor audit) — cannot be
executed in this sandbox; delivered as a ready-to-run endpoint-agnostic
runner plus a credential-free browser console, with the audit protocol
unchanged. M1 (human evaluation) — cannot be executed; the timing protocol
is amended based on an executed power analysis.

---

## 2. Related work: drafted additions (verified citations only)

**Long-form factuality and grounded verification.** Add after the FActScore
discussion: "Beyond reference-based factuality scoring, Wei et al. introduce
LongFact and the SAFE pipeline, decomposing long-form outputs into atomic
claims verified by search (NeurIPS 2024, arXiv:2403.18802); VeriScore
restricts scoring to verifiable claims (arXiv:2406.19276); and MiniCheck
targets efficient grounding checks of claims against documents
(arXiv:2404.10774). Corpus-side, RAGTruth provides word-level human
annotations of hallucinations in retrieval-grounded generation (Niu et al.,
ACL 2024, pp. 10862-10878; arXiv:2401.00396), and FaithBench/FaithJudge
maintain an evolving RAG-faithfulness leaderboard (EMNLP 2025 Industry,
arXiv:2505.04847). These lines verify against open-world references or human
annotation. Our benchmark instead adopts a closed world in which the
generator's entire evidentiary basis is machine-readable, so every checkable
claim has an exact, adjudicable truth value - trading topical breadth for
verification exactness."

**Synthetic AML data and detection benchmarks.** Add alongside Altman et al.
(AMLworld, arXiv:2306.16424, verified): "SAML-D (Oztas et al., 2023)
provides millions of synthetic monitoring records across 17 suspicious
typologies; SynthAML calibrates synthetic alerts to a systemically important
Danish bank (PMC10539331); and TransXion (arXiv:2604.17420, 2026) targets
graph-level fidelity to real transaction-network regularities. All are
detection-oriented: none attaches a narrative-generation task or a
faithfulness metric to its cases, which is the layer this work contributes."

**LLMs in AML reporting.** The Co-Investigator AI citation is verified as
arXiv:2509.08380 (Naik et al., 2025). Optionally add: "LLM pipelines are
already being evaluated for reasoning over AML subgraphs (arXiv:2507.14785)
and deployed under compliance-grade serving constraints, where unsupported
but fluent narratives are identified as a first-order operational risk
(arXiv:2605.11232); a recent survey covers the broader AML application space
(arXiv:2512.06240)."

**Novelty statement (verified 2026-07-12).** A live search found no existing
machine-checkable benchmark for the faithfulness of STR/SAR narrative
generation; nearest neighbors are the general RAG-faithfulness leaderboards
above and detection-side AML benchmarks. The novelty claim stands as of this
date.

---

## 3. Construct validity: K(G) against regulator guidance

Documentary crosswalk against FinCEN's *Guidance on Preparing A Complete &
Sufficient Suspicious Activity Report Narrative* (Nov 2003;
fincen.gov/system/files/shared/sarnarrcompletguidfinal_112003.pdf) and the
FFIEC BSA/AML Manual, Appendix L - SAR Quality Guidance
(bsaaml.ffiec.gov/manual/Appendices/13). Both instruct that a narrative
identify the five essential elements - who, what, when, where, why - plus
method of operation (how).

| Guidance element | Guidance language (paraphrase) | K(G) / claim-schema counterpart |
|---|---|---|
| Who | identify suspects and all affected account numbers | FOCAL and CP key facts; ENTITY claims |
| What / how much | include individual dates and amounts of transactions, not just the aggregated amount | per-transaction TX key facts; VALUE claims; AGG_* claims checked against per-transaction detail |
| When | dates of transactions; period of activity | TEMPORAL claims; WINDOW key fact |
| Where | institutions involved; foreign jurisdiction if any | institution/jurisdiction node attributes; INST claims |
| Why / how | why activity is suspicious; modus operandi | typology statement, captured as INFER claims (excluded from GP, surfaced to the reviewer) |
| Instruments / mechanisms | instruments used, e.g. funds transfers | CHANNEL claims (extended matcher, Section 4.6) |

Two consequences worth stating in the paper. First, the FinCEN instruction to
report *individual* dates and amounts rather than aggregates directly
motivates K(G)'s per-transaction key facts and the rule that aggregate claims
are recomputed from the narrative's own cited transaction set. Second, the
instruments/mechanisms element makes the channel claim type a
regulator-motivated addition rather than an ad hoc extension. This crosswalk
is documentary evidence of content validity; review by a qualified
compliance professional remains on the roadmap (see GAPS).

---

## 4. Extended validation: drafted section with executed results [R]

**4.1 Detector behavior across seeds and background base rates.** Across
seeds {7, 11, 23, 42, 101}, background streams of 160,541-163,308
transactions were generated and all 150 injected cases were confirmed in
every seed (recall 100% per typology, 750/750 overall) [R]. On
background-only streams (injections removed), cycle and scatter-gather
candidates were 0 in all five seeds, and layered-chain background candidates
were 0 (all non-confirmed chain candidates arose as sub-paths of injected
cycles and chains) [R]. Fan-in/fan-out produced 2,276-3,432 background
candidates per seed at the chosen threshold (>=8 distinct counterparties in
7 days) [R], i.e., raised-alert precision in the low single digits, matching
the operational reality that fan-style rules are noisy while multi-hop
value-following rules are quiet. This reframes Table 1: identical
raised/confirmed counts for cycle and scatter-gather are the structurally
expected outcome of near-zero base rates, not evidence of leakage. The
suspicious identity in the original run (163,521 - 161,977 = 1,544 =
candidate count) did not recur: at seed 7 the reimplementation injected
1,432 transactions and raised 5,981 candidates [R]. The design does not
force that equality; the authors should verify the original bookkeeping
before the camera-ready.

**4.2 Single-error injection, pooled.** Pooling five seeds gives 750 trials
per code: detection 750/750 for each of H1-H4 and O1 (Clopper-Pearson 95%
[99.5, 100.0]) and 0/750 false positives on clean narratives ([0.0, 0.5])
[R] - the paper's Table 4 replicated at five times the trial count with
non-degenerate intervals.

**4.3 Error co-occurrence has structure.** Single injections co-flag
predictably [R]: replacing an account in a transaction sentence (H1) always
also breaks that sentence's relational claim (H4 in 150/150); it
additionally produces O1 exactly when the replaced mention was the sole
evidence for a counterparty key fact - all 30 fan-out cases and no others.
Deleting a transaction sentence (O1) co-flags H2 precisely when a stated
aggregate depends on the deleted citation: 100% in fan-in, fan-out and
scatter-gather, 0% in cycle and layered chain, 60.0% overall (90/150) [R] -
turning the paper's observed 60% coupling into a mechanism with a
typology-level prediction.

**4.4 Multi-error injection.** With k in {2, 3, 4} distinct codes co-injected
per narrative, every injected code was flagged in every trial
(150/150, 150/150, 148/148; two narratives were too short to host four
disjoint mutations) [R]. Error attribution is compositional under
co-occurring corruptions.

**4.5 The rule extractor fails off-template, quantified.** Under five
meaning-preserving surface transforms of System T narratives, rule-extractor
recall against by-construction manifests collapses from 100% to 10.1%
(date-words), 11.4% (passive voice), 11.4% (actor-first), and 14.6% (merged
sentences), surviving only Indian digit regrouping at 100% [R]. This is the
non-circular counterpart to the extractor audit: it quantifies why the
frozen LLM extractor is mandatory for model arms and why the 20% human audit
of extraction is retained.

**4.6 Closing the documented blind spots.** An extended matcher (timestamp
granularity; CHANNEL claims typed as H2 attribute distortion; ORDER claims
for chronologically enumerated sequences) detects channel distortions
150/150 and same-day order swaps 21/21, both 0 under the paper's matcher,
with 0/150 false positives on clean narratives and single-error detection
unchanged at 100% per code [R]. Recommendation: adopt the extended matcher
as the default and report both modes once for continuity.

**4.7 Extractor audit and System T, replicated.** The exact multiset audit
gives precision = recall = 1.0000 on 10,896-11,150 claims per seed, and
System T scores GP = ER = GF1 = 1.0000 with zero error flags on all 150
cases in all five seeds under both matchers [R]. (Claim density is ~74 per
narrative here because CHANNEL/ORDER claims are included; the paper's ~44
reflects the original claim schema.)

**4.8 Power analysis and a protocol amendment.** Simulating the
pre-registered paired Wilcoxon on per-case GP (n = 150, alpha = 0.0125 Holm
worst case, claims/narrative ~ N(44, 8), shared case difficulty): power is
0.48 at a per-claim error-rate difference of 0.010, 0.98 at 0.020 [R] - the
protocol reliably detects arm differences of about 1.3 percentage points of
per-claim error and larger. The verification-time study as specified
(n = 15, paired, two-sided alpha = 0.05) has a minimal detectable effect of
dz = 0.78 at 80% power; detecting a medium effect (dz = 0.5) requires
n = 34 [R]. Amendment: expand the timing study to at least 34 cases or
pre-register it explicitly as a pilot excluded from confirmatory claims.

---

## 5. Model arms: status and instruments

**Arm G is executed; arm F is not.** A follow-up session with live network
access ran `runner_models.py` generate -> extract -> score end to end against
Llama 3.1 8B (generated locally via Ollama on an M2 GPU, then via the Groq
API for throughput) on all 150 seed-7 cases [R, live model, single seed].
Both endpoints required runner fixes discovered by manual audit of a 5-case
smoke test before the full run was trusted: the extraction prompt's claimed
"paise" unit was not honored by the model (amounts normalized to paise at
parse time instead), the sentence-only chunker collapsed bulleted narratives
into oversized chunks that silently dropped whole cases on truncation (fixed
by chunking on newlines too), and malformed claims of the wrong arity crashed
scoring outright rather than being logged and skipped. All three are now
defensive fixes in `runner_models.py`, not one-off patches.

Result: GP = 0.671 [0.645, 0.698], ER = 0.535 [0.495, 0.575], GF1 = 0.564
[0.532, 0.596] (bootstrap 95% CIs). Per typology (GP/ER): cycle 0.638/0.478,
fan_in 0.697/0.550, fan_out 0.597/0.433, layered_chain 0.732/0.664,
scatter_gather 0.694/0.550. Error counts across all 150 cases: H1=108,
H2=1174, H3=414, H4=771, O1=1525 - O1 (unsupported/uncited claims) dominates
every other error type combined, indicating this model's primary failure
mode is fabrication rather than distortion of grounded facts. Pipeline
health: 2/150 cases had zero extractable claims and are correctly excluded
from the GP mean rather than imputed as 0; 766 of 7,847 raw extracted claims
(9.8%) were malformed and skipped rather than silently miscounted.

Against System T's designed GP = ER = GF1 = 1.0 (Section 4.7), a real 8B
model arm shows a substantial, measurable faithfulness gap. This is the
first evidence that the benchmark discriminates between a template that
cannot fail by construction and an actual generator that does - the central
claim C1/C2 needed to resolve. One arm is not a benchmark paper's worth of
comparison: arm F (a frontier model) and at least one more open-weight model
are still needed (see GAPS).

`f_arm_console.jsx`, a browser console that runs the F arm live
(claude-sonnet-4-6, temperature 0) on a seed-7 subset with the deterministic
matcher ported to JS, plus an extractor-agreement mode against embedded
manifests, was not executed in this session; its first live run remains its
smoke test, per the pre-registered smoke-test requirement. Frozen prompts in
both instruments must be diffed against the archive copies before any scored
run is treated as final.

---

## 6. Limitations: drafted revisions

Add: (a) numbers in Section 4 above characterize an independent
reimplementation of the pipeline; the shipping harness (original or repro)
must regenerate all reported figures; (b) fan-rule candidate volume is
threshold-sensitive (a >=8-in-7-days rule yields thousands of background
candidates on 4,000 accounts), so detector precision claims should be scoped
accordingly; (c) H5 (ungrounded inference) remains unscored by construction
- INFER claims are surfaced and counted but excluded from GP; a screening
rule (flag narratives whose INFER claims exceed one sentence or introduce
non-evidence tokens) is a cheap partial mitigation; (d) the paraphrase suite
is programmatic, not human-written; it lower-bounds rather than fully
characterizes off-template variation.
