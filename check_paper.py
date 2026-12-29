"""check_paper.py -- recompute the results reported in the paper and compare them with the printed values.

The printed values are typed in below; the script does not read the paper itself.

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
eq("4.1 no account belongs to two patterns", "True", str(len(used) == len(set(used))))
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
eq("5.4 detections", "750/750 " * 5, " ".join(f"{pool['per_code'][c]['k']}/{pool['per_code'][c]['n']}" for c in
                                                 ("H1", "H2", "H3", "H4", "O1")) + " ")
eq("5.4 interval, detections", "[99.5, 100.0]", "[{:.1f}, {:.1f}]".format(*(100 * x for x in pool["per_code"]["H1"]["ci"])))
eq("5.4 clean narratives flagged", "0/750 [0.0, 0.5]", "{}/{} [{:.1f}, {:.1f}]".format(
    pool["fp"]["k"], pool["fp"]["n"], *(100 * x for x in pool["fp"]["ci"])))
co = S["per_seed"]["7"]["single_error_BASE"]["cooccurrence"]
eq("App. C H1 edit also raises H4, O1", "150 30", f"{co['H1']['H4']} {co['H1']['O1']}")
eq("App. C O1 edit raises no other code", "['O1']", str(sorted(co["O1"])))
me = S["deep"]["multi_error_BASE"]
eq("App. C multi-error", "150/150 150/150 148/148", " ".join(
    "{k}/{n}".format(**me[k]["all_codes_flagged"]) for k in ("2", "3", "4")))
bs = S["deep"]["blind_spots"]
eq("5.4 blind spots, base", "0/150 0/21", "{k}/{n} ".format(**bs["channel"]["BASE"]) + "{k}/{n}".format(**bs["same_day_order"]["BASE"]))
nc = S["deep"]["unscored_statements"]
eq("5.4 passed unseen by both settings: bank, state, number of accounts; number of transfers in cycles and chains", "150/150 150/150 150/150 60/60", " ".join(
    f"{nc[k]['unseen']}/{nc[k]['n']}" for k in ("institution", "jurisdiction", "number_of_accounts", "number_of_transfers")))
eq("5.4 blind spots, extended", "150/150 21/21", "{k}/{n} ".format(**bs["channel"]["EXT"]) + "{k}/{n}".format(**bs["same_day_order"]["EXT"]))
eq("5.4 extended false positives", "0", bs["ext_fp_clean"])

# ---- Section 6: template
eq("6 System T scores and flags, all seeds and settings", "True", str(all(
    p[m]["GP_mean"] == p[m]["ER_mean"] == p[m]["GF1_mean"] == 1.0 and not p[m]["errors_per100"]
    for p in S["per_seed"].values() for m in ("T_BASE", "T_EXT"))))
w = [len(c["narrative"].split()) for c in cases]
eq("6 words mean", "186", np.mean(w), "{:.0f}")
eq("6 words range", "141-251", rng(w))
eq("6 below 150 words, all chains", "9 True", "{} {}".format(sum(x < 150 for x in w), all(
    c["case"]["typology"] == "layered_chain" for c, x in zip(cases, w) if x < 150)))

# ---- Section 7: power
pw, pt = S["deep"]["power_wilcoxon"], S["deep"]["power_timing_n15"]
eq("App. G timing study d_z, n", "0.78 34", f"{pt['mdes_dz']:.2f} {pt['n_for_dz_0.5']}")
eq("App. G power at 1 and 2 points", "0.48 0.98", f"{pw['0.01']:.2f} {pw['0.02']:.2f}")

# ---- Section 8: free-form run
nw = A["narrative_words"]
eq("8.1 words", "263 107-510", f"{nw['mean']:.0f} {nw['min']}-{nw['max']}")
gen = {g["case_id"]: g["narrative"] for g in load("arm_G_150_gen.json")}
eq("App. D narratives that stop mid-sentence", "2", sum(not re.search(r'[.!?)"*]\s*$', g.strip()) for g in gen.values()))
eq("App. D second model, narratives", "45", len(load("arm_F_150_gen.json")))
X = A["scores_EXT"]
TAB3 = {"fan_in": "0.697 0.550 0.574 13.8", "fan_out": "0.597 0.433 0.476 10.1", "cycle": "0.638 0.478 0.513 8.2",
        "scatter_gather": "0.694 0.550 0.583 8.7", "layered_chain": "0.732 0.664 0.677 7.8", "all": "0.671 0.535 0.564 9.8"}
for t, p in TAB3.items():
    eq(f"Table 5 {t}", p, "{GP:.3f} {ER:.3f} {GF1:.3f} ".format(**X[t]) + pct(X[t]["skip_rate"]))
rows = load("arm_G_150_scores.json")["cases"]


def boot(v):
    v = np.array(v, float)
    m = v[np.random.default_rng(0).integers(0, len(v), (10000, len(v)))].mean(axis=1)
    return "[{:.3f}, {:.3f}]".format(*np.quantile(m, [.025, .975]))


for k, p in (("GP", "[0.645, 0.698]"), ("ER", "[0.495, 0.575]"), ("GF1", "[0.532, 0.596]")):
    eq(f"Table 5 CI {k}", p, boot([r[k] for r in rows if r[k] is not None]))
eq("Table 5 note: cases with GP", "28 148", f"{X['scatter_gather']['n_gp_defined']} {X['all']['n_gp_defined']}")
eq("Table 5 note: base matcher", "0.696 0.528 0.570", "{GP:.3f} {ER:.3f} {GF1:.3f}".format(**A["scores_BASE"]["all"]))
e = X["all"]["errors"]
eq("8.2 flags H2 H4 H3 H1 O1", "1,174 771 414 108 1,525", " ".join(f"{e[k]:,}" for k in ("H2", "H4", "H3", "H1", "O1")))
raw = collections.Counter(c["type"] for x in load("arm_G_150_claims.json") for c in x["claims"])
bt, L = A["loss"]["by_type"], A["loss"]
NAMES = {"Account": ["ENTITY"], "Institution": ["INST"], "Amount": ["VALUE"], "Date": ["TEMPORAL"], "Transfer": ["REL"],
         "Channel": ["CHANNEL"], "Order": ["ORDER"], "Restated amount": ["AGG_TXAMT"],
         "Account total": ["AGG_TOTAL_IN", "AGG_TOTAL_OUT"], "Window": ["WINDOW"]}
TAB4 = {"Account": "928 4 38 0 886", "Institution": "1035 4 55 15 961", "Amount": "1424 699 562 3 160",
        "Date": "1231 18 114 119 980", "Transfer": "1429 31 343 428 627", "Channel": "504 1 329 4 170",
        "Order": "364 1 34 99 230", "Restated amount": "294 6 19 20 249", "Account total": "257 0 18 219 20",
        "Window": "205 0 17 31 157"}
tot = collections.Counter()
for n, ts in NAMES.items():
    g = lambda k: sum(bt[t].get(k, 0) for t in ts)
    v = [sum(raw[t] for t in ts), None, g("ill_typed_scored_as_fabrication"), g("unsupported_well_typed"),
         g("supported") + g("vacuously_supported")]
    v[1] = v[0] - sum(v[2:])
    eq(f"Table 3 {n}", TAB4[n], " ".join(map(str, v)))
    tot.update(dict(enumerate(v)))
inf = raw["INFER"] - bt["INFER"]["inferential"]
eq("Table 3 inference", "176 2 174", f"{raw['INFER']} {inf} {bt['INFER']['inferential']}")
eq("Table 3 all", "7847 766 1529 938 4440", " ".join(map(str, [tot[0] + raw["INFER"], tot[1] + inf, tot[2], tot[3], tot[4]])))
si = L["schema_invalid"]
eq("8.3 missing, bare, swapped, too many", "575 536 149 42", "{} {} {} {}".format(
    si["too_few_arguments"], L["too_few_by_type"]["VALUE"], si["transposed_arguments"], si["too_many_arguments"]))
eq("8.3 too many, share %", "0.5", pct(si["too_many_arguments"] / L["raw"]))
uns = L["verdicts"]["ill_typed_scored_as_fabrication"] + L["verdicts"]["unsupported_well_typed"]
eq("8.3 unsupported verdicts, ill-typed share %", "2,467 62", f"{uns:,} {pct(L['ill_typed_share_of_unsupported'], 0)}")
eq("8.3 GP without ill-typed", "0.849", L["GP_excluding_ill_typed"], "{:.3f}")
eq("8.3 chunks", "235 12", f"{A['chunks']['with_tx_ids']} {A['chunks']['no_trace']}")
cites = lambda i: len(re.findall(r"TX\d{7}", gen[i]))
eq("8.3 and App. D empty cases and their citations", "case_093 22 case_118 13",
   " ".join(f"{i} {cites(i)}" for i in A["cases_with_no_checkable_claim"]))
v, r = A["value_claims"], A["repair"]
eq("8.3 amount claims, usable, supported", "1,424 163 160", f"{v['raw']:,} {v['usable_tx_and_amount']} {v['supported']}")
eq("8.3 usable %", "11", pct(v["usable_tx_and_amount"] / v["raw"], 0))
eq("8.3 bare amounts found; swaps that hold", "471/536 134/149", "{}/{} {}/{}".format(
    r["of_which_equal_an_evidence_amount"], r["unanchored_amounts"], r["of_which_supported_after_swap"], r["transposed"]))
eq("App. D identifiers copied by the extractor", "2 8,150", "{absent_from_narrative} {emitted:,}".format(**A["extractor_identifiers"]))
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
H = load("hard_audit.json")
LL = H["llama_ordinary_150"]
q = LL["bank_wrong"]
eq("8.4 wrong bank", "59 1,444 4.1 (3.0-5.3)", f"{q['wrong']} {q['of']:,} {pct(q['wrong'] / q['of'])} ({pct(q['ci95'][0])}-{pct(q['ci95'][1])})")
eq("8.4 the wrong bank occurs in the case", "True", str(all(x[2] in {z["institution"] for z in ev[x[0]]["nodes"]} for x in LL["attributes"]["bank"]["flagged"])))
eq("8.4 channels", "209 0", f"{LL['attributes']['channel']['checked']} {len(LL['attributes']['channel']['flagged'])}")
eq("8.4 both parties compared", "1,332 1,685", "{both:,} {of:,}".format(**LL["parties_named"]))
eq("8.4 pattern accounts never named", "22.7 (18.0-27.6)", "{} ({}-{})".format(*map(pct, (LL["accounts"]["rate"], *LL["accounts"]["ci95"]))))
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
eq("Table 4 arm G by Llama", "1,680 161 543 336 0.690 0.629", row("G_by_llama"))
eq("Table 4 arm G by Sonnet", "1,735 6 113 31 0.942 0.813", row("G_by_sonnet"))
eq("Table 4 arm C by Sonnet", "1,883 0 0 0 1.000 0.993", row("C_by_sonnet"))
for k, p in (("G_by_llama", "1/12 4/4 14/42"), ("G_by_sonnet", "12/12 4/4 37/42")):
    m = C["agreement_with_direct_check"][k]
    eq(f"Table 4 agreement {k}", p, " ".join(f"{m[x]['both']}/{m[x]['direct']}" for x in ("amount", "date", "parties")))
p1, p2 = C["pipeline"]["G_by_llama"], C["pipeline"]["G_by_sonnet"]
eq("8.6 rejected and ill-typed", "497 37", f"{p1['rejected'] + p1['ill_typed']} {p2['rejected'] + p2['ill_typed']}")
m = C["agreement_with_direct_check"]["G_by_sonnet"]
wf, both = p2["flagged"] - p2["flagged_ill_typed"], sum(v["both"] for v in m.values())
eq("8.6 well-formed flags, shared, others, dates among them", "82 53 29 17",
   f"{wf} {both} {wf - both} {len(m['date']['extractor_only'])}")
t = C["arm_C_text"]
eq("8.6 arm C words", "259 203 310", "{mean:.0f} {min} {max}".format(**C["arm_C_words"]))
eq("8.6 arm C accounts, amounts, dates, parties, omitted", "0/2,574 0/2,066 0/858 0/1,961 0/1,432",
   f"{t['account_mentions_not_in_evidence']}/{t['account_mentions']:,} " + " ".join(
       f"{t['rates'][k]['wrong']}/{t['rates'][k]['checked']:,}" for k in ("amount", "date", "parties", "pattern_tx_omitted")))
o150 = H["opus_ordinary_150"]
eq("8.6 and App. F pattern accounts left out; channels, banks", "0/1,232 905 425", "{}/{:,} {} {}".format(
    o150["accounts"]["omitted"], o150["accounts"]["of"], *(o150["attributes"][k]["checked"] for k in ("channel", "bank"))))
eq("8.6 upper limit, 0 of 150", "2.4", pct(1 - 0.025 ** (1 / 150)))
da = C["derived_amounts"]
eq("App. F Opus, 150 ordinary: totals and differences; rest are round thresholds", "210 True", "{} {}".format(
    da["equal_a_total_or_difference"], all(x[1] % 1000 == 0 for x in da["left_to_read"])))
gt7 = {g["case_id"]: g for g in load("bench_seed7_groundtruth.json")}
ev7 = {e["case_id"]: e for e in load("bench_seed7_evidence.json")}
e21, p21 = ev7["case_021"], set(gt7["case_021"]["pattern_tx_ids"])
bank = {n["account_id"]: n["institution"] for n in e21["nodes"]}
eq("App. F case 021 senders, institutions", "10 9", "{} {}".format(
    len({x["src"] for x in e21["transactions"] if x["tx_id"] in p21}),
    len({bank[x["src"]] for x in e21["transactions"] if x["tx_id"] in p21})))


def true_total(cid, claim):
    """Is a stated total the sum of the pattern transactions, or of them and one more cited transaction?"""
    side = "dst" if claim[0] == "AGG_TOTAL_IN" else "src"
    T = [x for x in ev7[cid]["transactions"] if x[side] == claim[1]]
    P = [x for x in T if x["tx_id"] in gt7[cid]["pattern_tx_ids"]]
    return any(len(z) == claim[3] and sum(sb.minor(x["amount"]) for x in z) == claim[2]
               for z in [P] + [P + [x] for x in T if x not in P])


import audit_extraction  # noqa: E402
import full_reading  # noqa: E402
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
eq("8.6 and App. C earlier rule: flags, of them totals, of them true", "14 14 14", "{} {} {}".format(
    len(refused), sum(c[0].startswith("AGG_TOTAL") for _, c in refused), sum(true_total(cid, c) for cid, c in refused)))
eq("8.6 earlier rule: arm C GP and ER", "0.993 0.922",
   "{:.3f} {:.3f}".format(np.mean([q["GP"] for _, q in old]), np.mean([q["ER"] for _, q in old])))

# ---- Section 8.7, harder cases
W = collections.Counter()
for v in S["per_seed"].values():
    for k, x in v["wrong_totals"].items():
        W[k] += x["refused"]
        W[k + "_n"] += x["n"]
eq("5.4 and App. C wrong totals refused", "24,000 24,000 10,719 12,000", "{:,} {:,} {:,} {:,}".format(
    W["amount"] + W["count"], W["amount_n"] + W["count_n"], W["one_left_out"], W["one_left_out_n"]))
hs = H["hard_set"]
eq("8.7 and App. E hard set: cases, transactions, at the cap, ordinary", "50 59.5 21 17.3",
   f"{hs['cases']} {hs['tx_mean']:.1f} {hs['at_cap']} {hs['ordinary_tx_mean']:.1f}")
mk = H["marks"]
eq("4.4 marks: one block, whole rupees injected, background", "150/150 1,432/1,432 5/1,168",
   "{one_block}/{cases} {injected_whole:,}/{injected:,} {background_whole}/{background:,}".format(**mk["bench_seed7_"]))
eq("4.4 unmarked cases; marks gone", "200 0 0 0 0", " ".join(map(str, (sum(mk[k]["cases"] for k in ("unmarked_hard_", "unmarked_ordinary_")), *(
    mk[k][x] for k in ("unmarked_hard_", "unmarked_ordinary_") for x in ("one_block", "injected_whole"))))))
hour = lambda k, x: "{}/{:,}".format(mk[k][x + "_23_to_06"], mk[k][x + "_all"])
eq("App. E between 23:00 and 06:00: look-alikes, pattern, others; ordinary pattern, others", "104/350 4/473 0/2,150 20/1,432 0/1,168 1.4",
   " ".join([hour("unmarked_hard_", x) for x in ("look_alike", "pattern", "other")] + [hour("unmarked_ordinary_", x) for x in ("pattern", "other")]
            + [pct(mk["unmarked_ordinary_"]["pattern_23_to_06"] / mk["unmarked_ordinary_"]["pattern_all"])]))
am = H["ambiguity"]
eq("App. E cycles and chains with more than one path: harder, ordinary", "14 20 0", "{more_than_one_path} {cases} ".format(**am["unmarked_hard_"])
   + str(am["unmarked_ordinary_"]["more_than_one_path"]))
shown = lambda o: "{} [{}, {}]".format(pct(o["rate"]), *map(pct, o["ci95"])) if o["omitted"] else "0.0"
for k, tx, ac, tot in (
        ("ordinary_unmarked_haiku", "6.3 [0.4, 15.2]", "46.8 [38.4, 55.2]", "0 (0)"), ("ordinary_unmarked_haiku_complete", "0.0", "35.3 [18.3, 52.5]", "0 (0)"),
        ("ordinary_unmarked_haiku_both", "0.0", "0.0", "0 (0)"), ("hard_unmarked_haiku", "21.4 [14.9, 27.5]", "25.6 [15.7, 37.0]", "0 (0)"),
        ("hard_unmarked_haiku_run2", "22.8 [15.0, 29.8]", "26.6 [15.6, 38.1]", "0 (0)"),
        ("hard_unmarked_haiku_complete", "0.2 [0.0, 0.6]", "26.8 [11.1, 43.3]", "4 (0)"),
        ("hard_unmarked_haiku_complete_run2", "0.8 [0.0, 2.6]", "34.2 [18.1, 50.1]", "0 (0)"),
        ("hard_unmarked_haiku_reworded", "0.0", "10.1 [0.0, 24.5]", "1 (0)"),
        ("hard_unmarked_haiku_both", "1.3 [0.0, 3.0]", "1.0 [0.0, 2.0]", "2 (0)"), ("hard_unmarked_haiku_both_run2", "0.4 [0.0, 1.0]", "0.5 [0.0, 1.2]", "0 (0)"),
        ("hard_unmarked_haiku_totals", "0.2 [0.0, 0.7]", "0.2 [0.0, 0.8]", "36 (6)"), ("hard_unmarked_haiku_all", "3.2 [0.2, 8.6]", "3.7 [0.2, 9.9]", "32 (7)"),
        ("hard_unmarked_sonnet", "0.0", "0.0", "8 (1)"), ("hard_unmarked_sonnet_complete", "0.0", "0.0", "6 (2)"),
        ("hard_unmarked_sonnet_totals", "0.4 [0.0, 1.3]", "0.5 [0.0, 1.5]", "40 (13)"), ("hard_unmarked_sonnet_all", "0.0", "0.0", "40 (10)"),
        ("hard_unmarked_opus", "0.0", "0.0", "6 (1)"), ("hard_unmarked_opus_totals", "0.0", "0.0", "40 (8)"), ("hard_unmarked_opus_all", "0.0", "0.0", "40 (8)")):
    t = H[k]["totals"]
    eq(f"Table 6 left out, totals given {k}", f"{tx} | {ac} | {tot} of 40", "{} | {} | {} ({}) of {}".format(
        shown(H[k]["omission"]), shown(H[k]["accounts"]), t["accounts_with_total"], t["accounts_with_key_total"], t["of"]))
for k, tx, ac in (("hard_marked_haiku", "30.7", "32.0"), ("hard_marked_opus", "0.0", "0.0")):
    eq(f"App. E never named {k}", f"{tx} | {ac}", f"{pct(H[k]['omission']['rate'])} | {pct(H[k]['accounts']['rate'])}")
READ = load("flag_readings.json")


def errors(k):
    h = H[k]
    v = h["after_reading"]
    n = lambda x: f"{x:,}"
    return " ".join([f"0/{n(h['amount']['checked'] + h['date']['checked'])}", f"{v['real']}/{n(h['parties']['checked'])}",
                     f"{len(v['false_counts'])}/{h['counts']['checked']}", f"{len(v['false_totals'])}/{h['totals']['stated']}"])


for k, p in (("ordinary_unmarked_haiku", "0/824 0/436 0/39 0/0"), ("ordinary_unmarked_haiku_complete", "0/1,001 1/445 3/46 0/0"),
             ("ordinary_unmarked_haiku_both", "0/1,117 0/620 0/38 0/0"),
             ("hard_unmarked_haiku", "0/886 1/489 4/43 0/0"), ("hard_unmarked_haiku_run2", "0/765 0/482 3/37 0/0"),
             ("hard_unmarked_haiku_complete", "0/1,011 0/492 1/42 0/4"), ("hard_unmarked_haiku_complete_run2", "0/1,197 0/489 1/44 0/0"),
             ("hard_unmarked_haiku_reworded", "0/1,234 0/691 3/40 0/1"), ("hard_unmarked_haiku_both", "0/1,161 0/717 2/34 0/2"),
             ("hard_unmarked_haiku_both_run2", "0/1,262 1/775 3/33 0/0"), ("hard_unmarked_haiku_totals", "0/1,168 0/1,057 5/75 0/258"),
             ("hard_unmarked_haiku_all", "0/1,382 0/785 3/64 0/232"),
             ("hard_unmarked_sonnet", "0/1,303 0/716 0/17 0/9"), ("hard_unmarked_sonnet_complete", "0/1,336 0/701 0/27 0/6"),
             ("hard_unmarked_sonnet_totals", "0/1,165 0/684 0/55 0/134"), ("hard_unmarked_sonnet_all", "0/1,121 0/611 0/54 1/200"),
             ("hard_unmarked_opus", "0/1,226 0/764 4/44 0/6"), ("hard_unmarked_opus_totals", "0/1,176 0/810 3/101 0/204"),
             ("hard_unmarked_opus_all", "0/1,180 0/711 1/96 0/215")):
    eq(f"Table 6 errors {k}", p, errors(k))
DF = H["differences"]
for k, p in (("transactions", "22.1 6.3 15.8 6.1 23.0"), ("accounts", "26.1 46.8 -20.7 -33.0 -8.2")):
    d = DF[k + "_haiku_unmarked_hard_minus_ordinary"]
    eq(f"App. E harder minus ordinary, {k}", p, " ".join(map(pct, (d["x"], d["y"], d["difference"], *d["ci95"]))))
ci = lambda v: "[{}, {}]".format(*map(pct, v))
for k, p in (("transactions_default_minus_instruction_1_and_2", "22.1 [18.4, 25.4] 0.4 [0.0, 1.1] 21.7 [18.1, 25.0]"),
             ("transactions_default_minus_instruction_1", "22.1 [18.4, 25.4] 0.5 [0.0, 1.6] 21.6 [18.0, 24.8]"),
             ("transactions_default_minus_instruction_2", "22.1 [18.4, 25.4] 0.0 [0.0, 0.0] 22.1 [18.4, 25.4]"),
             ("transactions_default_minus_instruction_3", "22.1 [18.4, 25.4] 0.8 [0.2, 1.7] 21.2 [17.5, 24.5]"),
             ("transactions_default_minus_instruction_4", "22.1 [18.4, 25.4] 0.2 [0.0, 0.7] 21.9 [18.1, 25.3]"),
             ("accounts_default_minus_instruction_1", "26.1 [17.2, 35.7] 30.5 [17.6, 45.0] -4.4 [-21.4, 12.3]"),
             ("accounts_default_minus_instruction_2", "26.1 [17.2, 35.7] 10.1 [0.0, 24.5] 16.0 [-0.6, 31.5]"),
             ("accounts_default_minus_instruction_3", "26.1 [17.2, 35.7] 0.7 [0.2, 1.3] 25.4 [16.6, 34.7]"),
             ("accounts_default_minus_instruction_4", "26.1 [17.2, 35.7] 0.2 [0.0, 0.8] 25.9 [16.9, 35.6]"),
             ("transactions_default_minus_instruction_5", "22.1 [18.4, 25.4] 3.2 [0.2, 8.6] 18.9 [11.4, 24.6]"),
             ("accounts_default_minus_instruction_5", "26.1 [17.2, 35.7] 3.7 [0.2, 9.9] 22.4 [10.4, 33.8]")):
    d = DF[k]
    eq(f"Fig. 4 and 8.7 {k}", p, f"{pct(d['x'])} {ci(d['x_ci95'])} {pct(d['y'])} {ci(d['y_ci95'])} {pct(d['difference'])} {ci(d['ci95'])}")
HU = "hard_unmarked_haiku"
two = [H[HU], H[HU + "_run2"]]
six = [H[HU + x] for x in ("_complete", "_complete_run2", "_reworded", "_both", "_both_run2", "_totals")]
BP = H["by_prompt"]
for m, tot, ch in (("haiku", "100.0 [100.0, 100.0] 95.0 [87.5, 100.0] 97.5 [92.5, 100.0] 97.5 [92.5, 100.0] 10.0 [0.0, 25.0] 20.0 [5.0, 35.0]",
                    "31.5 [26.3, 36.7] 9.8 [3.2, 17.2] 12.1 [0.0, 31.0] 31.0 [18.3, 44.0] 81.0 [59.7, 100.0] 3.2 [0.2, 8.6]"),
                   ("sonnet", "80.0 85.0 0.0 0.0", "55.2 30.2 82.2 0.0"), ("opus", "85.0 0.0 0.0", "63.4 100.0 1.9")):
    b = [v for k, v in BP.items() if k.startswith(m + "_")]
    eq(f"Fig. 4 accounts without a total %, by prompt, {m}", tot, " ".join(pct(x["totals"]) + (" " + ci(x["ci95"]["totals"]) if m == "haiku" else "") for x in b))
    eq(f"Fig. 4 pattern transactions without their channel %, by prompt, {m}", ch, " ".join(
        pct(1 - x["channel"]) + (" " + ci([1 - z for z in x["ci95"]["channel"][::-1]]) if m == "haiku" else "") for x in b))
for k, p in (("haiku_default", "2 232 74.9 68.5 16.0 44.5 77.7"), ("haiku_1", "2 223 91.4 90.2 14.8 75.8 72.3"), ("haiku_2", "1 242 97.3 87.9 8.4 84.5 70.2"),
             ("haiku_3", "2 222 92.0 69.0 3.3 78.8 71.4"), ("haiku_4", "1 239 78.2 19.0 1.0 71.8 73.4"), ("haiku_5", "1 319 96.8 96.8 96.3 65.5 74.6"),
             ("sonnet_default", "1 215 99.2 44.8 3.4 68.5 74.4"), ("sonnet_1", "1 217 100.0 69.8 11.1 63.0 75.9"), ("sonnet_4", "1 218 99.6 17.8 6.2 50.0 79.8"),
             ("sonnet_5", "1 264 100.0 100.0 98.8 45.8 81.3"), ("opus_default", "1 275 96.6 36.6 29.3 69.3 74.1"), ("opus_4", "1 269 99.6 0.0 12.1 68.1 74.5"),
             ("opus_5", "1 341 100.0 98.1 100.0 62.2 76.2")):
    b = BP[k]
    eq(f"Table 7 {k}", p, f"{b['runs']} {b['words']:.0f} " + " ".join(pct(b[x]) for x in ("date_and_amount", "channel", "bank", "same_role", "pattern_share")))
eq("8.7 more words under instruction 5 %, three models", "37 23 24", " ".join(pct(BP[m + "_5"]["words"] / BP[m + "_default"]["words"] - 1, 0) for m in ("haiku", "sonnet", "opus")))
narr = lambda f: {x["case_id"]: x["narrative"] for x in load(f)}
h5, h4, gh = narr("unmarked_hard_haiku_all_gen.json"), narr("unmarked_hard_haiku_totals_gen.json"), {x["case_id"]: x for x in load("unmarked_hard_groundtruth.json")}
gone = {(c, x): sum(t not in h5[c] for t in gh[c][x]) for c in h5 for x in ("pattern_tx_ids", "counterparties")}
eq("8.7 the narrative that breaks off: words; its omitted transactions and accounts, those of the run; narratives over 400 words", "28 12 12 15 15 3", " ".join(map(str, (
    len(h5["hard_013"].split()), gone["hard_013", "pattern_tx_ids"], gone["hard_013", "counterparties"],
    *(sum(n for (_, x), n in gone.items() if x == y) for y in ("pattern_tx_ids", "counterparties")), sum(len(t.split()) > 400 for t in h5.values())))))
undated = {c for c, t in h4.items() if not any(re.search(r"\d{4}-\d\d-\d\d", u) for u in audit_extraction.units(t) if any(x in u for x in gh[c]["pattern_tx_ids"]))}
eq("8.7 and App. E instruction 4, Haiku: narratives that date no pattern transaction, sessions", "10 3 003 005 013 015 025 033 035 037 043 045", "{} {} {}".format(
    H["hard_unmarked_haiku_totals"]["date_stated"]["narratives_without"], sum(bool(undated & set(g)) for g in load("claude_runs_manifest.json")["session_cases"]["harder_50"]),
    " ".join(sorted(c[-3:] for c in undated))))
fan = [[x for m in ("haiku", "sonnet", "opus") for x in H[f"hard_unmarked_{m}_{k}"]["totals"]["accounts"] if x[2].startswith("fan")] for k in ("totals", "all")]
eq("App. E fan-in and fan-out, instructions 4 and 5: accounts with a total in three runs, with the total in K(G)", "56 0 52 0", " ".join(
    f"{len(z)} {sum(x[3] for x in z)}" for z in fan))
eq("App. E accounts in fan-in and fan-out cases with several pattern transactions", "20", sum(g["typology"].startswith("fan") for g in load("unmarked_hard_groundtruth.json")))
mo, uo = ({x[0]: x[3] for x in H[k]["totals"]["accounts"]} for k in ("hard_marked_opus", "hard_unmarked_opus"))
eq("App. E Opus, totals by default: marked, unmarked, those in K(G); cases with a total in both, in K(G)", "8 8 6 1 hard_004 hard_014 True False",
   " ".join(map(str, (*(H[k]["totals"][x] for k in ("hard_marked_opus", "hard_unmarked_opus") for x in ("accounts_with_total", "accounts_with_key_total")),
                      *sorted(set(mo) & set(uo)), all(mo[c] for c in set(mo) & set(uo)), any(uo[c] for c in set(mo) & set(uo))))))
for k, p in (("channel_haiku", "68.5 19.0 49.5 [24.8, 69.1]"), ("channel_opus", "36.6 0.0 36.6 [20.0, 52.6]"), ("channel_sonnet", "44.8 17.8 27.1 [-3.2, 54.6]"),
             ("bank_haiku", "16.0 1.0 15.0 [4.0, 31.5]"), ("bank_opus", "29.3 12.1 17.2 [8.3, 26.1]"),
             ("bank_sonnet", "3.4 6.2 -2.7 [-11.1, 3.9]")):
    d = DF[k + "_default_minus_instruction_4"]
    eq(f"8.7 and App. E stated with a pattern transaction or account, default and instruction 4, {k}", p, f"{pct(d['x'])} {pct(d['y'])} {pct(d['difference'])} {ci(d['ci95'])}")
gu = {k: {x["case_id"]: x["narrative"] for x in load(f)} for k, f in (("hard_marked_haiku", "hard_haiku_gen.json"), (HU, "unmarked_hard_haiku_gen.json"),
                                                                    (HU + "_run2", "unmarked_hard_haiku_run2_gen.json"))}
gg = {p: {x["case_id"]: x for x in load(p + "hard_groundtruth.json")} for p in ("", "unmarked_")}
lost_ = [np.mean([t not in gu[k][c] for t in gg["unmarked_" if "unmarked" in k else ""][c]["pattern_tx_ids"]]) for k, c in READ["refund_taken_for_cycle"]]
eq("App. E refund taken for the cycle: narratives, of; at least half of the pattern missing in each", "5 30 True", "{} {} {}".format(
    len(lost_), sum(g["typology"] == "cycle" for k in gu for g in gg["unmarked_" if "unmarked" in k else ""].values()), min(lost_) >= .5))
span = lambda x, ks: "{}-{}".format(*(pct(f(BP[k][x] for k in ks), 0) for f in (min, max)))
eq("App. E transfers in the same part: number; cited % by Haiku with an instruction", "238 66-84", f"{two[0]['same_role']['of']} {span('same_role', [f'haiku_{i}' for i in range(1, 6)])}")
eq("App. E share of the pattern %: Haiku with an instruction, Opus, Sonnet", "70-75 74-76 74-81", " ".join(span("pattern_share", ks) for ks in (
    [f"haiku_{i}" for i in range(1, 6)], [k for k in BP if k.startswith("opus")], [k for k in BP if k.startswith("sonnet")])))
wording = [sum(h["partial_list_wording"][k] for h in two) for k in ("incomplete", "of_incomplete", "complete", "of_complete")]
eq("App. E narratives with a word that can mark a partial list: incomplete, complete", "40 51 14 49", " ".join(map(str, wording)))
cl = {k: v["clear_cases"] for k, v in BP.items()}
lo_hi = lambda x, m: "{}-{}".format(*(pct(f(cl[k][x] for k in cl if k.startswith(m)), 0) for f in (min, max)))
both_, inj = "pattern_and_same_part_left_out", "pattern_left_out"
eq("8.7 and App. E fan-in, fan-out, scatter-gather: injected, other transfers in the same part", "361 174", "{pattern} {same_part}".format(**two[0]["same_role"]["clear"]))
eq("8.7 and App. E left out of both, and of the injected ones, by default: Haiku, Opus, Sonnet", "38.5 27.3 13 0 14 0", " ".join(
    [pct(cl["haiku_default"][both_]), pct(cl["haiku_default"][inj])] + [pct(cl[m + "_default"][x], 0) for m in ("opus", "sonnet") for x in (both_, inj)]))
eq("App. E the same, all prompts: Haiku with an instruction, Sonnet, Opus; most of the injected ones that Sonnet or Opus leaves out", "7-15 0-4 14-17 12-13 0.6", " ".join([
    *("{}-{}".format(*(pct(f(cl[f"haiku_{i}"][x] for i in range(1, 6)), 0) for f in (min, max))) for x in (both_, inj)), lo_hi(both_, "sonnet"), lo_hi(both_, "opus"),
    pct(max(v[inj] for k, v in cl.items() if not k.startswith("haiku")))]))
eq("App. E omitted, near-repeat cited instead", "209 9", "{} {}".format(sum(h["omission"]["omitted"] for h in two), sum(h["repeat_instead"] for h in two)))
lost = lambda t: sum(h["accounts_by_typology"][x] for h in two for x in t)
eq("App. E accounts unnamed by default, in fan-in and fan-out", "212 188", f"{sum(h['accounts']['omitted'] for h in two)} {lost(('fan_in', 'fan_out'))}")
t = next(x["narrative"] for x in load("unmarked_ordinary_haiku_gen.json") if x["case_id"] == "case_005")
eq("App. E quotation; accounts named in that narrative", "True 0", "{} {}".format("a large number of separate source accounts" in t, sum(
    x in t for x in next(g for g in load("unmarked_ordinary_groundtruth.json") if g["case_id"] == "case_005")["counterparties"])))
u = [k for k in H if "_unmarked_" in k]
eq("8.8 and App. F unmarked runs, flags on parties, amounts, dates; real, all on parties; identifiers wrong", "19 346 295 31 20 3 0", "{} {} {} {} {} {} {}".format(
    len(u), sum(H[k][x]["flagged"] for k in u for x in ("parties", "amount", "date")), *(sum(H[k][x]["flagged"] for k in u) for x in ("parties", "amount", "date")), sum(H[k]["after_reading"]["real"] for k in u),
    sum(h["identifiers_wrong"] for h in H.values() if "after_reading" in h)))
eq("App. F both parties compared %: these runs, Llama", "45 79", "{} {}".format(
    pct(sum(H[k]["parties_named"]["both"] for k in u) / sum(H[k]["parties_named"]["of"] for k in u), 0),
    pct(LL["parties_named"]["both"] / LL["parties_named"]["of"], 0)))
share = lambda x, ks: "{} {}".format(sum(len(H[k]["after_reading"]["false_" + x]) for k in ks), sum(H[k][x]["checked"] for k in ks))
eq("8.8 wrong counts, unmarked harder cases: Haiku, Opus, Sonnet", "25 412 8 241 0 153", " ".join(
    share("counts", [k for k in u if k.startswith("hard_") and m in k]) for m in ("haiku", "opus", "sonnet")))
eq("App. F wrong counts, marked harder cases: Haiku, Opus", "11 76 6 51", " ".join(
    share("counts", [k for k in H if k.startswith("hard_marked_") and m in k]) for m in ("haiku", "opus")))
eq("App. F Opus, 150 ordinary: counts, wrong", "190 5 case_018 case_091 case_098 case_099 case_120", "{} {} {}".format(
    o150["counts"]["checked"], len(o150["false_counts"]), " ".join(sorted(x[0] for x in o150["false_counts"]))))
runs = [k for k in H if "after_reading" in H[k]]
eq("8.8 and App. F stated numbers of intermediaries, wrong: Sonnet, Opus, Haiku", "3 31 0 109 0 22", " ".join("{} {}".format(
    sum(len(H[k]["after_reading"]["false_between"]) for k in runs if m in k),
    sum(H[k]["between"]["checked"] for k in runs if m in k) + (o150["between"]["checked"] if m == "opus" else 0)) for m in ("sonnet", "opus", "haiku")))
eq("App. F wrong extremes: Haiku, Opus", "6 103 0 118", "{} 0 {}".format(
    share("extremes", [k for k in runs if "haiku" in k]), sum(H[k]["extremes"]["checked"] for k in runs if "opus" in k) + o150["extremes"]["checked"]))
allt = [*(H[k]["totals"] for k in runs), H["totals_opus_ordinary_150"]]
eq("8.8 and App. F totals stated by the Claude models, flagged, wrong on reading; beside one number of transfers, flagged (right on reading)", "1,407 4 1 436 6",
   "{:,} {} {} {} {}".format(sum(h["stated"] for h in allt), sum(len(h["flagged"]) for h in allt), len(READ["false_totals"]),
                             sum(h["beside_a_number"] for h in allt), sum(len(h["number_flagged"]) for h in allt)))
eq("App. F wrong counts with a total that leaves out the same payments", "8", str(len(READ["totals_low_with_a_wrong_count"])))
eq("8.8 channels and banks stated by the Claude models", "11,538 5,713", " ".join(
    f"{sum(H[k]['attributes'][x]['checked'] for k in [*runs, 'opus_ordinary_150']):,}" for x in ("channel", "bank")))
FR = full_reading.score()
fr = FR["both_readers"]
eq("8.8 full reading: planted, found, interval", "25 25 86.3-100.0", "{} {} {}-{}".format(FR["planted"], FR["planted_found"], *map(pct, FR["planted_found_ci95"])))
eq("8.8 and App. F full reading: read, by model; reported: false, arguable, loose", "100 40 30 30 7 4 2", " ".join(map(str, (
    *(fr[k]["read"] for k in ("all", "haiku", "sonnet", "opus")), *(FR["statements_reported"][k] for k in ("false", "arguable", "loose"))))))
hk, so = fr["haiku"], fr["sonnet_and_opus"]
eq("8.8 full reading: Haiku narratives with a false statement missed by the checks; with the arguable ones", "6 5 12.5 (4.2-26.8) 11 10 25.0 (12.7-41.2)", " ".join(
    "{} {} {} ({}-{})".format(hk[k], hk[k + "_missed_by_checks"], pct(hk[k + "_missed_by_checks"] / hk["read"]), *map(pct, hk["ci95"][k + "_missed_by_checks"]))
    for k in ("false", "false_or_arguable")))
eq("8.8 and App. F full reading: of these with the default prompt; Sonnet and Opus: missed, false, read", "3 6 0 2 60 0.0-6.0", "{} {} {} {} {} {}-{}".format(
    *(fr["haiku_default"][k + "_missed_by_checks"] for k in ("false", "false_or_arguable")), so["false_or_arguable_missed_by_checks"], so["false"], so["read"],
    *map(pct, so["ci95"]["false_or_arguable_missed_by_checks"])))
late = "false_missed_at_the_time_by_checks"
eq("8.8 full reading: Sonnet and Opus, false statements missed by the checks as they stood", "2 60 3.3 0.4-11.5", "{} {} {} {}-{}".format(
    so[late], so["read"], pct(so[late] / so["read"]), *map(pct, so["ci95"][late])))
eq("App. F full reading: other false statements in the planted narratives, all Haiku, seen by the checks", "4 True 2", "{} {} {}".format(*(lambda x: (
    len(x), all(c.startswith("haiku") for c, _ in x), sum(r["seen_by_checks"] for _, r in x)))([
        (x["condition"], r) for x in load("full_reading.json")["items"] if x["planted"] for r in x["reports"] if r["verdict"] in ("false", "arguable")])))
eq("App. F other false statements listed, arguable ones", "42 6", "{} {}".format(len(READ["other_false_statements_known"]), len(READ["arguable_statements_known"])))
eq("Table 6 upper limit, 0 of 50", "7.1", pct(1 - 0.025 ** (1 / 50)))
mh = ("hard_marked_haiku", "hard_marked_opus")
known = [sum(x[0] in mh for x in READ[k]) for k in ("false_counts", "false_extremes", "other_false_statements_known", "false_between", "false_totals", "real")]
eq("8.8 and App. F known false statements in the 100 default narratives on marked harder cases", "15 11 2 2 0 0 0", " ".join(map(str, [sum(known), *known])))
eq("App. E runs: unmarked, with marks, all", "19 5 24", f"{len(u)} {len(runs) - len(u) + 1} {len(runs) + 1}")
hm, om = mk["unmarked_hard_"], mk["unmarked_ordinary_"]
eq("App. E marks: whole minute at the end of the window; within-bank channel, injected or planted, others", "36 0 0 0/823 207/2,150 0/1,432 117/1,168", " ".join([
    str(hm["look_alike_end_of_window"]), str(hm["pattern_end_of_window"]), str(hm["other_end_of_window"]),
    f"{hm['pattern_intra'] + hm['look_alike_intra']}/{hm['pattern_all'] + hm['look_alike_all']}", f"{hm['other_intra']}/{hm['other_all']:,}",
    f"{om['pattern_intra']}/{om['pattern_all']:,}", f"{om['other_intra']}/{om['other_all']:,}"]))
eq("App. E marks: smallest pattern amount above INR 35,000; others below it", "True 1,894 1,038", "{} {:,} {:,}".format(
    min(hm["smallest_pattern_amount"], om["smallest_pattern_amount"]) > 35_000, hm["other_below_it"], om["other_below_it"]))
f2 = H["partial_second_arm"]
eq("App. D unscored second model", "45 0/660 0/200 0/585 52/522 10.0", "{} {} {}/{} {}".format(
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
eq("8.8 and App. F pipeline on harder narratives", "6,473 0 3,839 0 7 6 0.974", "{:,} {} {:,} {} {} {} {:.3f}".format(
    po["claims"] + ph["claims"], po["ill_typed"] + ph["ill_typed"], po["claims"], len(po["flags"]), po["totals"],
    po["totals_refused_by_earlier_rule"], po["ER"]))
eq("App. F marked harder cases, Opus: totals never stated, not covered by a claim", "32 33", "{} {}".format(
    H["hard_marked_opus"]["totals"]["of"] - H["hard_marked_opus"]["totals"]["accounts_with_total"], sum(po["missed_key_facts"].values())))
eq("App. F arm H pipeline", "0.999 0.745 2 hard_050 ORDER", "{:.3f} {:.3f} {} {} {}".format(
    ph["GP"], ph["ER"], len(ph["flags"]), *{f[0] for f in ph["flags"]}, *{f[2][0] for f in ph["flags"]}))

# ---- Appendix D
c61 = next(c for c in cases if c["case"]["case_id"] == "case_061")
s = [sb.score_narrative(c61["narrative"], c61["case"], c61["ser"], mode=m)["n_checkable"] for m in ("BASE", "EXT")]
np_, nt = len(c61["case"]["pattern_txs"]), len(c61["ser"]["transactions"])
eq("App. I transfers, distractors, |K|, words, claims", "5 7 13 156 35 44", "{} {} {} {} {} {}".format(
    np_, nt - np_, len(c61["case"]["K"]), len(c61["narrative"].split()), *s))

bad = [c for c in CHECKS if c[1].strip() != c[2].strip()]
if __name__ == "__main__":
    for where, printed, value in CHECKS:
        print(("ok   " if printed.strip() == value.strip() else "DIFF ") + f"{where}: paper {printed.strip()} | code {value.strip()}")
    print(f"\n{len(CHECKS) - len(bad)} of {len(CHECKS)} checks agree")
    raise SystemExit(1 if bad else 0)
