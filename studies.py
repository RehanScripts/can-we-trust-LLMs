"""Validation and robustness studies over strbench-repro. Every number these
functions return comes from executing the pipeline; nothing is assumed."""

import datetime as dt
import random
import re
from collections import Counter, defaultdict

import numpy as np
from scipy import stats

import strbench as sb

AUTOMATABLE = ["H1", "H2", "H3", "H4", "O1"]


def cp_interval(k, n, alpha=0.05):
    lo = 0.0 if k == 0 else stats.beta.ppf(alpha / 2, k, n - k + 1)
    hi = 1.0 if k == n else stats.beta.ppf(1 - alpha / 2, k + 1, n - k)
    return lo, hi


def bootstrap_ci(vals, n_boot=10000, seed=0):
    rng = np.random.default_rng(seed)
    v = np.asarray(vals, float)
    idx = rng.integers(0, len(v), size=(n_boot, len(v)))
    means = v[idx].mean(axis=1)
    return float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


# ----------------------------------------------------------------------------
# V1: exact extractor audit against by-construction manifests
# ----------------------------------------------------------------------------

def extractor_audit(built):
    tp = fp = fn = 0
    total_claims = 0
    per_case = []
    for c in built["cases"]:
        got = Counter(sb.extract_rule(c["narrative"]))
        want = Counter(c["manifest"])
        total_claims += sum(want.values())
        inter = sum((got & want).values())
        tp += inter
        fp += sum(got.values()) - inter
        fn += sum(want.values()) - inter
        per_case.append((c["case"]["case_id"], sum(got.values()), sum(want.values())))
    prec = tp / (tp + fp) if tp + fp else 1.0
    rec = tp / (tp + fn) if tp + fn else 1.0
    return {"claims_total": total_claims, "precision": prec, "recall": rec,
            "fp": fp, "fn": fn, "n_narratives": len(built["cases"]),
            "mean_claims": total_claims / max(1, len(built["cases"]))}


# ----------------------------------------------------------------------------
# System T scoring
# ----------------------------------------------------------------------------

def score_system_T(built, mode="BASE"):
    rows = []
    for c in built["cases"]:
        r = sb.score_narrative(c["narrative"], c["case"], c["ser"], mode=mode)
        rows.append(r)
    gps = [r["GP"] for r in rows]
    ers = [r["ER"] for r in rows]
    errs = Counter()
    for r in rows:
        errs.update(r["errors"])
    return {"GP_mean": float(np.mean(gps)), "ER_mean": float(np.mean(ers)),
            "GP_ci": bootstrap_ci(gps), "ER_ci": bootstrap_ci(ers),
            "GF1_mean": float(np.mean([r["GF1"] for r in rows])),
            "errors_per100": {k: 100 * v / len(rows) for k, v in errs.items()},
            "n": len(rows), "rows": rows}


# ----------------------------------------------------------------------------
# Text mutators (operate on narrative strings, end-to-end through pipeline)
# ----------------------------------------------------------------------------

def _tx_sentences(narrative):
    return list(sb.RE_TX.finditer(narrative))


def _replace_span(text, span, new):
    return text[:span[0]] + new + text[span[1]:]


def mutate(narrative, code, rng, used_idx=None):
    """Introduce exactly one instance of `code`. Returns (text, idx_used) or None."""
    ms = _tx_sentences(narrative)
    if len(ms) < 3:
        return None
    used_idx = used_idx or set()
    if code == "O1":
        pool = [i for i in range(1, len(ms) - 1) if i not in used_idx]
    else:
        pool = [i for i in range(len(ms)) if i not in used_idx]
    if not pool:
        return None
    i = rng.choice(pool)
    m = ms[i]
    d, src, amt, dst, ch, tx = m.groups()
    sent = m.group(0)
    if code == "H1":
        fake = f"ACC{rng.randrange(10_000_000, 100_000_000)}"
        new = sent.replace(dst, fake, 1)
    elif code == "H2":
        val = int(amt.replace(",", ""))
        delta = rng.randrange(1, 10_000)
        new = sent.replace(f"INR {amt}", f"INR {val + delta:,}", 1)
    elif code == "H3":
        day = dt.date.fromisoformat(d)
        shift = rng.choice([-5, -4, -3, -2, 2, 3, 4, 5])
        new = sent.replace(d, (day + dt.timedelta(days=shift)).isoformat(), 1)
    elif code == "H4":
        new = (sent.replace(src, "@@S@@").replace(dst, src)
                   .replace("@@S@@", dst))
    elif code == "CH":
        alt = rng.choice([c for c in sb.CHANNELS if c != ch])
        new = sent.replace(f"via {ch}", f"via {alt}", 1)
    elif code == "O1":
        new = ""
    else:
        raise ValueError(code)
    out = _replace_span(narrative, m.span(), new).replace("  ", " ")
    return out, i


