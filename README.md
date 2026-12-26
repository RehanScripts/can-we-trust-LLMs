# Grounded Narratives

Benchmark, metric and audit code for the paper *Grounded Narratives: A Machine-Checkable Benchmark for
Faithfulness in Suspicious Transaction Report Generation* (R. Pinjari). All accounts, banks and transactions
are synthetic.

## Reproduce the paper

```
pip install numpy scipy
python3 run_all.py            # Sections III-VII, Tables I and III (about two minutes)
python3 audit_extraction.py   # Section VIII, Tables IV and V, Fig. 3 (seconds)
python3 check_paper.py        # recomputes every reported number and compares it with the paper
```

`run_all.py` rewrites `results/summary.json` and `results/REPORT.md`.

## Files

| File | Content |
|---|---|
| `strbench.py` | generator, detector, template narrator, rule extractor, matcher |
| `studies.py`, `run_all.py` | validation studies over five seeds |
| `runner_models.py` | runner for the LLM arms, including both prompts |
| `audit_extraction.py`, `direction.py` | audit of the free-form narratives |
| `check_paper.py` | number-by-number check against the paper |
| `results/bench_seed7_*.json` | the 150 cases: evidence, ground truth, template narratives |
| `results/arm_G_150_*.json` | narratives, extracted claims and scores of the exploratory run |
| `results/extraction_audit.json` | audit output, listing every mismatch with its sentence |

## Matcher versions

The arm G scores were produced by a matcher with two defects: a supported transfer claim was not credited to
its transaction, and a total of zero over zero transactions counted as supported. Both are fixed. Set
`strbench.AS_RUN = True` to reproduce the original scores (`audit_extraction.py` does this for the as-run
figures). The template and error-injection results are the same either way.

## About the exploratory run

The arm G run has no manifest: the exact model tag, the split between serving endpoints and the decoding
settings were not recorded. Do not cite its scores as the faithfulness of a named model. `GAPS.md` and
`paper_addendum.md` are working notes from July 2026; where they differ from the paper, the paper is right.
