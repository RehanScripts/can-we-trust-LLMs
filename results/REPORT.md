# strbench-repro: executed results

Independent reimplementation of the Grounded Narratives pipeline, built from the paper's specification and executed end to end. **These numbers characterize this reimplementation, not the earlier prototype harness.** Seeds: [7, 11, 23, 42, 101]. Runtime: 93.1s.


## 1. Streams and detector behavior across seeds

| Seed | Background tx | Injected tx | Total tx | Confirmed cases |
|---|---|---|---|---|
| 7 | 160,541 | 1,432 | 161,973 | 150/150 |
| 11 | 163,308 | 1,424 | 164,732 | 150/150 |
| 23 | 161,068 | 1,396 | 162,464 | 150/150 |
| 42 | 162,667 | 1,409 | 164,076 | 150/150 |
| 101 | 162,730 | 1,408 | 164,138 | 150/150 |

### Detector candidates by typology (full stream vs background-only), and recall on injections

| Seed | Typology | Cands (full) | Cands (bg-only) | Confirmed | Recall |
|---|---|---|---|---|---|
| 7 | fan_in | 2369 | 2276 | 30 | 100.0% |
| 7 | fan_out | 3394 | 3324 | 30 | 100.0% |
| 7 | cycle | 30 | 0 | 30 | 100.0% |
| 7 | scatter_gather | 30 | 0 | 30 | 100.0% |
| 7 | layered_chain | 158 | 0 | 30 | 100.0% |
| 11 | fan_in | 2633 | 2528 | 30 | 100.0% |
| 11 | fan_out | 3425 | 3347 | 30 | 100.0% |
| 11 | cycle | 30 | 0 | 30 | 100.0% |
| 11 | scatter_gather | 30 | 0 | 30 | 100.0% |
| 11 | layered_chain | 157 | 0 | 30 | 100.0% |
| 23 | fan_in | 2440 | 2334 | 30 | 100.0% |
| 23 | fan_out | 3500 | 3432 | 30 | 100.0% |
| 23 | cycle | 30 | 0 | 30 | 100.0% |
| 23 | scatter_gather | 30 | 0 | 30 | 100.0% |
| 23 | layered_chain | 145 | 0 | 30 | 100.0% |
| 42 | fan_in | 2563 | 2447 | 30 | 100.0% |
| 42 | fan_out | 3482 | 3399 | 30 | 100.0% |
| 42 | cycle | 30 | 0 | 30 | 100.0% |
| 42 | scatter_gather | 30 | 0 | 30 | 100.0% |
| 42 | layered_chain | 149 | 0 | 30 | 100.0% |
| 101 | fan_in | 2626 | 2518 | 30 | 100.0% |
| 101 | fan_out | 3505 | 3432 | 30 | 100.0% |
| 101 | cycle | 30 | 0 | 30 | 100.0% |
| 101 | scatter_gather | 30 | 0 | 30 | 100.0% |
| 101 | layered_chain | 153 | 0 | 30 | 100.0% |

## 2. Benchmark statistics (seed 7, means per case)

| Typology | Cases | V | E | K | Window (d) | Words |
|---|---|---|---|---|---|---|
| fan_in | 30 | 19.5 | 18.5 | 26.5 | 5.5 | 191 |
| fan_out | 30 | 18.9 | 17.9 | 25.7 | 5.6 | 187 |
| cycle | 30 | 18.8 | 18.8 | 15.1 | 10.6 | 171 |
| scatter_gather | 30 | 15.7 | 20.4 | 25.0 | 4.8 | 222 |
| layered_chain | 30 | 12.1 | 11.1 | 14.4 | 5.0 | 158 |

## 3. Extractor audit vs by-construction manifests

| Seed | Narratives | Claims | Precision | Recall |
|---|---|---|---|---|
| 7 | 150 | 11,150 | 1.0000 | 1.0000 |
| 11 | 150 | 11,089 | 1.0000 | 1.0000 |
| 23 | 150 | 10,896 | 1.0000 | 1.0000 |
| 42 | 150 | 10,991 | 1.0000 | 1.0000 |
| 101 | 150 | 10,973 | 1.0000 | 1.0000 |

## 4. System T under the automated metric

| Seed | Mode | GP (95% CI) | ER (95% CI) | GF1 | errors/100 |
|---|---|---|---|---|---|
| 7 | BASE | 1.0000 [100.0, 100.0] | 1.0000 [100.0, 100.0] | 1.0000 | none |
| 7 | EXT | 1.0000 [100.0, 100.0] | 1.0000 [100.0, 100.0] | 1.0000 | none |
| 11 | BASE | 1.0000 [100.0, 100.0] | 1.0000 [100.0, 100.0] | 1.0000 | none |
| 11 | EXT | 1.0000 [100.0, 100.0] | 1.0000 [100.0, 100.0] | 1.0000 | none |
| 23 | BASE | 1.0000 [100.0, 100.0] | 1.0000 [100.0, 100.0] | 1.0000 | none |
| 23 | EXT | 1.0000 [100.0, 100.0] | 1.0000 [100.0, 100.0] | 1.0000 | none |
| 42 | BASE | 1.0000 [100.0, 100.0] | 1.0000 [100.0, 100.0] | 1.0000 | none |
| 42 | EXT | 1.0000 [100.0, 100.0] | 1.0000 [100.0, 100.0] | 1.0000 | none |
| 101 | BASE | 1.0000 [100.0, 100.0] | 1.0000 [100.0, 100.0] | 1.0000 | none |
| 101 | EXT | 1.0000 [100.0, 100.0] | 1.0000 [100.0, 100.0] | 1.0000 | none |

