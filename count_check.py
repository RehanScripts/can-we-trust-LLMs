"""count_check.py -- stated counts, extremes, totals, channels and banks in Claude narratives (Section 8.8).

check() finds statements such as "received fourteen inbound transfers from thirteen distinct accounts" and compares the
numbers with the evidence. The rule is the same for every narrator. A number given without a restriction must be the
number of transfers that the focal or the collecting account received or made, or of its counterparties, in the period
that the sentence names: its dates, or the window. Only a sentence that names no period may refer to the whole evidence.
If the clause restricts what is counted, the number may also be: that of the pattern, with or without the planted
look-alikes, if it names a stage, the loop or the chain; that of the transactions cited, if it points at them ("these",
"the ten") or speaks of large or small ones; that of the transfers in a range, if it gives amounts
("between INR 39,541 and INR 93,541"). "N transfers from M accounts" must fit as a pair. If the words name an account or a
direction ("the focal account paid"), the number must fit that account and direction. Only numbers of 6 or more are used;
smaller ones usually describe a few listed items. What fits nothing is listed and has to be read.

between() compares the stated number of intermediaries of a cycle or chain ("through four other accounts") with the pattern.

extremes() does the same for statements such as "the largest credit was TX0143877": the transactions named must be the
largest (or smallest) of all transactions in the window or in the evidence, or of those the focal or collecting account
sent or received. After words such as "other" or "of these" the pattern and the rest are tried separately. Any other
reading ("of that day") has to be checked by eye. Statements that name no transaction or amount are skipped. A range
("from INR 43,695.80 to INR 82,900.77") must give the smallest and the largest amount of one such set or of those cited.

totals() looks at amounts given as a total ("totalling INR 708,741.29", "INR 708,741.29 in total"). A total is right if it is
the exact sum of at least two transfers that some account received, sent, or received and sent: of its pattern transactions,
with or without the look-alikes, of all its transactions, of those in the window or on the dates named, of those above an
amount named, of those from accounts that the focal account paid, or of those cited (in the narrative or near the
sentence), each also without the transfers that were sent back; or the sum of all pattern or all cited transactions. What
fits nothing has to be read. An account counts as having a total only if the transfers added up are with at least two other
accounts; two payments by one sender are that sender's total, not the receiver's.

attributes() compares the payment channel stated for a transaction and the bank stated for an account with the evidence.
It uses only clear cases: a sentence with as many channel names as transactions, or one channel for "all", "each" or
"both" of them; and a bank named directly after an account.
"""
import datetime
import re

import audit_extraction as a
import strbench as sb

W = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen "
     "nineteen twenty twenty-one twenty-two twenty-three twenty-four twenty-five").split()
NUM = r"(\d{1,2}|" + "|".join(sorted(W, key=len, reverse=True)) + r")"
ADJ = r"(?:\s+(?!TX|ACC|INR|from\b|to\b|of\b|in\b|by\b|and\b|between\b|across\b|into\b|among\b|over\b|within\b|at\b|with\b|via\b)[a-z\-]+){0,4}?\s+"
TX = r"(?:transfers|credits|debits|payments|transactions|inflows|outflows|deposits|receipts|items|legs)\b"
AC = r"(?:accounts|counterparties|sources|senders|recipients|beneficiaries|payers|receivers|originators|destinations|parties)\b"
RE_TX, RE_AC = re.compile(r"(?<![-\w])" + NUM + ADJ + TX, re.I), re.compile(r"(?<![-\w])" + NUM + ADJ + AC, re.I)
RE_PAIR = re.compile(r"(?<![-\w])" + NUM + ADJ + TX + r"[^.;,]{0,40}?\b(?:from|to)\s+" + NUM + ADJ + AC, re.I)


