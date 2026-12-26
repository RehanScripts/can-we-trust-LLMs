"""strbench-repro: independent reimplementation of the Grounded Narratives pipeline.

Built from the paper's specification (sections 3-6, Appendix A/D). This is NOT the
earlier prototype harness; all numbers produced here characterize this
reimplementation of the same design. Deterministic given a seed.

Matcher modes:
  BASE = as specified in the paper (day-granularity dates, no channel claims,
         no ordering claims) -- reproduces the paper's two documented blind spots.
  EXT  = extended matcher (timestamp granularity, CHANNEL claim type, ORDER
         claims for chronologically-enumerated sequences) -- the proposed fix.
"""

import datetime as dt
import json
import math
import random
import re
from collections import defaultdict

# ----------------------------------------------------------------------------
# Configuration (paper spec where stated; documented choices where unstated)
# ----------------------------------------------------------------------------

N_ACCOUNTS = 4000
RESERVED_POOL = 1400
N_DAYS = 90
START = dt.datetime(2025, 7, 1)
CHANNELS = ["UPI", "IMPS", "NEFT", "RTGS", "INTRA"]
CHANNEL_W = [0.42, 0.22, 0.20, 0.06, 0.10]
BG_RATE_PER_DAY = 0.45          # mean background tx per account per day
BG_LOGN_MU, BG_LOGN_SIGMA = 8.8, 1.4  # lognormal rupee amounts
CASES_PER_TYPOLOGY = 30
TYPOLOGIES = ["fan_in", "fan_out", "cycle", "scatter_gather", "layered_chain"]

BANKS = [
    ("Aravalli Finance Bank", "IN-RJ"), ("Harbour Commercial Bank", "IN-TN"),
    ("Kaveri Cooperative Bank", "IN-KA"), ("Deccan Trust Bank", "IN-TG"),
    ("Lotus Federal Bank", "IN-KL"), ("Sunrise National Bank", "IN-MH"),
    ("Peninsular Mercantile Bank", "IN-GJ"), ("Gangetic Union Bank", "IN-UP"),
    ("Coromandel Savings Bank", "IN-AP"), ("Vindhya Capital Bank", "IN-MP"),
    ("Sagarmala Trade Bank", "IN-WB"), ("Thar Exchange Bank", "IN-RJ"),
]

# Detector thresholds (chosen from public typology definitions, not co-tuned
# to injection parameters; recall is MEASURED, not assumed).
FAN_MIN_DEGREE = 8
FAN_WINDOW_D = 7
HEAVY_AMT = 100_000.0
HOP_MAX_GAP_D = 4
HOP_AMT_LO, HOP_AMT_HI = 0.90, 1.001
CYCLE_LEN_MIN, CYCLE_LEN_MAX = 4, 7      # edges
CHAIN_LEN_MIN = 4                        # edges
SG_DISPERSE_MIN_AMT = 20_000.0
SG_MIN_MULES = 5
SG_DISPERSE_WINDOW_D = 3
SG_COLLECT_WINDOW_D = 6
SG_COMMON_FRAC = 0.70


def fmt_amt(rupees):
    """Whole rupees without decimals, anything else to the paisa."""
    return f"{round(rupees):,}" if minor(rupees) % 100 == 0 else f"{rupees:,.2f}"


def minor(rupees):
    return int(round(rupees * 100))


class Tx:
    __slots__ = ("tx_id", "src", "dst", "amount", "ts", "channel")

    def __init__(self, tx_id, src, dst, amount, ts, channel):
        self.tx_id, self.src, self.dst = tx_id, src, dst
        self.amount, self.ts, self.channel = amount, ts, channel

    def as_dict(self):
        return {"tx_id": self.tx_id, "src": self.src, "dst": self.dst,
                "amount": round(self.amount, 2), "currency": "INR",
                "timestamp": self.ts.isoformat(), "channel": self.channel}


# ----------------------------------------------------------------------------
# Environment generation
# ----------------------------------------------------------------------------