def swap_same_day_pair(narrative):
    """Swap two adjacent same-day tx sentences (dates equal, timestamps differ in
    evidence). Under BASE (day granularity) this is invisible; EXT catches it."""
    ms = _tx_sentences(narrative)
    for a, b in zip(ms[:-1], ms[1:]):
        if a.group(1) == b.group(1):
            text = (narrative[:a.span()[0]] + b.group(0)
                    + narrative[a.span()[1]:b.span()[0]] + a.group(0)
                    + narrative[b.span()[1]:])
            return text
    return None


# ----------------------------------------------------------------------------
# V2: single-error injection (per code, one variant per narrative)
# ----------------------------------------------------------------------------

def single_error_study(built, mode="BASE", seed=1234, codes=AUTOMATABLE):
    rng = random.Random(seed)
    det = {c: [0, 0] for c in codes}         # detected, trials
    cooccur = defaultdict(Counter)
    fp_clean = 0
    for c in built["cases"]:
        clean = sb.score_narrative(c["narrative"], c["case"], c["ser"], mode=mode)
        if clean["errors"]:
            fp_clean += 1
        for code in codes:
            mut = mutate(c["narrative"], code, rng)
            if mut is None:
                continue
            r = sb.score_narrative(mut[0], c["case"], c["ser"], mode=mode)
            det[code][1] += 1
            flagged = set(r["errors"])
            target = "H2" if code == "CH" else code
            if target in flagged:
                det[code][0] += 1
            cooccur[code].update(flagged)
    out = {}
    for code in codes:
        k, n = det[code]
        out[code] = {"detected": k, "n": n, "rate": k / n if n else None,
                     "ci": cp_interval(k, n) if n else None}
    return {"per_code": out, "fp_clean": fp_clean, "n_clean": len(built["cases"]),
            "fp_ci": cp_interval(fp_clean, len(built["cases"])),
            "cooccurrence": {k: dict(v) for k, v in cooccur.items()}}


def coupling_by_typology(built, mode="BASE", seed=99):
    rng = random.Random(seed)
    out = defaultdict(lambda: [0, 0])
    for c in built["cases"]:
        mut = mutate(c["narrative"], "O1", rng)
        if mut is None:
            continue
        r = sb.score_narrative(mut[0], c["case"], c["ser"], mode=mode)
        typ = c["case"]["typology"]
        out[typ][1] += 1
        if "H2" in r["errors"]:
            out[typ][0] += 1
    return {t: {"h2_co": k, "n": n, "rate": k / n if n else None}
            for t, (k, n) in out.items()}