## 5. Single-error injection, pooled across all seeds (BASE matcher)

| Code | Detected | Trials | Rate | Clopper-Pearson 95% |
|---|---|---|---|---|
| H1 | 750 | 750 | 100.0% | [99.5, 100.0] |
| H2 | 750 | 750 | 100.0% | [99.5, 100.0] |
| H3 | 750 | 750 | 100.0% | [99.5, 100.0] |
| H4 | 750 | 750 | 100.0% | [99.5, 100.0] |
| O1 | 750 | 750 | 100.0% | [99.5, 100.0] |
| clean FP | 0 | 750 | 0.0% | [0.0, 0.5] |

### Error-code co-occurrence under single injections (seed 7)

| Injected \ Flagged | H1 | H2 | H3 | H4 | O1 |
|---|---|---|---|---|---|
| H1 | 150 | 0 | 0 | 150 | 30 |
| H2 | 0 | 150 | 0 | 0 | 0 |
| H3 | 0 | 0 | 150 | 0 | 0 |
| H4 | 0 | 0 | 0 | 150 | 0 |
| O1 | 0 | 0 | 0 | 0 | 150 |

### O1 -> H2 coupling by typology (seed 7)

| Typology | H2 co-flag on O1 injection | n | Rate |
|---|---|---|---|
| cycle | 0 | 30 | 0.0% |
| fan_in | 0 | 30 | 0.0% |
| fan_out | 0 | 30 | 0.0% |
| layered_chain | 0 | 30 | 0.0% |
| scatter_gather | 0 | 30 | 0.0% |

### Wrong totals still refused by the matcher

| Seed | Amount off | Count off by one | One transaction left out |
|---|---|---|---|
| 7 | 2400/2400 | 2400/2400 | 2151/2400 |
| 11 | 2400/2400 | 2400/2400 | 2132/2400 |
| 23 | 2400/2400 | 2400/2400 | 2164/2400 |
| 42 | 2400/2400 | 2400/2400 | 2150/2400 |
| 101 | 2400/2400 | 2400/2400 | 2122/2400 |

## 6. Multi-error injection (seed 7, BASE)

| k errors | All injected codes flagged | Per-code recall |
|---|---|---|
| 2 | 150/150 (100.0%) | H1:100.0%, H2:100.0%, H3:100.0%, H4:100.0%, O1:100.0% |
| 3 | 150/150 (100.0%) | H1:100.0%, H2:100.0%, H3:100.0%, H4:100.0%, O1:100.0% |
| 4 | 148/148 (100.0%) | H1:100.0%, H2:100.0%, H3:100.0%, H4:100.0%, O1:100.0% |

## 7. Rule-extractor recall under meaning-preserving surface variation (seed 7)

| Transform | Manifest claims | Extractor recall |
|---|---|---|
| P1 date-words | 11,150 | 10.1% |
| P2 indian-grouping | 11,150 | 100.0% |
| P3 passive-voice | 11,150 | 11.4% |
| P4 actor-first | 11,150 | 11.4% |
| P5 merged-sentences | 11,150 | 14.6% |

## 8. Blind-spot closure: BASE vs EXT matcher (seed 7)

| Perturbation | BASE detection | EXT detection |
|---|---|---|
| Channel distortion | 0/150 | 150/150 |
| Same-day order swap (chains) | 0/21 | 21/21 |

EXT false positives on clean narratives: 0/150.


False statements for which no claim type exists, passed by both matcher settings without a flag: institution 150/150, jurisdiction 150/150, number of accounts 150/150, number of transfers 60/60.


### Single-error detection under EXT matcher (seed 7)

| Code | Rate | 95% CI |
|---|---|---|
| H1 | 100.0% | [97.6, 100.0] |
| H2 | 100.0% | [97.6, 100.0] |
| H3 | 100.0% | [97.6, 100.0] |
| H4 | 100.0% | [97.6, 100.0] |
| O1 | 100.0% | [97.6, 100.0] |

## 9. Power analysis for the pre-specified hypotheses

Paired Wilcoxon on per-case GP, n=150 cases, alpha=0.0125 (Holm worst case across four hypotheses); simulated per-claim error model (claims/narrative ~ N(44,8), shared case difficulty):

| Delta in per-claim error rate | Power |
|---|---|
| 0.005 | 0.10 |
| 0.010 | 0.48 |
| 0.020 | 0.98 |
| 0.030 | 1.00 |
| 0.050 | 1.00 |

Verification-time study as specified (n=15, paired, two-sided alpha=0.05): minimal detectable effect **dz = 0.78** at 80% power. To detect a medium effect (dz = 0.5) at 80% power requires **n = 34** cases.

