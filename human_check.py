"""human_check.py -- human check of the claim extractor and the direct check (Section 7.2).

make   python3 human_check.py make              writes rating_A.xlsx and rating_B.xlsx (same 150 rows)
score  python3 human_check.py score A.xlsx B.xlsx   agreement of the raters with each other and with the code

150 claims from the 30 sampled arm G narratives, five per narrative: up to two that the code says contradict the
evidence, the rest at random among those it says agree. Raters are not told which are which.
Needs openpyxl.
"""
import collections
import random
import re
import sys

import audit_extraction as a
import runner_models as rm
import strbench as sb

SEED = 20261227


def sample():
    x = a.load("extract_sonnet_30.json")
    ev = {e["case_id"]: e for e in a.load("bench_seed7_evidence.json")}
    G = {g["case_id"]: g["narrative"] for g in a.load("arm_G_150_gen.json")}
    rng, rows, key = random.Random(SEED), [], []
    for c in x["sample"]:
        tx, text, cand = {t["tx_id"]: t for t in ev[c]["transactions"]}, G[c], {}
        for q in x["arm_G"][c]:
            try:
                k = rm._to_tuple(q)
            except (KeyError, IndexError, TypeError, ValueError):
                continue
            t = tx.get(k[3] if k[0] == "REL" else k[1])
            if k[0] not in ("VALUE", "TEMPORAL", "REL") or not a.well_typed(k) or t is None or t["tx_id"] not in text:
                continue
            ok = {"VALUE": lambda: sb.minor(t["amount"]) == k[2], "TEMPORAL": lambda: t["timestamp"][:10] == k[2],
                  "REL": lambda: (k[1], k[2]) == (t["src"], t["dst"])}[k[0]]()
            cand[k] = (ok, t)
        bad, good = ([k for k, v in cand.items() if v[0] is w] for w in (False, True))
        rng.shuffle(bad)
        rng.shuffle(good)
        pick = bad[:2] + good[:5 - len(bad[:2])]
        rng.shuffle(pick)
        for k in pick:
            ok, t = cand[k]
            i = text.find(t["tx_id"])
            st = max([0] + [m.end() for m in re.finditer(r"(?<=[.:])\s+(?=[A-Z\-*0-9])|\n+", text[:max(0, i - 250)])])
            m = re.compile(r"(?<=[.])\s+(?=[A-Z\-*])|\n").search(text, i + 9)
            en = m.start() if m else len(text)
            excerpt = re.sub(r"\s+", " ", ("... " if st else "") + text[st:en] + (" ..." if en < len(text) else ""))
            claim = {"VALUE": lambda: f"{t['tx_id']} was for INR {k[2] / 100:,.2f}",
                     "TEMPORAL": lambda: f"{t['tx_id']} took place on {k[2]}",
                     "REL": lambda: f"In {t['tx_id']}, {k[1]} paid {k[2]}"}[k[0]]()
            rec = f"{t['timestamp'][:10]}: {t['src']} paid {t['dst']}, INR {t['amount']:,.2f}"
            rows.append([len(rows) + 1, c, ev[c]["focal_account"], excerpt, claim, rec])
            key.append((k[0], ok))
    return rows, key


