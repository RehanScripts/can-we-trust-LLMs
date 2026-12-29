"""audit_extraction.py -- mechanical audit of the free-form (arm G) extraction stage.

Purpose
-------
The grounding score of a free-form narrative is only as good as the claims that
were extracted from it. This script asks how much of the arm-G score is about the
NARRATIVE and how much is about the EXTRACTOR, using only deterministic checks:

  1. loss accounting   - what happened to every extracted claim object;
  2. chunk trace       - narrative chunks whose transaction ids reached no claim;
  3. direct text check - identifiers, amounts, dates and transfer parties read from
                         the narrative text itself, with no claim extraction between.

It is NOT the human precision/recall audit the protocol requires (Section 7.2).

Run from the repository root:   python3 audit_extraction.py
Reads results/bench_seed7_{evidence,groundtruth}.json and results/arm_G_150_*.json;
writes results/extraction_audit.json. Needs numpy and the repository's own modules.
"""
import collections
import json
import os
import re

import numpy as np

import direction
import runner_models as rm
import strbench as sb

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
TX, ACC = re.compile(r"TX\d{7}"), re.compile(r"ACC\d{8}")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
MONTHS = {m: i + 1 for i, m in enumerate(
    "january february march april may june july august september october "
    "november december".split())}


def load(name):
    with open(os.path.join(RES, name)) as f:
        return json.load(f)


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else None


# ---------------------------------------------------------------- 1. claims

def full(rx, x):
    return isinstance(x, str) and rx.fullmatch(x) is not None


CHANNEL = re.compile("|".join(sb.CHANNELS), re.I)
PLACE = re.compile("IN-[A-Z]{2}|Andhra Pradesh|Gujarat|Karnataka|Kerala|Madhya Pradesh|Maharashtra|Rajasthan|Tamil Nadu|"
                   "Telangana|Uttar Pradesh|West Bengal")


def well_typed(c):
    """Every account, institution, transaction, date and channel slot holds a value of the right kind: a channel slot one of the
    five channels, an institution slot no account, transaction, channel or state. Says nothing about whether the claim is true."""
    t, a = c[0], c[1:]
    if t == "ENTITY" or t in ("AGG_TOTAL_IN", "AGG_TOTAL_OUT"):
        return full(ACC, a[0])
    if t == "INST":
        return isinstance(a[0], str) and bool(a[0]) and not any(full(rx, a[0]) for rx in (ACC, TX, CHANNEL, PLACE))
    if t in ("VALUE", "AGG_TXAMT"):
        return full(TX, a[0])
    if t == "CHANNEL":
        return full(TX, a[0]) and full(CHANNEL, a[1])
    if t == "TEMPORAL":
        return full(TX, a[0]) and full(DATE, a[1])
    if t == "REL":
        return full(ACC, a[0]) and full(ACC, a[1]) and full(TX, a[2])
    if t == "ORDER":
        return full(TX, a[0]) and full(TX, a[1])
    if t == "WINDOW":
        return full(DATE, a[0]) and full(DATE, a[1])
    return True                                                        # INFER


def is_num(x):
    if isinstance(x, str):
        return re.fullmatch(r"\d+(?:\.\d+)?", x) is not None
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def failure_mode(c):
    want, got = rm._ARITY[c["type"]], len(c["args"])
    if got < want:
        return "too_few_arguments"
    if got > want:
        return "too_many_arguments"
    if c["type"] == "VALUE" and is_num(c["args"][0]) and full(TX, c["args"][1]):
        return "transposed_arguments"
    return "other_conversion_error"


# ---------------------------------------------------------------- 3. text

def units(text):
    out = []
    for line in text.strip().splitlines():
        if line.strip():
            out += [s for s in re.split(r"(?<=\.)\s+", line.strip()) if s]
    return out


NUM = r"\d[\d,]*(?:\.\d+)?"
AMT = re.compile(rf"INR\s*({NUM})|(?<![\w-])({NUM})\s*INR")


def amounts(u):
    """Rupee amounts in a sentence, in order. Identifiers are masked first so a
    transaction number can never be read as an amount."""
    u = re.sub(r"(?:TX|ACC)\d+", lambda m: "#" * len(m.group(0)), u)
    return [round(float((m.group(1) or m.group(2)).replace(",", "").rstrip(".")), 2)
            for m in AMT.finditer(u)]


def dates(u):
    out = [m.group(0) for m in DATE.finditer(u)]
    for m in re.finditer(r"\b([A-Z][a-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})", u):
        if m.group(1).lower() in MONTHS:
            out.append(f"{m.group(3)}-{MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}")
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Z][a-z]+),?\s+(\d{4})", u):
        if m.group(2).lower() in MONTHS:
            out.append(f"{m.group(3)}-{MONTHS[m.group(2).lower()]:02d}-{int(m.group(1)):02d}")
    return out


