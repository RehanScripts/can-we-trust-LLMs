"""Runner for LLM narrators and the LLM claim extractor.

Endpoint-agnostic: any OpenAI-/Anthropic-style chat endpoint works.

Usage:
  export STRB_URL="https://api.example.com/v1/chat/completions"
  export STRB_KEY="..."
  export STRB_MODEL="gemma-2-9b-it"
  python3 runner_models.py generate results/bench_seed7_evidence.json out_gen.json
  python3 runner_models.py extract  out_gen.json out_claims.json
  python3 runner_models.py score    out_claims.json results/bench_seed7_evidence.json \
                                    results/bench_seed7_groundtruth.json out_scores.json

The prompts are those of Appendices A and B. Smoke-test on a few cases and read the output before a scored run.
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

import strbench as sb

GEN_PROMPT = """You are drafting the narrative section of a suspicious \
transaction report for a financial-intelligence reviewer.

Evidence (JSON): a case subgraph with a focal account, node table, transaction \
table, detector typology, and active window.

Write a narrative of 150-400 words that:
1. States the focal account and its institution.
2. Describes the suspicious pattern consistent with the detector typology.
3. Cites every transaction you mention by its transaction identifier (TXnnnnnnn).
4. States dates as YYYY-MM-DD, amounts in INR, and the active window.
5. Uses ONLY facts present in the evidence JSON. Do not invent accounts, \
amounts, dates, channels, or relationships. Do not speculate beyond one \
sentence noting consistency with the assigned typology.

Evidence:
"""

# The same prompt with the instructions 1 to 5 tested in Section 8.7. "totals" names every kind of fact in K(G), "all" also the
# details that K(G) does not contain: channel and banks.
EXTRA = {"complete": "6. Covers the whole pattern: cite every transaction that is part of the suspicious pattern, leaving none out.",
         "reworded": "6. Is complete: a reviewer who reads only the narrative must find in it each transfer that makes up the pattern, with its identifier.",
         "both": "6. Covers the whole pattern: cite every transaction that is part of the suspicious pattern and name both of its accounts, leaving none out.",
         "totals": "6. Covers the whole pattern: cite every transaction that is part of the suspicious pattern and name both of its accounts, leaving none out. "
                   "For each account that sends or receives more than one of these transactions, state their number and their total amount.",
         "all": "6. Covers the whole pattern: cite every transaction that is part of the suspicious pattern, leaving none out, each with its date, "
                "its amount, its payment channel and both of its accounts with their banks. "
                "For each account that sends or receives more than one of these transactions, state their number and their total amount."}
GEN_PROMPTS = {"default": GEN_PROMPT, **{k: GEN_PROMPT.replace("\n\nEvidence:\n", "\n" + v + "\n\nEvidence:\n") for k, v in EXTRA.items()}}

EXTRACT_PROMPT = """You are a claim extractor for suspicious-transaction-report \
narratives. Read the narrative excerpt and output ONLY a JSON array of claims, \
no prose, no markdown. Each claim is an object:
  {"type": T, "args": [...]}
with T one of:
  ENTITY [account_id]                    - an account is mentioned
  INST [institution_name]               - an institution is mentioned
  VALUE [tx_id, amount_rupees]          - a transaction amount, as a plain \
number of rupees exactly as stated in the text (e.g. "INR 84,565" -> 84565; \
"INR 1,254.55" -> 1254.55). Do NOT convert to paise.
  TEMPORAL [tx_id, "YYYY-MM-DD"]        - a transaction date
  REL [src_account, dst_account, tx_id] - a directed transfer
  CHANNEL [tx_id, channel]              - a payment channel for a transaction; \
only emit this claim if the text actually states a channel
  ORDER [tx_id_a, tx_id_b]              - text explicitly asserts a occurred \
before b; do not emit this for items merely listed together
  AGG_TXAMT [tx_id, amount_rupees]      - restated amount of one transaction, \
same units as VALUE
  AGG_TOTAL_IN [account_id, amount_rupees, count]
  AGG_TOTAL_OUT [account_id, amount_rupees, count]
  WINDOW ["YYYY-MM-DD", "YYYY-MM-DD"]   - the stated active window
  INFER [typology_string]               - a typology/inference statement
All amount args must be plain JSON numbers (int or float), never quoted strings.
Extract every claim the excerpt commits to; do not add claims it does not make.