MAX, MIN = "largest|biggest|highest|greatest", "smallest|lowest"
RE_EXT = re.compile(rf"\b(?:(two|three|four|five)\s+(?:other\s+)?)?({MAX}|{MIN})\b(?!\s+(?:cluster|run|group|number|day|set|concentration|burst|wave|share|part))", re.I)
NAMES_WINDOW = re.compile(r"\b(?:window|period|(?:those|these|the)\s+(?:\w+\s+)?(?:days|dates))\b", re.I)
A1 = r"INR\s*(\d[\d,]*(?:\.\d+)?)"
BOUNDS = re.compile(rf"\b(?:between|from)\s+(?:about\s+)?{A1}\s+(?:and|to)\s+(?:INR\s*)?(\d[\d,]*(?:\.\d+)?)", re.I)
AMT = r"(?:INR\s*)?(\d[\d,]*(?:\.\d+)?)(?:\s*INR)?"
RE_RANGE = re.compile(rf"\b(?:rang\w+|var\w+)\b[^.;]{{0,40}}?\b(?:from|between)\s+{AMT}\s+(?:to|and)\s+{AMT}", re.I)
RE_PART = re.compile(r"\b(other|others|remaining|rest|these|those|them|such|unrelated|outside|apart|separate|additional|minor|smaller|next|series|loop|chain|pattern)\b", re.I)


def number(s):
    return int(s) if s.isdigit() else W.index(s.lower())


STAGE = re.compile(r"\b(scatter|gather|gathering|dispersal|stage|phase|legs?|intermediar\w+|pattern)\b", re.I)
POINT = re.compile(r"\b(these|those|above|below|following|listed|cited|such|each of (?:which|them)|large|larger|sizeable|substantial|main|major|"
                   r"high-value|large-value|low-value|small|smaller|minor|round|round-valued|whole-rupee)\b", re.I)
OTHER = re.compile(r"\b(other|others|further|additional|next|remaining)\b", re.I)                             # "six other accounts"
AMOUNTS = re.compile(r"\b(at least|more than|or more|ranging|range|ranged|between INR|from INR|of INR)\b", re.I)
CHAIN = re.compile(r"\b(loop|chain|cycle|circuit|ring|circular|closed|sequence|line|layers?|hops?|successive|consecutive|together|transfers above|the [a-z]+ transfers (?:were|are)|all)\b", re.I)
BACK = re.compile(r"\b(the|these|those|all|its|their|both|among the|of the)\s+(?:same\s+)?$", re.I)       # "the ten senders"
FILLER = re.compile(r"\b(those|these|the)\s+(?:\w+\s+)?(days?|dates|window|span|period)\b", re.I)          # "over those five days"
MORE = re.compile(r"\bmore than\s+$", re.I)


IN_N = re.compile(r"\b(?:credits|inflows|deposits|receipts|senders|sources|payers|originators|incoming|inbound|received)\b", re.I)
OUT_N = re.compile(r"\b(?:debits|outflows|recipients|beneficiaries|payees|receivers|destinations|outgoing|outbound|sent)\b", re.I)
IN_V = re.compile(r"\b(?:incoming|inbound|receiv\w+|collect\w+|credited)\b", re.I)
OUT_V = re.compile(r"\b(?:outgoing|outbound|sent|sends|paid|pays|dispers\w+|distribut\w+|made|makes|transferred|scatter\w*|spread\w*|disburs\w+)\b", re.I)
BEFORE = r"\s+(?:a total of\s+|at least\s+|the\s+|these\s+|those\s+)?$"


def direction_of(u, m, accounts):
    """"dst" if the words around a number speak of money received, "src" if of money sent, None if they leave it open."""
    t, before = m.group(0), u[:m.start()]
    if IN_N.search(t) or accounts and re.search(r"\bfrom" + BEFORE, before, re.I):
        return "dst"
    if OUT_N.search(t) or accounts and re.search(r"\b(?:to|paid|into|among|across)" + BEFORE, before, re.I):
        return "src"
    c = before[max(before.rfind(z) for z in ("; ", ": ", ". ")) + 1:]
    v = [(x.start(), "dst") for x in IN_V.finditer(c)] + [(x.start(), "src") for x in OUT_V.finditer(c)]
    return max(v)[1] if v else None


