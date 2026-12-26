"""hardset.py -- 50 harder cases (Section 8.7). Writes results/hard_{evidence,groundtruth,systemT}.json.

Same generator and detector as the main benchmark, new seed. Look-alikes are planted in the first 15 cases of each
typology and the first ten that the detector still confirms are kept. What is harder:
  * evidence covers the activity of every pattern account, not only of the focal account, up to 70 transactions
    (all focal activity, then the largest background transactions of the other pattern accounts);
  * seven planted look-alikes per case: two refunds (a pattern transfer sent back in full), two near-repeats (same
    payer and payee, two digits of the amount exchanged), and three large transfers that compete with the pattern.
Look-alikes are true transactions of the evidence. They are listed in the ground truth and are not key facts.
"""
import datetime as dt
import json
import os
import random

import strbench as sb

SEED, POOL, PER_TYPOLOGY, MAX_TX = 2027, 15, 10, 70
RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")


def swap_digits(amount, rng):
    """Exchange two neighbouring, different digits (never producing a leading zero)."""
    s = str(int(amount))
    spots = [i for i in range(len(s) - 1) if s[i] != s[i + 1] and not (i == 0 and s[1] == "0")]
    i = rng.choice(spots)
    return float(s[:i] + s[i + 1] + s[i] + s[i + 2:])


def plant(case, env, rng, next_id, outsiders):
    P, f = sorted(case["pattern_txs"], key=lambda t: t.ts), case["focal"]
    lo = dt.datetime.combine(case["window"][0], dt.time(8))
    hi = dt.datetime.combine(case["window"][1], dt.time(20))
    later = lambda t, a, b: min(t.ts + dt.timedelta(hours=rng.uniform(a, b)), hi + dt.timedelta(minutes=rng.randrange(50)))
    anywhere = lambda: lo + dt.timedelta(seconds=rng.randrange(int((hi - lo).total_seconds())))
    out = []
    pick = rng.sample(P, 4)
    for t in pick[:2]:
        out.append(("refund", sb.Tx(next_id(), t.dst, t.src, t.amount, later(t, 5, 30), t.channel)))
    for t in pick[2:]:
        out.append(("near_repeat", sb.Tx(next_id(), t.src, t.dst, swap_digits(t.amount, rng), later(t, 5, 40), t.channel)))
    typ = case["typology"]
    for _ in range(3):
        o, ch = outsiders.pop(), rng.choice(["IMPS", "NEFT", "RTGS"])
        if typ in ("fan_in", "fan_out"):                       # the opposite direction, in pattern-sized amounts
            a, b = (f, o) if typ == "fan_in" else (o, f)
            out.append(("competing", sb.Tx(next_id(), a, b, float(rng.randrange(35_000, 95_000)), anywhere(), ch)))
        elif typ == "scatter_gather":                          # outsiders who also pay the collector
            out.append(("competing", sb.Tx(next_id(), o, case["counterparties"][-1],
                                           float(rng.randrange(40_000, 120_000)), anywhere(), ch)))
        else:                                                  # a side branch that takes the hop amount elsewhere
            t = rng.choice(P[:-1])
            out.append(("competing", sb.Tx(next_id(), t.dst, o, round(t.amount * rng.uniform(0.93, 0.99)),
                                           later(t, 1, 20), ch)))
    return out


def serialize(case, env, planted):
    ser = sb.serialize_case(case, env)
    have = {t["tx_id"] for t in ser["transactions"]}
    members = {case["focal"], *case["counterparties"]}
    lo, hi = case["window"]
    extra = [t for t in env["txs"] if t.tx_id not in have and (t.src in members or t.dst in members)
             and lo <= t.ts.date() <= hi and t.tx_id not in {x.tx_id for _, x in planted}]
    must = [x for _, x in planted if x.tx_id not in have]
    extra.sort(key=lambda t: -t.amount)
    room = max(0, MAX_TX - len(ser["transactions"]) - len(must))
    ser["transactions"] = sorted(ser["transactions"] + [t.as_dict() for t in must + extra[:room]],
                                 key=lambda t: t["timestamp"])
    nodes = sorted({t[k] for t in ser["transactions"] for k in ("src", "dst")})
    ser["nodes"] = [{"account_id": a, **env["meta"][a]} for a in nodes]
    return ser


def build():
    env = sb.gen_environment(SEED)
    rng = random.Random(SEED + 1)
    n = [len(env["txs"])]

    def next_id():
        n[0] += 1
        return f"TX{n[0]:07d}"

    used = {a for c in env["injected"] for a in (c["focal"], *c["counterparties"])}
    outsiders = [a for a in env["accounts"] if a not in used and a not in env["reserved"]]
    rng.shuffle(outsiders)
    chosen, planted = [], {}
    for typ in sb.TYPOLOGIES:
        chosen += [c for c in env["injected"] if c["typology"] == typ][:POOL]
    for c in chosen:
        planted[c["case_id"]] = plant(c, env, rng, next_id, outsiders)
        env["txs"].extend(x for _, x in planted[c["case_id"]])
    env["txs"].sort(key=lambda t: t.ts)
    confirmed = {c["case_id"] for c in sb.confirm(sb.run_detector(env["txs"]), chosen)}
    print({t: sum(c["case_id"] in confirmed for c in chosen if c["typology"] == t) for t in sb.TYPOLOGIES}, "of", POOL, "confirmed")
    chosen = [c for t in sb.TYPOLOGIES
              for c in [x for x in chosen if x["typology"] == t and x["case_id"] in confirmed][:PER_TYPOLOGY]]
    ev, gt, T = [], [], []
    for i, c in enumerate(chosen, 1):
        old, c["case_id"] = c["case_id"], f"hard_{i:03d}"
        ser = serialize(c, env, planted[old])
        text, manifest = sb.narrate_T(c, env)
        ev.append(ser)
        gt.append({"case_id": c["case_id"], "typology": c["typology"], "pattern_tx_ids": [t.tx_id for t in c["pattern_txs"]],
                   "counterparties": c["counterparties"], "K": c["K"],
                   "planted": {k: [x.tx_id for kk, x in planted[old] if kk == k] for k in ("refund", "near_repeat", "competing")}})
        T.append({"case_id": c["case_id"], "narrative": text})
    return ev, gt, T


if __name__ == "__main__":
    ev, gt, T = build()
    for name, x in (("evidence", ev), ("groundtruth", gt), ("systemT", T)):
        with open(os.path.join(RES, f"hard_{name}.json"), "w") as f:
            json.dump(x, f, separators=(",", ":"), ensure_ascii=False)
    bad = 0
    for e, g, t in zip(ev, gt, T):
        case = {"K": [tuple(k) for k in g["K"]], "focal": e["focal_account"], "counterparties": g["counterparties"]}
        r = sb.score_narrative(t["narrative"], case, e, mode="EXT")
        bad += r["GP"] != 1 or r["ER"] != 1
    m = [len(e["transactions"]) for e in ev]
    print(len(ev), "cases confirmed; transactions per case", min(m), sum(m) / len(m), max(m), "; template narratives below 1.0:", bad)
