"""Pattern-based reader for who-paid-whom, used by audit_extraction.py. Returns the parties a sentence states for one
transaction id, or None where the wording does not settle it. Conservative by design: unclear wording is left undecided."""
import re
P = r"(ACC\d{8}|[Tt]he (?:focal )?account(?! holder)|[Ii]tself|[Tt]his account)"
LOC = (r"(?:\s*\((?!TX)[^()]*\)|,?\s+(?:at|in|held at|with)\s+(?:the state of\s+)?[A-Z][A-Za-z]*(?:\s+[A-Z][A-Za-z]*)*"
       r"(?:,\s*[A-Z][A-Za-z-]+(?:\s[A-Z][a-z]+)?)?(?:,\s*India)?)")
SENT, RECV = r"(?:sent|transferred|sends|transfers|sending|transferring|made|forwarded|forwards|forwarding)", r"(?:received|receives|receiving)"
ADV = r"(?:\s+(?:also|then|subsequently|later|additionally|further))*"
SUBJ = re.compile(rf"\b{P}(?:,\s*ACC\d{{8}},?)?{LOC}*,?{ADV}\s+({SENT}|{RECV})\b")
SUBJ_AND = re.compile(rf"\band\s+(?:then\s+|also\s+)?({SENT}|{RECV})\b|,\s*(?:then\s+)?({SENT}|{RECV})\b", re.I)
FROM, TO = re.compile(rf"\bfrom\s+(?:account\s+)?{P}"), re.compile(rf"\bto\s+(?:account\s+)?{P}")
PAIR = re.compile(rf"(?:^|[(:;,|\u2014\u2013-])\s*(ACC\d{{8}}){LOC}*\s*(?:(?:back\s+)?to|->|\u2192)\s*(ACC\d{{8}})")      # lists: "TX0140703: ACC a to ACC b"
TXM = re.compile(r"TX\d{7}")
AFTER = re.compile(r"\)?\s*(?:was\b|were\b|to\s+(?:ACC|the focal|account)|from\s+(?:ACC|the focal|account)|via\s+\w+\s+(?:to|from)\b)")

def who(p, foc):
    return p.upper() if p.upper().startswith("ACC") else foc

def clause(u, ms, i):
    """Text span that describes transaction mention i, and whether it follows the id."""
    m = ms[i]
    paren = u.rfind("(", 0, m.start()) > u.rfind(")", 0, m.start())
    close = u.find(")", m.end()) if paren else m.end() - 1
    after = u[close:] if paren and close >= 0 else u[m.end():]
    if not paren or AFTER.match(after):
        lo, hi = m.end(), (ms[i + 1].start() if i + 1 < len(ms) else len(u))
        return lo, hi, True
    prev = u.find(")", ms[i - 1].end()) + 1 if i else 0
    return max(prev, 0), m.start(), False

def asserted(u, ms, i, foc):
    lo, hi, follows = clause(u, ms, i)
    seg = u[lo:hi]
    if follows and i + 1 < len(ms):                        # drop a lead-in that belongs to the next item
        seg = re.split(r",\s*and\s*$|;\s*and\s*$|\band\s+(?:the focal account|ACC\d{8})\b", seg)[0]
    if re.search(r"\bwhich\b|\brespectively\b|\bitself\b|to and from", u[:hi]) or re.search(r"\bvia\s+ACC", seg):
        return None, None
    pair = set(PAIR.findall(seg))
    if len(pair) == 1 and "respectively" not in u:
        return pair.pop()
    fr, to = FROM.findall(seg), TO.findall(seg)
    if len(set(fr)) > 1 or len(set(to)) > 1:
        return None, None
    src = who(fr[0], foc) if fr else None
    dst = who(to[0], foc) if to else None
    if src and dst:
        return src, dst
    head = u[:hi] if not follows else u[:ms[i].start()] + " " + seg
    subj = None
    for subj in SUBJ.finditer(head):
        pass
    if subj is None:
        return src, dst
    name, verb = who(subj.group(1), foc), subj.group(2)
    for more in SUBJ_AND.finditer(head, subj.end()):       # "... received X from A and sent Y to B"
        verb = more.group(1) or more.group(2)
    if re.match(SENT + "$", verb, re.I):
        src = src or name
        if fr and not to:                                  # "sent ... from A": wording unclear
            return None, None
    else:
        dst = dst or name
        if to and not fr:
            return None, None
    return src, dst

def verdict(t, src, dst):
    if (src is None and dst is None) or src == dst:
        return "undecidable"
    if src in (None, t["src"]) and dst in (None, t["dst"]):
        return "right"
    if src in (None, t["dst"]) and dst in (None, t["src"]):
        return "reversed"
    return "wrong_party"