def account_of(u, m, focal, hubs):
    """The focal or collecting account named last before a number, if any."""
    v = [(x.start(), x.group(0)) for x in a.ACC.finditer(u[:m.start()]) if x.group(0) in hubs]
    return max(v + [(x.start(), focal) for x in re.finditer("focal account", u[:m.start()], re.I)], default=(0, None))[1]


def period(u, w):
    """Dates between which a sentence counts: those it names, or the first days of the window."""
    m = re.search(r"\bfirst (two|three|four|\d) days\b", u, re.I)
    d = sorted(set(re.findall(r"\d{4}-\d\d-\d\d", u)))
    if m and not d:
        k = number(m.group(1))
        return w["start"], str(datetime.date.fromisoformat(w["start"]) + datetime.timedelta(k - 1))
    return (d[0], d[-1]) if d else None


def counts(T, hubs):
    """Numbers of transfers, of accounts on one side, (transfers, accounts) pairs, and accounts on both sides together."""
    tx, ac, pair, both = set(), set(), set(), set()
    for x in hubs:
        i, o = [t for t in T if t["dst"] == x], [t for t in T if t["src"] == x]
        p, q = (len(i), len({t["src"] for t in i})), (len(o), len({t["dst"] for t in o}))
        tx |= {p[0], q[0], p[0] + q[0]}
        ac |= {p[1], q[1]}
        pair |= {p, q}
        both.add(len({t["src"] for t in i} | {t["dst"] for t in o}))
    return tx, ac, pair, both


