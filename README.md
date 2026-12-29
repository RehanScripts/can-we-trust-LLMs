# Grounded Narratives

Benchmark, metric and audit code for the paper *Grounded Narratives: A Machine-Checkable Benchmark for
Faithfulness in Suspicious Transaction Report Generation* (R. Pinjari). All accounts, banks and transactions
are synthetic.

## Reproduce the paper

```
pip install numpy scipy openpyxl
python3 run_all.py            # Sections 3-6, Appendix C, Table 1 (about two minutes)
python3 audit_extraction.py   # Sections 8.2-8.5, Appendix D, Tables 3 and 5, Fig. 3 (seconds)
python3 compare_arms.py       # Section 8.6, Table 4 (seconds)
python3 hardset.py            # the 50 harder cases as generated (seconds)
python3 unmarked.py           # all 200 cases without the two marks of Section 4.4 (seconds)
python3 hard_arms.py          # Sections 4.4, 8.7 and 8.8, Appendices E and F, Tables 6 and 7, Fig. 4 (about twenty seconds)
python3 full_reading.py       # Section 8.8, the full reading of 100 narratives (seconds)
python3 check_paper.py        # recomputes the reported numbers and compares them with the values printed in the paper, typed in by hand
```

## Files

| File | Content |
|---|---|
| `strbench.py` | generator, detector, template narrator, rule extractor, matcher |
| `studies.py`, `run_all.py` | validation studies over five seeds |
| `runner_models.py` | all prompts, and the runner of the July 2026 runs |
| `logged_run.py` | runner for open-weights models through Ollama that records every request, reply, version and setting; it can enforce the claim schema during decoding |
| `audit_extraction.py`, `direction.py` | direct text check and audit of the extracted claims |
| `compare_arms.py` | second extractor and second narrator |
| `hardset.py`, `unmarked.py`, `hard_arms.py` | the harder cases, the unmarked versions of all cases, and the narrators on them |
| `count_check.py` | checks of stated counts, extremes and ranges, totals, payment channels and banks |
| `full_reading.py` | the full reading of 100 sampled narratives, with 25 planted errors that test the reader |
| `score_text.py` | scores your own narratives without a claim extractor |
| `human_check.py` | makes the two rating files for the human check and scores them |
| `check_paper.py` | number-by-number check against the paper |
| `results/bench_seed7_*.json` | the 150 cases: evidence, ground truth, template narratives |
| `results/hard_evidence.json`, `hard_groundtruth.json`, `hard_systemT.json` | the 50 harder cases, with the planted look-alikes marked |
| `results/unmarked_*` | all cases with random identifiers and random paise, and the narratives written from them |
| `results/arm_G_150_*.json` | Llama 3.1 8B: narratives, extracted claims and scores ("arm G" in older file names) |
| `results/arm_C_150_gen.json`, `*_opus_gen.json` | narratives by Claude Opus 5.6 |
| `results/*haiku*_gen.json`, `*_sonnet*_gen.json` | narratives by Claude Haiku 5.5 and Sonnet 5.6; `complete` = asked to cite every pattern transaction (instruction 1 in the paper), `reworded` = the same in other words (instruction 2), `both` = asked for every pattern transaction and both of its accounts (instruction 3), `totals` = also for the number and total of the transactions of an account that has several (instruction 4), `all` = also for the date, amount, channel and banks of every transaction (instruction 5), `run2` = repeated in new sessions |
| `results/arm_F_150_gen.json`, `f_arm_console.jsx` | 45 narratives by a second model whose identity was not recorded, and the page once meant to collect them |
| `results/extract_sonnet_30.json`, `extract_sonnet_hard.json` | claims extracted by Claude Sonnet 5.6 |
| `results/flag_readings.json` | verdicts reached by reading, and other false statements we know of |
| `results/full_reading.json` | what the reader reported for each of the 125 narratives, with a verdict for every statement |
| `results/claude_runs_manifest.json` | what was and was not recorded about the Claude runs, and which cases shared a session |
| `results/smoke_*.json` | small test files of the runner |
| `results/*_audit.json` | audit outputs, listing every mismatch with its sentence |

## Score your own model

1. For each case in `results/unmarked_hard_evidence.json` (50 harder cases) or `results/unmarked_ordinary_evidence.json`
   (150 cases), send a prompt from `runner_models.py` followed by the case as JSON. We recommend `GEN_PROMPTS["all"]`
   (instruction 5 in the paper), which names everything that is scored; what a prompt does not name is often left out.
   `GEN_PROMPT` is the default prompt of the paper. Say which one you used.
2. Save the answers as a list of `{"case_id": ..., "narrative": ...}`.
3. Run `python3 score_text.py hard my_narratives.json` (or `ordinary`). It prints how many pattern
   transactions and accounts are never named, how many are given with date, amount, channel and bank, how many totals are stated
   and the number of flags, and writes every flag with its sentence. Read the flags before you count them as errors.

`python3 logged_run.py` does steps 1 and 2 for models served by Ollama and keeps a complete record (see its first lines).

Do not use `bench_seed7_evidence.json` or `hard_evidence.json` for new narrators. There the injected transactions have
consecutive identifiers above all others and whole-rupee amounts, so a model can find the pattern from that alone.
Weaker marks are left in the unmarked files (Appendix E of the paper). 104 of the 350 planted look-alikes fall between 23:00
and 06:00, where other transactions almost never do; 36 of them are dated at a full minute between 20:00 and 20:49 on the last
day of the window, and no other transaction is; no injected or planted transfer uses the within-bank channel (INTRA); and
pattern amounts are all above INR 35,000, most others below. They do not single out the pattern.

Two runs by Haiku on the marked files, `haiku_base50_gen.json` (ordinary cases, default prompt) and
`hard_haiku_complete_gen.json` (harder cases, instruction 1), are scored in `results/hard_audit.json` but have no row in the
paper's tables, because the marks may have helped the model.

## Matcher versions

The first scores were produced by a matcher with four faults, all fixed: a supported transfer claim was not credited to
its transaction; a total of zero over zero transactions counted as supported; a true total was refused when the narrative
also cited background transactions of the account; and the first and last amounts of a chain were credited only through
one claim type. `strbench.AS_RUN = True` restores all four, `strbench.CITED_TOTALS = True` only the last two. The
error-injection results are 750/750 per code under every setting.

## About the exploratory run

The arm G run has no manifest: the exact model tag, the split between serving endpoints and the decoding
settings were not recorded. Do not cite its scores as the faithfulness of a named model.
