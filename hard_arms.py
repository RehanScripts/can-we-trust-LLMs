"""hard_arms.py -- Claude narrators on ordinary and harder cases, with and without the generator's marks (Sections 8.7 and 8.8).

Sets of 50 cases: ordinary and harder, each as generated ("marked") and rewritten by unmarked.py ("unmarked").
Narrators: Opus 5.6, Sonnet 5.6 and Haiku 5.5, with the default prompt or with one added instruction: "complete" asks to
cite every pattern transaction, "reworded" asks the same in other words, "both" asks for the transactions and both of
their accounts, "totals" asks for all this and for the number and total of the transfers of an account that has several, "all" also
for the date, amount and channel of each transaction and the banks of both accounts.
"run2" repeats a condition in new sessions. Omission is counted for transactions, accounts and totals. Cases that one
session wrote are not independent, so the intervals for Claude narratives resample whole sessions.
Every flag on this text was read; results/flag_readings.json holds the verdicts. Writes results/hard_audit.json.
"""
import collections
import datetime as dt
import json
import os
import re

import numpy as np

import audit_extraction as a
import count_check
import direction
import runner_models as rm
import strbench as sb

load = lambda n: {x["case_id"]: x for x in a.load(n)}
text = lambda n: {k: v["narrative"] for k, v in load(n).items()}
SESSIONS = a.load("claude_runs_manifest.json")["session_cases"]
sessions = lambda prefix: SESSIONS["harder_50" if "hard_" in prefix else "ordinary_50"]


def draws(cases, groups=None, seed=0, n=10_000):
    """Bootstrap samples of case numbers: of whole sessions, or of single cases if no sessions are given."""
    rng = np.random.default_rng(seed)
    if groups is None:
        return rng.integers(0, len(cases), (n, len(cases)))
    pos = {c: i for i, c in enumerate(cases)}
    g = np.array([[pos[c] for c in x] for x in groups])
    return g[rng.integers(0, len(g), (n, len(g)))].reshape(n, -1)


ci = lambda v: [float(np.quantile(v, q)) for q in (.025, .975)]


def k_n(gen, gt, what="pattern_tx_ids"):
    """Cases, and per case the number of pattern transactions (or accounts, "counterparties") never named, and of all."""
    c = sorted(gen)
    return c, np.array([sum(t not in gen[x] for t in gt[x][what]) for x in c]), np.array([len(gt[x][what]) for x in c])


def omission(gen, gt, what="pattern_tx_ids", groups=None):
    """Pattern transactions or accounts never named: count, share, 95% cluster bootstrap over sessions (or narratives)."""
    c, k, n = k_n(gen, gt, what)
    i = draws(c, groups)
    return {"omitted": int(k.sum()), "of": int(n.sum()), "rate": float(k.sum() / n.sum()),
            "ci95": ci(k[i].sum(1) / n[i].sum(1)), "narratives_affected": int((k > 0).sum())}


def named_parties(gen, ev):
    """Party statements in which payer and payee are both named, among those that the direct check can decide."""
    both = n = 0
    for c, g in gen.items():
        tx = {t["tx_id"]: t for t in ev[c]["transactions"]}
        for u in a.units(g):
            ms = [m for m in a.TX.finditer(u) if m.group(0) in tx]
            for i, m in enumerate(ms):
                x, y = direction.asserted(u, ms, i, ev[c]["focal_account"])
                if direction.verdict(tx[m.group(0)], x, y) != "undecidable":
                    n, both = n + 1, both + bool(x and y)
    return {"both": both, "of": n}


def amount_in(x, plain):
    """Does an amount stand in a text without thousands separators?"""
    forms = {f"{x:.2f}", f"{x:.2f}".rstrip("0").rstrip("."), f"{x:.1f}" if round(x, 1) == x else f"{x:.2f}"}
    return any(re.search(rf"(?<![\d.]){re.escape(f)}(?!\d|\.\d)", plain) for f in forms)