def make():
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    rows, _ = sample()
    F = lambda **k: Font(name="Arial", size=k.pop("size", 10), **k)
    yellow, head = PatternFill("solid", fgColor="FFFF99"), PatternFill("solid", fgColor="1F3864")
    wrap = Alignment(wrap_text=True, vertical="top")
    for who in "AB":
        wb = Workbook()
        ws = wb.active
        ws.title = "Instructions"
        lines = [("Human check: does the claim match the text, and does it match the evidence?", True),
                 (f"You are rater {who}. Fill in only the yellow cells on the sheet Rating. Work alone and do not compare answers until both files are done.", False),
                 ("", False),
                 ("Question 1. Does the excerpt say this?  Compare column E (claim) with column D (excerpt).", True),
                 ("yes = the excerpt states it, even if it is false.  no = the excerpt says something else.  unclear = the wording can be read both ways.", False),
                 ("\"The focal account\", \"the account\" and \"it\" usually mean the account in column C.  \"The same day\" refers to the last date given.", False),
                 ("", False),
                 ("Question 2. Is the claim true?  Compare column E (claim) with column F (evidence). The evidence is always right.", True),
                 ("yes = the claim agrees with the evidence.  no = it does not. Amounts must match to the paisa.", False),
                 ("", False),
                 ("Example (not part of the 150 rows)", True),
                 ("Excerpt: On 2025-08-19 the account received INR 56,849 from ACC21420815 (TX0160544).", False),
                 ("Claim: TX0160544 took place on 2025-08-20.   Evidence: 2025-08-19: ACC21420815 paid ACC42665365, INR 56,849.00.", False),
                 ("Answers: question 1 = no, question 2 = no.", False),
                 ("", False),
                 ("Name of rater:", True), ("Date finished:", True), ("Rows answered:", True)]
        for i, (t, b) in enumerate(lines, 1):
            ws.cell(i, 1, t).font = F(bold=b, size=13 if i == 1 else 10)
            ws.cell(i, 1).alignment = wrap
        n = len(lines)
        ws.cell(n - 2, 2).fill = ws.cell(n - 1, 2).fill = yellow
        ws.cell(n, 2, "=SUMPRODUCT((Rating!G2:G151<>\"\")*(Rating!H2:H151<>\"\"))&\" of 150\"").font = F()
        ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 110, 26
        wr = wb.create_sheet("Rating")
        for j, (h, w) in enumerate((("Row", 6), ("Case", 10), ("Focal account", 14), ("Excerpt from the narrative", 78), ("Claim", 34),
                                    ("Evidence", 36), ("1. Does the excerpt say this?", 14), ("2. Is the claim true?", 12), ("Comment (optional)", 28)), 1):
            c = wr.cell(1, j, h)
            c.font, c.fill, c.alignment = F(bold=True, color="FFFFFF"), head, Alignment(wrap_text=True, vertical="center")
            wr.column_dimensions["ABCDEFGHI"[j - 1]].width = w
        for i, r in enumerate(rows, 2):
            for j, v in enumerate(r, 1):
                c = wr.cell(i, j, v)
                c.font, c.alignment = F(), wrap
            for j in (7, 8, 9):
                c = wr.cell(i, j)
                c.fill, c.font, c.alignment = yellow, F(), wrap
            wr.row_dimensions[i].height = max(42, 13.5 * -(-len(r[3]) // 82) + 6)
        for col, opts in (("G", "yes,no,unclear"), ("H", "yes,no")):
            dv = DataValidation(type="list", formula1=f'"{opts}"', allow_blank=True, showErrorMessage=True)
            wr.add_data_validation(dv)
            dv.add(f"{col}2:{col}{len(rows) + 1}")
        wr.freeze_panes = "E2"
        wr.auto_filter.ref = f"A1:I{len(rows) + 1}"
        wr.page_setup.orientation, wr.page_setup.fitToWidth, wr.page_setup.fitToHeight = "landscape", 1, 0
        wr.sheet_properties.pageSetUpPr.fitToPage = True
        wr.print_title_rows = "1:1"
        wb.save(f"rating_{who}.xlsx")
    print(len(rows), "rows per file")


def population():
    """How many amount, date and transfer claims in the 30 narratives agree with the evidence, and how many do not."""
    x, n = a.load("extract_sonnet_30.json"), {True: 0, False: 0}
    ev = {e["case_id"]: e for e in a.load("bench_seed7_evidence.json")}
    for c in x["sample"]:
        tx, seen = {t["tx_id"]: t for t in ev[c]["transactions"]}, set()
        for q in x["arm_G"][c]:
            try:
                k = rm._to_tuple(q)
            except (KeyError, IndexError, TypeError, ValueError):
                continue
            t = tx.get(k[3] if k[0] == "REL" else k[1])
            if k[0] in ("VALUE", "TEMPORAL", "REL") and a.well_typed(k) and t is not None and k not in seen:
                seen.add(k)
                n[{"VALUE": lambda: sb.minor(t["amount"]) == k[2], "TEMPORAL": lambda: t["timestamp"][:10] == k[2],
                   "REL": lambda: (k[1], k[2]) == (t["src"], t["dst"])}[k[0]]()] += 1
    return n


def kappa(x, y):
    n, cx, cy = len(x), collections.Counter(x), collections.Counter(y)
    po, pe = sum(p == q for p, q in zip(x, y)) / n, sum(cx[k] * cy[k] for k in cx) / n ** 2
    return po, (po - pe) / (1 - pe) if pe < 1 else float("nan")


def score(paths):
    from openpyxl import load_workbook
    rows, key = sample()
    N = population()
    R = []
    for p in paths:
        ws = load_workbook(p, data_only=True)["Rating"]
        got = [[str(ws.cell(i, j).value or "").strip().lower() for j in (7, 8)] for i in range(2, len(rows) + 2)]
        assert [ws.cell(i, 5).value for i in range(2, len(rows) + 2)] == [r[4] for r in rows], p + ": rows were moved or edited"
        print(p, "answered:", sum(all(g) for g in got), "of", len(rows))
        R.append(got)
    for q, name in enumerate(("1 excerpt says this", "2 claim is true")):
        both = [i for i in range(len(rows)) if all(r[i][q] for r in R)]
        if len(R) == 2 and both:
            print(name, "raters agree %.3f, kappa %.3f on %d rows" % (*kappa(*([r[i][q] for i in both] for r in R)), len(both)))
        for p, r in zip(paths, R):
            v = [(r[i][q], key[i]) for i in range(len(rows)) if r[i][q]]
            if q == 0:
                print("  ", p, "extraction right (rater says yes): %d of %d" % (sum(x == "yes" for x, _ in v), len(v)))
                # claims that contradict the evidence are oversampled: weight both groups by their share of all claims
                w = {ok: N[ok] / sum(N.values()) for ok in N}
                g = {ok: [x == "yes" for x, k in v if k[1] is ok] for ok in N}
                if all(g.values()):
                    print("      weighted to all claims of these types: %.3f" % sum(w[o] * sum(g[o]) / len(g[o]) for o in g))
            else:
                print("  ", p, "same verdict as the code: %d of %d" % (sum((x == "yes") == k[1] for x, k in v), len(v)))


if __name__ == "__main__":
    make() if sys.argv[1] == "make" else score(sys.argv[2:])