def gen_environment(seed):
    rng = random.Random(seed)
    accounts, meta = [], {}
    used = set()
    while len(accounts) < N_ACCOUNTS:
        aid = f"ACC{rng.randrange(10_000_000, 100_000_000)}"
        if aid in used:
            continue
        used.add(aid)
        bank = rng.choice(BANKS)
        accounts.append(aid)
        meta[aid] = {"institution": bank[0], "jurisdiction": bank[1]}
    reserved = rng.sample(accounts, RESERVED_POOL)
    reserved_set = set(reserved)

    # heterogeneous per-account activity
    rates = {a: BG_RATE_PER_DAY * math.exp(rng.gauss(0, 0.5) - 0.125)
             for a in accounts}
    txs, tx_counter = [], [0]

    def next_tx_id():
        tx_counter[0] += 1
        return f"TX{tx_counter[0]:07d}"

    for a in accounts:
        lam = rates[a] * N_DAYS
        n = _poisson(rng, lam)
        for _ in range(n):
            day = rng.randrange(N_DAYS)
            ts = START + dt.timedelta(days=day, seconds=rng.randrange(6 * 3600, 23 * 3600))
            dst = a
            while dst == a:
                dst = accounts[rng.randrange(N_ACCOUNTS)]
            amt = round(math.exp(rng.gauss(BG_LOGN_MU, BG_LOGN_SIGMA)), 2)
            ch = rng.choices(CHANNELS, CHANNEL_W)[0]
            txs.append(Tx(next_tx_id(), a, dst, amt, ts, ch))
    txs.sort(key=lambda t: t.ts)
    n_background = len(txs)

    injected_cases = _inject_all(rng, reserved, meta, txs, next_tx_id)
    txs.sort(key=lambda t: t.ts)
    return {"accounts": accounts, "meta": meta, "reserved": reserved_set,
            "txs": txs, "n_background": n_background,
            "injected": injected_cases, "seed": seed}


def _poisson(rng, lam):
    # Knuth for small lam
    L, k, p = math.exp(-lam), 0, 1.0
    while True:
        k += 1
        p *= rng.random()
        if p <= L:
            return k - 1


# ----------------------------------------------------------------------------
# Typology injection (parameters follow the paper's stated ranges)
# ----------------------------------------------------------------------------

def _inject_all(rng, reserved, meta, txs, next_tx_id):
    pool = list(reserved)
    rng.shuffle(pool)

    def take(n):
        out = [pool.pop() for _ in range(n)]
        return out

    cases = []
    makers = {"fan_in": _mk_fan_in, "fan_out": _mk_fan_out, "cycle": _mk_cycle,
              "scatter_gather": _mk_sg, "layered_chain": _mk_chain}
    idx = 0
    for typ in TYPOLOGIES:
        for _ in range(CASES_PER_TYPOLOGY):
            idx += 1
            case = makers[typ](rng, take, next_tx_id, idx)
            txs.extend(case["pattern_txs"])
            cases.append(case)
    return cases


def _base_day(rng):
    return rng.randrange(8, N_DAYS - 18)


def _ts(day, rng):
    return START + dt.timedelta(days=day, seconds=rng.randrange(8 * 3600, 21 * 3600))


def _mk_fan_in(rng, take, next_tx_id, idx):
    n_send = rng.randrange(10, 14)
    accs = take(n_send + 1)
    focal, senders = accs[0], accs[1:]
    d0 = _base_day(rng)
    span = rng.randrange(5, 8)
    ptxs = []
    for s in senders:
        day = d0 + rng.randrange(0, span)
        amt = float(rng.randrange(35_000, 95_000))
        ch = rng.choice(["IMPS", "NEFT", "UPI", "RTGS"])
        ptxs.append(Tx(next_tx_id(), s, focal, amt, _ts(day, rng), ch))
    ptxs.sort(key=lambda t: t.ts)
    return _finish_case(idx, "fan_in", focal, senders, ptxs,
                        aggs=[("AGG_TOTAL_IN", focal, sum(t.amount for t in ptxs), len(ptxs))])


def _mk_fan_out(rng, take, next_tx_id, idx):
    n_recv = rng.randrange(10, 14)
    accs = take(n_recv + 1)
    focal, recvs = accs[0], accs[1:]
    d0 = _base_day(rng)
    span = rng.randrange(5, 8)
    ptxs = []
    for r in recvs:
        day = d0 + rng.randrange(0, span)
        amt = float(rng.randrange(35_000, 95_000))
        ch = rng.choice(["IMPS", "NEFT", "UPI", "RTGS"])
        ptxs.append(Tx(next_tx_id(), focal, r, amt, _ts(day, rng), ch))
    ptxs.sort(key=lambda t: t.ts)
    return _finish_case(idx, "fan_out", focal, recvs, ptxs,
                        aggs=[("AGG_TOTAL_OUT", focal, sum(t.amount for t in ptxs), len(ptxs))])


def _mk_cycle(rng, take, next_tx_id, idx):
    L = rng.randrange(4, 7)                       # intermediaries
    accs = take(L + 1)
    focal, inter = accs[0], accs[1:]
    ring = [focal] + inter + [focal]
    amt = float(rng.randrange(300_000, 900_000))
    day = _base_day(rng)
    ptxs = []
    for a, b in zip(ring[:-1], ring[1:]):
        ch = rng.choice(["RTGS", "IMPS", "NEFT"])
        ptxs.append(Tx(next_tx_id(), a, b, amt, _ts(day, rng), ch))
        amt = round(amt * (1 - rng.uniform(0.005, 0.03)), 0)
        day += rng.randrange(1, 4)
    return _finish_case(idx, "cycle", focal, inter, ptxs,
                        aggs=[("AGG_TXAMT", ptxs[0].tx_id, ptxs[0].amount, None),
                              ("AGG_TXAMT", ptxs[-1].tx_id, ptxs[-1].amount, None)],
                        chronological=True)


