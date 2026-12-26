"""check_paper.py -- recompute every number printed in the paper and compare.

Order:  python3 run_all.py            (five seeds, about two minutes)
        python3 audit_extraction.py   (free-form audit, seconds)
        python3 compare_arms.py       (second extractor and narrator, seconds)
        python3 hardset.py            (the 50 harder cases, seconds)
        python3 hard_arms.py          (narrators on the harder cases, seconds)
        python3 check_paper.py        (this file)
"""
import collections
import datetime as dt
import json
import os
import re

import numpy as np

import strbench as sb

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")


def load(name):
    with open(os.path.join(RES, name)) as f:
        return json.load(f)


S, A = load("summary.json"), load("extraction_audit.json")
B = sb.build(7)
cases, env = B["cases"], B["env"]
CHECKS = []


def eq(where, printed, value, fmt="{:,}"):
    CHECKS.append((where, printed, fmt.format(value) if not isinstance(value, str) else value))


def pct(x, d=1):
    return f"{100 * x:.{d}f}"


def rng(xs):
    xs = list(xs)
    return f"{min(xs)}-{max(xs)}"


# ---- Section 4: benchmark
eq("4.1 accounts", "4,000", len(env["accounts"]))
eq("4.1 reserved pool", "1,400", len(env["reserved"]))
eq("4.1 background", "160,541", env["n_background"])
eq("4.1 injected", "1,432", sum(len(c["pattern_txs"]) for c in env["injected"]))
eq("4.1 stream", "161,973", len(env["txs"]))
by = {t: [c for c in cases if c["case"]["typology"] == t] for t in sb.TYPOLOGIES}
ncp = lambda t: [len(c["case"]["counterparties"]) for c in by[t]]
eq("4.1 fan-in senders", "10-13", rng(ncp("fan_in")))
eq("4.1 fan-out receivers", "10-13", rng(ncp("fan_out")))
eq("4.1 cycle intermediaries", "4-6", rng(ncp("cycle")))
eq("4.1 mules (collector excluded)", "5-8", rng(n - 1 for n in ncp("scatter_gather")))
eq("4.1 chain hops", "4-6", rng(len(c["case"]["pattern_txs"]) for c in by["layered_chain"]))
used = [a for c in env["injected"] for a in [c["focal"], *c["counterparties"]]]
eq("4.1 no shared accounts", "True", str(len(used) == len(set(used))))
full = collections.Counter(c["typology"] for c in B["cands"])
back = collections.Counter(c["typology"] for c in B["cands_bg"])
TAB1 = {"fan_in": "2,369 2,276 30 19.5 18.5 11.8 26.5 5.5", "fan_out": "3,394 3,324 30 18.9 17.9 11.4 25.7 5.6",
        "cycle": "30 0 30 18.8 18.8 6.1 15.1 10.6", "scatter_gather": "30 0 30 15.7 20.4 13.3 25.0 4.8",
        "layered_chain": "158 0 30 12.1 11.1 5.2 14.4 5.0", "all": "5,981 5,600 150 17.0 17.3 9.5 21.4 6.3"}


def row(cs, f, b):
    m = lambda g: f"{np.mean([g(c) for c in cs]):.1f}"
    days = lambda c: (c["case"]["window"][1] - c["case"]["window"][0]).days + 1
    return " ".join([f"{f:,}", f"{b:,}", str(len(cs)), m(lambda c: len(c["ser"]["nodes"])),
                     m(lambda c: len(c["ser"]["transactions"])), m(lambda c: len(c["case"]["pattern_txs"])),
                     m(lambda c: len(c["case"]["K"])), m(days)])


for t in sb.TYPOLOGIES:
    eq(f"Table 1 {t}", TAB1[t], row(by[t], full[t], back[t]))
