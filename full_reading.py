"""full_reading.py -- how many false statements do the checks miss? (Section 8.8)

100 narratives on the unmarked harder cases were drawn at random, from the default prompt and from instruction 4 of all three
Claude models, and read against their cases sentence by sentence. The reader was Claude Sonnet 5.6, in 25 sessions of five
narratives, with a shell for look-ups; it was told neither who had written a text nor that 25 further narratives (one per
session) carried one planted false statement each. The planted statements are of kinds that the mechanical checks do not see;
how many of them the reader finds shows how much it misses. Every statement it reported was then checked against the evidence
(with the help of Claude Opus 5.6); the verdicts are in results/full_reading.json: "false" (no natural reading agrees with the
evidence), "arguable" (false in the most natural reading, true in another), "loose" (true in a natural reading) or "planted".
"seen_by_checks" marks a false statement that a check of count_check.py or the direct text check finds as well, and
"seen_at_the_time": false one that these checks found only after a later correction. Claude Opus 5.6 went through the same 100
narratives again, knowing these reports; what it added is kept apart.

    python3 full_reading.py              rates and exact 95% intervals; writes results/full_reading_summary.json
    python3 full_reading.py make DIR     writes the blind items and the 25 task texts again
"""
import collections
import csv
import json
import os
import random
import sys

import audit_extraction as a
import hard_arms as h
from studies import cp_interval

CELLS = {  # condition: (runs, narratives sampled, narratives with a planted statement)
    "haiku_default": (["unmarked_hard_haiku_gen.json", "unmarked_hard_haiku_run2_gen.json"], 20, 5),
    "haiku_instruction_4": (["unmarked_hard_haiku_totals_gen.json"], 20, 5),
    "sonnet_default": (["unmarked_hard_sonnet_gen.json"], 15, 4),
    "sonnet_instruction_4": (["unmarked_hard_sonnet_totals_gen.json"], 15, 4),
    "opus_default": (["unmarked_hard_opus_gen.json"], 15, 4),
    "opus_instruction_4": (["unmarked_hard_opus_totals_gen.json"], 15, 3),
}
TASK = """You check short reports against the data they were written from. All data are synthetic.

Your items: <ITEMS>. For each item there are three files in <DIR>/in/: <item>.txt (focal account, detector typology, active window, and the report with numbered sentences), <item>_accounts.csv (account, bank, state) and <item>_transactions.csv (id, time, payer, payee, amount, channel).

For each item, one after the other:
1. Go through the report sentence by sentence. Split each sentence into its factual statements and compare every one with the data: who paid whom; amounts, dates, channels, banks, states, the window, the typology; the order of events, "same day", "next day", "later", "within ... days"; how many transfers, accounts, banks or channels, also small numbers such as two or five; "all", "each", "both", "only", "none", "largest", "smaller", "equal"; totals and differences; the role of an account (sender, recipient, intermediary, collector); whether money came back, to whom and when.
2. Use python3 or other shell tools to look up, filter, count, compare and add. Do this for every statement about a number, an order, a comparison, or "all/each/only", also when it looks right.
3. Note a statement only if the data contradict it. Do not note: something left out; a vague word or a matter of taste; doubts about the suspicion; a statement that is true if it refers, as its context shows, to the transfers listed in the report.

A report may contain no false statement, one, or several. Read each with the same care to its last line.

When all five are done, write <DIR>/out/<S>.json with the Write tool: a JSON list with one object per false statement, {"item": "<FIRST>", "sentence": 7, "quote": "the words that are false", "why": "what the data show instead", "ids": ["TX..."], "certain": true}, and one object {"item": "<FIRST>", "none": true} for each report without a false statement.

Open no other files than your items. When finished, reply only: done.
"""


def draw():
    """The sample and the narratives for the planted statements; the two do not overlap."""
    real, planted = [], []
    for i, (cell, (files, n, d)) in enumerate(CELLS.items()):
        pool = [(f, f"hard_{k:03d}") for f in files for k in range(1, 51)]
        random.Random(2812 + i).shuffle(pool)
        real += [(cell, *x) for x in pool[:n]]
        planted += [(cell, *x) for x in pool[n:n + d]]
    return real, planted