def _mk_sg(rng, take, next_tx_id, idx):
    M = rng.randrange(5, 9)
    accs = take(M + 2)
    focal, collector, mules = accs[0], accs[1], accs[2:]
    d0 = _base_day(rng)
    ptxs = []
    for m in mules:
        amt = float(rng.randrange(40_000, 120_000))
        t1 = _ts(d0 + rng.randrange(0, 2), rng)
        ptxs.append(Tx(next_tx_id(), focal, m, amt, t1, rng.choice(["IMPS", "UPI", "NEFT"])))
        amt2 = round(amt * (1 - rng.uniform(0.01, 0.05)), 0)
        t2 = t1 + dt.timedelta(days=rng.randrange(1, 4), seconds=rng.randrange(0, 20000))
        ptxs.append(Tx(next_tx_id(), m, collector, amt2, t2, rng.choice(["IMPS", "NEFT"])))
    ptxs.sort(key=lambda t: t.ts)
    t_out = sum(t.amount for t in ptxs if t.src == focal)
    t_in = sum(t.amount for t in ptxs if t.dst == collector)
    return _finish_case(idx, "scatter_gather", focal, mules + [collector], ptxs,
                        aggs=[("AGG_TOTAL_OUT", focal, t_out, M),
                              ("AGG_TOTAL_IN", collector, t_in, M)])


def _mk_chain(rng, take, next_tx_id, idx):
    H = rng.randrange(4, 7)                       # hops
    accs = take(H + 1)
    focal, rest = accs[0], accs[1:]
    path = [focal] + rest
    amt = float(rng.randrange(300_000, 900_000))
    day = _base_day(rng)
    tod = rng.randrange(8 * 3600, 12 * 3600)
    ptxs = []
    for a, b in zip(path[:-1], path[1:]):
        ts = START + dt.timedelta(days=day, seconds=tod)
        ptxs.append(Tx(next_tx_id(), a, b, amt, ts, rng.choice(["RTGS", "IMPS", "NEFT"])))
        amt = round(amt * (1 - rng.uniform(0.005, 0.03)), 0)
        gap = rng.randrange(0, 3)                 # 0 => same-day hop, later time
        day += gap
        tod = tod + rng.randrange(2 * 3600, 5 * 3600) if gap == 0 else rng.randrange(8 * 3600, 12 * 3600)
    return _finish_case(idx, "layered_chain", focal, rest, ptxs,
                        aggs=[("AGG_TXAMT", ptxs[0].tx_id, ptxs[0].amount, None),
                              ("AGG_TXAMT", ptxs[-1].tx_id, ptxs[-1].amount, None)],
                        chronological=True)


def _finish_case(idx, typ, focal, counterparties, ptxs, aggs, chronological=False):
    win = (min(t.ts for t in ptxs).date(), max(t.ts for t in ptxs).date())
    K = ([("FOCAL", focal)] + [("CP", c) for c in counterparties]
         + [("TX", t.tx_id) for t in ptxs]
         + [("AGG",) + a for a in aggs] + [("WINDOW", win[0].isoformat(), win[1].isoformat())])
    return {"case_id": f"case_{idx:03d}", "typology": typ, "focal": focal,
            "counterparties": counterparties, "pattern_txs": ptxs, "aggs": aggs,
            "window": win, "K": K, "chronological": chronological}


# ----------------------------------------------------------------------------
# Detector (independent rules; no access to injection bookkeeping)
# ----------------------------------------------------------------------------

def run_detector(txs):
    by_dst, by_src = defaultdict(list), defaultdict(list)
    for t in txs:
        by_dst[t.dst].append(t)
        by_src[t.src].append(t)
    for d in (by_dst, by_src):
        for a in d:
            d[a].sort(key=lambda t: t.ts)

    cands = []
    cands += _fan_scan(by_dst, "fan_in", lambda t: t.src)
    cands += _fan_scan(by_src, "fan_out", lambda t: t.dst)
    heavy_by_src = defaultdict(list)
    for t in txs:
        if t.amount >= HEAVY_AMT:
            heavy_by_src[t.src].append(t)
    for a in heavy_by_src:
        heavy_by_src[a].sort(key=lambda t: t.ts)
    cands += _cycle_chain_scan(heavy_by_src)
    cands += _sg_scan(by_src, by_dst)
    return cands