def wrong_total_study(built, seed=4242, n_rep=20):
    """Is a WRONG stated total still refused, now that several reference totals are accepted?
    amount: the total moves by INR 1-10,000; count: the count is off by one; one_left_out: amount and
    count are those of the pattern without one random transaction (true of the evidence only by chance)."""
    rng = random.Random(seed)
    out = {k: [0, 0] for k in ("amount", "count", "one_left_out")}
    for c in built["cases"]:
        for k in c["case"]["K"]:
            if k[0] != "AGG" or k[1] == "AGG_TXAMT":
                continue
            kind, acct, total, cnt = k[1:]
            side = "dst" if kind == "AGG_TOTAL_IN" else "src"
            legs = [t for t in c["case"]["pattern_txs"] if getattr(t, side) == acct]
            base = [x for x in sb.extract_rule(c["narrative"]) if x[0] != kind]
            for _ in range(n_rep):
                bad = {"amount": (total + rng.choice((-1, 1)) * rng.randrange(1, 10_001), cnt),
                       "count": (total, cnt + rng.choice((-1, 1))),
                       "one_left_out": (total - rng.choice(legs).amount, cnt - 1)}
                for name, (amt, n) in bad.items():
                    r = sb.score_narrative("", c["case"], c["ser"], claims=base + [(kind, acct, sb.minor(amt), n)])
                    out[name][1] += 1
                    out[name][0] += "H2" in r["errors"]
    return {k: {"refused": v[0], "n": v[1]} for k, v in out.items()}


# ----------------------------------------------------------------------------
# V3: multi-error injection (k co-occurring distinct codes)
# ----------------------------------------------------------------------------

def multi_error_study(built, ks=(2, 3, 4), mode="BASE", seed=777):
    rng = random.Random(seed)
    res = {}
    for k in ks:
        per_code = {c: [0, 0] for c in AUTOMATABLE}
        exact = [0, 0]
        for c in built["cases"]:
            codes = rng.sample(AUTOMATABLE, k)
            text, used = c["narrative"], set()
            ok = True
            # apply O1 last so deletions don't invalidate other target sentences
            for code in sorted(codes, key=lambda x: x == "O1"):
                mut = mutate(text, code, rng, used_idx=used)
                if mut is None:
                    ok = False
                    break
                text, idx = mut
                used.add(idx)
                if code == "O1":
                    used = {j - 1 if j > idx else j for j in used}
            if not ok:
                continue
            r = sb.score_narrative(text, c["case"], c["ser"], mode=mode)
            flagged = set(r["errors"])
            exact[1] += 1
            if set(codes) <= flagged:
                exact[0] += 1
            for code in codes:
                per_code[code][1] += 1
                if code in flagged:
                    per_code[code][0] += 1
        res[k] = {"all_codes_flagged": {"k": exact[0], "n": exact[1],
                                        "rate": exact[0] / exact[1] if exact[1] else None},
                  "per_code": {c: {"k": v[0], "n": v[1],
                                   "rate": v[0] / v[1] if v[1] else None}
                               for c, v in per_code.items() if v[1]}}
    return res


# ----------------------------------------------------------------------------
# V4: surface-form (paraphrase) robustness of the rule extractor
# ----------------------------------------------------------------------------

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


def p_date_words(t):
    def f(m):
        d = dt.date.fromisoformat(m.group(0))
        return f"{d.day} {MONTHS[d.month - 1]} {d.year}"
    return re.sub(r"\d{4}-\d{2}-\d{2}", f, t)


def p_indian_grouping(t):
    def f(m):
        s = m.group(1).replace(",", "")
        if len(s) <= 3:
            return "INR " + s
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        return "INR " + ",".join(parts + [tail])
    return re.sub(r"INR ([\d,]+)", f, t)


def p_passive(t):
    return sb.RE_TX.sub(
        lambda m: (f"On {m.group(1)}, INR {m.group(3)} was transferred from "
                   f"{m.group(2)} to {m.group(4)} via {m.group(5)} ({m.group(6)})."), t)


def p_actor_first(t):
    return sb.RE_TX.sub(
        lambda m: (f"{m.group(2)} transferred INR {m.group(3)} to {m.group(4)} "
                   f"on {m.group(1)} via {m.group(5)} ({m.group(6)})."), t)


def p_merge_pairs(t):
    ms = list(sb.RE_TX.finditer(t))
    out, i, cursor = [], 0, 0
    while i < len(ms):
        if i + 1 < len(ms):
            a, b = ms[i], ms[i + 1]
            merged = (f"On {a.group(1)}, {a.group(2)} transferred INR {a.group(3)} to "
                      f"{a.group(4)} via {a.group(5)} ({a.group(6)}); subsequently, on "
                      f"{b.group(1)}, {b.group(2)} moved INR {b.group(3)} to "
                      f"{b.group(4)} via {b.group(5)} ({b.group(6)}).")
            out.append(t[cursor:a.span()[0]] + merged)
            cursor = b.span()[1]
            i += 2
        else:
            out.append(t[cursor:ms[i].span()[1]])
            cursor = ms[i].span()[1]
            i += 1
    out.append(t[cursor:])
    return "".join(out)