DATE_ANY = re.compile(r"\d{4}-\d\d-\d\d|\b[A-Z][a-z]+ \d{1,2}(?:st|nd|rd|th)?,? \d{4}")
RANGE = re.compile(r"\b(?:between|from|through|until|window)\b", re.I)


def clustered(per, bad, base, n_boot=10000, seed=0):
    """Pooled error rate with a 95% bootstrap interval over narratives, not statements."""
    x = np.array([[sum(c[k] for k in bad), sum(c[k] for k in base)] for c in per.values()], float)
    s = x[np.random.default_rng(seed).integers(0, len(x), (n_boot, len(x)))].sum(axis=1)
    lo, hi = np.quantile(s[:, 0] / s[:, 1], [0.025, 0.975])
    return {"wrong": int(x[:, 0].sum()), "checked": int(x[:, 1].sum()),
            "rate": float(x[:, 0].sum() / x[:, 1].sum()), "ci95": [float(lo), float(hi)],
            "narratives_affected": int((x[:, 0] > 0).sum())}


def text_check(gen, ev, gt):
    total, wrong_amt, wrong_date, wrong_dir, wrong_id = collections.Counter(), [], [], [], []
    per = {}
    seen_tx = []
    for cid, g in gen.items():
        c = per[cid] = collections.Counter()
        nodes = {n["account_id"] for n in ev[cid]["nodes"]}
        tx = {t["tx_id"]: t for t in ev[cid]["transactions"]}
        acc = re.findall(r"ACC\d+", g)
        c["account_mentions"] += len(acc)
        c["account_mentions_not_in_evidence"] += sum(a not in nodes for a in acc)
        ids = re.findall(r"TX\d+", g)
        c["tx_mentions"] += len(ids)
        c["tx_mentions_not_in_evidence"] += sum(t not in tx for t in ids)
        banks = re.findall(r"\b(?:[A-Z][a-z]+ ){2}Bank\b", g)
        known = {n["institution"] for n in ev[cid]["nodes"]}
        c["bank_mentions"] += len(banks)
        c["bank_mentions_not_in_evidence"] += sum(b not in known for b in banks)
        wrong_id += [[cid, x] for x in acc if x not in nodes]
        wrong_id += [[cid, x] for x in ids if x not in tx]
        wrong_id += [[cid, x] for x in banks if x not in known]
        pat = gt[cid]["pattern_tx_ids"]
        k = sum(t in set(ids) for t in pat)
        c["pattern_tx"] += len(pat)
        c["pattern_tx_mentioned"] += k
        c["pattern_tx_omitted"] += len(pat) - k
        seen_tx.append(k / len(pat))
        for u in units(g):
            here = [t for t in TX.findall(u) if t in tx]
            if not here:
                continue
            A, D = amounts(u), sorted(set(dates(u)))
            ms = [m for m in TX.finditer(u) if m.group(0) in tx]
            for i, m in enumerate(ms):
                t = tx[m.group(0)]
                src, dst = direction.asserted(u, ms, i, ev[cid]["focal_account"])
                k = direction.verdict(t, src, dst)
                c["parties_" + k] += 1
                if k in ("reversed", "wrong_party"):
                    wrong_dir.append([cid, m.group(0), k, [t["src"], t["dst"]], [src, dst], u])
            for i, t in enumerate(here):
                true = round(tx[t]["amount"], 2)
                if not A:
                    c["amount_not_stated"] += 1
                elif len(A) == len(here):                 # one amount per id: bind in order
                    ok = abs(A[i] - true) < 0.005
                    c["amount_right" if ok else "amount_wrong"] += 1
                    if not ok:
                        wrong_amt.append([cid, t, true, A[i], u])
                elif any(abs(a - true) < 0.005 for a in A):
                    c["amount_right"] += 1
                else:
                    c["amount_unbound"] += 1              # counts differ: undecidable
                if len(D) == 1 and not RANGE.search(u.split("TX")[0][:60]) and not (
                        len(here) > 1 and DATE_ANY.search(u, u.find(here[0]))):   # date after the first of several ids
                    ok = D[0] == tx[t]["timestamp"][:10]
                    c["date_right" if ok else "date_wrong"] += 1
                    if not ok:
                        wrong_date.append([cid, t, tx[t]["timestamp"][:10], D[0], u])
                else:
                    c["date_not_decidable"] += 1
    for c in per.values():
        total.update(c)
    out = dict(total)
    for k in ("account_mentions_not_in_evidence", "bank_mentions_not_in_evidence"):
        out.setdefault(k, 0)
    out["rates"] = {
        "amount": clustered(per, ["amount_wrong"], ["amount_wrong", "amount_right"]),
        "date": clustered(per, ["date_wrong"], ["date_wrong", "date_right"]),
        "parties": clustered(per, ["parties_reversed", "parties_wrong_party"],
                             ["parties_reversed", "parties_wrong_party", "parties_right"]),
        "pattern_tx_omitted": clustered(per, ["pattern_tx_omitted"], ["pattern_tx"])}
    out["pattern_tx_mentioned_mean_per_case"] = mean(seen_tx)
    return out, wrong_amt, wrong_date, wrong_dir, wrong_id


