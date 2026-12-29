"""unmarked.py -- the same cases without the marks the generator leaves on its patterns (Section 4.4).

In the generated files the injected transactions of a case carry consecutive identifiers above all background
identifiers, and their amounts are whole rupees, which background amounts almost never are. A narrator can
therefore find the pattern without reading it. This script rewrites the evidence of the 50 harder and of all 150
ordinary cases: every transaction gets a random identifier, and injected and planted amounts get random paise
(a refund keeps the amount of the transfer it returns; a near-repeat keeps its paise). Fractions of a second are
dropped, and a look-alike that preceded its original is moved behind it.
Writes results/unmarked_{hard,ordinary}_{evidence,groundtruth,systemT}.json.
"""
import copy
import datetime as dt
import json
import random

import audit_extraction as a
import strbench as sb

SEED = 4711


def unmark(ev, gt, rng, ids):
    ev, gt = copy.deepcopy(ev), copy.deepcopy(gt)
    tx = {t["tx_id"]: t for t in ev["transactions"]}
    planted = gt.get("planted", {"refund": [], "near_repeat": [], "competing": []})
    pattern = [tx[i] for i in gt["pattern_tx_ids"]]
    for t in pattern:
        t["amount"] = round(t["amount"] + rng.randrange(1, 100) / 100, 2)
    whole = lambda t: int(t["amount"])
    for kind in ("refund", "near_repeat"):
        for i in planted[kind]:
            t = tx[i]
            if kind == "refund":
                o = next(p for p in pattern if (p["dst"], p["src"]) == (t["src"], t["dst"]) and whole(p) == whole(t))
                t["amount"] = o["amount"]
            else:
                o = next(p for p in pattern if (p["src"], p["dst"]) == (t["src"], t["dst"]))
                t["amount"] = round(whole(t) + o["amount"] - whole(o), 2)
            if t["timestamp"] <= o["timestamp"]:
                t["timestamp"] = (dt.datetime.fromisoformat(o["timestamp"]) + dt.timedelta(minutes=rng.randrange(40, 600))).isoformat()
    for i in planted["competing"]:
        tx[i]["amount"] = round(tx[i]["amount"] + rng.randrange(1, 100) / 100, 2)
    new = {i: ids.pop() for i in tx}
    for t in ev["transactions"]:
        t["tx_id"], t["timestamp"] = new[t["tx_id"]], t["timestamp"][:19]
    ev["transactions"].sort(key=lambda t: t["timestamp"])
    gt["pattern_tx_ids"] = [new[i] for i in gt["pattern_tx_ids"]]
    if "planted" in gt:
        gt["planted"] = {k: [new[i] for i in v] for k, v in planted.items()}
    K = []
    for k in gt["K"]:
        if k[0] == "TX":
            k = ["TX", new[k[1]]]
        elif k[0] == "AGG" and k[1] == "AGG_TXAMT":
            k = ["AGG", k[1], new[k[2]], tx[k[2]]["amount"], None]
        elif k[0] == "AGG":
            side = "dst" if k[1] == "AGG_TOTAL_IN" else "src"
            k = ["AGG", k[1], k[2], round(sum(t["amount"] for t in pattern if t[side] == k[2]), 2), k[4]]
        K.append(k)
    gt["K"] = K
    return ev, gt


def template(ev, gt):
    P = [sb.Tx(t["tx_id"], t["src"], t["dst"], t["amount"], dt.datetime.fromisoformat(t["timestamp"]), t["channel"])
         for t in ev["transactions"] if t["tx_id"] in set(gt["pattern_tx_ids"])]
    case = {"typology": ev["detector_typology"], "focal": ev["focal_account"], "pattern_txs": P, "counterparties": gt["counterparties"],
            "aggs": [tuple(k[1:]) for k in gt["K"] if k[0] == "AGG"], "K": [tuple(k) for k in gt["K"]],
            "window": tuple(dt.date.fromisoformat(ev["window"][k]) for k in ("start", "end"))}
    text, _ = sb.narrate_T(case, {"meta": {n["account_id"]: n for n in ev["nodes"]}})
    return text, case


def main():
    rng = random.Random(SEED)
    ids = [f"TX{i:07d}" for i in rng.sample(range(1, 170_000), 20_000)]
    first = {x["case_id"] for x in a.load("haiku_base50_gen.json")}      # the 50 ordinary cases that were narrated
    for name, e, g in (("hard", "hard_evidence.json", "hard_groundtruth.json"),
                       ("ordinary", "bench_seed7_evidence.json", "bench_seed7_groundtruth.json")):
        G, cases, done, bad = {x["case_id"]: x for x in a.load(g)}, a.load(e), {}, 0
        # random numbers are drawn for the narrated cases first, so that extending the set leaves them unchanged
        for ev in sorted(cases, key=lambda x: name == "ordinary" and x["case_id"] not in first):
            ev, gt = unmark(ev, G[ev["case_id"]], rng, ids)
            text, case = template(ev, gt)
            r = sb.score_narrative(text, case, ev, mode="EXT")
            bad += r["GP"] != 1 or r["ER"] != 1
            done[ev["case_id"]] = ev, gt, {"case_id": ev["case_id"], "narrative": text}
        for k, part in enumerate(("evidence", "groundtruth", "systemT")):
            with open(f"{a.RES}/unmarked_{name}_{part}.json", "w") as f:
                json.dump([done[c["case_id"]][k] for c in cases], f, separators=(",", ":"), ensure_ascii=False)
        print(name, len(cases), "cases; template narratives below 1.0:", bad)


if __name__ == "__main__":
    main()
