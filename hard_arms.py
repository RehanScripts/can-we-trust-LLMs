"""hard_arms.py -- Claude narrators on ordinary and harder cases, with and without the generator's marks (Section 8.7).

Sets of 50 cases: ordinary and harder, each as generated ("marked") and rewritten by unmarked.py ("unmarked").
Narrators: Opus 5.6, Haiku 5.5, and Haiku with one added instruction to cite the whole pattern ("complete").
Every flag on this text was read; results/flag_readings.json holds the verdicts. Writes results/hard_audit.json.
"""
import collections
import json
import os

import numpy as np

import audit_extraction as a
import count_check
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
            "flags": {"amount": A, "date": D, "parties": P, "identifiers": I}}, (k_n(gen, gt), boot)


def k_n(gen, gt):
    c = sorted(gen)
    return c, np.array([sum(t not in gen[x] for t in gt[x]["pattern_tx_ids"]) for x in c]), np.array(
        [len(gt[x]["pattern_tx_ids"]) for x in c])


def difference(x, y, paired):
    """Omission rate of x minus that of y, 95% bootstrap over cases (the same resample for both if paired)."""
    (cx, kx, nx), (cy, ky, ny) = x, y
    rng = np.random.default_rng(0)
    i = rng.integers(0, len(kx), (10_000, len(kx)))
    j = i if paired else rng.integers(0, len(ky), (10_000, len(ky)))
    assert not paired or cx == cy
    d = kx[i].sum(1) / nx[i].sum(1) - ky[j].sum(1) / ny[j].sum(1)
    return {"difference": float(kx.sum() / nx.sum() - ky.sum() / ny.sum()), "ci95": [float(np.quantile(d, q)) for q in (.025, .975)]}


SETS = {   # name: (narratives, evidence prefix)
    "ordinary_marked_haiku": ("haiku_base50_gen.json", "bench_seed7_"),
    "ordinary_unmarked_haiku": ("unmarked_ordinary_haiku_gen.json", "unmarked_ordinary_"),
    "hard_marked_haiku": ("hard_haiku_gen.json", "hard_"),
    "hard_marked_haiku_complete": ("hard_haiku_complete_gen.json", "hard_"),
    "hard_marked_opus": ("hard_opus_gen.json", "hard_"),
    "hard_unmarked_haiku": ("unmarked_hard_haiku_gen.json", "unmarked_hard_"),
    "hard_unmarked_haiku_complete": ("unmarked_hard_haiku_complete_gen.json", "unmarked_hard_"),
    "hard_unmarked_opus": ("unmarked_hard_opus_gen.json", "unmarked_hard_"),
}


def marks(prefix, cases=None):
    """How the generator gives its patterns away: identifier blocks and whole-rupee amounts."""
    ev, gt = load(prefix + "evidence.json"), load(prefix + "groundtruth.json")
    out = collections.Counter()
    for c, e in ev.items():
        look = {t for v in gt[c].get("planted", {}).values() for t in v}
        pat = set(gt[c]["pattern_tx_ids"])
        num = {k: [int(t["tx_id"][2:]) for t in e["transactions"] if (t["tx_id"] in pat) == (k == "pat") and t["tx_id"] not in look]
               for k in ("pat", "bg")}
        out["cases"] += 1
        out["one_block"] += max(num["pat"]) - min(num["pat"]) + 1 == len(num["pat"]) and min(num["pat"]) > max(num["bg"], default=0)
        for t in e["transactions"]:
            k = "background" if t["tx_id"] not in pat | look else "injected"
            out[k] += 1
            out[k + "_whole"] += sb.minor(t["amount"]) % 100 == 0
    return dict(out)


def main():
    out, kn, read = {}, {}, a.load("flag_readings.json")
    bv, bg = load("bench_seed7_evidence.json"), load("bench_seed7_groundtruth.json")
    fifty = text("haiku_base50_gen.json")
    same = lambda n: {c: t for c, t in text(n).items() if c in fifty}
    for name, f in (("ordinary_marked_llama", "arm_G_150_gen.json"), ("ordinary_marked_opus", "arm_C_150_gen.json")):
        out[name], (kn[name], _) = row(same(f), bv, bg)
    for name, (f, p) in SETS.items():
        gen, ev, gt = text(f), load(p + "evidence.json"), load(p + "groundtruth.json")
        out[name], (kn[name], _) = row(gen, ev, gt)
        n, odd = count_check.check(gen, ev, gt)
        out[name]["counts"] = {"checked": n, "flagged": [o[:2] for o in odd]}
        fl = [[k, x[0], x[1]] for k, v in out[name]["flags"].items() for x in v]
        real = [r[1:] for r in read["real"] if r[0] == name]
        out[name]["after_reading"] = {"flags": len(fl), "real": sum(x in real for x in fl),
                                      "false_counts": [r[1:] for r in read["false_counts"] if r[0] == name]}
        out[name]["partial_listing"] = sum(any(t not in gen[c] for t in gt[c]["pattern_tx_ids"]) and
                                           any(w in gen[c].lower() for w in ("includ", "such as", "representative", "among", "example"))
                                           for c in gen)
    out["differences"] = {
        "haiku_unmarked_hard_minus_ordinary": difference(kn["hard_unmarked_haiku"], kn["ordinary_unmarked_haiku"], False),
        "haiku_hard_unmarked_minus_marked": difference(kn["hard_unmarked_haiku"], kn["hard_marked_haiku"], True),
        "haiku_hard_complete_minus_default": difference(kn["hard_unmarked_haiku_complete"], kn["hard_unmarked_haiku"], True)}
    out["marks"] = {p: marks(p) for p in ("bench_seed7_", "hard_", "unmarked_hard_", "unmarked_ordinary_")}
    hv, hg = load("hard_evidence.json"), load("hard_groundtruth.json")
    n = [len(e["transactions"]) for e in hv.values()]
    out["hard_set"] = {"cases": len(n), "tx_mean": a.mean(n), "tx_min": min(n), "tx_max": max(n), "at_cap": sum(x == 70 for x in n),
                       "ordinary_tx_mean": a.mean([len(e["transactions"]) for e in bv.values()])}
    f = text("arm_F_150_gen.json")
    r, _ = row(f, bv, bg)
    out["partial_second_arm"] = {k: r[k] for k in ("narratives", "omission", "amount", "date", "parties")}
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
        print(k, {x: y for x, y in v.items() if x != "flags"})


if __name__ == "__main__":
    main()