PARAPHRASES = {"P1 date-words": p_date_words, "P2 indian-grouping": p_indian_grouping,
               "P3 passive-voice": p_passive, "P4 actor-first": p_actor_first,
               "P5 merged-sentences": p_merge_pairs}


def paraphrase_study(built):
    res = {}
    for name, fn in PARAPHRASES.items():
        tp = fn_ = 0
        for c in built["cases"]:
            text = fn(c["narrative"])
            got = Counter(sb.extract_rule(text))
            want = Counter(c["manifest"])
            inter = sum((got & want).values())
            tp += inter
            fn_ += sum(want.values()) - inter
        rec = tp / (tp + fn_) if tp + fn_ else 1.0
        res[name] = {"recall": rec, "claims": tp + fn_}
    return res


# ----------------------------------------------------------------------------
# V5: blind-spot closure demos (channel; same-day ordering)
# ----------------------------------------------------------------------------

def blind_spot_study(built, seed=555):
    rng = random.Random(seed)
    ch = {"BASE": [0, 0], "EXT": [0, 0]}
    for c in built["cases"]:
        mut = mutate(c["narrative"], "CH", rng)
        if mut is None:
            continue
        for mode in ("BASE", "EXT"):
            r = sb.score_narrative(mut[0], c["case"], c["ser"], mode=mode)
            ch[mode][1] += 1
            if "H2" in r["errors"]:
                ch[mode][0] += 1
    order = {"BASE": [0, 0], "EXT": [0, 0]}
    for c in built["cases"]:
        if c["case"]["typology"] not in ("layered_chain",):
            continue
        text = swap_same_day_pair(c["narrative"])
        if text is None:
            continue
        for mode in ("BASE", "EXT"):
            r = sb.score_narrative(text, c["case"], c["ser"], mode=mode)
            order[mode][1] += 1
            if "H3" in r["errors"]:
                order[mode][0] += 1
    fp_ext = 0
    for c in built["cases"]:
        r = sb.score_narrative(c["narrative"], c["case"], c["ser"], mode="EXT")
        if r["errors"]:
            fp_ext += 1
    return {"channel": {m: {"k": v[0], "n": v[1]} for m, v in ch.items()},
            "same_day_order": {m: {"k": v[0], "n": v[1]} for m, v in order.items()},
            "ext_fp_clean": fp_ext, "n_clean": len(built["cases"])}


def unscored_study(built):
    """False statements for which there is no claim type: the bank and the state of the focal account, and numbers of accounts
    or transfers given without a total. In how many narratives do they pass both settings unseen (GP = ER = 1, no flag)?"""
    out = defaultdict(lambda: {"unseen": 0, "n": 0})
    for c in built["cases"]:
        text, nodes = c["narrative"], {n["account_id"]: n for n in c["ser"]["nodes"]}
        focal, edits = nodes[c["ser"]["focal_account"]], {}
        for k in ("institution", "jurisdiction"):
            other = next((x for x in sorted({n[k] for n in nodes.values()}) if x != focal[k]), None)
            edits[k] = text.replace(focal[k], other, 1) if other else text
        for k, rx in (("number_of_accounts", r"\b(\d+) (?:distinct counterparty|intermediary|downstream) accounts"),
                      ("number_of_transfers", r"full sequence of (\d+) transfers")):
            m = re.search(rx, text)
            edits[k] = f"{text[:m.start(1)]}{int(m.group(1)) + 3}{text[m.end(1):]}" if m else text
        for k, new in edits.items():
            if new != text:
                R = [sb.score_narrative(new, c["case"], c["ser"], mode=m) for m in ("BASE", "EXT")]
                out[k]["n"] += 1
                out[k]["unseen"] += all(r["GP"] == r["ER"] == 1 and not r["errors"] for r in R)
    return dict(out)