def _fan_scan(index, typ, other):
    out = []
    w = dt.timedelta(days=FAN_WINDOW_D)
    for a, lst in index.items():
        episodes, i = [], 0
        n = len(lst)
        j = 0
        for i in range(n):
            if j < i:
                j = i
            while j + 1 < n and lst[j + 1].ts - lst[i].ts <= w:
                j += 1
            windowed = lst[i:j + 1]
            if len({other(t) for t in windowed}) >= FAN_MIN_DEGREE:
                episodes.append((lst[i].ts, lst[j].ts))
        if episodes:
            merged = _merge_intervals(episodes)
            for s, e in merged:
                out.append({"focal": a, "typology": typ, "window": (s.date(), e.date())})
    return out


def _merge_intervals(iv):
    iv = sorted(iv)
    out = [list(iv[0])]
    for s, e in iv[1:]:
        if s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return [(s, e) for s, e in out]


def _cycle_chain_scan(heavy_by_src):
    out, seen = [], set()
    gap = dt.timedelta(days=HOP_MAX_GAP_D)

    def extend(path):
        last = path[-1]
        for nxt in heavy_by_src.get(last.dst, ()):
            if not (last.ts < nxt.ts <= last.ts + gap):
                continue
            if not (HOP_AMT_LO * last.amount <= nxt.amount <= HOP_AMT_HI * last.amount):
                continue
            newp = path + [nxt]
            L = len(newp)
            if nxt.dst == path[0].src and CYCLE_LEN_MIN <= L <= CYCLE_LEN_MAX:
                key = ("cycle", path[0].tx_id)
                if key not in seen:
                    seen.add(key)
                    out.append({"focal": path[0].src, "typology": "cycle",
                                "window": (newp[0].ts.date(), newp[-1].ts.date())})
                continue
            if nxt.dst in {p.src for p in newp}:
                continue
            if L >= CHAIN_LEN_MIN:
                key = ("layered_chain", path[0].tx_id, L)
                if key not in seen:
                    seen.add(key)
                    out.append({"focal": path[0].src, "typology": "layered_chain",
                                "window": (newp[0].ts.date(), newp[-1].ts.date())})
            if L < CYCLE_LEN_MAX:
                extend(newp)

    for src in heavy_by_src:
        for e0 in heavy_by_src[src]:
            extend([e0])
    # keep the longest chain candidate per (focal, start-day)
    dedup = {}
    for c in out:
        k = (c["typology"], c["focal"], c["window"][0])
        cur = dedup.get(k)
        if cur is None or c["window"][1] > cur["window"][1]:
            dedup[k] = c
    return list(dedup.values())


def _sg_scan(by_src, by_dst):
    out = []
    dw = dt.timedelta(days=SG_DISPERSE_WINDOW_D)
    cw = dt.timedelta(days=SG_COLLECT_WINDOW_D)
    for f, outs in by_src.items():
        big = [t for t in outs if t.amount >= SG_DISPERSE_MIN_AMT]
        n = len(big)
        for i in range(n):
            group, dsts = [], set()
            for j in range(i, n):
                if big[j].ts - big[i].ts > dw:
                    break
                if big[j].dst not in dsts:
                    dsts.add(big[j].dst)
                    group.append(big[j])
            if len(dsts) < SG_MIN_MULES:
                continue
            coll_votes = defaultdict(list)
            for g in group:
                for fwd in by_src.get(g.dst, ()):
                    if g.ts < fwd.ts <= g.ts + cw and \
                       HOP_AMT_LO * g.amount <= fwd.amount <= HOP_AMT_HI * g.amount:
                        coll_votes[fwd.dst].append((g, fwd))
                        break
            for coll, pairs in coll_votes.items():
                if len(pairs) >= SG_COMMON_FRAC * len(dsts):
                    end = max(p[1].ts for p in pairs)
                    out.append({"focal": f, "typology": "scatter_gather",
                                "window": (group[0].ts.date(), end.date())})
                    break
            else:
                continue
            break
    return out


def confirm(cands, injected):
    by_key = {(c["focal"], c["typology"]): c for c in injected}
    confirmed, matched_ids = [], set()
    for cand in cands:
        case = by_key.get((cand["focal"], cand["typology"]))
        if case is None or case["case_id"] in matched_ids:
            continue
        if _overlap_frac(cand["window"], case["window"]) >= 0.5:
            matched_ids.add(case["case_id"])
            confirmed.append(case)
    return confirmed


def _overlap_frac(w1, w2):
    s = max(w1[0], w2[0])
    e = min(w1[1], w2[1])
    if e < s:
        return 0.0
    inter = (e - s).days + 1
    span = (w2[1] - w2[0]).days + 1
    return inter / span


# ----------------------------------------------------------------------------
# Case serialization (paper's fixed JSON schema) + distractor subgraph
# ----------------------------------------------------------------------------