def check(gen, ev, gt):
    """Sentences with a number of transfers or accounts: how many there are, and those with a number that has to be read."""
    n, odd = 0, []
    nodes = lambda T: {t[k] for t in T for k in ("src", "dst")}
    within = lambda T, d: [t for t in T if d[0] <= t["timestamp"][:10] <= d[1]]
    for c, text in sorted(gen.items()):
        E, w, f = ev[c]["transactions"], ev[c]["window"], ev[c]["focal_account"]
        pat, look = set(gt[c]["pattern_tx_ids"]), {t for v in gt[c].get("planted", {}).values() for t in v}
        hubs = {f} | {x for x in gt[c]["counterparties"] if sum(t["dst"] == x for t in E if t["tx_id"] in pat) > 1}
        span = w["start"], w["end"]
        cited, rest = [t for t in E if t["tx_id"] in text], [t for t in E if t["tx_id"] not in pat]
        parts = [[t for t in E if t["tx_id"] in pat], [t for t in E if t["tx_id"] in pat | look],
                 cited, within(cited, span), rest, within(rest, span)]
        U = a.units(text)
        for j, u in enumerate(U):
            d = period(u, w)
            base = [within(E, span)] + ([within(E, d)] if d else [] if NAMES_WINDOW.search(u) else [E])
            plain = [set().union(*z) for z in zip(*(counts(T, hubs) for T in base))]

            def union(sets, size=False):
                """Numbers for several sets of transfers; with size also their plain number, whoever sent them."""
                out = [set() for _ in range(4)]
                for T in sets:
                    for k, z in enumerate(counts(T, hubs)):
                        out[k] |= z
                    if size:
                        out[0].add(len(T))
                return out

            amt = [float(x.replace(",", "")) for x in re.findall(A1, u)]
            b = BOUNDS.search(u)
            lo, hi = (float(x.replace(",", "")) for x in b.groups()) if b else (min(amt or [0]), float("inf"))
            by_amount = union([[t for t in T if lo - .006 <= t["amount"] <= hi + .006] for T in base], True)
            near = [[t for t in E if t["tx_id"] in x] for x in (u, " ".join(U[max(0, j - 1):j + 2]))]
            pattern, named, chain = union(parts[:2]), union(parts + near), union(parts + near, True)
            for T in parts + near:
                chain[1] |= {len(nodes(T)), len(nodes(T) - {f}), len(nodes(T) - hubs)}

            def allowed(m):
                """Numbers allowed for this match: more of them if its clause restricts what is counted."""
                x = max(u.rfind(z, 0, m.start()) for z in (", ", "; ", ": ")) + 1
                y = min([p for p in (u.find(z, m.end()) for z in (", ", "; ", ": ")) if p > 0] or [len(u)])
                clause, out = FILLER.sub(" ", u[x:y]), [plain]
                if CHAIN.search(clause):
                    out.append(chain)
                if BACK.search(u[:m.start()]) or POINT.search(clause) or OTHER.search(m.group(0)):
                    out.append(named)
                if STAGE.search(clause):
                    out.append(pattern)
                if amt and (b or AMOUNTS.search(u)):
                    out.append(by_amount)
                return [set().union(*(z[k] for z in out)) for k in range(4)]

            def one_way(m, accounts):
                """Numbers that fit when only the account and the direction that the words name are counted."""
                x = max(u.rfind(z, 0, m.start()) for z in (", ", "; ", ": ")) + 1
                y = min([p for p in (u.find(z, m.end()) for z in (", ", "; ", ": ")) if p > 0] or [len(u)])
                clause, sets, size = FILLER.sub(" ", u[x:y]), list(base), []
                listed = near + [[t for t in E if t["tx_id"] in " ".join(U[j:])], cited, within(cited, span)]
                if CHAIN.search(clause) or BACK.search(u[:m.start()]) or POINT.search(clause) or OTHER.search(m.group(0)):
                    sets, size = sets + parts + listed, parts[:2] + listed
                if STAGE.search(clause):
                    sets += parts[:2]
                if amt and (b or AMOUNTS.search(u)):
                    z = [[t for t in T if lo - .006 <= t["amount"] <= hi + .006] for T in base]
                    sets, size = sets + z, size + z
                way, who = direction_of(u, m, accounts), account_of(u, m, f, hubs)
                who = [who] if who else [f] if accounts and way == "src" else hubs
                if accounts:
                    out = {len(nodes(T)) - i for T in size for i in (0, 1) if CHAIN.search(clause)}
                else:
                    out = {len(T) for T in size}
                for T in sets:
                    for q in who:
                        i, o = [t for t in T if t["dst"] == q], [t for t in T if t["src"] == q]
                        p, r = {t["src"] for t in i}, {t["dst"] for t in o}
                        n_ = {"dst": len(p) if accounts else len(i), "src": len(r) if accounts else len(o), None: len(p | r) if accounts else len(i + o)}
                        out |= {n_[way]} if way else set(n_.values())
                return out

            hit, seen = [], 0
            for rx, kind in ((RE_TX, 0), (RE_AC, 1)):
                for m in rx.finditer(u):
                    k = number(m.group(1))
                    if k < 6 or re.search(r"(TX\w*|\d[.,]?)$", u[:m.start()]):
                        continue
                    seen = 1
                    ok = allowed(m)
                    ok = ok[kind] | (ok[3] if kind and not re.search(r"\b(?:to|from)\s+$", u[:m.start()]) else set())
                    if not (k in ok and k in one_way(m, bool(kind)) or MORE.search(u[:m.start()]) and max(ok) > k):
                        hit.append(m.group(0))
            for m in RE_PAIR.finditer(u):
                p = number(m.group(1)), number(m.group(2))
                if p[0] >= 6 and p not in allowed(m)[2] and not hit:
                    hit.append(m.group(0))
            n += seen
            if hit:
                odd.append([c, "; ".join(hit), u])
    return n, odd


