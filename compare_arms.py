"""compare_arms.py -- a second narrator and a second extractor (Section 8.6, Table 4).

Reads the arm C narratives (Claude Opus 5.6, 150 cases) and the claims that Claude Sonnet 5.6 extracted from
the same 30 cases of arm G and arm C. Writes results/arm_C_audit.json. See results/claude_runs_manifest.json.
"""
import itertools
import json
import os

import audit_extraction as a
import runner_models as rm
import strbench as sb

ev = {e["case_id"]: e for e in a.load("bench_seed7_evidence.json")}
gt = {g["case_id"]: g for g in a.load("bench_seed7_groundtruth.json")}


def score(claims, sample):
    n = dict(claims=0, rejected=0, ill_typed=0, flagged=0, flagged_ill_typed=0, totals_flagged=0)
    gp, er, flags = [], [], []
    for cid in sample:
        g, ok = gt[cid], []
        case = {"K": [tuple(k) for k in g["K"]], "focal": ev[cid]["focal_account"], "counterparties": g["counterparties"]}
        for x in claims[cid]:
            n["claims"] += 1
            try:
                ok.append(rm._to_tuple(x))
            except (KeyError, IndexError, TypeError, ValueError):
                n["rejected"] += 1
        r = sb.score_narrative("", case, ev[cid], mode="EXT", claims=ok)
        for c, v, _ in r["verdicts"]:
            bad = not a.well_typed(c)
            n["ill_typed"] += bad
            if v not in ("SUPPORTED", "INFERENTIAL"):
                n["flagged"] += 1
                n["flagged_ill_typed"] += bad
                n["totals_flagged"] += c[0].startswith("AGG_TOTAL")
                flags.append([cid, v, list(c)])
        er.append(r["ER"])
        if r["GP"] is not None:
            gp.append(r["GP"])
    return {**n, "GP": a.mean(gp), "ER": a.mean(er)}, flags


def mismatches(claims, sample):
    """(case, tx) pairs on which a well-formed claim contradicts the evidence."""
    out = {"amount": set(), "date": set(), "parties": set()}
    for cid in sample:
        tx = {t["tx_id"]: t for t in ev[cid]["transactions"]}
        for x in claims[cid]:
            try:
                c = rm._to_tuple(x)
            except (KeyError, IndexError, TypeError, ValueError):
                continue
            t = tx.get(c[3] if c[0] == "REL" else c[1])
            if t is None or not a.well_typed(c):
                continue
            if c[0] in ("VALUE", "AGG_TXAMT") and c[2] != sb.minor(t["amount"]):
                out["amount"].add((cid, t["tx_id"]))
            if c[0] == "TEMPORAL" and c[2] != t["timestamp"][:10]:
                out["date"].add((cid, t["tx_id"]))
            if c[0] == "REL" and (c[1], c[2]) != (t["src"], t["dst"]):
                out["parties"].add((cid, t["tx_id"]))
    return out


def derived_amounts(gen):
    """Amounts that are no transaction amount: do they equal a total or a difference in the evidence?"""
    n, left = 0, []
    for cid, g in gen.items():
        T, f, w = ev[cid]["transactions"], ev[cid]["focal_account"], ev[cid]["window"]
        pat, cents = set(gt[cid]["pattern_tx_ids"]), lambda t: sb.minor(t["amount"])
        inside = [t for t in T if w["start"] <= t["timestamp"][:10] <= w["end"]]
        P, D = [t for t in T if t["tx_id"] in pat], [t for t in T if t["tx_id"] not in pat]
        groups = [T, P, D, inside, [t for t in D if t in inside]] + [P + [d] for d in D]
        sums = set()
        for s, side in itertools.product(groups, ("src", "dst", "any", "neither")):
            z = [t for t in s if side == "any" or (f not in (t["src"], t["dst"]) if side == "neither" else t[side] == f)]
            days = {t["timestamp"][:10] for t in z}
            sums.add(sum(map(cents, z)))
            sums |= {sum(cents(t) for t in z if cmp(t["timestamp"][:10], d)) for d in days
                     for cmp in (str.__eq__, str.__le__, str.__ge__)}
        raw = {cents(t) for t in T}
        for u in a.units(g):
            for x in a.amounts(u):
                v = round(x * 100)
                if v in raw:
                    continue
                n += 1
                if v not in sums and not any(v + b in sums or v + b in raw for b in sums | raw):
                    left.append([cid, x, u])
    return n, left


def main():
    gen = {g["case_id"]: g["narrative"] for g in a.load("arm_C_150_gen.json")}
    gen_g = {g["case_id"]: g["narrative"] for g in a.load("arm_G_150_gen.json")}
    ext = a.load("extract_sonnet_30.json")
    sample = ext["sample"]
    G8 = {c["case_id"]: c["claims"] for c in a.load("arm_G_150_claims.json")}
    text, amt, date, party, ident = a.text_check(gen, ev, gt)
    words = [len(g.split()) for g in gen.values()]
    n, left = derived_amounts(gen)
    out = {"arm_C_text": text, "arm_C_mismatches": {"amount": amt, "date": date, "parties": party, "identifiers": ident},
           "arm_C_words": {"mean": a.mean(words), "min": min(words), "max": max(words)},
           "derived_amounts": {"checked": n, "equal_a_total_or_difference": n - len(left), "left_to_read": left},
           "sample": sample, "pipeline": {}, "agreement_with_direct_check": {}}
    for name, cl in (("G_by_llama", G8), ("G_by_sonnet", ext["arm_G"]), ("C_by_sonnet", ext["arm_C"])):
        out["pipeline"][name], flags = score(cl, sample)
        if name != "G_by_llama":
            out["pipeline"][name]["flags"] = flags
    _, A, D, P, _ = a.text_check({c: gen_g[c] for c in sample}, ev, gt)
    direct = {k: {(m[0], m[1]) for m in v} for k, v in (("amount", A), ("date", D), ("parties", P))}
    for name, cl in (("G_by_llama", G8), ("G_by_sonnet", ext["arm_G"])):
        m = mismatches(cl, sample)
        out["agreement_with_direct_check"][name] = {
            k: {"direct": len(direct[k]), "extractor": len(m[k]), "both": len(direct[k] & m[k]),
                "extractor_only": sorted(map(list, m[k] - direct[k])) if "sonnet" in name else len(m[k] - direct[k])}
            for k in direct}
    with open(os.path.join(a.RES, "arm_C_audit.json"), "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    for k, v in out["pipeline"].items():
        print(k, {x: y for x, y in v.items() if x != "flags"})
    print("arm C mismatches:", {k: len(v) for k, v in out["arm_C_mismatches"].items()},
          "| derived amounts:", n, "left:", len(left))


if __name__ == "__main__":
    main()