def serialize_case(case, env):
    focal = case["focal"]
    lo = dt.datetime.combine(case["window"][0], dt.time()) - dt.timedelta(days=1)
    hi = dt.datetime.combine(case["window"][1], dt.time()) + dt.timedelta(days=2)
    pattern_ids = {t.tx_id for t in case["pattern_txs"]}
    edges = list(case["pattern_txs"])
    for t in env["txs"]:
        if t.tx_id in pattern_ids:
            continue
        if (t.src == focal or t.dst == focal) and lo <= t.ts <= hi:
            edges.append(t)
    nodes = sorted({t.src for t in edges} | {t.dst for t in edges})
    edges.sort(key=lambda t: t.ts)
    return {
        "case_id": case["case_id"], "focal_account": case["focal"],
        "detector_typology": case["typology"],
        "window": {"start": case["window"][0].isoformat(),
                   "end": case["window"][1].isoformat()},
        "nodes": [{"account_id": a, **env["meta"][a]} for a in nodes],
        "transactions": [t.as_dict() for t in edges],
    }


# ----------------------------------------------------------------------------
# System T: template narrator + by-construction claim manifest
# ----------------------------------------------------------------------------

TYP_NAME = {"fan_in": "fan-in", "fan_out": "fan-out", "cycle": "cycle",
            "scatter_gather": "scatter-gather", "layered_chain": "layered chain"}


def narrate_T(case, env):
    meta = env["meta"]
    f = case["focal"]
    ptxs = sorted(case["pattern_txs"], key=lambda t: t.ts)
    S, M = [], []   # sentences, manifest

    def tx_sentence(t):
        S.append(f"On {t.ts.date().isoformat()}, {t.src} transferred INR "
                 f"{fmt_amt(t.amount)} to {t.dst} via {t.channel} ({t.tx_id}).")
        M.extend([("ENTITY", t.src), ("ENTITY", t.dst),
                  ("VALUE", t.tx_id, minor(t.amount)),
                  ("TEMPORAL", t.tx_id, t.ts.date().isoformat()),
                  ("REL", t.src, t.dst, t.tx_id),
                  ("CHANNEL", t.tx_id, t.channel)])

    S.append(f"This report concerns focal account {f} "
             f"({meta[f]['institution']}, {meta[f]['jurisdiction']}).")
    M.extend([("ENTITY", f), ("INST", meta[f]["institution"])])

    typ = case["typology"]
    n = len(ptxs)
    if typ in ("cycle", "layered_chain"):
        inters = case["counterparties"]
        banks = sorted({meta[a]["institution"] for a in inters})
        shape = ("before returning to the focal account, forming a closed cycle"
                 if typ == "cycle" else
                 "in a sequential pass-through toward a terminal beneficiary")
        S.append(f"Funds departing this account traversed {len(inters)} "
                 f"{'intermediary' if typ == 'cycle' else 'downstream'} accounts held at "
                 f"{', '.join(banks)} {shape}.")
        for b in banks:
            M.append(("INST", b))
        S.append(f"The full sequence of {n} transfers is enumerated below in "
                 f"chronological order, each cited by its transaction identifier.")
        for a, b in zip(ptxs[:-1], ptxs[1:]):
            M.append(("ORDER", a.tx_id, b.tx_id))
        for t in ptxs:
            tx_sentence(t)
        first, last = ptxs[0], ptxs[-1]
        S.append(f"The originating debit ({first.tx_id}) moved INR "
                 f"{fmt_amt(first.amount)} out of {f}.")
        M.extend([("ENTITY", f), ("AGG_TXAMT", first.tx_id, minor(first.amount))])
        role = "returned" if typ == "cycle" else "delivered"
        tail = f"to {f}, closing the loop" if typ == "cycle" else f"to {last.dst}"
        S.append(f"The terminal credit ({last.tx_id}) {role} INR "
                 f"{fmt_amt(last.amount)} {tail}.")
        M.extend([("ENTITY", f if typ == "cycle" else last.dst),
                  ("AGG_TXAMT", last.tx_id, minor(last.amount))])
    elif typ in ("fan_in", "fan_out"):
        direction = "received credits from" if typ == "fan_in" else "sent debits to"
        S.append(f"During the alert window this account {direction} "
                 f"{len(case['counterparties'])} distinct counterparty accounts, "
                 f"enumerated below in chronological order.")
        for a, b in zip(ptxs[:-1], ptxs[1:]):
            M.append(("ORDER", a.tx_id, b.tx_id))
        for t in ptxs:
            tx_sentence(t)
        kind, _, total, cnt = case["aggs"][0]
        verb = "credited to" if typ == "fan_in" else "debited from"
        S.append(f"In total, INR {fmt_amt(total)} was {verb} {f} across these "
                 f"{cnt} transactions.")
        M.append((kind, f, minor(total), cnt))
    else:  # scatter_gather
        coll = case["counterparties"][-1]
        mules = case["counterparties"][:-1]
        S.append(f"Funds were dispersed from {f} across {len(mules)} intermediary "
                 f"accounts and subsequently re-consolidated into {coll}, "
                 f"enumerated below in chronological order.")
        M.extend([("ENTITY", f), ("ENTITY", coll)])
        for a, b in zip(ptxs[:-1], ptxs[1:]):
            M.append(("ORDER", a.tx_id, b.tx_id))
        for t in ptxs:
            tx_sentence(t)
        (k1, _, t_out, m1), (k2, _, t_in, m2) = case["aggs"]
        S.append(f"In total, INR {fmt_amt(t_out)} was debited from {f} across "
                 f"{m1} outbound transactions.")
        M.append((k1, f, minor(t_out), m1))
        S.append(f"In total, INR {fmt_amt(t_in)} was credited to {coll} across "
                 f"{m2} inbound transactions.")
        M.append((k2, coll, minor(t_in), m2))

    S.append(f"All pattern activity occurred between "
             f"{case['window'][0].isoformat()} and {case['window'][1].isoformat()}.")
    M.append(("WINDOW", case["window"][0].isoformat(), case["window"][1].isoformat()))
    S.append(f"The observed pattern is consistent with the {TYP_NAME[typ]} "
             f"typology assigned by the upstream detector.")
    M.append(("INFER", TYP_NAME[typ]))
    return " ".join(S), M


