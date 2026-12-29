"""Run everything. Writes results/summary.json and results/REPORT.md.
All tables in REPORT.md are generated programmatically from executed results."""

import json
import os
import sys
import time

import numpy as np

import strbench as sb
import studies as st

SEEDS = [7, 11, 23, 42, 101]
OUT = os.path.join(os.path.dirname(__file__), "results")
os.makedirs(OUT, exist_ok=True)


def pct(x):
    return "-" if x is None else f"{100 * x:.1f}%"


def ci_str(ci):
    return "-" if ci is None else f"[{100 * ci[0]:.1f}, {100 * ci[1]:.1f}]"


def main():
    t0 = time.time()
    all_seed = {}
    primary = None
    for seed in SEEDS:
        print(f"== seed {seed} ==", flush=True)
        built = sb.build(seed)
        summ = st.seed_summary(built)
        summ["extractor_audit"] = st.extractor_audit(built)
        tscore = st.score_system_T(built, mode="BASE")
        summ["T_BASE"] = {k: v for k, v in tscore.items() if k != "rows"}
        tscore_ext = st.score_system_T(built, mode="EXT")
        summ["T_EXT"] = {k: v for k, v in tscore_ext.items() if k != "rows"}
        summ["single_error_BASE"] = st.single_error_study(built, mode="BASE",
                                                          seed=1000 + seed)
        summ["wrong_totals"] = st.wrong_total_study(built, seed=4242 + seed)
        all_seed[seed] = summ
        if seed == SEEDS[0]:
            primary = built
    p = all_seed[SEEDS[0]]

    # deep studies on primary seed
    deep = {
        "single_error_EXT": st.single_error_study(primary, mode="EXT", seed=31),
        "multi_error_BASE": st.multi_error_study(primary, mode="BASE"),
        "coupling_O1_H2": st.coupling_by_typology(primary, mode="BASE"),
        "paraphrase": st.paraphrase_study(primary),
        "blind_spots": st.blind_spot_study(primary),
        "unscored_statements": st.unscored_study(primary),
        "power_wilcoxon": st.power_wilcoxon_gp(),
        "power_timing_n15": st.power_timing(15),
    }

    # pooled single-error across seeds (BASE)
    pooled = {c: [0, 0] for c in st.AUTOMATABLE}
    fp_pool = [0, 0]
    for seed in SEEDS:
        se = all_seed[seed]["single_error_BASE"]
        for c in st.AUTOMATABLE:
            pooled[c][0] += se["per_code"][c]["detected"]
            pooled[c][1] += se["per_code"][c]["n"]
        fp_pool[0] += se["fp_clean"]
        fp_pool[1] += se["n_clean"]
    pooled_out = {c: {"k": v[0], "n": v[1], "rate": v[0] / v[1],
                      "ci": st.cp_interval(v[0], v[1])} for c, v in pooled.items()}
    deep["single_error_pooled_BASE"] = {"per_code": pooled_out,
                                        "fp": {"k": fp_pool[0], "n": fp_pool[1],
                                               "ci": st.cp_interval(*fp_pool)}}

    results = {"seeds": SEEDS, "per_seed": all_seed, "deep": deep,
               "runtime_s": round(time.time() - t0, 1)}
    with open(os.path.join(OUT, "summary.json"), "w") as f:
        json.dump(results, f, indent=1, default=str)

    write_report(results)
    dump_case_subset(primary)
    print(f"done in {results['runtime_s']}s")


def dump_case_subset(built, per_typ=2):
    """Compact stratified subset for the model-arm artifact runner."""
    by_typ = {}
    for c in built["cases"]:
        by_typ.setdefault(c["case"]["typology"], []).append(c)
    subset = []
    for t in sb.TYPOLOGIES:
        for c in by_typ.get(t, [])[:per_typ]:
            subset.append({
                "evidence": c["ser"],
                "gt": {"pattern_tx_ids": [x.tx_id for x in c["case"]["pattern_txs"]],
                       "K": c["case"]["K"],
                       "counterparties": c["case"]["counterparties"]},
                "t_narrative": c["narrative"],
                "t_manifest": c["manifest"],
            })
    with open(os.path.join(OUT, "artifact_cases.json"), "w") as f:
        json.dump(subset, f, separators=(",", ":"), default=str)


