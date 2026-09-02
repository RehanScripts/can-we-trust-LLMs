# GAPS: what this session could not do, and what the authors must still do

Ordered by importance for acceptance. Items 1-2 are the difference between a
protocol paper and an evaluation paper; nothing in the addendum substitutes
for them.

1. **Run the model arms.** Arm G complete: Llama 3.1 8B run on all 150 cases
   via `runner_models.py` generate -> extract -> score (local Ollama, then
   Groq API), seed 7 - GP = 0.671, ER = 0.535, GF1 = 0.564 (see paper_addendum
   Section 5). Still needed: arm F (a frontier model, via the console or
   runner_models.py against an Anthropic/OpenAI-style endpoint) and at least
   one more open-weight model, to reach the 3-5 models a benchmark paper
   should report. The original plan named Gemma-2-9B for arm G; Llama 3.1 8B
   was substituted for credential/availability reasons this session - note
   the deviation or re-run with Gemma-2-9B if the paper commits to that model
   name specifically.

2. **Human evaluation with qualified reviewers.** The pre-registered design
   (4 undergraduate annotators) will not survive review for a
   compliance-domain task; recruit at least one credentialed AML/compliance
   professional for rubric validation, and either expand the timing study to
   n >= 34 cases (executed power analysis: n = 15 detects only dz >= 0.78) or
   pre-register it as a pilot.

3. **LLM-extractor human audit.** Once model narratives exist, run the frozen
   extractor and hand-audit a 20% sample as pre-registered. The console's
   agreement mode automates the manifest comparison on System T text only -
   that is a smoke test, not the audit.

4. **Decide harness lineage, then regenerate every number.** Either port the
   extensions (extended matcher, multi-error and paraphrase studies,
   multi-seed driver, background-only base-rate run) into the original
   harness, or adopt `strbench-repro` as the released harness. All figures in
   the camera-ready must come from whichever harness ships; the [R] figures
   in the addendum are drop-in text but must be re-derived if the original
   harness is kept.

5. **Verify the 1,544 identity.** In the original run, total minus background
   transactions equals the candidate count exactly. The reimplementation
   shows the design does not force this (seed 7: 1,432 injected vs 5,981
   candidates), so confirm it was coincidence or fix the bookkeeping before
   anyone else notices.

6. **Smoke-test the F-arm console.** It has never been run against the live
   endpoint. Open it, run one case, read the claim ledger, and check the
   extractor-agreement tab before trusting aggregates. Diff both frozen
   prompts against the archive copies (Appendix A/B) - the versions here are
   faithful re-statements from the paper text, not byte-identical copies.

7. **SME review of K(G).** The FinCEN/FFIEC crosswalk in the addendum is
   documentary content-validity evidence; a compliance professional should
   still confirm the key-fact sets on a sample of cases (the 45-case human
   subset is a natural choice).

8. **H5 decision.** Either implement the INFER screening rule sketched in the
   limitations and validate it, or keep H5 explicitly out of scope in the
   abstract and introduction (the current abstract implies broader coverage
   than the metric delivers).

9. **Reference hygiene.** New citations in the addendum were verified against
   live sources on 2026-07-12 (IDs in the text). Format them to the venue
   style; SynthAML is cited by PMC ID because author metadata was not
   verified in-session - complete it from the article page before submission.