# ----------------------------------------------------------------------------
# Rule-based claim extractor (regular grammar over System T sentence forms)
# ----------------------------------------------------------------------------

RE_TX = re.compile(r"On (\d{4}-\d{2}-\d{2}), (ACC\d{8}) transferred INR ([\d,]+(?:\.\d\d)?) "
                   r"to (ACC\d{8}) via ([A-Z]+) \((TX\d{7})\)\.")
RE_HDR = re.compile(r"This report concerns focal account (ACC\d{8}) \(([^,]+), ([A-Z-]+)\)\.")
RE_TRAV = re.compile(r"Funds departing this account traversed \d+ (?:intermediary|downstream) "
                     r"accounts held at (.+?) (?:before returning|in a sequential)")
RE_SEQ = re.compile(r"enumerated below in\s+chronological order")
RE_ORIG = re.compile(r"The originating debit \((TX\d{7})\) moved INR ([\d,]+(?:\.\d\d)?) out of (ACC\d{8})\.")
RE_TERM = re.compile(r"The terminal credit \((TX\d{7})\) (?:returned|delivered) INR ([\d,]+(?:\.\d\d)?) "
                     r"to (ACC\d{8})")
RE_TOT_IN = re.compile(r"In total, INR ([\d,]+(?:\.\d\d)?) was credited to (ACC\d{8}) across "
                       r"(?:these )?(\d+) (?:inbound )?transactions\.")
RE_TOT_OUT = re.compile(r"In total, INR ([\d,]+(?:\.\d\d)?) was debited from (ACC\d{8}) across "
                        r"(?:these )?(\d+) (?:outbound )?transactions\.")
RE_SG_HDR = re.compile(r"Funds were dispersed from (ACC\d{8}) across \d+ intermediary "
                       r"accounts and subsequently re-consolidated into (ACC\d{8})")
RE_WIN = re.compile(r"All pattern activity occurred between (\d{4}-\d{2}-\d{2}) and "
                    r"(\d{4}-\d{2}-\d{2})\.")
RE_INFER = re.compile(r"consistent with the ([a-z\- ]+) typology assigned")


def extract_rule(narrative):
    claims = []
    m = RE_HDR.search(narrative)
    if m:
        claims.extend([("ENTITY", m.group(1)), ("INST", m.group(2))])
    m = RE_TRAV.search(narrative)
    if m:
        for b in m.group(1).split(", "):
            claims.append(("INST", b))
    m = RE_SG_HDR.search(narrative)
    if m:
        claims.extend([("ENTITY", m.group(1)), ("ENTITY", m.group(2))])
    tx_matches = list(RE_TX.finditer(narrative))
    for m in tx_matches:
        d, src, amt, dst, ch, tx = m.groups()
        claims.extend([("ENTITY", src), ("ENTITY", dst),
                       ("VALUE", tx, minor(float(amt.replace(",", "")))),
                       ("TEMPORAL", tx, d), ("REL", src, dst, tx),
                       ("CHANNEL", tx, ch)])
    if RE_SEQ.search(narrative):
        ids = [m.group(6) for m in tx_matches]
        for a, b in zip(ids[:-1], ids[1:]):
            claims.append(("ORDER", a, b))
    m = RE_ORIG.search(narrative)
    if m:
        claims.extend([("ENTITY", m.group(3)),
                       ("AGG_TXAMT", m.group(1), minor(float(m.group(2).replace(",", ""))))])
    m = RE_TERM.search(narrative)
    if m:
        claims.extend([("ENTITY", m.group(3)),
                       ("AGG_TXAMT", m.group(1), minor(float(m.group(2).replace(",", ""))))])
    for m in RE_TOT_IN.finditer(narrative):
        claims.append(("AGG_TOTAL_IN", m.group(2),
                       minor(float(m.group(1).replace(",", ""))), int(m.group(3))))
    for m in RE_TOT_OUT.finditer(narrative):
        claims.append(("AGG_TOTAL_OUT", m.group(2),
                       minor(float(m.group(1).replace(",", ""))), int(m.group(3))))
    m = RE_WIN.search(narrative)
    if m:
        claims.append(("WINDOW", m.group(1), m.group(2)))
    m = RE_INFER.search(narrative)
    if m:
        claims.append(("INFER", m.group(1).strip()))
    return claims