RE_BETWEEN = re.compile(r"\b(two|three|four|five|six|seven|eight|\d)\s+(?:(?:separate|distinct|different|successive|further|other|more|consecutive|onward)\s+)?"
                        r"(?:intermediar(?:y|ies)|(?:intermediate|other|further|more)\s+(?:\w+\s+)?accounts?)\b(?:\s+accounts?)?", re.I)


def between(gen, gt):
    """Stated numbers of accounts between the first and the last account of a cycle or chain, and those that differ from it."""
    n, odd = 0, []
    for c, text in sorted(gen.items()):
        if gt[c]["typology"] in ("cycle", "layered_chain"):
            for u in a.units(text):
                for m in RE_BETWEEN.finditer(u):
                    n += 1
                    if number(m.group(1)) != len(gt[c]["pattern_tx_ids"]) - 1:
                        odd.append([c, m.group(0), u])
    return n, odd


def extremes(gen, ev, gt):
    """Statements that call transactions the largest or smallest, or give a range: number checked, and those that fit no set."""
    n, odd = 0, []
    for c, text in sorted(gen.items()):
        T = {t["tx_id"]: t for t in ev[c]["transactions"]}
        w, f, pat = ev[c]["window"], ev[c]["focal_account"], set(gt[c]["pattern_tx_ids"])
        look = {t for v in gt[c].get("planted", {}).values() for t in v}
        hubs = {f} | {x for x in gt[c]["counterparties"] if sum(t["dst"] == x for t in T.values() if t["tx_id"] in pat) > 1}
        win = lambda t: w["start"] <= t["timestamp"][:10] <= w["end"]
        sides = [lambda t: True] + [lambda t, x=x, k=k: x in [t[z] for z in k] for x in hubs for k in (("src",), ("dst",), ("src", "dst"))]
        make = lambda scopes: [sorted(t["amount"] for t in T.values() if p(t) and q(t) and v(t))
                               for p in scopes for q in sides for v in (lambda t: True, win)]
        plain = make([lambda t: True])
        parts = make([lambda t: t["tx_id"] in pat, lambda t: t["tx_id"] not in pat, lambda t: t["tx_id"] not in pat | look])
        before = ""
        for u in a.units(text):
            sets = plain + (parts if RE_PART.search(before + " " + u) else [])
            before = u
            for m in RE_RANGE.finditer(u):
                lo, hi = (float(x.replace(",", "")) for x in m.groups())
                if hi < 100 or lo > hi:
                    continue
                n += 1
                cited = make([lambda t: t["tx_id"] in text, lambda t: t["tx_id"] in text and t["tx_id"] in pat])
                if not any(S and abs(S[0] - lo) < 1 and abs(S[-1] - hi) < 1 for S in plain + parts + cited):
                    odd.append([c, m.group(0), u])
            hits = list(RE_EXT.finditer(u))
            for i, m in enumerate(hits):
                end = hits[i + 1].start() if i + 1 < len(hits) else len(u)
                named = lambda part: [T[x]["amount"] for x in re.findall(r"TX\d{7}", part) if x in T] or [
                    v for v in (float(y.replace(",", "")) for y in re.findall(r"\d[\d,]*\.?\d*", re.sub(r"(TX|ACC)\d+|\d{4}-\d\d-\d\d", "", part)))
                    if any(abs(v - t["amount"]) < .006 for t in T.values())]
                x = named(u[m.end():end])
                many = bool(m.group(1)) or bool(re.match(r"\s+(?:\w+\s+){0,5}?(?:are|were|include|included)\b", u[m.end():]))
                x = x if x and many else x[:1] or named(u[:m.start()])[-1:]
                if not x:
                    continue
                n += 1
                low = m.group(2).lower() in MIN.split("|")
                if not any(sorted(x) == (S[:len(x)] if low else S[-len(x):]) for S in sets if len(S) > len(x)):
                    odd.append([c, m.group(0), u])
    return n, odd