eq("Table 1 all", TAB1["all"], row(cases, sum(full.values()), sum(back.values())))
eq("3.2 |K| range", "12-29", rng(len(c["case"]["K"]) for c in cases))
conf = {c["focal"] for c in B["confirmed"] if c["typology"] == "layered_chain"}
multi = {a for c in env["injected"] if c["typology"] in ("cycle", "layered_chain")
         for a in [c["focal"], *c["counterparties"]]}
extra = [c for c in B["cands"] if c["typology"] == "layered_chain" and c["focal"] not in conf]
eq("4.2 surplus chain candidates", "128", len(extra))
eq("4.2 all start at injected accounts", "True", str(all(c["focal"] in multi for c in extra)))
eq("4.2 confirmed at each seed", "150 150 150 150 150",
   " ".join(str(sum(p["confirmed"].values())) for p in S["per_seed"].values()))
E = sum(len(c["ser"]["transactions"]) for c in cases)
P = sum(len(c["case"]["pattern_txs"]) for c in cases)
eq("4.3 distractor share %", "45", pct(1 - P / E, 0))
eq("4.3 distractors per case", "7.8", (E - P) / 150, "{:.1f}")

# ---- Section 5: validation
ex = [p["extractor_audit"] for p in S["per_seed"].values()]
eq("5.3 claims, five seeds", "55,099", sum(x["claims_total"] for x in ex))
eq("5.3 claims, seed 7", "11,150", ex[0]["claims_total"])
eq("5.3 claims per narrative", "74", ex[0]["mean_claims"], "{:.0f}")
eq("5.3 extraction errors", "0", sum(x["fp"] + x["fn"] for x in ex))
par = S["deep"]["paraphrase"]
eq("5.3 paraphrase recall %", "10.1 11.4 11.4 14.6 100.0",
   " ".join(pct(next(v["recall"] for k, v in par.items() if k.startswith(p))) for p in ("P1", "P3", "P4", "P5", "P2")))
pool = S["deep"]["single_error_pooled_BASE"]
eq("Table 3 detections", "750/750 " * 5, " ".join(f"{pool['per_code'][c]['k']}/{pool['per_code'][c]['n']}" for c in
                                                 ("H1", "H2", "H3", "H4", "O1")) + " ")
eq("Table 3 CI", "[99.5, 100.0]", "[{:.1f}, {:.1f}]".format(*(100 * x for x in pool["per_code"]["H1"]["ci"])))
eq("Table 3 clean flagged", "0/750 [0.0, 0.5]", "{}/{} [{:.1f}, {:.1f}]".format(
    pool["fp"]["k"], pool["fp"]["n"], *(100 * x for x in pool["fp"]["ci"])))
co = S["per_seed"]["7"]["single_error_BASE"]["cooccurrence"]
eq("5.4 H1 edit also raises H4, O1", "150 30", f"{co['H1']['H4']} {co['H1']['O1']}")
eq("5.4 O1 edit raises no other code", "['O1']", str(sorted(co["O1"])))
me = S["deep"]["multi_error_BASE"]
eq("5.4 multi-error", "150/150 150/150 148/148", " ".join(
    "{k}/{n}".format(**me[k]["all_codes_flagged"]) for k in ("2", "3", "4")))
bs = S["deep"]["blind_spots"]
eq("5.4 blind spots, base", "0/150 0/21", "{k}/{n} ".format(**bs["channel"]["BASE"]) + "{k}/{n}".format(**bs["same_day_order"]["BASE"]))
eq("5.4 blind spots, extended", "150/150 21/21", "{k}/{n} ".format(**bs["channel"]["EXT"]) + "{k}/{n}".format(**bs["same_day_order"]["EXT"]))
eq("5.4 extended false positives", "0", bs["ext_fp_clean"])

# ---- Section 6: template
eq("VI System T scores and flags, all seeds and settings", "True", str(all(
    p[m]["GP_mean"] == p[m]["ER_mean"] == p[m]["GF1_mean"] == 1.0 and not p[m]["errors_per100"]
    for p in S["per_seed"].values() for m in ("T_BASE", "T_EXT"))))