def amounts_stated(gen, ev, gt):
    """Pattern transactions whose amount appears anywhere in the narrative."""
    n = k = 0
    for c, g in gen.items():
        amount, plain = {t["tx_id"]: t["amount"] for t in ev[c]["transactions"]}, g.replace(",", "")
        for t in gt[c]["pattern_tx_ids"]:
            n, k = n + 1, k + amount_in(amount[t], plain)
    return {"stated": k, "of": n}


DETAILS = "channel", "date", "bank", "date_and_amount"
PROMPTS = {"haiku": {"default": ["", "_run2"], "1": ["_complete", "_complete_run2"], "2": ["_reworded"], "3": ["_both", "_both_run2"], "4": ["_totals"],
                     "5": ["_all"]},
           "sonnet": {"default": [""], "1": ["_complete"], "4": ["_totals"], "5": ["_all"]}, "opus": {"default": [""], "4": ["_totals"], "5": ["_all"]}}


def dated(text, date):
    """Transactions whose date stands in a sentence that cites them or, if that sentence has none, is the last date given before it."""
    out, last = set(), None
    for u in a.units(text):
        d = set(re.findall(r"\d{4}-\d\d-\d\d", u))
        out |= {t for t in date if t in u and (date[t] in d or not d and last == date[t])}
        if d:
            last = d.pop() if len(d) == 1 else None                                    # two dates, such as the window, are no heading
    return out


def detail_n(gen, ev, gt, key):
    """Cases, and per case the number of pattern transactions stated with a detail, and of all. key: "channel" (in a sentence that
    cites the transaction), "date", "date_and_amount"; or "bank": pattern accounts with their bank in a sentence that names them."""
    c, k, n = sorted(gen), [], []
    for x in c:
        T, U, plain = {t["tx_id"]: t for t in ev[x]["transactions"]}, a.units(gen[x]), gen[x].replace(",", "")
        P = gt[x]["counterparties" if key == "bank" else "pattern_tx_ids"]
        if key in ("bank", "channel"):
            word = {z["account_id"]: z["institution"] for z in ev[x]["nodes"]} if key == "bank" else {t: T[t]["channel"] for t in T}
            k.append(sum(any(p in u and re.search(rf"\b{re.escape(word[p])}\b", u) for u in U) for p in P))
        else:
            D = dated(gen[x], {p: T[p]["timestamp"][:10] for p in P})
            k.append(sum(key == "date" or amount_in(T[p]["amount"], plain) for p in D))
        n.append(len(P))
    return c, np.array(k), np.array(n)


def no_total(totals, gt):
    """Cases, and per case the accounts with several pattern transfers for which no total is stated, and all such accounts."""
    c, have = sorted(gt), collections.Counter(x[0] for x in totals["accounts"])
    n = [sum(k[0] == "AGG" and k[1].startswith("AGG_TOTAL") for k in gt[x]["K"]) for x in c]
    return c, np.array([m - have[x] for x, m in zip(c, n)]), np.array(n)


def row(gen, ev, gt, groups=None):
    out, A, D, P, I = a.text_check(gen, ev, gt)
    return {"narratives": len(gen), "words": a.mean([len(g.split()) for g in gen.values()]), "omission": omission(gen, gt, groups=groups),
            "accounts": omission(gen, gt, "counterparties", groups),
            "identifiers": out["account_mentions"] + out["tx_mentions"] + out["bank_mentions"], "identifiers_wrong": len(I),
            **{k: {"flagged": out["rates"][k]["wrong"], "checked": out["rates"][k]["checked"]} for k in ("amount", "date", "parties")},
            "amounts_stated": amounts_stated(gen, ev, gt), "parties_named": named_parties(gen, ev), "flags": {"amount": A, "date": D, "parties": P, "identifiers": I}}


def difference(x, y, gx, gy):
    """Omission rate of x minus that of y; bootstrap over sessions, the same sample for both if they share their cases."""
    (cx, kx, nx), (cy, ky, ny) = x, y
    i = draws(cx, gx)
    j = i if cx == cy else draws(cy, gy, seed=1)
    d = kx[i].sum(1) / nx[i].sum(1) - ky[j].sum(1) / ny[j].sum(1)
    return {"difference": float(kx.sum() / nx.sum() - ky.sum() / ny.sum()), "ci95": ci(d)}