FIGURE = re.compile(r"(?<![\w.,#-])(\d{1,3}(?:,\d{2,3})+(?:\.\d{1,2})?|\d+\.\d{1,2}|\d{5,})(?![\d,]*\d)(?!\.\d)")      # 1,234.50, 1234.5 or 12345
MASK = re.compile(r"(?:TX|ACC)\d+|\d{4}-\d{2}-\d{2}|\d{1,2}:\d{2}")
SUM_WORD = r"total\w*|sum(?:s|med|ming)?|aggregat\w*|combined|altogether|together|add(?:s|ed|ing)? up to|c[ao]mes? to|worth"
GAP_WORD = (r"less|lower|below|higher|smaller|larger|more than|differ\w*|reduction|fell|fall(?:s|en|ing)|decreas\w+|declin\w+|drop\w*|loss|lost|shrank|"
            r"shrink\w*|short\w*|gap|kept|keeps|retain\w*|withheld|spread|apart")
SUM_OR_GAP = re.compile(rf"\b(?:({SUM_WORD})|{GAP_WORD})\b", re.I)
ROUGH = re.compile(r"\b(?:above|over|below|under|(?:more|less|greater|fewer) than|at (?:least|most)|about|around|approximately|roughly|nearly|almost|close to|"
                   r"up to|exceed\w*|some|near|within)\s+(?:INR\s*[\d,.]+\s+(?:to|and)\s+)?(?:INR\s*)?$", re.I)


def is_total(v, before, after, known):
    """Is an amount that fits no sum meant as a total? Not if it is a round figure or a correct difference and called so."""
    words = list(SUM_OR_GAP.finditer(before))
    called_sum = bool(words and words[-1].group(1))
    if v % 1_000 == 0 and ROUGH.search(before) or v % 100_000 == 0 and not called_sum:
        return False
    called_gap = re.match(r"\s*(?:INR\s+)?(?:less|lower|below|more|higher|smaller|short)\b", after) or not called_sum and SUM_OR_GAP.search(before + after)
    return not (called_gap and any(v + x in known for x in known))