w = [len(c["narrative"].split()) for c in cases]
eq("VI words mean", "186", np.mean(w), "{:.0f}")
eq("VI words range", "141-251", rng(w))
eq("VI below 150 words, all chains", "9 True", "{} {}".format(sum(x < 150 for x in w), all(
    c["case"]["typology"] == "layered_chain" for c, x in zip(cases, w) if x < 150)))

# ---- Section 7: power
pw, pt = S["deep"]["power_wilcoxon"], S["deep"]["power_timing_n15"]
eq("7.3 timing study d_z, n", "0.78 34", f"{pt['mdes_dz']:.2f} {pt['n_for_dz_0.5']}")
eq("7.4 power at 1 and 2 points", "0.48 0.98", f"{pw['0.01']:.2f} {pw['0.02']:.2f}")

# ---- Section 8: free-form run
nw = A["narrative_words"]
eq("8.1 words", "263 107-510", f"{nw['mean']:.0f} {nw['min']}-{nw['max']}")
gen = {g["case_id"]: g["narrative"] for g in load("arm_G_150_gen.json")}
eq("8.1 narratives that stop mid-sentence", "2", sum(not re.search(r'[.!?)"*]\s*$', g.strip()) for g in gen.values()))
eq("8.1 arm F narratives", "45", len(load("arm_F_150_gen.json")))
X = A["scores_EXT"]
TAB4 = {"fan_in": "0.697 0.550 0.574 13.8", "fan_out": "0.597 0.433 0.476 10.1", "cycle": "0.638 0.478 0.513 8.2",
        "scatter_gather": "0.694 0.550 0.583 8.7", "layered_chain": "0.732 0.664 0.677 7.8", "all": "0.671 0.535 0.564 9.8"}
for t, p in TAB4.items():
    eq(f"Table 4 {t}", p, "{GP:.3f} {ER:.3f} {GF1:.3f} ".format(**X[t]) + pct(X[t]["skip_rate"]))
rows = load("arm_G_150_scores.json")["cases"]


def boot(v):
    v = np.array(v, float)
    m = v[np.random.default_rng(0).integers(0, len(v), (10000, len(v)))].mean(axis=1)
    return "[{:.3f}, {:.3f}]".format(*np.quantile(m, [.025, .975]))


for k, p in (("GP", "[0.645, 0.698]"), ("ER", "[0.495, 0.575]"), ("GF1", "[0.532, 0.596]")):
    eq(f"Table 4 CI {k}", p, boot([r[k] for r in rows if r[k] is not None]))
eq("Table 4 note: cases with GP", "28 148", f"{X['scatter_gather']['n_gp_defined']} {X['all']['n_gp_defined']}")
eq("Table 4 note: base matcher", "0.696 0.528 0.570", "{GP:.3f} {ER:.3f} {GF1:.3f}".format(**A["scores_BASE"]["all"]))
e = X["all"]["errors"]
eq("8.2 flags H2 H4 H3 H1 O1", "1,174 771 414 108 1,525", " ".join(f"{e[k]:,}" for k in ("H2", "H4", "H3", "H1", "O1")))
raw = collections.Counter(c["type"] for x in load("arm_G_150_claims.json") for c in x["claims"])
bt, L = A["loss"]["by_type"], A["loss"]
NAMES = {"Account": ["ENTITY"], "Institution": ["INST"], "Amount": ["VALUE"], "Date": ["TEMPORAL"], "Transfer": ["REL"],
         "Channel": ["CHANNEL"], "Order": ["ORDER"], "Restated amount": ["AGG_TXAMT"],
         "Account total": ["AGG_TOTAL_IN", "AGG_TOTAL_OUT"], "Window": ["WINDOW"]}
