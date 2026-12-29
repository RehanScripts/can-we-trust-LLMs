"""score_text.py -- check narratives written from the unmarked cases, without a claim extractor.

    python3 score_text.py hard my_narratives.json          (or: ordinary)

The input is a list of {"case_id": ..., "narrative": ...}; a subset of the cases is fine. Prompt: GEN_PROMPTS["all"] of
runner_models.py, which names everything that is counted here (or GEN_PROMPT, the default of the paper), followed by one case
of results/unmarked_hard_evidence.json (or unmarked_ordinary_evidence.json) as JSON.

Prints the share of pattern transactions and of pattern accounts never named, with 95% intervals over cases; for how many of
the accounts with several pattern transactions a total is stated; the share of the pattern transactions stated with date and
amount and with their channel, and of the pattern accounts with their bank; and how many statements the direct checks flag.
All flags are written with their sentences to my_narratives_flags.json. A flag is a candidate error: the patterns misread
some phrasings, so read the flags before you count them.
"""
import json
import os
import re
import sys

import count_check
import hard_arms as h


def score(which, gen):
    p = f"unmarked_{which}_"
    ev, gt = h.load(p + "evidence.json"), h.load(p + "groundtruth.json")
    unknown = sorted(set(gen) - set(ev))
    if unknown:
        raise SystemExit(f"not in the {which} set: {unknown[:5]}")
    out = h.row(gen, ev, gt)
    for k, f in (("counts", count_check.check), ("extremes", count_check.extremes)):
        n, odd = f(gen, ev, gt)
        out[k] = {"flagged": len(odd), "checked": n}
        out["flags"][k] = odd
    n, odd = count_check.attributes(gen, ev)
    for k in n:
        out[k] = {"flagged": len(odd[k]), "checked": n[k]}
        out["flags"][k] = odd[k]
    n, odd = count_check.between(gen, gt)
    out["intermediaries"], out["flags"]["intermediaries"] = {"flagged": len(odd), "checked": n}, odd
    out["details"] = {k: float(x[1].sum() / x[2].sum()) for k in h.DETAILS for x in [h.detail_n(gen, ev, gt, k)]}
    out["cited"] = h.cited(gen, ev, gt)
    n, odd = count_check.totals(gen, ev, gt)[:2]
    out["totals"], out["flags"]["totals"] = {**h.key_totals(gen, ev, gt), "flagged": len(odd), "checked": n}, odd
    out["unknown_transactions"] = sum(t not in {x["tx_id"] for x in ev[c]["transactions"]} for c, g in gen.items()
                                      for t in set(re.findall(r"\bTX\d{7}\b", g)))
    return out


def report(r):
    c, m = r["cited"], r["narratives"]
    print(f"{r['narratives']} narratives, {r['words']:.0f} words on average")
    for k, o in (("transactions", r["omission"]), ("accounts", r["accounts"])):
        print("pattern {} never named: {}/{} = {:.1f}% [{:.1f}, {:.1f}]".format(k, o["omitted"], o["of"], 100 * o["rate"], *(100 * x for x in o["ci95"])))
    print("accounts with several pattern transactions for which a total is stated: {accounts_with_total}/{of}".format(**r["totals"]))
    print("stated with date and amount: {:.1f}% of the pattern transactions; with channel: {:.1f}%; accounts with their bank: {:.1f}%".format(
        *(100 * r["details"][k] for k in ("date_and_amount", "channel", "bank"))))
    print("unrelated transactions cited per narrative: {:.2f} of {:.1f}".format(c["other"] / m, c["other_available"] / m))
    for k in ("near_repeat", "refund", "competing"):
        if k + "_available" in c:
            print(f"planted look-alikes cited, {k}: {c[k]} of {c[k + '_available']}")
    print("transaction identifiers that do not exist:", r["unknown_transactions"])
    for k in ("amount", "date", "parties", "channel", "bank", "counts", "intermediaries", "extremes", "totals"):
        print(f"{k}: {r[k]['flagged']} flagged of {r[k]['checked']} checked")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("hard", "ordinary"):
        raise SystemExit(__doc__)
    with open(sys.argv[2], encoding="utf-8") as f:
        texts = {x["case_id"]: x["narrative"] for x in json.load(f)}
    res = score(sys.argv[1], texts)
    report(res)
    path = os.path.splitext(sys.argv[2])[0] + "_flags.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, ensure_ascii=False, default=float)
    print("flags:", path)
