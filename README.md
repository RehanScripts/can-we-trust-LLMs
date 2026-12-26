# Grounded Narratives

Benchmark, metric and audit code for the paper *Grounded Narratives: A Machine-Checkable Benchmark for
Faithfulness in Suspicious Transaction Report Generation* (R. Pinjari). All accounts, banks and transactions
are synthetic.

## Reproduce the paper

```
pip install numpy scipy openpyxl
python3 run_all.py            # Sections 3-7, Tables 1 and 3 (about two minutes)
python3 audit_extraction.py   # Sections 8.2-8.5, Tables 4 and 5, Fig. 3 (seconds)
python3 compare_arms.py       # Section 8.6, Table 6 (seconds)
python3 hardset.py            # the 50 harder cases as generated (seconds)
python3 unmarked.py           # the same cases, and 50 ordinary ones, without the generator's marks (seconds)
python3 hard_arms.py          # Sections 4.4 and 8.7, Table 7 (seconds)
python3 check_paper.py        # recomputes the reported numbers and compares them with the paper
```

## Files

| File | Content |
|---|---|
| `strbench.py` | generator, detector, template narrator, rule extractor, matcher |
| `studies.py`, `run_all.py` | validation studies over five seeds |
| `runner_models.py` | runner for the LLM arms, including both prompts |
| `audit_extraction.py`, `direction.py` | direct text check and audit of the extracted claims |
| `compare_arms.py` | second extractor and second narrator |
| `hardset.py`, `unmarked.py`, `hard_arms.py`, `count_check.py` | the harder cases, their unmarked versions, the narrators on them, and the check of stated counts |
| `human_check.py` | makes the two rating files for the human check and scores them |
| `check_paper.py` | number-by-number check against the paper |
| `results/bench_seed7_*.json` | the 150 cases: evidence, ground truth, template narratives |
| `results/hard_evidence.json`, `hard_groundtruth.json`, `hard_systemT.json` | the 50 harder cases, with the planted look-alikes marked |
| `results/unmarked_*` | cases with random identifiers and random paise, and the narratives written from them |
| `results/arm_G_150_*.json` | Llama 3.1 8B: narratives, extracted claims and scores ("arm G" in older file names) |
| `results/arm_C_150_gen.json`, `*_opus_gen.json` | narratives by Claude Opus 5.6 |
| `results/*haiku*_gen.json` | narratives by Claude Haiku 5.5; `complete` = asked to cite the whole pattern |
| `results/arm_F_150_gen.json`, `f_arm_console.jsx` | 45 narratives by a second model whose identity was not recorded, and the page once meant to collect them |
| `results/extract_sonnet_30.json`, `extract_sonnet_hard.json` | claims extracted by Claude Sonnet 5.6 |
| `results/flag_readings.json` | verdicts reached by reading, and other false statements we know of |
| `results/claude_runs_manifest.json` | what was and was not recorded about the Claude runs |
| `results/smoke_*.json` | small test files of the runner |
| `results/*_audit.json` | audit outputs, listing every mismatch with its sentence |

## Use the unmarked cases for new narrators

In `bench_seed7_evidence.json` and `hard_evidence.json` the injected transactions have consecutive identifiers above all
others and whole-rupee amounts. A model can find the pattern from that alone. `results/unmarked_*_evidence.json` are free
of both marks.

## Matcher versions

The first scores were produced by a matcher with four faults, all fixed: a supported transfer claim was not credited to
its transaction; a total of zero over zero transactions counted as supported; a true total was refused when the narrative
also cited background transactions of the account; and the first and last amounts of a chain were credited only through
one claim type. `strbench.AS_RUN = True` restores all four, `strbench.CITED_TOTALS = True` only the last two. The
error-injection results are 750/750 per code under every setting.

## About the exploratory run

The arm G run has no manifest: the exact model tag, the split between serving endpoints and the decoding
settings were not recorded. Do not cite its scores as the faithfulness of a named model.