TAB5 = {"Account": "928 4 38 0 886", "Institution": "1035 4 38 32 961", "Amount": "1424 699 562 3 160",
        "Date": "1231 18 114 119 980", "Transfer": "1429 31 343 428 627", "Channel": "504 1 178 155 170",
        "Order": "364 1 34 99 230", "Restated amount": "294 6 19 20 249", "Account total": "257 0 18 219 20",
        "Window": "205 0 17 31 157"}
tot = collections.Counter()
for n, ts in NAMES.items():
    g = lambda k: sum(bt[t].get(k, 0) for t in ts)
    v = [sum(raw[t] for t in ts), None, g("ill_typed_scored_as_fabrication"), g("unsupported_well_typed"),
         g("supported") + g("vacuously_supported")]
    v[1] = v[0] - sum(v[2:])
    eq(f"Table 5 {n}", TAB5[n], " ".join(map(str, v)))
    tot.update(dict(enumerate(v)))
inf = raw["INFER"] - bt["INFER"]["inferential"]
eq("Table 5 inference", "176 2 174", f"{raw['INFER']} {inf} {bt['INFER']['inferential']}")
eq("Table 5 all", "7847 766 1361 1106 4440", " ".join(map(str, [tot[0] + raw["INFER"], tot[1] + inf, tot[2], tot[3], tot[4]])))
si = L["schema_invalid"]
eq("8.3 missing, bare, swapped, too many", "575 536 149 42", "{} {} {} {}".format(
    si["too_few_arguments"], L["too_few_by_type"]["VALUE"], si["transposed_arguments"], si["too_many_arguments"]))
eq("8.3 too many, share %", "0.5", pct(si["too_many_arguments"] / L["raw"]))
uns = L["verdicts"]["ill_typed_scored_as_fabrication"] + L["verdicts"]["unsupported_well_typed"]
eq("8.3 unsupported verdicts, ill-typed share %", "2,467 55", f"{uns:,} {pct(L['ill_typed_share_of_unsupported'], 0)}")
eq("8.3 GP without ill-typed", "0.828", L["GP_excluding_ill_typed"], "{:.3f}")
eq("8.3 chunks", "235 12", f"{A['chunks']['with_tx_ids']} {A['chunks']['no_trace']}")
cites = lambda i: len(re.findall(r"TX\d{7}", gen[i]))
eq("8.3 empty cases and their citations", "case_093 22 case_118 13",
   " ".join(f"{i} {cites(i)}" for i in A["cases_with_no_checkable_claim"]))
v, r = A["value_claims"], A["repair"]
eq("8.3 amount claims, usable, supported", "1,424 163 160", f"{v['raw']:,} {v['usable_tx_and_amount']} {v['supported']}")
eq("8.3 usable %", "11", pct(v["usable_tx_and_amount"] / v["raw"], 0))
eq("8.3 bare amounts found; swaps that hold", "471/536 134/149", "{}/{} {}/{}".format(
    r["of_which_equal_an_evidence_amount"], r["unanchored_amounts"], r["of_which_supported_after_swap"], r["transposed"]))
eq("8.3 identifiers", "2 8,150", "{absent_from_narrative} {emitted:,}".format(**A["extractor_identifiers"]))
T = A["text"]
R = T["rates"]
eq("8.4 accounts", "0 2,321", f"{T['account_mentions_not_in_evidence']} {T['account_mentions']:,}")
eq("8.4 transactions", "1 1,784", f"{T['tx_mentions_not_in_evidence']} {T['tx_mentions']:,}")
eq("8.4 banks", "1 1,586", f"{T['bank_mentions_not_in_evidence']} {T['bank_mentions']:,}")
for k, p in (("amount", "53 1,694 3.1 (1.7-4.8)"), ("date", "48 1,052 4.6 (3.1-6.2)"),
             ("parties", "262 1,685 15.5 (11.8-19.7)"), ("pattern_tx_omitted", "364 1,432 25.4 (20.9-30.1)")):
    q = R[k]
    eq(f"8.4 {k}", p, f"{q['wrong']} {q['checked']:,} {pct(q['rate'])} ({pct(q['ci95'][0])}-{pct(q['ci95'][1])})")