def write_report(R):
    L = []
    A = L.append
    seeds = R["seeds"]
    p0 = R["per_seed"][seeds[0]]
    A("# strbench-repro: executed results\n")
    A("Independent reimplementation of the Grounded Narratives pipeline, built "
      "from the paper's specification and executed end to end. **These numbers "
      "characterize this reimplementation, not the earlier prototype harness.** "
      f"Seeds: {seeds}. Runtime: {R['runtime_s']}s.\n")

    A("\n## 1. Streams and detector behavior across seeds\n")
    A("| Seed | Background tx | Injected tx | Total tx | Confirmed cases |")
    A("|---|---|---|---|---|")
    for s in seeds:
        d = R["per_seed"][s]
        A(f"| {s} | {d['n_background']:,} | {d['n_injected_tx']:,} | "
          f"{d['n_total_tx']:,} | {sum(d['confirmed'].values())}/150 |")

    A("\n### Detector candidates by typology (full stream vs background-only), "
      "and recall on injections\n")
    A("| Seed | Typology | Cands (full) | Cands (bg-only) | Confirmed | Recall |")
    A("|---|---|---|---|---|---|")
    for s in seeds:
        d = R["per_seed"][s]
        for t in sb.TYPOLOGIES:
            A(f"| {s} | {t} | {d['candidates_full'].get(t, 0)} | "
              f"{d['candidates_bg_only'].get(t, 0)} | {d['confirmed'].get(t, 0)} | "
              f"{pct(d['recall'][t])} |")

    A(f"\n## 2. Benchmark statistics (seed {seeds[0]}, means per case)\n")
    A("| Typology | Cases | V | E | K | Window (d) | Words |")
    A("|---|---|---|---|---|---|---|")
    for t in sb.TYPOLOGIES:
        b = p0["bench_stats"].get(t)
        if not b:
            continue
        n = p0["confirmed"].get(t, 0)
        A(f"| {t} | {n} | {b['V']:.1f} | {b['E']:.1f} | {b['K']:.1f} | "
          f"{b['win']:.1f} | {b['words']:.0f} |")

    A("\n## 3. Extractor audit vs by-construction manifests\n")
    A("| Seed | Narratives | Claims | Precision | Recall |")
    A("|---|---|---|---|---|")
    for s in seeds:
        a = R["per_seed"][s]["extractor_audit"]
        A(f"| {s} | {a['n_narratives']} | {a['claims_total']:,} | "
          f"{a['precision']:.4f} | {a['recall']:.4f} |")

    A("\n## 4. System T under the automated metric\n")
    A("| Seed | Mode | GP (95% CI) | ER (95% CI) | GF1 | errors/100 |")
    A("|---|---|---|---|---|---|")
    for s in seeds:
        for mode in ("T_BASE", "T_EXT"):
            d = R["per_seed"][s][mode]
            e = ", ".join(f"{k}:{v:.1f}" for k, v in sorted(d["errors_per100"].items())) or "none"
            A(f"| {s} | {mode[2:]} | {d['GP_mean']:.4f} {ci_str(d['GP_ci'])} | "
              f"{d['ER_mean']:.4f} {ci_str(d['ER_ci'])} | {d['GF1_mean']:.4f} | {e} |")

    A("\n## 5. Single-error injection, pooled across all seeds (BASE matcher)\n")
    pe = R["deep"]["single_error_pooled_BASE"]
    A("| Code | Detected | Trials | Rate | Clopper-Pearson 95% |")
    A("|---|---|---|---|---|")
    for c in st.AUTOMATABLE:
        d = pe["per_code"][c]
        A(f"| {c} | {d['k']} | {d['n']} | {pct(d['rate'])} | {ci_str(d['ci'])} |")
    fp = pe["fp"]
    A(f"| clean FP | {fp['k']} | {fp['n']} | {pct(fp['k'] / fp['n'])} | "
      f"{ci_str(fp['ci'])} |")

    A(f"\n### Error-code co-occurrence under single injections (seed {seeds[0]})\n")
    co = R["per_seed"][seeds[0]]["single_error_BASE"]["cooccurrence"]
    codes = ["H1", "H2", "H3", "H4", "O1"]
    A("| Injected \\ Flagged | " + " | ".join(codes) + " |")
    A("|" + "---|" * (len(codes) + 1))
    for inj in codes:
        row = co.get(inj, {})
        A(f"| {inj} | " + " | ".join(str(row.get(c, 0)) for c in codes) + " |")

    A("\n### O1 -> H2 coupling by typology (seed {})\n".format(seeds[0]))
    A("| Typology | H2 co-flag on O1 injection | n | Rate |")
    A("|---|---|---|---|")
    for t, d in sorted(R["deep"]["coupling_O1_H2"].items()):
        A(f"| {t} | {d['h2_co']} | {d['n']} | {pct(d['rate'])} |")

    A("\n### Wrong totals still refused by the matcher\n")
    A("| Seed | Amount off | Count off by one | One transaction left out |")
    A("|---|---|---|---|")
    for s in seeds:
        w = R["per_seed"][s]["wrong_totals"]
        A(f"| {s} | " + " | ".join(f"{w[k]['refused']}/{w[k]['n']}" for k in ("amount", "count", "one_left_out")) + " |")

    A("\n## 6. Multi-error injection (seed {}, BASE)\n".format(seeds[0]))
    A("| k errors | All injected codes flagged | Per-code recall |")
    A("|---|---|---|")
    for k, d in R["deep"]["multi_error_BASE"].items():
        pc = ", ".join(f"{c}:{pct(v['rate'])}" for c, v in sorted(d["per_code"].items()))
        a = d["all_codes_flagged"]
        A(f"| {k} | {a['k']}/{a['n']} ({pct(a['rate'])}) | {pc} |")

    A("\n## 7. Rule-extractor recall under meaning-preserving surface variation "
      "(seed {})\n".format(seeds[0]))
    A("| Transform | Manifest claims | Extractor recall |")
    A("|---|---|---|")
    for name, d in R["deep"]["paraphrase"].items():
        A(f"| {name} | {d['claims']:,} | {pct(d['recall'])} |")

    A("\n## 8. Blind-spot closure: BASE vs EXT matcher (seed {})\n".format(seeds[0]))
    bs = R["deep"]["blind_spots"]
    A("| Perturbation | BASE detection | EXT detection |")
    A("|---|---|---|")
    ch = bs["channel"]
    A(f"| Channel distortion | {ch['BASE']['k']}/{ch['BASE']['n']} | "
      f"{ch['EXT']['k']}/{ch['EXT']['n']} |")
    od = bs["same_day_order"]
    A(f"| Same-day order swap (chains) | {od['BASE']['k']}/{od['BASE']['n']} | "
      f"{od['EXT']['k']}/{od['EXT']['n']} |")
    A(f"\nEXT false positives on clean narratives: {bs['ext_fp_clean']}/{bs['n_clean']}.\n")
    A("\nFalse statements for which no claim type exists, passed by both matcher settings without a flag: " + ", ".join(
        f"{k.replace('_', ' ')} {v['unseen']}/{v['n']}" for k, v in R["deep"]["unscored_statements"].items()) + ".\n")

    A("\n### Single-error detection under EXT matcher (seed {})\n".format(seeds[0]))
    se = R["deep"]["single_error_EXT"]["per_code"]
    A("| Code | Rate | 95% CI |")
    A("|---|---|---|")
    for c in st.AUTOMATABLE:
        d = se[c]
        A(f"| {c} | {pct(d['rate'])} | {ci_str(d['ci'])} |")

    A("\n## 9. Power analysis for the pre-specified hypotheses\n")
    A("Paired Wilcoxon on per-case GP, n=150 cases, alpha=0.0125 (Holm worst "
      "case across four hypotheses); simulated per-claim error model "
      "(claims/narrative ~ N(44,8), shared case difficulty):\n")
    A("| Delta in per-claim error rate | Power |")
    A("|---|---|")
    for d, pw in R["deep"]["power_wilcoxon"].items():
        A(f"| {d:.3f} | {pw:.2f} |")
    pt = R["deep"]["power_timing_n15"]
    A(f"\nVerification-time study as specified (n={pt['n']}, paired, two-sided "
      f"alpha=0.05): minimal detectable effect **dz = {pt['mdes_dz']:.2f}** at 80% "
      f"power. To detect a medium effect (dz = 0.5) at 80% power requires "
      f"**n = {pt['n_for_dz_0.5']}** cases.\n")

    with open(os.path.join(OUT, "REPORT.md"), "w") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    sys.setrecursionlimit(100000)
    main()