SETS = {   # name: (narratives, evidence prefix)
    "ordinary_marked_haiku": ("haiku_base50_gen.json", "bench_seed7_"),
    "ordinary_unmarked_haiku": ("unmarked_ordinary_haiku_gen.json", "unmarked_ordinary_"),
    "hard_marked_haiku": ("hard_haiku_gen.json", "hard_"),
    "hard_marked_haiku_complete": ("hard_haiku_complete_gen.json", "hard_"),
    "hard_marked_opus": ("hard_opus_gen.json", "hard_"),
    "hard_unmarked_haiku": ("unmarked_hard_haiku_gen.json", "unmarked_hard_"),
    "hard_unmarked_haiku_complete": ("unmarked_hard_haiku_complete_gen.json", "unmarked_hard_"),
    "hard_unmarked_opus": ("unmarked_hard_opus_gen.json", "unmarked_hard_"),
    "ordinary_unmarked_haiku_complete": ("unmarked_ordinary_haiku_complete_gen.json", "unmarked_ordinary_"),
    "hard_unmarked_haiku_run2": ("unmarked_hard_haiku_run2_gen.json", "unmarked_hard_"),
    "hard_unmarked_haiku_complete_run2": ("unmarked_hard_haiku_complete_run2_gen.json", "unmarked_hard_"),
    "hard_unmarked_haiku_reworded": ("unmarked_hard_haiku_reworded_gen.json", "unmarked_hard_"),
    "hard_unmarked_sonnet": ("unmarked_hard_sonnet_gen.json", "unmarked_hard_"),
    "hard_unmarked_sonnet_complete": ("unmarked_hard_sonnet_complete_gen.json", "unmarked_hard_"),
    "hard_unmarked_haiku_both": ("unmarked_hard_haiku_both_gen.json", "unmarked_hard_"),
    "hard_unmarked_haiku_both_run2": ("unmarked_hard_haiku_both_run2_gen.json", "unmarked_hard_"),
    "ordinary_unmarked_haiku_both": ("unmarked_ordinary_haiku_both_gen.json", "unmarked_ordinary_"),
    "hard_unmarked_haiku_totals": ("unmarked_hard_haiku_totals_gen.json", "unmarked_hard_"),
    "hard_unmarked_sonnet_totals": ("unmarked_hard_sonnet_totals_gen.json", "unmarked_hard_"),
    "hard_unmarked_opus_totals": ("unmarked_hard_opus_totals_gen.json", "unmarked_hard_"),
    "hard_unmarked_haiku_all": ("unmarked_hard_haiku_all_gen.json", "unmarked_hard_"),
    "hard_unmarked_sonnet_all": ("unmarked_hard_sonnet_all_gen.json", "unmarked_hard_"),
    "hard_unmarked_opus_all": ("unmarked_hard_opus_all_gen.json", "unmarked_hard_"),
}


def pooled(xs, ys, groups, other=None):
    """Omission rate over several runs xs minus that over ys; other: the sessions of ys if they are other cases."""
    i = draws(xs[0][0], groups)
    j = draws(ys[0][0], other, seed=1) if other else i
    rate = lambda zs, d: sum(z[1][d].sum(-1) for z in zs) / sum(z[2][d].sum(-1) for z in zs)
    all_ = lambda zs: float(rate(zs, np.arange(len(zs[0][1]))))
    x, y = rate(xs, i), rate(ys, j)
    return {"x": all_(xs), "x_ci95": ci(x), "y": all_(ys), "y_ci95": ci(y), "difference": all_(xs) - all_(ys), "ci95": ci(x - y)}


def cited(gen, ev, gt):
    """Transactions cited over all narratives, by kind, and how many of each kind the evidence holds."""
    out = collections.Counter()
    for c, g in gen.items():
        kind = {t: "pattern" for t in gt[c]["pattern_tx_ids"]} | {t: k for k, v in gt[c].get("planted", {}).items() for t in v}
        for t in ev[c]["transactions"]:
            k = kind.get(t["tx_id"], "other")
            out[k + "_available"] += 1
            out[k] += t["tx_id"] in g
    return dict(out)