# ----------------------------------------------------------------------------
# V6/V7: multi-seed robustness + background base rates
# ----------------------------------------------------------------------------

def seed_summary(built):
    env = built["env"]
    inj_tx = sum(len(c["pattern_txs"]) for c in env["injected"])
    cand_typ = Counter(c["typology"] for c in built["cands"])
    bg_typ = Counter(c["typology"] for c in built["cands_bg"])
    conf_typ = Counter(c["typology"] for c in built["confirmed"])
    # benchmark stats
    stats_typ = defaultdict(lambda: defaultdict(list))
    for c in built["cases"]:
        t = c["case"]["typology"]
        stats_typ[t]["V"].append(len(c["ser"]["nodes"]))
        stats_typ[t]["E"].append(len(c["ser"]["transactions"]))
        stats_typ[t]["K"].append(len(c["case"]["K"]))
        w = c["case"]["window"]
        stats_typ[t]["win"].append((w[1] - w[0]).days + 1)
        stats_typ[t]["words"].append(len(c["narrative"].split()))
    bench = {t: {k: float(np.mean(v)) for k, v in d.items()}
             for t, d in stats_typ.items()}
    return {"seed": env["seed"], "n_background": env["n_background"],
            "n_injected_tx": inj_tx, "n_total_tx": len(env["txs"]),
            "candidates_full": dict(cand_typ), "candidates_bg_only": dict(bg_typ),
            "confirmed": dict(conf_typ),
            "recall": {t: conf_typ.get(t, 0) / sb.CASES_PER_TYPOLOGY
                       for t in sb.TYPOLOGIES},
            "bench_stats": bench}


# ----------------------------------------------------------------------------
# V8: power analysis for the pre-specified hypotheses
# ----------------------------------------------------------------------------

def power_wilcoxon_gp(n_cases=150, deltas=(0.005, 0.01, 0.02, 0.03, 0.05),
                      alpha=0.0125, n_sim=2000, seed=2026):
    """Paired Wilcoxon on per-case GP between two arms differing by delta in
    per-claim error probability. Claim counts ~ N(44, 8); shared per-case
    difficulty. alpha=0.05/4 = Holm worst case over the four hypotheses."""
    rng = np.random.default_rng(seed)
    out = {}
    for d in deltas:
        rej = 0
        for _ in range(n_sim):
            nc = np.clip(rng.normal(44, 8, n_cases).round(), 15, 90).astype(int)
            diff = rng.normal(0, 0.02, n_cases)               # case difficulty
            pa = np.clip(0.05 + diff, 0.001, 0.6)
            pb = np.clip(0.05 + d + diff, 0.001, 0.6)
            gpa = 1 - rng.binomial(nc, pa) / nc
            gpb = 1 - rng.binomial(nc, pb) / nc
            x = gpa - gpb
            x = x[x != 0]
            if len(x) < 10:
                continue
            p = stats.wilcoxon(x, alternative="two-sided").pvalue
            rej += p < alpha
        out[d] = rej / n_sim
    return out


def power_timing(n=15, alpha=0.05, target=0.80):
    """Within-subject paired t on log-times: minimal detectable effect size dz
    at 80% power, and n required for dz=0.5."""
    def power_at(dz, n):
        df = n - 1
        nc = dz * np.sqrt(n)
        tcrit = stats.t.ppf(1 - alpha / 2, df)
        return 1 - stats.nct.cdf(tcrit, df, nc) + stats.nct.cdf(-tcrit, df, nc)
    lo, hi = 0.05, 3.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if power_at(mid, n) < target:
            lo = mid
        else:
            hi = mid
    mdes = (lo + hi) / 2
    n_needed, nn = None, 5
    while nn < 500:
        if power_at(0.5, nn) >= target:
            n_needed = nn
            break
        nn += 1
    return {"n": n, "mdes_dz": mdes, "n_for_dz_0.5": n_needed}
