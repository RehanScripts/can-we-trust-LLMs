"""count_check.py -- stated counts of the focal account's (or collector's) transfers and counterparties (Section 8.7).

Finds statements such as "received fourteen inbound transfers from thirteen distinct accounts" and compares the number
with every count it may refer to: all transactions of that direction, those inside the window, the pattern, the
transactions cited, the pattern plus look-alikes, and single days. "N transfers from M accounts" must fit one of these
sets as a pair. Only numbers of 6 or more are used; smaller ones usually describe
a few listed items. A number that fits none is a candidate error and has to be read.
"""
import re

import audit_extraction as a

W = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen "
     "nineteen twenty twenty-one twenty-two twenty-three twenty-four twenty-five").split()
NUM = r"(\d{1,2}|" + "|".join(sorted(W, key=len, reverse=True)) + r")"
ADJ = r"(?:\s+(?!TX|ACC|INR)[a-z\-]+){0,4}?\s+"
TX = r"(?:transfers|credits|debits|payments|transactions|inflows|outflows|deposits|receipts|items|legs)\b"
AC = r"(?:accounts|counterparties|sources|senders|recipients|beneficiaries|payers|receivers|originators|destinations|parties)\b"
RE_TX, RE_AC = re.compile(r"(?<![-\w])" + NUM + ADJ + TX, re.I), re.compile(r"(?<![-\w])" + NUM + ADJ + AC, re.I)
RE_PAIR = re.compile(r"(?<![-\w])" + NUM + ADJ + TX + r"[^.;,]{0,40}?\b(?:from|to)\s+" + NUM + ADJ + AC, re.I)


def number(s):
    return int(s) if s.isdigit() else W.index(s.lower())


def counts(ev, gt, text):
    f, w = ev["focal_account"], ev["window"]
    pat = set(gt["pattern_tx_ids"])
    look = {t for v in gt.get("planted", {}).values() for t in v}
    tx, ac, pair = set(), set(), set()
    hubs = {f} | {c for c in gt["counterparties"] if sum(t["dst"] == c for t in ev["transactions"] if t["tx_id"] in pat) > 1}
    days = [lambda t, d=d: t["timestamp"][:10] == d for d in {t["timestamp"][:10] for t in ev["transactions"]}]
    for keep in (*days, lambda t: True, lambda t: w["start"] <= t["timestamp"][:10] <= w["end"], lambda t: t["tx_id"] in pat,
                 lambda t: t["tx_id"] in text, lambda t: t["tx_id"] in pat | look,
                 lambda t: t["tx_id"] in text and w["start"] <= t["timestamp"][:10] <= w["end"]):
        S = [t for t in ev["transactions"] if keep(t)]
        tx.add(len(S))
        ac |= {len({t[k] for t in S for k in ("src", "dst")}), len({t[k] for t in S for k in ("src", "dst")} - {f})}
        for h in hubs:
            i, o = [t for t in S if t["dst"] == h], [t for t in S if t["src"] == h]
            tx |= {len(i), len(o), len(i) + len(o)}
            pair |= {(len(i), len({t["src"] for t in i})), (len(o), len({t["dst"] for t in o}))}
            ac |= {len({t["src"] for t in i}), len({t["dst"] for t in o}), len({t["src"] for t in i} | {t["dst"] for t in o})}
    return tx, ac, pair


def check(gen, ev, gt):
    n, odd = 0, []
    for c, text in sorted(gen.items()):
        tx, ac, pair = counts(ev[c], gt[c], text)
        for u in a.units(text):
            for rx, ref in ((RE_TX, tx), (RE_AC, ac)):
                for m in rx.finditer(u):
                    k = number(m.group(1))
                    if k < 6 or re.search(r"TX\w*$", u[:m.start()]):
                        continue
                    n += 1
                    if k not in ref:
                        odd.append([c, m.group(0), u])
            for m in RE_PAIR.finditer(u):
                p = number(m.group(1)), number(m.group(2))
                if p[0] >= 6 and p not in pair and not any(o[0] == c and o[2] == u for o in odd):
                    odd.append([c, m.group(0), u])
    return n, odd