# ---------------------------------------------------------------- main

def main():
    ev = {e["case_id"]: e for e in load("bench_seed7_evidence.json")}
    gt = {g["case_id"]: g for g in load("bench_seed7_groundtruth.json")}
    gen = {g["case_id"]: g["narrative"] for g in load("arm_G_150_gen.json")}
    raw = {c["case_id"]: c["claims"] for c in load("arm_G_150_claims.json")}
    R = {}

    # -- as-run scores, both matchers
    parsed, skipped = {}, {}
    for cid in ev:
        parsed[cid], skipped[cid] = [], []
        for c in raw[cid]:
            try:
                parsed[cid].append(rm._to_tuple(c))
            except (KeyError, IndexError, TypeError, ValueError):
                skipped[cid].append(c)
    typ = {cid: ev[cid]["detector_typology"] for cid in ev}
    scored = {}
    sb.AS_RUN = True                 # reproduce the matcher that produced the stored scores
    for mode in ("BASE", "EXT"):
        rows = {}
        for cid in ev:
            case = {"K": [tuple(k) for k in gt[cid]["K"]]}
            rows[cid] = sb.score_narrative("", case, ev[cid], mode=mode, claims=parsed[cid])
        scored[mode] = rows

        def agg(ids):
            r = [rows[i] for i in ids]
            e = collections.Counter()
            for x in r:
                e.update(x["errors"])
            n_raw, n_sk = sum(len(raw[i]) for i in ids), sum(len(skipped[i]) for i in ids)
            return {"n": len(ids), "n_gp_defined": sum(x["GP"] is not None for x in r),
                    "GP": mean(x["GP"] for x in r if x["GP"] is not None),
                    "ER": mean(x["ER"] for x in r),
                    "GF1": mean(x["GF1"] for x in r if x["GF1"] is not None),
                    "errors": dict(e), "raw": n_raw, "skipped": n_sk, "skip_rate": n_sk / n_raw}
        R[f"scores_{mode}"] = {"all": agg(list(ev)), **{
            t: agg([i for i in ev if typ[i] == t]) for t in sb.TYPOLOGIES}}
    stored = {c["case_id"]: c for c in load("arm_G_150_scores.json")["cases"]}
    assert all(scored["EXT"][i]["ER"] == stored[i]["ER"] and scored["EXT"][i]["GP"] == stored[i]["GP"]
               for i in ev), "as-run scores do not reproduce the stored file"
    sb.AS_RUN = False                # corrected matcher (see strbench.AS_RUN)
    fixed = {i: sb.score_narrative("", {"K": [tuple(k) for k in gt[i]["K"]]}, ev[i], mode="EXT",
                                   claims=parsed[i]) for i in ev}
    R["scores_EXT_corrected"] = {
        "GP": mean(x["GP"] for x in fixed.values() if x["GP"] is not None),
        "ER": mean(x["ER"] for x in fixed.values()),
        "GF1": mean(x["GF1"] for x in fixed.values() if x["GF1"] is not None)}
    R["cases_with_no_checkable_claim"] = [i for i in ev if scored["EXT"][i]["GP"] is None]

    # -- loss accounting
    modes = collections.Counter(failure_mode(c) for i in ev for c in skipped[i])
    few = collections.Counter(c["type"] for i in ev for c in skipped[i]
                              if failure_mode(c) == "too_few_arguments")
    verd = collections.Counter()
    by_type = collections.defaultdict(collections.Counter)
    gp_wt = []
    for i in ev:
        s = n = 0
        for c, v, _ in scored["EXT"][i]["verdicts"]:
            if v == "INFERENTIAL":
                k = "inferential"
            elif c[0].startswith("AGG_TOTAL") and v == "SUPPORTED" and c[3] == 0:
                k = "vacuously_supported"      # zero transactions summing to zero
            elif not well_typed(c):
                k = "ill_typed_scored_as_fabrication"
                assert v != "SUPPORTED"
            else:
                n += 1
                s += v == "SUPPORTED"
                k = "supported" if v == "SUPPORTED" else "unsupported_well_typed"
            verd[k] += 1
            by_type[c[0]][k] += 1
        if n:
            gp_wt.append(s / n)
    unsup = verd["ill_typed_scored_as_fabrication"] + verd["unsupported_well_typed"]
    R["loss"] = {"raw": sum(map(len, raw.values())),
                 "schema_invalid": dict(modes), "too_few_by_type": dict(few),
                 "verdicts": dict(verd), "by_type": {k: dict(v) for k, v in by_type.items()},
                 "ill_typed_share_of_unsupported": verd["ill_typed_scored_as_fabrication"] / unsup,
                 "GP_excluding_ill_typed": mean(gp_wt), "n_cases_GP_excluding": len(gp_wt)}
    n_val = sum(c["type"] == "VALUE" for i in ev for c in raw[i])
    n_val_ok = sum(c[0] == "VALUE" and well_typed(c) for i in ev for c in parsed[i])
    n_val_sup = by_type["VALUE"]["supported"]
    R["value_claims"] = {"raw": n_val, "usable_tx_and_amount": n_val_ok, "supported": n_val_sup}

    ids = [(i, a) for i in ev for c in raw[i] for a in c["args"] if full(TX, a) or full(ACC, a)]
    R["extractor_identifiers"] = {"emitted": len(ids), "absent_from_narrative":
                                  sum(a not in gen[i] for i, a in ids)}

    # -- were the lost amounts wrong, or just unanchored?
    una = [(i, c["args"][0]) for i in ev for c in skipped[i]
           if c["type"] == "VALUE" and failure_mode(c) == "too_few_arguments" and is_num(c["args"][0])]
    hit = sum(any(abs(t["amount"] - float(a)) < 0.005 for t in ev[i]["transactions"]) for i, a in una)
    swp = [(i, c["args"]) for i in ev for c in skipped[i] if failure_mode(c) == "transposed_arguments"]
    ok = sum(any(t["tx_id"] == a[1] and abs(t["amount"] - float(a[0])) < 0.005
                 for t in ev[i]["transactions"]) for i, a in swp)
    R["repair"] = {"unanchored_amounts": len(una), "of_which_equal_an_evidence_amount": hit,
                   "transposed": len(swp), "of_which_supported_after_swap": ok}

    # -- chunks that left no trace
    lost, n_chunks, n_tx_chunks, lost_mentions = [], 0, 0, 0
    for i in ev:
        seen = set()
        for c in raw[i]:
            for a in c.get("args") or []:
                if isinstance(a, str):
                    seen |= set(TX.findall(a))
                    if a.isdigit():
                        seen.add(f"TX{int(a):07d}")
                elif is_num(a) and float(a).is_integer():
                    seen.add(f"TX{int(a):07d}")
        for j, ch in enumerate(rm._chunks(gen[i])):
            n_chunks += 1
            ids = TX.findall(ch)
            if ids:
                n_tx_chunks += 1
                if not set(ids) & seen:
                    lost.append([i, j, len(ids)])
                    lost_mentions += len(ids)
    R["chunks"] = {"total": n_chunks, "with_tx_ids": n_tx_chunks, "no_trace": len(lost),
                   "tx_mentions_in_untraced": lost_mentions, "where": lost}

    # -- direct text check, and the metric's own coverage of the same facts
    R["text"], wa, wd, wp, wi = text_check(gen, ev, gt)
    legs = collections.Counter()
    for cid, tx_id, _, (src, _dst), _said, _u in wp:
        if typ[cid] == "scatter_gather":
            legs["distractor" if tx_id not in gt[cid]["pattern_tx_ids"] else
                 "dispersal" if src == ev[cid]["focal_account"] else "re-consolidation"] += 1
    R["text"]["party_errors_by_typology"] = dict(collections.Counter(typ[x[0]] for x in wp))
    R["text"]["scatter_gather_party_errors_by_leg"] = dict(legs)
    cov = tot = 0
    for i in ev:
        miss = {m[1] for m in scored["EXT"][i]["misses"] if m[0] == "TX"}
        ks = [k[1] for k in gt[i]["K"] if k[0] == "TX"]
        tot += len(ks)
        cov += sum(k not in miss for k in ks)
    R["metric_pattern_tx_covered"] = [cov, tot]
    R["amount_mismatches"], R["date_mismatches"], R["party_mismatches"] = wa, wd, wp
    R["identifier_mismatches"] = wi
    w = [len(g.split()) for g in gen.values()]
    R["narrative_words"] = {"mean": mean(w), "min": min(w), "max": max(w),
                            "below_150": sum(x < 150 for x in w), "above_400": sum(x > 400 for x in w)}
    with open(os.path.join(RES, "extraction_audit.json"), "w") as f:
        json.dump(R, f, indent=1)
    show = {k: v for k, v in R.items() if not k.endswith("_mismatches")}
    print(json.dumps(show, indent=1))
    print("mismatch listings -- amounts:", len(wa), " dates:", len(wd), " parties:", len(wp), " identifiers:", wi)


if __name__ == "__main__":
    main()