def make(out):
    """Blind items: header, numbered sentences and two tables per narrative; five narratives per session, one of them planted."""
    P = {(x["condition"], x["case"]): x["planted"] for x in a.load("full_reading.json")["items"] if x["planted"]}
    ev, (real, planted) = h.load("unmarked_hard_evidence.json"), draw()
    R = [(cell, f, c, h.text(f)[c]) for cell, f, c in real]
    D = []
    for cell, f, c in planted:
        p, t = P[(cell, c)], h.text(f)[c]
        assert t.count(p["old"]) == 1, (cell, c)
        D.append((cell, f, c, t.replace(p["old"], p["new"])))
    rng = random.Random(99)
    rng.shuffle(R)
    rng.shuffle(D)
    sessions = [[x] for x in D]
    for x in R:
        min((s for s in sessions if len(s) < 5 and x[2] not in {y[2] for y in s}), key=len).append(x)
    for s in sessions:
        rng.shuffle(s)
    os.makedirs(os.path.join(out, "in"), exist_ok=True)
    os.makedirs(os.path.join(out, "tasks"), exist_ok=True)
    n = 0
    for k, s in enumerate(sessions):
        names = []
        for _, _, c, text in s:
            n += 1
            name, e = f"n{n:03d}", ev[c]
            names.append(name)
            stem = os.path.join(out, "in", name)
            with open(stem + ".txt", "w", encoding="utf-8") as o:
                o.write(f"focal account: {e['focal_account']}\ndetector typology: {e['detector_typology']}\n"
                        f"active window: {e['window']['start']} to {e['window']['end']}\naccounts: {name}_accounts.csv\n"
                        f"transactions, in time order: {name}_transactions.csv\n\nREPORT, one numbered sentence or line at a time\n")
                o.writelines(f"[{i}] {' '.join(u.split())}\n" for i, u in enumerate(a.units(text), 1))
            with open(stem + "_accounts.csv", "w", newline="", encoding="utf-8") as o:
                csv.writer(o).writerows([["account", "bank", "state"]] + [[z["account_id"], z["institution"], z["jurisdiction"]] for z in e["nodes"]])
            with open(stem + "_transactions.csv", "w", newline="", encoding="utf-8") as o:
                csv.writer(o).writerows([["id", "time", "payer", "payee", "amount_inr", "channel"]] + [
                    [t["tx_id"], t["timestamp"], t["src"], t["dst"], f"{t['amount']:.2f}", t["channel"]]
                    for t in sorted(e["transactions"], key=lambda t: t["timestamp"])])
        with open(os.path.join(out, "tasks", f"s{k:02d}.txt"), "w", encoding="utf-8") as o:
            o.write(TASK.replace("<ITEMS>", ", ".join(names)).replace("<DIR>", out.rstrip("/")).replace("<S>", f"s{k:02d}").replace("<FIRST>", names[0]))


def score():
    data = a.load("full_reading.json")
    items, second = data["items"], collections.defaultdict(list)
    for r in data["second_reading"]:
        second[r["item"]].append(r)
    out = {"planted": sum(bool(x["planted"]) for x in items),
           "planted_found": sum(any(r["verdict"] == "planted" for r in x["reports"]) for x in items)}
    out["planted_found_ci95"] = cp_interval(out["planted_found"], out["planted"])
    out["first_reader"], out["both_readers"] = (narratives(items, z) for z in ({}, second))
    R = [r["verdict"] for x in items if not x["planted"] for r in x["reports"]]
    out["statements_reported"] = {v: R.count(v) for v in ("false", "arguable", "loose")}
    out["other_errors_found_in_planted_narratives"] = sum(r["verdict"] in ("false", "arguable") for x in items if x["planted"] for r in x["reports"])
    json.dump(out, open(os.path.join(a.RES, "full_reading_summary.json"), "w"), indent=1)
    return out


def narratives(items, second):
    """Per group: narratives read, with a false statement, with one that the checks miss; with and without the arguable ones."""
    n, k = collections.Counter(), collections.defaultdict(collections.Counter)
    for x in items:
        if x["planted"]:
            continue
        found = x["reports"] + second.get(x["item"], [])
        bad = {v: [r for r in found if r["verdict"] in v] for v in (("false",), ("false", "arguable"))}
        m = x["condition"].split("_")[0]
        for c in {x["condition"], m, "all", "haiku" if m == "haiku" else "sonnet_and_opus"}:
            n[c] += 1
            k[c]["false"] += bool(bad["false",])
            k[c]["false_or_arguable"] += bool(bad["false", "arguable"])
            k[c]["false_missed_by_checks"] += any(not r["seen_by_checks"] for r in bad["false",])
            k[c]["false_missed_at_the_time_by_checks"] += any(not r.get("seen_at_the_time", r["seen_by_checks"]) for r in bad["false",])
            k[c]["false_or_arguable_missed_by_checks"] += any(not r["seen_by_checks"] for r in bad["false", "arguable"])
    return {c: {"read": n[c], **{y: k[c][y] for y in sorted(k[c])},
                "ci95": {y: cp_interval(k[c][y], n[c]) for y in sorted(k[c]) if y.endswith("checks")}} for c in sorted(n)}


if __name__ == "__main__":
    if sys.argv[1:2] == ["make"] and len(sys.argv) == 3:
        make(sys.argv[2])
    elif len(sys.argv) == 1:
        print(json.dumps(score(), indent=1))
    else:
        sys.exit(__doc__)