Narrative excerpt:
"""


def call_llm(prompt, max_tokens=900, temperature=0.0):
    url = os.environ["STRB_URL"]
    key = os.environ.get("STRB_KEY", "")
    model = os.environ["STRB_MODEL"]
    body = {"model": model, "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}]}
    if "anthropic" in url:
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01",
                   "content-type": "application/json"}
    else:
        headers = {"Authorization": f"Bearer {key}",
                   "content-type": "application/json"}
    # Some providers front their API with bot-fingerprint filtering (e.g.
    # Cloudflare) that blocks urllib's default "Python-urllib/x.y" UA.
    headers["User-Agent"] = "curl/8.7.1"
    req = urllib.request.Request(url, json.dumps(body).encode(), headers)
    max_attempts = 20
    for attempt in range(max_attempts):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                out = json.load(r)
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == max_attempts - 1:
                raise
            wait = e.headers.get("Retry-After") or e.headers.get("x-ratelimit-reset-tokens", "").rstrip("s")
            wait = float(wait) if wait else 10.0
            wait = min(wait, 60.0) + 1.0
            print(f"  ! 429 rate limited, waiting {wait:.1f}s "
                  f"(attempt {attempt+1}/{max_attempts})", flush=True)
            time.sleep(wait)
    if "content" in out:                       # anthropic
        return "".join(b.get("text", "") for b in out["content"])
    return out["choices"][0]["message"]["content"]


def cmd_generate(evidence_path, out_path):
    cases = json.load(open(evidence_path))
    outs = json.load(open(out_path)) if os.path.exists(out_path) else []
    done = {o["case_id"] for o in outs}
    remaining = [ev for ev in cases if ev["case_id"] not in done]
    if done:
        print(f"resuming: {len(done)}/{len(cases)} already done, "
              f"{len(remaining)} remaining", flush=True)
    for i, ev in enumerate(remaining):
        prompt = GEN_PROMPT + json.dumps(ev, separators=(",", ":"))
        txt = call_llm(prompt, max_tokens=900)
        outs.append({"case_id": ev["case_id"], "narrative": txt})
        print(f"[{len(outs)}/{len(cases)}] {ev['case_id']} ok", flush=True)
        time.sleep(0.3)
        json.dump(outs, open(out_path, "w"), indent=1)


def _chunks(narrative, n=10):
    # Split on sentence-ending periods AND newlines, so bulleted/list-style
    # narratives (no terminal periods per line) still get split into small
    # units instead of collapsing into one oversized chunk.
    units = []
    for line in narrative.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        units.extend(s for s in re.split(r"(?<=\.)\s+", line) if s)
    for i in range(0, len(units), n):
        yield " ".join(units[i:i + n])


def cmd_extract(gen_path, out_path):
    gens = json.load(open(gen_path))
    outs = json.load(open(out_path)) if os.path.exists(out_path) else []
    done = {o["case_id"] for o in outs}
    remaining = [g for g in gens if g["case_id"] not in done]
    if done:
        print(f"resuming: {len(done)}/{len(gens)} already done, "
              f"{len(remaining)} remaining", flush=True)
    for g in remaining:
        claims = []
        for ch in _chunks(g["narrative"]):
            raw = call_llm(EXTRACT_PROMPT + ch, max_tokens=2500)
            raw = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
            try:
                claims += json.loads(raw)
            except json.JSONDecodeError:
                print(f"  ! JSON parse failure in {g['case_id']}; chunk skipped "
                      f"(record for the human audit)", flush=True)
        outs.append({"case_id": g["case_id"], "claims": claims})
        print(f"[{len(outs)}/{len(gens)}] {g['case_id']}: {len(claims)} claims", flush=True)
        json.dump(outs, open(out_path, "w"), indent=1)


def _rupees_to_paise(x):
    # The extraction prompt asks for plain rupee amounts (see EXTRACT_PROMPT);
    # the scorer's ground truth is in paise (strbench.minor()). Models do not
    # reliably self-convert, so normalize here rather than trust the model to
    # emit already-scaled minor units.
    return int(round(float(x) * 100))


_ARITY = {"ENTITY": 1, "INST": 1, "VALUE": 2, "TEMPORAL": 2, "REL": 3,
          "CHANNEL": 2, "ORDER": 2, "AGG_TXAMT": 2, "AGG_TOTAL_IN": 3,
          "AGG_TOTAL_OUT": 3, "WINDOW": 2, "INFER": 1}


def _to_tuple(c):
    t, a = c["type"], list(c["args"])
    want = _ARITY.get(t)
    if want is None:
        raise ValueError(f"unknown claim type {t!r}")
    if len(a) != want:
        raise ValueError(f"{t} expects {want} args, got {len(a)}: {a!r}")
    if t in ("VALUE", "AGG_TXAMT"):
        a = [a[0], _rupees_to_paise(a[1])]
    if t in ("AGG_TOTAL_IN", "AGG_TOTAL_OUT"):
        a = [a[0], _rupees_to_paise(a[1]), int(a[2])]
    return tuple([t] + a)


def cmd_score(claims_path, evidence_path, gt_path, out_path, mode="EXT"):
    claims_all = {c["case_id"]: c["claims"] for c in json.load(open(claims_path))}
    ev_all = {e["case_id"]: e for e in json.load(open(evidence_path))}
    gt_all = {g["case_id"]: g for g in json.load(open(gt_path))}
    rows = []
    n_skipped_total = 0
    for cid, ev in ev_all.items():
        gt = gt_all[cid]
        case = {"K": [tuple(k) for k in gt["K"]], "focal": ev["focal_account"],
                "counterparties": gt["counterparties"]}
        claims, n_skipped = [], 0
        for c in claims_all.get(cid, []):
            try:
                claims.append(_to_tuple(c))
            except (KeyError, IndexError, TypeError, ValueError) as e:
                n_skipped += 1
                print(f"  ! malformed claim in {cid} skipped ({e}): {c}", flush=True)
        n_skipped_total += n_skipped
        r = sb.score_narrative("", case, ev, mode=mode, claims=claims)
        rows.append({"case_id": cid, "GP": r["GP"], "ER": r["ER"],
                     "GF1": r["GF1"], "errors": r["errors"],
                     "n_checkable": r["n_checkable"], "n_claims_skipped": n_skipped})
    gps = [r["GP"] for r in rows if r["GP"] is not None]
    ers = [r["ER"] for r in rows]
    summary = {"n": len(rows),
               "GP_mean": sum(gps) / len(gps) if gps else None,
               "ER_mean": sum(ers) / len(ers),
               "n_claims_skipped_total": n_skipped_total}
    json.dump({"summary": summary, "cases": rows}, open(out_path, "w"), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    if cmd == "generate":
        cmd_generate(sys.argv[2], sys.argv[3])
    elif cmd == "extract":
        cmd_extract(sys.argv[2], sys.argv[3])
    elif cmd == "score":
        cmd_score(*sys.argv[2:6])
    else:
        print(__doc__)