def repeat_instead(gen, ev, gt):
    """Omitted pattern transactions whose planted near-repeat (same payer and payee, two digits exchanged) is cited."""
    n = 0
    for c, g in gen.items():
        T = {t["tx_id"]: t for t in ev[c]["transactions"]}
        near = [T[x] for x in gt[c].get("planted", {}).get("near_repeat", []) if x in g]
        n += sum(any((x["src"], x["dst"]) == (T[t]["src"], T[t]["dst"]) for x in near) for t in gt[c]["pattern_tx_ids"] if t not in g)
    return n


def same_role(gen, ev, gt):
    """Transfers in the window that play the part of pattern transfers without being injected: into (out of) the focal account
    for fan-in (fan-out), out of the focal or into the collecting account for scatter-gather, and at least as large as the
    smallest pattern transfer for cycles and chains; refunds, which run against the pattern, are not counted. How many are cited,
    and the share of the pattern among all cited in that role. "clear" holds the numbers without cycles and chains."""
    n = k = p = 0
    clear = collections.Counter()
    for c, g in gen.items():
        e, pat = ev[c], set(gt[c]["pattern_tx_ids"])
        f, w, typ, P = e["focal_account"], e["window"], gt[c]["typology"], [t for t in e["transactions"] if t["tx_id"] in pat]
        hub = {x for x in gt[c]["counterparties"] if sum(t["dst"] == x for t in P) > 1}
        role = {"fan_in": lambda t: t["dst"] == f, "fan_out": lambda t: t["src"] == f,
                "scatter_gather": lambda t: t["src"] == f or t["dst"] in hub}.get(typ, lambda t: t["amount"] >= min(x["amount"] for x in P))
        back = set(gt[c].get("planted", {}).get("refund", ()))
        o = [t["tx_id"] for t in e["transactions"] if t["tx_id"] not in pat | back and w["start"] <= t["timestamp"][:10] <= w["end"] and role(t)]
        n, k, p = n + len(o), k + sum(x in g for x in o), p + sum(x in g for x in pat)
        if typ in ("fan_in", "fan_out", "scatter_gather"):
            clear.update({"pattern": len(pat), "pattern_cited": sum(x in g for x in pat), "same_part": len(o), "same_part_cited": sum(x in g for x in o)})
    return {"cited": k, "of": n, "pattern_cited": p, "pattern_share": p / (p + k), "clear": dict(clear)}


def key_totals(gen, ev, gt):
    """Accounts with several pattern transfers: those with a stated total of their transfers, and whether it is the one in K(G)."""
    want = {(c, k[2], "dst" if k[1] == "AGG_TOTAL_IN" else "src"): sb.minor(k[3])
            for c in gen for k in gt[c]["K"] if k[0] == "AGG" and k[1].startswith("AGG_TOTAL")}
    n, odd, given, stated, beside = count_check.totals(gen, ev, gt)
    have = [[c, x, gt[c]["typology"], v in stated.get(c, ())] for (c, x, k), v in want.items() if (x, k) in given.get(c, ())]
    return {"stated": n, "flagged": [o[:2] for o in odd], "beside_a_number": beside[0], "number_flagged": [o[:2] for o in beside[1]],
            "accounts_with_total": len(have), "accounts_with_key_total": sum(x[3] for x in have), "of": len(want), "accounts": have}