eq("Abstract: amounts right %", "97", pct(1 - R["amount"]["rate"], 0))
am = A["amount_mismatches"]
p10 = sum(any(abs(got - true * 10.0 ** k) < 0.011 for k in (-3, -2, -1, 1, 2, 3)) for _, _, true, got, _ in am)
eq("8.4 power of ten; paise dropped", "12 10", f"{p10} {sum(got == int(true) for _, _, true, got, _ in am)}")
d = [abs((dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days) for _, _, a, b, _ in A["date_mismatches"]]
eq("8.4 dates off by one day", "44", d.count(1))
ev = {x["case_id"]: x for x in load("bench_seed7_evidence.json")}
wp = [x for x in A["party_mismatches"] if x[2] == "wrong_party"]
foc = sum(ev[c]["focal_account"] in said and ev[c]["focal_account"] not in true for c, _, _, true, said, _ in wp)
eq("8.4 reversed, wrong party, credited to focal", "141 121 119", f"{T['parties_reversed']} {len(wp)} {foc}")
eq("8.4 narratives affected; scatter-gather; re-consolidation", "64 153 96", "{} {} {}".format(
    R["parties"]["narratives_affected"], T["party_errors_by_typology"]["scatter_gather"],
    T["scatter_gather_party_errors_by_leg"]["re-consolidation"]))
cov, n = A["metric_pattern_tx_covered"]
eq("8.4 omitted per metric; of those cited", "741 377", f"{n - cov} {n - cov - R['pattern_tx_omitted']['wrong']}")
sc = lambda *ts: (sum(bt[t].get(k, 0) for t in ts for k in ("ill_typed_scored_as_fabrication", "unsupported_well_typed")),
                  sum(sum(bt[t].values()) for t in ts))
for lab, ts, p in (("accounts, banks", ("ENTITY", "INST"), "108 1,955 5.5"), ("amounts", ("VALUE",), "565 725 77.9"),
                   ("dates", ("TEMPORAL",), "233 1,213 19.2"), ("payer and payee", ("REL",), "771 1,398 55.2")):
    a, b = sc(*ts)
    eq(f"Fig. 3 pipeline: {lab}", p, f"{a} {b:,} {pct(a / b)}")
eq("Fig. 3 pipeline: omitted", "741 1,432 51.7", f"{n - cov} {n:,} {pct(1 - cov / n)}")
eq("Fig. 3 text: accounts and banks", "1 3,907", f"{T['bank_mentions_not_in_evidence']} {T['account_mentions'] + T['bank_mentions']:,}")
fx = A["scores_EXT_corrected"]
eq("8.5 corrected ER and GP", "0.561 0.673", f"{fx['ER']:.3f} {fx['GP']:.3f}")

# ---- Section 8.6
C = load("arm_C_audit.json")
row = lambda k: "{claims:,} {rejected} {flagged} {flagged_ill_typed} {GP:.3f} {ER:.3f}".format(**C["pipeline"][k])
eq("Table 6 arm G by Llama", "1,680 161 543 309 0.690 0.629", row("G_by_llama"))
eq("Table 6 arm G by Sonnet", "1,735 6 113 31 0.942 0.813", row("G_by_sonnet"))
eq("Table 6 arm C by Sonnet", "1,883 0 0 0 1.000 0.993", row("C_by_sonnet"))
for k, p in (("G_by_llama", "1/12 4/4 14/42"), ("G_by_sonnet", "12/12 4/4 37/42")):
    m = C["agreement_with_direct_check"][k]
    eq(f"Table 6 agreement {k}", p, " ".join(f"{m[x]['both']}/{m[x]['direct']}" for x in ("amount", "date", "parties")))
p1, p2 = C["pipeline"]["G_by_llama"], C["pipeline"]["G_by_sonnet"]
eq("8.6 rejected and ill-typed", "470 37", f"{p1['rejected'] + p1['ill_typed']} {p2['rejected'] + p2['ill_typed']}")
m = C["agreement_with_direct_check"]["G_by_sonnet"]
wf, both = p2["flagged"] - p2["flagged_ill_typed"], sum(v["both"] for v in m.values())
eq("8.6 well-formed flags, shared, others, dates among them", "82 53 29 17",
   f"{wf} {both} {wf - both} {len(m['date']['extractor_only'])}")
t = C["arm_C_text"]
eq("8.6 arm C words", "259 203 310", "{mean:.0f} {min} {max}".format(**C["arm_C_words"]))
eq("8.6 arm C accounts, amounts, dates, parties, omitted", "0/2,574 0/2,066 0/858 0/1,961 0/1,432",
   f"{t['account_mentions_not_in_evidence']}/{t['account_mentions']:,} " + " ".join(
       f"{t['rates'][k]['wrong']}/{t['rates'][k]['checked']:,}" for k in ("amount", "date", "parties", "pattern_tx_omitted")))
eq("8.6 upper limit, 0 of 150", "2.4", pct(1 - 0.025 ** (1 / 150)))
da = C["derived_amounts"]
eq("8.6 totals and differences; rest are round thresholds", "210 True", "{} {}".format(
    da["equal_a_total_or_difference"], all(x[1] % 1000 == 0 for x in da["left_to_read"])))
gt7 = {g["case_id"]: g for g in load("bench_seed7_groundtruth.json")}
ev7 = {e["case_id"]: e for e in load("bench_seed7_evidence.json")}
e21, p21 = ev7["case_021"], set(gt7["case_021"]["pattern_tx_ids"])
bank = {n["account_id"]: n["institution"] for n in e21["nodes"]}
eq("8.6 case 021 senders, institutions", "10 9", "{} {}".format(
    len({x["src"] for x in e21["transactions"] if x["tx_id"] in p21}),
    len({bank[x["src"]] for x in e21["transactions"] if x["tx_id"] in p21})))


def true_total(cid, claim):
    """Is a stated total the sum of the pattern transactions, or of them and one more cited transaction?"""
    side = "dst" if claim[0] == "AGG_TOTAL_IN" else "src"
    T = [x for x in ev7[cid]["transactions"] if x[side] == claim[1]]
    P = [x for x in T if x["tx_id"] in gt7[cid]["pattern_tx_ids"]]
    return any(len(z) == claim[3] and sum(sb.minor(x["amount"]) for x in z) == claim[2]
               for z in [P] + [P + [x] for x in T if x not in P])


import runner_models as rm  # noqa: E402
xs = load("extract_sonnet_30.json")
sb.CITED_TOTALS, old = True, []
for cid in xs["sample"]:
    g = gt7[cid]
    old.append((cid, sb.score_narrative("", {"K": [tuple(k) for k in g["K"]], "focal": ev7[cid]["focal_account"],
                                             "counterparties": g["counterparties"]}, ev7[cid], mode="EXT",
                                        claims=[rm._to_tuple(x) for x in xs["arm_C"][cid]])))
sb.CITED_TOTALS = False
refused = [(cid, c) for cid, q in old for c, v, _ in q["verdicts"] if v not in ("SUPPORTED", "INFERENTIAL")]
eq("8.6 earlier rule: flags, of them totals, of them true", "14 14 14", "{} {} {}".format(
    len(refused), sum(c[0].startswith("AGG_TOTAL") for _, c in refused), sum(true_total(cid, c) for cid, c in refused)))
eq("8.6 earlier rule: arm C GP and ER", "0.993 0.922",
   "{:.3f} {:.3f}".format(np.mean([q["GP"] for _, q in old]), np.mean([q["ER"] for _, q in old])))

# ---- Section 8.7, harder cases
W = collections.Counter()
for v in S["per_seed"].values():
    for k, x in v["wrong_totals"].items():
        W[k] += x["refused"]
        W[k + "_n"] += x["n"]
eq("5.4 wrong totals refused", "24,000 24,000 10,719 12,000", "{:,} {:,} {:,} {:,}".format(
    W["amount"] + W["count"], W["amount_n"] + W["count_n"], W["one_left_out"], W["one_left_out_n"]))
H = load("hard_audit.json")
hs = H["hard_set"]
eq("8.7 hard set: cases, transactions, at the cap, ordinary", "50 59.5 21 17.3",
   f"{hs['cases']} {hs['tx_mean']:.1f} {hs['at_cap']} {hs['ordinary_tx_mean']:.1f}")
mk = H["marks"]
eq("4.4 marks: one block, whole rupees injected, background", "150/150 1,432/1,432 5/1,168",
   "{one_block}/{cases} {injected_whole:,}/{injected:,} {background_whole}/{background:,}".format(**mk["bench_seed7_"]))
eq("4.4 marks gone", "0 0 0 0", " ".join(str(mk[k][x]) for k in ("unmarked_hard_", "unmarked_ordinary_") for x in ("one_block", "injected_whole")))
om = lambda k: "{} [{}, {}]".format(pct(H[k]["omission"]["rate"]), *map(pct, H[k]["omission"]["ci95"]))
for k, p in (("ordinary_marked_llama", "28.2 [20.2, 36.7]"), ("ordinary_unmarked_haiku", "6.3 [1.7, 11.9]"), ("ordinary_marked_haiku", "8.8 [3.7, 14.3]"),
             ("ordinary_marked_opus", "0.0 [0.0, 0.0]"), ("hard_unmarked_haiku", "21.4 [15.2, 27.6]"), ("hard_marked_haiku", "30.7 [23.0, 37.9]"),
             ("hard_unmarked_haiku_complete", "0.2 [0.0, 0.7]"), ("hard_marked_haiku_complete", "0.0 [0.0, 0.0]"),
             ("hard_unmarked_opus", "0.0 [0.0, 0.0]"), ("hard_marked_opus", "0.0 [0.0, 0.0]")):
    eq(f"Table 7 omission {k}", p, om(k))


def errors(k):
    h, real = H[k], [x for x in load("flag_readings.json")["real"] if x[0] == k]
    n = {t: sum(x[1] == t for x in real) for t in ("amount", "date", "parties")}
    return " ".join(f"{n[t]}/{h[t]['checked']}" for t in n) + f" {len(h['after_reading']['false_counts'])}/{h['counts']['checked']}"


for k, p in (("ordinary_unmarked_haiku", "0/539 0/285 0/436 0/57"), ("hard_unmarked_haiku", "0/694 0/192 1/489 3/70"),
             ("hard_unmarked_haiku_complete", "0/724 0/287 0/492 0/64"), ("hard_unmarked_opus", "0/846 0/380 0/764 0/60")):
    eq(f"Table 7 errors {k}", p, errors(k))
eq("8.7 false counts on the marked harder cases", "5 0 0", " ".join(
    str(len(H[k]["after_reading"]["false_counts"])) for k in ("hard_marked_haiku", "hard_marked_opus", "hard_marked_haiku_complete")))
for k, p in (("haiku_unmarked_hard_minus_ordinary", "15.0 6.8 23.0"), ("haiku_hard_complete_minus_default", "-21.1 -27.4 -15.0"),
             ("haiku_hard_unmarked_minus_marked", "-9.3 -16.5 -2.2")):
    d = H["differences"][k]
    eq(f"8.7 {k}", p, " ".join(map(pct, (d["difference"], *d["ci95"]))))
u = [k for k in H if "_unmarked_" in k]
eq("8.7 flags on parties, unmarked runs; real", "52 1", "{} {}".format(
    sum(H[k]["parties"]["flagged"] for k in u), sum(H[k]["after_reading"]["real"] for k in u)))
h = H["hard_unmarked_haiku"]
eq("8.7 incomplete narratives, with partial listing; words", "25 21 231 220", "{} {} {:.0f} {:.0f}".format(
    h["omission"]["narratives_affected"], h["partial_listing"], h["words"], H["hard_unmarked_haiku_complete"]["words"]))
eq("8.7 upper limit, 0 of 50", "7.1", pct(1 - 0.025 ** (1 / 50)))
f2 = H["partial_second_arm"]
eq("8.1 unscored second model", "45 0/660 0/200 0/585 52/522 10.0", "{} {} {}/{} {}".format(
    f2["narratives"], " ".join(f"{f2[x]['flagged']}/{f2[x]['checked']}" for x in ("amount", "date", "parties")),
    f2["omission"]["omitted"], f2["omission"]["of"], pct(f2["omission"]["rate"])))
L8 = {c["case_id"]: c["claims"] for c in load("arm_G_150_claims.json")}


def gp_of(claims, cid):
    ok = []
    for x in claims[cid]:
        try:
            ok.append(rm._to_tuple(x))
        except (KeyError, IndexError, TypeError, ValueError):
            pass
    g = gt7[cid]
    return sb.score_narrative("", {"K": [tuple(k) for k in g["K"]], "focal": ev7[cid]["focal_account"],
                                   "counterparties": g["counterparties"]}, ev7[cid], mode="EXT", claims=ok)["GP"]


dg = np.array([gp_of(xs["arm_G"], c) - gp_of(L8, c) for c in xs["sample"]])
bt_ = dg[np.random.default_rng(0).integers(0, len(dg), (10_000, len(dg)))].mean(1)
eq("8.6 GP gain from the other extractor", "0.252 0.182 0.321 28", "{:.3f} {:.3f} {:.3f} {}".format(
    dg.mean(), *np.quantile(bt_, [.025, .975]), int((dg > 0).sum())))
po, ph = H["pipeline_hard_opus"], H["pipeline_hard_haiku"]
eq("8.7 pipeline on harder narratives", "6,473 0 3,839 0 7 6 0.974", "{:,} {} {:,} {} {} {} {:.3f}".format(
    po["claims"] + ph["claims"], po["ill_typed"] + ph["ill_typed"], po["claims"], len(po["flags"]), po["totals"],
    po["totals_refused_by_earlier_rule"], po["ER"]))
eq("8.7 arm C totals never stated", "33", sum(po["missed_key_facts"].values()))
eq("8.7 arm H pipeline", "0.999 0.745 2 hard_050 ORDER", "{:.3f} {:.3f} {} {} {}".format(
    ph["GP"], ph["ER"], len(ph["flags"]), *{f[0] for f in ph["flags"]}, *{f[2][0] for f in ph["flags"]}))

# ---- Appendix D
c61 = next(c for c in cases if c["case"]["case_id"] == "case_061")
s = [sb.score_narrative(c61["narrative"], c61["case"], c61["ser"], mode=m)["n_checkable"] for m in ("BASE", "EXT")]
np_, nt = len(c61["case"]["pattern_txs"]), len(c61["ser"]["transactions"])
eq("App. D transfers, distractors, |K|, words, claims", "5 7 13 156 35 44", "{} {} {} {} {} {}".format(
    np_, nt - np_, len(c61["case"]["K"]), len(c61["narrative"].split()), *s))

bad = [c for c in CHECKS if c[1].strip() != c[2].strip()]
if __name__ == "__main__":
    for where, printed, value in CHECKS:
        print(("ok   " if printed.strip() == value.strip() else "DIFF ") + f"{where}: paper {printed.strip()} | code {value.strip()}")
    print(f"\n{len(CHECKS) - len(bad)} of {len(CHECKS)} checks agree")
    raise SystemExit(1 if bad else 0)
