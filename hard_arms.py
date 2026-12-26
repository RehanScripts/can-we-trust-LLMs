"""hard_arms.py -- narrators on ordinary and hard cases (Table 7). Writes results/hard_audit.json.

hard_{opus,haiku}_gen.json   50 hard cases each (evidence: hardset.py)
haiku_base50_gen.json        50 ordinary cases, ten per typology; arms G and C are read on the same 50
extract_sonnet_hard.json     claims extracted by Claude Sonnet 5.6 from both sets of hard narratives
The raw flags of the text check are listed so that they can be read. All flags on Claude text were read:
each one is a misreading by the check, not an error of the narrator (field "flags_read").
"""
import collections
import json
import os

import numpy as np

import audit_extraction as a
import runner_models as rm
import strbench as sb

load = lambda n: {x["case_id"]: x for x in a.load(n)}
text = lambda n: {k: v["narrative"] for k, v in load(n).items()}


def omission(gen, gt):
    """Pattern transactions never mentioned: count, share, 95% cluster bootstrap over narratives."""
    k = np.array([sum(t not in gen[c] for t in gt[c]["pattern_tx_ids"]) for c in sorted(gen)])
    n = np.array([len(gt[c]["pattern_tx_ids"]) for c in sorted(gen)])
    idx = np.random.default_rng(0).integers(0, len(k), (10_000, len(k)))
    b = k[idx].sum(1) / n[idx].sum(1)
    return {"omitted": int(k.sum()), "of": int(n.sum()), "rate": k.sum() / n.sum(),
            "ci95": [float(np.quantile(b, q)) for q in (.025, .975)], "narratives_affected": int((k > 0).sum())}, b


def row(gen, ev, gt):
    out, A, D, P, I = a.text_check(gen, ev, gt)
    om, boot = omission(gen, gt)
    return {"narratives": len(gen), "words": a.mean([len(g.split()) for g in gen.values()]), "omission": om,
            "identifiers": out["account_mentions"] + out["tx_mentions"] + out["bank_mentions"], "identifiers_wrong": len(I),
            **{k: {"flagged": out["rates"][k]["wrong"], "checked": out["rates"][k]["checked"]} for k in ("amount", "date", "parties")},
            "flags": {"amount": A, "date": D, "parties": P, "identifiers": I}}, boot


def main():
    hv, hg = load("hard_evidence.json"), load("hard_groundtruth.json")
    bv, bg = load("bench_seed7_evidence.json"), load("bench_seed7_groundtruth.json")
    haiku = text("haiku_base50_gen.json")
    same = lambda n: {c: t for c, t in text(n).items() if c in haiku}
    out, boot = {}, {}
    for name, gen, ev, gt in (("ordinary_G", same("arm_G_150_gen.json"), bv, bg), ("ordinary_haiku", haiku, bv, bg),
                              ("ordinary_opus", same("arm_C_150_gen.json"), bv, bg),
                              ("hard_haiku", text("hard_haiku_gen.json"), hv, hg), ("hard_opus", text("hard_opus_gen.json"), hv, hg)):
        out[name], boot[name] = row(gen, ev, gt)
        out[name]["flags_read"] = "all misreadings by the check" if name != "ordinary_G" else "not read again here"
    d = boot["hard_haiku"] - boot["ordinary_haiku"][np.random.default_rng(1).permutation(10_000)]
    out["haiku_hard_minus_ordinary"] = {"difference": out["hard_haiku"]["omission"]["rate"] - out["ordinary_haiku"]["omission"]["rate"],
                                        "ci95": [float(np.quantile(d, q)) for q in (.025, .975)]}
    n = [len(e["transactions"]) for e in hv.values()]
    out["hard_set"] = {"cases": len(n), "tx_mean": a.mean(n), "tx_min": min(n), "tx_max": max(n),
                       "ordinary_tx_mean": a.mean([len(e["transactions"]) for e in bv.values()]),
                       "planted": sum(len(v) for g in hg.values() for v in g["planted"].values())}
    ext = a.load("extract_sonnet_hard.json")
    for m in ("opus", "haiku"):
        c, gp, er, flags, miss = collections.Counter(), [], [], [], collections.Counter()
        for cid, g in hg.items():
            claims = [rm._to_tuple(x) for x in ext[m][cid]]                 # raises if a claim breaks the schema
            case = {"K": [tuple(k) for k in g["K"]], "focal": hv[cid]["focal_account"], "counterparties": g["counterparties"]}
            r = sb.score_narrative("", case, hv[cid], mode="EXT", claims=claims)
            c["claims"] += len(claims)
            c["ill_typed"] += sum(not a.well_typed(k) for k in claims)
            c["totals"] += sum(k[0].startswith("AGG_TOTAL") for k in claims)
            flags += [[cid, v, list(k)] for k, v, _ in r["verdicts"] if v not in ("SUPPORTED", "INFERENTIAL")]
            miss.update(k[0] + ":" + str(k[1]) if k[0] == "AGG" else k[0] for k in r["misses"])
            gp.append(r["GP"])
            er.append(r["ER"])
        out["pipeline_hard_" + m] = {"claims": c["claims"], "ill_typed": c["ill_typed"], "totals": c["totals"], "flags": flags,
                                     "GP": a.mean(gp), "ER": a.mean(er), "missed_key_facts": dict(miss)}
    # the same totals under the earlier rule (sum of all cited transactions)
    sb.CITED_TOTALS = True
    old = 0
    for cid, g in hg.items():
        case = {"K": [tuple(k) for k in g["K"]], "focal": hv[cid]["focal_account"], "counterparties": g["counterparties"]}
        r = sb.score_narrative("", case, hv[cid], mode="EXT", claims=[rm._to_tuple(x) for x in ext["opus"][cid]])
        old += sum(v == "H2" and k[0].startswith("AGG_TOTAL") for k, v, _ in r["verdicts"])
    sb.CITED_TOTALS = False
    out["pipeline_hard_opus"]["totals_refused_by_earlier_rule"] = old
    with open(os.path.join(a.RES, "hard_audit.json"), "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    for k, v in out.items():
        print(k, {x: y for x, y in v.items() if x != "flags"}, "" if "flags" not in v else "flags %d" % (
            len(v["flags"]) if isinstance(v["flags"], list) else sum(map(len, v["flags"].values()))))


if __name__ == "__main__":
    main()