def paths(ev, typ):
    """All cycles, or all longest chains, that start at the focal account and obey the detector's rules for each hop."""
    by = collections.defaultdict(list)
    for t in sorted((t for t in ev["transactions"] if t["amount"] >= sb.HEAVY_AMT), key=lambda t: t["timestamp"]):
        by[t["src"]].append(t)
    ts, gap, f, out = lambda t: dt.datetime.fromisoformat(t["timestamp"]), dt.timedelta(days=sb.HOP_MAX_GAP_D), ev["focal_account"], []

    def go(p):
        last = p[-1]
        if typ == "layered_chain" and len(p) >= sb.CHAIN_LEN_MIN:
            out.append(p)
        if len(p) == sb.CYCLE_LEN_MAX:
            return
        for x in by[last["dst"]]:
            if ts(last) < ts(x) <= ts(last) + gap and sb.HOP_AMT_LO * last["amount"] <= x["amount"] <= sb.HOP_AMT_HI * last["amount"]:
                if x["dst"] == f:
                    if typ == "cycle" and len(p) + 1 >= sb.CYCLE_LEN_MIN:
                        out.append(p + [x])
                elif x["dst"] not in {t["src"] for t in p + [x]}:
                    go(p + [x])

    for t in by[f]:
        go([t])
    longest = max(map(len, out), default=0)
    return [{t["tx_id"] for t in p} for p in out if typ == "cycle" or len(p) == longest]


def ambiguity(prefix):
    """Cycle and chain cases in which more than one path obeys the detector's rules; the true path must be among them."""
    ev, gt, n, more = load(prefix + "evidence.json"), load(prefix + "groundtruth.json"), 0, 0
    for c, g in gt.items():
        if g["typology"] in ("cycle", "layered_chain"):
            p = paths(ev[c], g["typology"])
            assert set(g["pattern_tx_ids"]) in p, c
            n, more = n + 1, more + (len(p) > 1)
    return {"cases": n, "more_than_one_path": more}


def marks(prefix):
    """How the files give patterns or look-alikes away: identifier blocks, whole-rupee amounts, hour of the day."""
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
            k = "pattern" if t["tx_id"] in pat else "look_alike" if t["tx_id"] in look else "other"
            out[k + "_23_to_06"] += not 6 <= int(t["timestamp"][11:13]) < 23
            out[k + "_all"] += 1
            clock = t["timestamp"][11:]
            out[k + "_whole_minute"] += clock[6:8] == "00"
            out[k + "_end_of_window"] += clock[6:8] == "00" and t["timestamp"][:10] == e["window"]["end"] and "20:00" <= clock[:5] <= "20:49"
            out[k + "_intra"] += t["channel"] == "INTRA"
    low = min(t["amount"] for c, e in ev.items() for t in e["transactions"] if t["tx_id"] in gt[c]["pattern_tx_ids"])
    return {**out, "smallest_pattern_amount": low, "other_below_it": sum(
        t["amount"] < low and t["tx_id"] not in gt[c]["pattern_tx_ids"] and t["tx_id"] not in {x for v in gt[c].get("planted", {}).values() for x in v}
        for c, e in ev.items() for t in e["transactions"])}