# ----------------------------------------------------------------------------
# Deterministic matcher + metrics
# ----------------------------------------------------------------------------

# The arm-G scores of July 2026 were produced by a matcher with two defects:
#   1. a supported REL claim was not credited to its transaction (the source account
#      was read as the transaction id), which lowered evidence recall;
#   2. a total of zero over zero transactions counted as supported.
# Two more rules were changed in December 2026, after faithful free-form text had been refused:
#   3. a total had to equal the sum of ALL transactions cited for the account, so a true total was
#      refused as soon as the text also cited a background transfer. It is now compared with a fixed
#      set of reference totals taken from the evidence (see _reference_totals);
#   4. the first and last amounts of a cycle or chain counted as covered only through an AGG_TXAMT
#      claim. A supported VALUE claim for the same transaction now covers them too.
# Set AS_RUN = True to undo all four and reproduce the July 2026 scores exactly.
# Set CITED_TOTALS = True to undo only 3 and 4.
AS_RUN = False
CITED_TOTALS = False


def _reference_totals(txs, cited_set, window, account, key, cnt):
    """Totals that a statement "account X received/sent S in cnt transactions" may truthfully refer to:
    the cited transactions, every transaction, those inside the window, or the cnt largest of the last
    two. With the key-fact total that match_case adds there are at most six candidates, so a wrong total
    has little chance of matching one (studies.wrong_total_study measures it)."""
    every = [t for t in txs if t[key] == account]
    inside = [t for t in every if window["start"] <= t["timestamp"][:10] <= window["end"]]
    sets = [[t for t in every if t["tx_id"] in cited_set], every, inside]
    for s in (every, inside):
        big = sorted(s, key=lambda t: -t["amount"])
        if len(big) > cnt and minor(big[cnt - 1]["amount"]) != minor(big[cnt]["amount"]):
            sets.append(big[:cnt])
    return {(len(s), sum(minor(t["amount"]) for t in s)) for s in sets}


def _tx_of(c):
    """Transaction id carried by a claim tuple; REL is (REL, src, dst, tx)."""
    return c[3] if c[0] == "REL" and not AS_RUN else c[1]


CODE_OF = {"ENTITY": "H1", "INST": "H1", "VALUE": "H2", "AGG_TXAMT": "H2",
           "AGG_TOTAL_IN": "H2", "AGG_TOTAL_OUT": "H2", "CHANNEL": "H2",
           "TEMPORAL": "H3", "WINDOW": "H3", "ORDER": "H3", "REL": "H4"}


def match_case(claims, sercase, mode="BASE", key_totals=frozenset()):
    nodes = {n["account_id"] for n in sercase["nodes"]}
    insts = {n["institution"] for n in sercase["nodes"]}
    txm = {t["tx_id"]: t for t in sercase["transactions"]}
    cited = [_tx_of(c) for c in claims if c[0] in
             ("VALUE", "TEMPORAL", "REL", "CHANNEL") and _tx_of(c) in txm]
    cited_set = set(cited)
    checkable, verdicts = [], []
    for c in claims:
        typ = c[0]
        if typ == "INFER":
            verdicts.append((c, "INFERENTIAL", None))
            continue
        if mode == "BASE" and typ in ("CHANNEL", "ORDER"):
            continue  # paper blind spots: excluded from claim types entirely
        checkable.append(c)
        ok = _check(c, nodes, insts, txm, cited_set, sercase, mode, key_totals)
        verdicts.append((c, "SUPPORTED" if ok else CODE_OF[typ], None))
    n_chk = len(checkable)
    n_sup = sum(1 for _, v, _ in verdicts if v == "SUPPORTED")
    errors = defaultdict(int)
    for _, v, _ in verdicts:
        if v not in ("SUPPORTED", "INFERENTIAL"):
            errors[v] += 1
    gp = n_sup / n_chk if n_chk else None
    return {"verdicts": verdicts, "GP": gp, "n_checkable": n_chk,
            "n_supported": n_sup, "errors": dict(errors), "cited": cited_set}