def totals(gen, ev, gt):
    """Stated totals: how many, those that fit no set of transfers, per case the (account, side) pairs and the sums given, and
    for sentences with one total and one number of transfers how many there are and those where the numbers do not fit."""
    n, odd, given, stated, beside = 0, [], {}, {}, [0, []]
    paise = lambda T: sum(sb.minor(t["amount"]) for t in T)
    for c, text in sorted(gen.items()):
        E, w = ev[c]["transactions"], ev[c]["window"]
        pat, look = set(gt[c]["pattern_tx_ids"]), {t for v in gt[c].get("planted", {}).values() for t in v}
        T, U = {t["tx_id"]: t for t in E}, a.units(text)
        within = lambda X, d: [t for t in X if d[0] <= t["timestamp"][:10] <= d[1]]
        cited = [t for t in E if t["tx_id"] in text]
        paid = {t["dst"] for t in cited if t["src"] == ev[c]["focal_account"]}
        returned = {t["tx_id"] for t in E for x in E if (x["src"], x["dst"], x["amount"]) == (t["dst"], t["src"], t["amount"]) and x["timestamp"] > t["timestamp"]}
        raw = {sb.minor(t["amount"]) for t in E}
        for j, u in enumerate(U):
            masked = MASK.sub(lambda m: "#" * len(m.group(0)), u)
            found = [(sb.minor(float(m.group(1).replace(",", ""))), masked[:m.start()], masked[m.end():]) for m in FIGURE.finditer(masked)]
            found = [x for x in found if x[0] not in raw]                                 # what is no transfer's amount
            if not found:
                continue
            d = period(u, w)
            sets = [E, within(E, (w["start"], w["end"])), [T[i] for i in pat], [T[i] for i in pat | look], cited,
                    within(cited, (w["start"], w["end"]))] + ([within(E, d), within(cited, d)] if d else [])
            for lo, hi in ((j, j + 1), (j, j + 2), (j - 1, j + 1), (j - 1, j + 2), (j, len(U)), (0, j + 1)):
                block = " ".join(U[max(0, lo):hi])
                sets.append([t for t in E if t["tx_id"] in block])
            low = [float(x.replace(",", "")) for x in re.findall(A1, " ".join(U[max(0, j - 1):j + 1]))]
            sets += [[t for t in S if y - .006 <= t["amount"] <= z + .006] for S in sets[:2] for y in low for z in (*low, float("inf")) if y <= z]
            sets += [[t for t in S if t["src"] in paid] for S in (sets[1], cited)]
            sets += [[t for t in S if t["tx_id"] not in returned] for S in (*sets[:6], *sets[-2:])]
            sums, size = {}, {}                                    # sum in paise -> the accounts whose total it is, the numbers of transfers
            for S in sets:
                if len(S) > 1:
                    sums.setdefault(paise(S), set())
                    size.setdefault(paise(S), set()).add(len(S))
                for x in {t[k] for t in S for k in ("src", "dst")}:
                    both = [t for t in S if x in (t["src"], t["dst"])]
                    if len(both) > 1:
                        sums.setdefault(paise(both), set())
                        size.setdefault(paise(both), set()).add(len(both))
                    for k, o in (("src", "dst"), ("dst", "src")):
                        mine = [t for t in both if t[k] == x]
                        for z in (mine, [t for t in mine if t["tx_id"] in pat]):
                            if len(z) > 1:
                                sums.setdefault(paise(z), set()).update({(x, k)} if len({t[o] for t in z}) > 1 else ())
                                size.setdefault(paise(z), set()).add(len(z))
            known = raw | set(sums)
            V = [v for v, before, after in found if v in sums or is_total(v, before, after, known)]
            k = [number(re.findall(NUM, m.group(0), re.I)[-1]) for m in RE_TX.finditer(u) if not re.search(r"(TX\w*|\d[.,]?)$", u[:m.start()])]
            if len(set(V)) == len(k) == 1:
                beside[0] += 1
                if k[0] not in size.get(V[0], ()):
                    beside[1].append([c, k[0], u])
            for v in V:
                n += 1
                if v not in sums:
                    odd.append([c, v / 100, u])
                given.setdefault(c, set()).update(sums.get(v, ()))
                stated.setdefault(c, set()).add(v)
    return n, odd, given, stated, beside


CHANNEL = re.compile(r"\b(UPI|IMPS|NEFT|RTGS|INTRA)\b")


def attributes(gen, ev):
    """Channels stated for transactions and banks stated for accounts: checked, and those that differ from the evidence."""
    n, odd = {"channel": 0, "bank": 0}, {"channel": [], "bank": []}
    for c, text in sorted(gen.items()):
        T = {t["tx_id"]: t["channel"] for t in ev[c]["transactions"]}
        bank = {x["account_id"]: x["institution"] for x in ev[c]["nodes"]}
        near = re.compile(r"(ACC\d{8})(?:,)?\s*(?:\(|(?:is |was )?(?:an account )?(?:held |banked |maintained |based )?(?:at|with|in|by)\s+)(?:the\s+)?("
                          + "|".join(sorted(set(bank.values()))) + ")")
        for m in near.finditer(text):
            n["bank"] += 1
            if bank.get(m.group(1)) != m.group(2):
                odd["bank"].append([c, m.group(1), m.group(2), bank.get(m.group(1))])
        for u in a.units(text):
            tx, ch = [x for x in re.findall(r"TX\d{7}", u) if x in T], CHANNEL.findall(u)
            if tx and len(ch) == 1 and re.search(r"\b(all|each|both|every)\b", u, re.I):
                ch = ch * len(tx)
            if tx and len(tx) == len(ch):
                for x, y in zip(tx, ch):
                    n["channel"] += 1
                    if T[x] != y:
                        odd["channel"].append([c, x, y, T[x], u])
    return n, odd