def main():
    out, kn, ac, detail, read = {}, {}, {}, {}, a.load("flag_readings.json")
    bv, bg = load("bench_seed7_evidence.json"), load("bench_seed7_groundtruth.json")
    fifty = text("haiku_base50_gen.json")
    same = lambda n: {c: t for c, t in text(n).items() if c in fifty}
    out["ordinary_marked_llama"] = row(same("arm_G_150_gen.json"), bv, bg)                 # one call per case
    out["ordinary_marked_opus"] = row(same("arm_C_150_gen.json"), bv, bg, sessions("bench_seed7_"))
    for name, (f, p) in SETS.items():
        gen, ev, gt = text(f), load(p + "evidence.json"), load(p + "groundtruth.json")
        out[name] = row(gen, ev, gt, sessions(p))
        kn[name], ac[name], detail[name] = k_n(gen, gt), k_n(gen, gt, "counterparties"), {k: detail_n(gen, ev, gt, k) for k in DETAILS}
        for k, x in detail[name].items():
            out[name][k + "_stated"] = {"stated": int(x[1].sum()), "of": int(x[2].sum()), "narratives_without": int((x[1] == 0).sum())}
        n, odd = count_check.check(gen, ev, gt)
        out[name]["counts"] = {"checked": n, "flagged": [o[:2] for o in odd]}
        n, odd = count_check.between(gen, gt)
        out[name]["between"] = {"checked": n, "flagged": [o[:2] for o in odd]}
        n, odd = count_check.extremes(gen, ev, gt)
        out[name]["extremes"] = {"checked": n, "flagged": [o[:2] for o in odd]}
        n, odd = count_check.attributes(gen, ev)
        out[name]["attributes"] = {k: {"checked": n[k], "flagged": [o[:4] for o in odd[k]]} for k in n}
        out[name].update({"cited": cited(gen, ev, gt), "repeat_instead": repeat_instead(gen, ev, gt), "same_role": same_role(gen, ev, gt),
                          "totals": key_totals(gen, ev, gt)})
        lost = collections.Counter()
        for c, g in gen.items():
            lost[gt[c]["typology"]] += sum(x not in g for x in gt[c]["counterparties"])
            lost[gt[c]["typology"] + "_of"] += len(gt[c]["counterparties"])
        out[name]["accounts_by_typology"] = dict(lost)
        fl = [[k, x[0], x[1]] for k, v in out[name]["flags"].items() for x in v]
        real = [r[1:] for r in read["real"] if r[0] == name]
        out[name]["after_reading"] = {"flags": len(fl), "real": sum(x in real for x in fl),
                                      "false_counts": [r[1:] for r in read["false_counts"] if r[0] == name],
                                      "false_between": [r[1:] for r in read["false_between"] if r[0] == name],
                                      "false_extremes": [r[1:] for r in read["false_extremes"] if r[0] == name],
                                      "false_totals": [r[1:] for r in read["false_totals"] if r[0] == name]}
        for k in ("counts", "between", "extremes", "totals"):                             # every error listed after reading was raised by the check
            assert {x[0] for x in out[name]["after_reading"]["false_" + k]} <= {x[0] for x in out[name][k]["flagged"]}, name
        part = collections.Counter((any(t not in gen[c] for t in gt[c]["pattern_tx_ids"]),                       # words that can mark a partial list
                                    any(w in gen[c].lower() for w in ("includ", "such as", "representative", "among", "example"))) for c in gen)
        out[name]["partial_list_wording"] = {"incomplete": part[True, True], "of_incomplete": part[True, True] + part[True, False],
                                             "complete": part[False, True], "of_complete": part[False, True] + part[False, False]}
    H_, O_ = SESSIONS["harder_50"], SESSIONS["ordinary_50"]
    dif = lambda x, y: difference(kn[x], kn[y], *(H_ if z.startswith("hard") else O_ for z in (x, y)))
    U = "hard_unmarked_haiku"
    out["differences"] = {
        **{f"{k}_haiku_unmarked_hard_minus_ordinary": pooled([x[U], x[U + "_run2"]], [x["ordinary_unmarked_haiku"]], H_, O_)
           for k, x in (("transactions", kn), ("accounts", ac))}, "haiku_hard_unmarked_minus_marked": dif(U, "hard_marked_haiku"),
        "haiku_hard_run2_minus_run1": dif(U + "_run2", U),
        "haiku_ordinary_complete_minus_default": dif("ordinary_unmarked_haiku_complete", "ordinary_unmarked_haiku")}
    default = [U, U + "_run2"]
    for k, x in (("transactions", kn), ("accounts", ac)):
        for lab, runs in [("1_and_2", ["_complete", "_complete_run2", "_reworded"]), *list(PROMPTS["haiku"].items())[1:]]:
            out["differences"][f"{k}_default_minus_instruction_{lab}"] = pooled([x[n] for n in default], [x[U + n] for n in runs], H_)
    for m, runs in (("haiku", default), ("sonnet", ["hard_unmarked_sonnet"]), ("opus", ["hard_unmarked_opus"])):
        for k in DETAILS:
            for lab, x in (("4", "_totals"), ("5", "_all")):
                new = detail[f"hard_unmarked_{m}{x}"][k]
                out["differences"][f"{k}_{m}_default_minus_instruction_{lab}"] = pooled([detail[z][k] for z in runs], [new], H_)
    # Fig. 4 and Table 7: the runs with the same prompt taken together
    share = lambda xs: float(sum(x[1].sum() for x in xs) / sum(x[2].sum() for x in xs))
    out["by_prompt"], G = {}, load("unmarked_hard_groundtruth.json")
    for m, prompts in PROMPTS.items():
        for p, runs in prompts.items():
            K = [f"hard_unmarked_{m}{x}" for x in runs]
            role, tot = [out[k]["same_role"] for k in K], [no_total(out[k]["totals"], G) for k in K]
            out["by_prompt"][f"{m}_{p}"] = {
                "runs": len(K), "transactions": share([kn[k] for k in K]), "accounts": share([ac[k] for k in K]),
                "totals": share(tot),
                **{d: share([detail[k][d] for k in K]) for d in DETAILS}, "words": a.mean([out[k]["words"] for k in K]),
                "same_role": sum(x["cited"] for x in role) / sum(x["of"] for x in role),
                "pattern_share": sum(x["pattern_cited"] for x in role) / sum(x["pattern_cited"] + x["cited"] for x in role),
                "clear_cases": {"pattern_left_out": 1 - sum(x["clear"]["pattern_cited"] for x in role) / sum(x["clear"]["pattern"] for x in role),
                                "pattern_and_same_part_left_out": 1 - sum(x["clear"]["pattern_cited"] + x["clear"]["same_part_cited"] for x in role) /
                                sum(x["clear"]["pattern"] + x["clear"]["same_part"] for x in role)},
                "ci95": {d: pooled(x, x, H_)["x_ci95"] for d, x in (("transactions", [kn[k] for k in K]), ("accounts", [ac[k] for k in K]),
                                                                   ("totals", tot), ("channel", [detail[k]["channel"] for k in K]))}}
    out["opus_ordinary_150"] = {"false_counts": [r[1:] for r in read["false_counts"] if r[0] == "opus_ordinary_150"]}
    n, odd = count_check.between(text("arm_C_150_gen.json"), bg)
    out["opus_ordinary_150"]["between"] = {"checked": n, "flagged": [o[:2] for o in odd]}
    for k, f in (("counts", count_check.check), ("extremes", count_check.extremes)):
        n, odd = f(text("arm_C_150_gen.json"), bv, bg)
        out["opus_ordinary_150"][k] = {"checked": n, "flagged": [o[:2] for o in odd]}
    for name, f in (("opus_ordinary_150", "arm_C_150_gen.json"), ("llama_ordinary_150", "arm_G_150_gen.json")):
        n, odd = count_check.attributes(text(f), bv)
        out.setdefault(name, {})["attributes"] = {k: {"checked": n[k], "flagged": [o[:4] for o in odd[k]]} for k in n}
        out[name]["accounts"], out[name]["parties_named"] = omission(text(f), bg, "counterparties"), named_parties(text(f), bv)
    one = [count_check.attributes({c: t}, bv) for c, t in sorted(text("arm_G_150_gen.json").items())]
    n, k = np.array([x[0]["bank"] for x in one]), np.array([len(x[1]["bank"]) for x in one])
    i = np.random.default_rng(0).integers(0, len(n), (10_000, len(n)))
    b = k[i].sum(1) / n[i].sum(1)
    out["llama_ordinary_150"]["bank_wrong"] = {"wrong": int(k.sum()), "of": int(n.sum()), "narratives": int((k > 0).sum()),
                                               "ci95": [float(np.quantile(b, q)) for q in (.025, .975)]}
    out["ambiguity"] = {p: ambiguity(p) for p in ("unmarked_hard_", "unmarked_ordinary_")}
    out["totals_opus_ordinary_150"] = key_totals(text("arm_C_150_gen.json"), bv, bg)
    out["marks"] = {p: marks(p) for p in ("bench_seed7_", "hard_", "unmarked_hard_", "unmarked_ordinary_")}
    hv, hg = load("hard_evidence.json"), load("hard_groundtruth.json")
    n = [len(e["transactions"]) for e in hv.values()]
    out["hard_set"] = {"cases": len(n), "tx_mean": a.mean(n), "tx_min": min(n), "tx_max": max(n), "at_cap": sum(x == 70 for x in n),
                       "ordinary_tx_mean": a.mean([len(e["transactions"]) for e in bv.values()])}
    f = text("arm_F_150_gen.json")
    r = row(f, bv, bg)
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