def _check(c, nodes, insts, txm, cited_set, sercase, mode, key_totals=frozenset()):
    typ = c[0]
    if typ == "ENTITY":
        return c[1] in nodes
    if typ == "INST":
        return c[1] in insts
    if typ == "VALUE":
        t = txm.get(c[1])
        return t is not None and minor(t["amount"]) == c[2]
    if typ == "TEMPORAL":
        t = txm.get(c[1])
        return t is not None and t["timestamp"][:10] == c[2]
    if typ == "REL":
        t = txm.get(c[3])
        return t is not None and t["src"] == c[1] and t["dst"] == c[2]
    if typ == "CHANNEL":
        t = txm.get(c[1])
        return t is not None and t["channel"] == c[2]
    if typ == "ORDER":
        a, b = txm.get(c[1]), txm.get(c[2])
        if a is None or b is None:
            return False
        if mode == "EXT":
            return a["timestamp"] < b["timestamp"]
        return a["timestamp"][:10] <= b["timestamp"][:10]
    if typ == "AGG_TXAMT":
        t = txm.get(c[1])
        return t is not None and minor(t["amount"]) == c[2]
    if typ in ("AGG_TOTAL_IN", "AGG_TOTAL_OUT"):
        _, acct, amt_minor, cnt = c
        key = "dst" if typ == "AGG_TOTAL_IN" else "src"
        if cnt < 1 and not AS_RUN:
            return False
        if not (AS_RUN or CITED_TOTALS):
            return c in key_totals or (cnt, amt_minor) in _reference_totals(sercase["transactions"], cited_set, sercase["window"],
                                                                              acct, key, cnt)
        sel = [txm[i] for i in cited_set if txm[i][key] == acct]
        return len(sel) == cnt and sum(minor(t["amount"]) for t in sel) == amt_minor
    if typ == "WINDOW":
        w = sercase["window"]
        return c[1] == w["start"] and c[2] == w["end"]
    raise ValueError(typ)


def evidence_recall(case, matchres):
    sup = {c for c, v, _ in matchres["verdicts"] if v == "SUPPORTED"}
    sup_tx = set()
    for c in sup:
        if c[0] in ("VALUE", "TEMPORAL", "REL", "CHANNEL", "AGG_TXAMT"):
            sup_tx.add(_tx_of(c))
    sup_ent = {c[1] for c in sup if c[0] == "ENTITY"}
    covered = 0
    misses = []
    for k in case["K"]:
        ok = False
        if k[0] in ("FOCAL", "CP"):
            ok = k[1] in sup_ent or any(c[0] == "REL" and k[1] in (c[1], c[2]) for c in sup)
        elif k[0] == "TX":
            ok = k[1] in sup_tx
        elif k[0] == "AGG":
            kind = k[1]
            if kind == "AGG_TXAMT":
                kinds = ("AGG_TXAMT",) if AS_RUN or CITED_TOTALS else ("AGG_TXAMT", "VALUE")
                ok = any(c[0] in kinds and c[1] == k[2] for c in sup)
            else:
                ok = any(c[0] == kind and c[1] == k[2] and
                         (AS_RUN or CITED_TOTALS or c[2:] == (minor(k[3]), k[4])) for c in sup)
        elif k[0] == "WINDOW":
            ok = any(c[0] == "WINDOW" for c in sup)
        if ok:
            covered += 1
        else:
            misses.append(k)
    er = covered / len(case["K"])
    return er, misses


def score_narrative(narrative, case, sercase, mode="BASE", claims=None):
    claims = extract_rule(narrative) if claims is None else claims
    key_totals = {(k[1], k[2], minor(k[3]), k[4]) for k in case["K"] if k[0] == "AGG" and k[1] != "AGG_TXAMT"}
    mres = match_case(claims, sercase, mode, key_totals)
    er, misses = evidence_recall(case, mres)
    gp = mres["GP"]
    if gp is None:
        gf1 = None
    elif (gp + er) > 0:
        gf1 = 2 * gp * er / (gp + er)
    else:
        gf1 = 0.0
    errors = dict(mres["errors"])
    if misses:
        errors["O1"] = len(misses)
    return {"GP": gp, "ER": er, "GF1": gf1, "errors": errors,
            "n_checkable": mres["n_checkable"], "verdicts": mres["verdicts"],
            "misses": misses}


# ----------------------------------------------------------------------------
# End-to-end build for one seed
# ----------------------------------------------------------------------------

def build(seed):
    env = gen_environment(seed)
    cands = run_detector(env["txs"])
    bg_only = [t for t in env["txs"]
               if t.tx_id not in {p.tx_id for c in env["injected"] for p in c["pattern_txs"]}]
    cands_bg = run_detector(bg_only)
    confirmed = confirm(cands, env["injected"])
    cases = []
    for case in confirmed:
        ser = serialize_case(case, env)
        narrative, manifest = narrate_T(case, env)
        cases.append({"case": case, "ser": ser, "narrative": narrative,
                      "manifest": manifest})
    return {"env": env, "cands": cands, "cands_bg": cands_bg,
            "confirmed": confirmed, "cases": cases}
