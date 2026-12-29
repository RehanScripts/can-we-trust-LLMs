"""logged_run.py -- fully logged runs of open-weights models on the unmarked cases, through Ollama.

    python3 logged_run.py make-data data.json                       (collects cases and prompts from this repository)
    python3 logged_run.py run data.json OUT http://127.0.0.1:11434  (several servers: separate them by commas)

Each call becomes one line in OUT/raw/: time, model, digest, options, full prompt and its hash, raw reply, stop reason and
token counts. OUT/manifest.json holds versions, model details and the hashes of data and prompts. A run that was stopped
continues where it was when it is started again with the same OUT. One worker per server; the tasks are done in the order
of BLOCKS, so the most important ones are finished first if time runs out (MAX_HOURS, default 11). If a model falls into
a loop, the server ends the call without a reply; such a call is logged as failed and not repeated.
"""
import collections
import datetime
import hashlib
import json
import os
import platform
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
import zipfile

MODELS = {"llama": "llama3.1:8b", "gemma": "gemma4:12b", "qwen": "qwen3.5:9b", "ministral": "ministral-3:8b"}
HARD = [("gen", "hard", "default"), ("gen", "hard", "all"), ("gen", "hard", "complete")]           # prompts: see runner_models.py
BLOCKS = [("llama", HARD + [("ext", "llama30", "free"), ("ext", "llama30", "schema")]),
          ("gemma", HARD), ("qwen", HARD), ("ministral", HARD),
          ("gemma", [("ext", "llama30", "schema"), ("ext", "llama30", "free")]),
          ("qwen", [("ext", "llama30", "schema"), ("ext", "llama30", "free")]),
          ("llama", [("gen", "ordinary", "default"), ("ext", "own", "free"), ("gen", "ordinary", "all"), ("ext", "own", "schema")])]
NUM_CTX, GEN_MAX, EXT_MAX, SEED = 20480, 2500, 4000, 7
MAX_CASES = int(os.environ.get("N_CASES", "0"))
DEADLINE = float(os.environ.get("START", time.time())) + 3600 * float(os.environ.get("MAX_HOURS", "11"))
if os.environ.get("TEST_MODEL"):                                                   # for a trial run with one small model
    MODELS = {k: os.environ["TEST_MODEL"] for k in MODELS}
TEST_OPTIONS = json.loads(os.environ.get("TEST_OPTIONS", "{}"))
LOOP = "repeat limit"                                                              # wording of the server's error

# The twelve claim types as a JSON schema: the right number of slots, each with a value of the right kind.
ACC, TX, DAY = ({"type": "string", "pattern": p} for p in ("^ACC[0-9]{8}$", "^TX[0-9]{7}$", "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"))
NUM, INT, TEXT = {"type": "number"}, {"type": "integer"}, {"type": "string", "minLength": 1, "maxLength": 80}
WAY = {"type": "string", "enum": ["UPI", "IMPS", "NEFT", "RTGS", "INTRA"]}
SLOTS = {"ENTITY": [ACC], "INST": [TEXT], "VALUE": [TX, NUM], "TEMPORAL": [TX, DAY], "REL": [ACC, ACC, TX], "CHANNEL": [TX, WAY],
         "ORDER": [TX, TX], "AGG_TXAMT": [TX, NUM], "AGG_TOTAL_IN": [ACC, NUM, INT], "AGG_TOTAL_OUT": [ACC, NUM, INT],
         "WINDOW": [DAY, DAY], "INFER": [TEXT]}
SCHEMA = {"type": "array", "items": {"anyOf": [
    {"type": "object", "required": ["type", "args"], "additionalProperties": False, "properties": {
        "type": {"const": t}, "args": {"type": "array", "prefixItems": s, "minItems": len(s), "maxItems": len(s)}}} for t, s in SLOTS.items()]}}


class OutOfTime(Exception):
    pass


LOCK = threading.Lock()
now = lambda: datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
sha = lambda b: hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def say(*x):
    with LOCK:
        print(f"[{now()[11:19]}]", *x, flush=True)


def dump(obj, path):
    tmp = f"{path}.{threading.get_ident()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def api(host, path, body=None, timeout=1800):
    req = urllib.request.Request(host + path, None if body is None else json.dumps(body).encode(), {"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode(errors='replace')[:500]}") from None


def shell(cmd):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception as e:
        return repr(e)


def make_data(path):
    import random                                                                  # only here is the repository needed
    import runner_models as rm
    res = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
    load = lambda n: json.load(open(os.path.join(res, n), encoding="utf-8"))
    ev = {s: load(f"unmarked_{s}_evidence.json") for s in ("hard", "ordinary")}
    for s in ev:                                                                   # a random order, so that a partial run is still balanced
        random.Random(SEED).shuffle(ev[s])
    llama, sample = {x["case_id"]: x["narrative"] for x in load("arm_G_150_gen.json")}, load("extract_sonnet_30.json")["sample"]
    data = {"evidence": ev, "pattern": {s: {g["case_id"]: g["pattern_tx_ids"] for g in load(f"unmarked_{s}_groundtruth.json")} for s in ev},
            "llama30": [{"case_id": c, "chunks": list(rm._chunks(llama[c]))} for c in sample],
            "accounts": {s: {g["case_id"]: g["counterparties"] for g in load(f"unmarked_{s}_groundtruth.json")} for s in ev},
            "prompts": {**{k: rm.GEN_PROMPTS[k] for k in ("default", "complete", "all")}, "extract": rm.EXTRACT_PROMPT}}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"), ensure_ascii=False)


def chunks(narrative, n=10):
    """As runner_models._chunks: up to ten sentences or lines."""
    import re
    units = [s for line in narrative.strip().splitlines() if line.strip() for s in re.split(r"(?<=\.)\s+", line.strip()) if s]
    return [" ".join(units[i:i + n]) for i in range(0, len(units), n)]


class Run:
    def __init__(self, data_path, out):
        self.raw_data = open(data_path, "rb").read()
        self.data, self.out = json.loads(self.raw_data), out
        os.makedirs(os.path.join(out, "raw"), exist_ok=True)
        self.path = lambda *p: os.path.join(out, *p)
        self.man = json.load(open(self.path("manifest.json"))) if os.path.exists(self.path("manifest.json")) else {"models": {}, "sessions": []}
        self.status = {}

    def note(self, label, value):
        with LOCK:                                                                 # the workers share this file
            self.status[label] = value
            dump(self.status, self.path("status.json"))

    def begin(self, hosts):
        self.man.update({"options": {"temperature": 0.0, "seed": SEED, "num_ctx": NUM_CTX, "num_predict_generate": GEN_MAX,
                                     "num_predict_extract": EXT_MAX, "think": False, "truncate": False, "requests_at_a_time_per_server": 1},
                         "endpoint": "Ollama /api/chat on the same machine", "data_sha256": sha(self.raw_data),
                         "prompt_sha256": {k: sha(v) for k, v in self.data["prompts"].items()}, "schema": SCHEMA,
                         "script_sha256": sha(open(os.path.abspath(__file__), "rb").read())})
        self.man["sessions"].append({"start": now(), "servers": [{"host": h, "version": api(h, "/api/version")["version"]} for h in hosts],
                                     "python": sys.version, "platform": platform.platform(),
                                     "gpu": shell("nvidia-smi --query-gpu=index,name,driver_version,memory.total --format=csv,noheader")})
        dump(self.man, self.path("manifest.json"))

    def prepare(self, host, name):
        tag = MODELS[name]
        have = lambda: {m["name"]: m for m in api(host, "/api/tags")["models"]}
        full = tag if ":" in tag else tag + ":latest"
        if full not in have():
            say("pulling", tag)
            api(host, "/api/pull", {"model": tag, "stream": False}, timeout=5400)
        show, digest = api(host, "/api/show", {"model": tag}), have()[full]["digest"]
        with LOCK:
            old = self.man["models"].get(name)
            if old and old["digest"] != digest:
                raise RuntimeError(f"{tag} has another digest than in the earlier session")
            self.man["models"][name] = {"tag": tag, "digest": digest, "details": show.get("details"), "capabilities": show.get("capabilities"),
                                        "thinking": show.get("thinking"), "parameters": show.get("parameters"),
                                        "template_sha256": sha(show.get("template") or ""), "license": (show.get("license") or "")[:200]}
            dump(self.man, self.path("manifest.json"))
        return digest

    def ask(self, host, log, done, key, name, digest, prompt, max_tokens, schema=None):
        if key in done and done[key]["prompt_sha256"] == sha(prompt):
            return done[key]
        if time.time() > DEADLINE:
            raise OutOfTime
        size = len(prompt.encode()) + max_tokens + 300                              # a token is at least one byte
        if size > NUM_CTX:
            raise RuntimeError(f"{key}: the prompt may not fit the context window ({size} > {NUM_CTX})")
        body = {"model": MODELS[name], "stream": False, "keep_alive": "60m", "think": False, "truncate": False,
                "messages": [{"role": "user", "content": prompt}],
                "options": {"temperature": 0.0, "seed": SEED, "num_ctx": NUM_CTX, "num_predict": max_tokens, **TEST_OPTIONS}}
        if schema:
            body["format"] = schema
        rec = {"key": key, "utc": now(), "model": MODELS[name], "digest": digest, "options": body["options"], "schema": bool(schema),
               "prompt_sha256": sha(prompt), "prompt": prompt, "reply": None}
        for attempt in range(1, 4):
            t = time.time()
            try:
                out = api(host, "/api/chat", body)
                rec.update({"reply": out["message"]["content"], "thinking_chars": len(out["message"].get("thinking") or ""), "attempt": attempt,
                            "done_reason": out.get("done_reason"), "prompt_tokens": out.get("prompt_eval_count"),
                            "reply_tokens": out.get("eval_count"), "seconds": round(time.time() - t, 2)})
                break
            except Exception as e:
                rec["error"], rec["attempt"] = repr(e)[:600], attempt
                say("  !", name, key, f"attempt {attempt}:", rec["error"][:200])
                if LOOP in rec["error"]:
                    break
                time.sleep(min(10 * attempt, max(0, DEADLINE - time.time())))
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec

    def task(self, host, name, digest, kind, source, variant):
        label = f"{kind}_{name}_{source}_{variant}"
        log, done = self.path("raw", label + ".jsonl"), {}
        if os.path.exists(log):
            for line in open(log, encoding="utf-8"):
                try:
                    x = json.loads(line)
                except json.JSONDecodeError:
                    continue                                                       # cut off when the session stopped
                if x["reply"] is not None or LOOP in x.get("error", ""):
                    done[x["key"]] = x
        if kind == "gen":
            items = [(e["case_id"], self.data["prompts"][variant] + json.dumps(e, separators=(",", ":"))) for e in self.data["evidence"][source]]
        elif source == "llama30":
            items = [(f"{x['case_id']}#{i}", self.data["prompts"]["extract"] + c) for x in self.data["llama30"] for i, c in enumerate(x["chunks"])]
        else:
            own = json.load(open(self.path(f"gen_{name}_ordinary_default.json"), encoding="utf-8"))
            items = [(f"{x['case_id']}#{i}", self.data["prompts"]["extract"] + c) for x in own for i, c in enumerate(chunks(x["narrative"]))]
        if MAX_CASES:
            items = items[:MAX_CASES]
        recs, row, stopped = {}, 0, False
        for n, (key, prompt) in enumerate(items, 1):
            try:
                recs[key] = self.ask(host, log, done, key, name, digest, prompt, GEN_MAX if kind == "gen" else EXT_MAX, SCHEMA if variant == "schema" else None)
            except OutOfTime:
                stopped = True
                break
            row = row + 1 if recs[key]["reply"] is None and LOOP not in recs[key].get("error", "") else 0
            if row == 3:
                raise RuntimeError(f"{label}: three calls in a row failed; last error {recs[key].get('error')}")
            if n % 10 == 0 or n == len(items):
                say(f"{label}: {n}/{len(items)}")
        ok = {k: r["reply"] for k, r in recs.items() if r["reply"] is not None}
        cut, loops = (sum(f(r) for r in recs.values()) for f in (lambda r: r.get("done_reason") == "length", lambda r: LOOP in r.get("error", "")))
        if kind == "gen":
            dump(sorted(({"case_id": k, "narrative": v.strip()} for k, v in ok.items()), key=lambda x: x["case_id"]), self.path(label + ".json"))
            note = "never named: "
            for what in ("pattern", "accounts"):
                want = self.data[what][source]
                miss, of = sum(t not in v for k, v in ok.items() for t in want[k]), sum(len(want[k]) for k in ok)
                note += f"{miss}/{of} {'transactions' if what == 'pattern' else 'accounts'} ({100 * miss / max(of, 1):.1f}%) "
        else:
            claims, failed = collections.defaultdict(list), []
            for k, v in ok.items():
                v = v.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
                try:
                    got = json.loads(v)
                    if not isinstance(got, list):
                        raise ValueError("not a JSON array")
                    claims[k.split("#")[0]] += got
                except ValueError as e:
                    failed.append({"chunk": k, "why": str(e), "done_reason": recs[k]["done_reason"]})
                    claims[k.split("#")[0]] += []
            dump({"claims": [{"case_id": k, "claims": v} for k, v in sorted(claims.items())], "failed_chunks": failed}, self.path(label + ".json"))
            note = f"{sum(map(len, claims.values()))} claims, {len(failed)} of {len(ok)} chunks without valid JSON"
        self.note(label, {"done": len(ok), "of": len(items), "cut_off": cut, "loops": loops, "result": note})
        if stopped:
            raise OutOfTime

    def worker(self, host, queue):
        while True:
            with LOCK:
                if not queue:
                    return
                name, tasks = queue.pop(0)
            try:
                digest = self.prepare(host, name)
                for t in tasks:
                    self.task(host, name, digest, *t)
                api(host, "/api/generate", {"model": MODELS[name], "keep_alive": 0})   # frees the graphics memory
            except OutOfTime:
                say(name, "stopped at the time limit")
                return
            except Exception as e:
                say(f"!! {name} stopped:", repr(e)[:600])
                self.note(f"error_{name}_{now()}", {"error": traceback.format_exc()[-1500:]})


def main(data_path, out, hosts):
    run = Run(data_path, out)
    run.begin(hosts)
    queue = [(m, list(t)) for m, t in BLOCKS]
    pool = [threading.Thread(target=run.worker, args=(h, queue)) for h in hosts]
    for t in pool:
        t.start()
    for t in pool:
        t.join()
    want = [f"{k}_{m}_{s}_{v}" for m, ts in BLOCKS for k, s, v in ts]
    full = [w for w in want if run.status.get(w, {}).get("done", 0) + run.status.get(w, {}).get("loops", 0) == run.status.get(w, {}).get("of", -1)]
    run.man["sessions"][-1].update({"end": now(), "complete_tasks": len(full), "tasks": len(want)})
    dump(run.man, run.path("manifest.json"))
    with zipfile.ZipFile(out + ".zip", "w", zipfile.ZIP_DEFLATED) as z:
        for d, _, fs in sorted(os.walk(out)):
            for f in sorted(fs):
                z.write(os.path.join(d, f), os.path.join("logged_runs", os.path.relpath(os.path.join(d, f), out)))
    print("\n" + "=" * 78)
    for w in want:
        x = run.status.get(w)
        print(f"{w:<36}", f"{x['done']}/{x['of']}  {x['result']}" + (f"; {x['loops']} ended in a loop" if x["loops"] else "") if x else "not started")
    for k, x in run.status.items():
        if "error" in x:
            print(k, x["error"].strip().splitlines()[-1][:200])
    print("=" * 78 + f"\n{len(full)} of {len(want)} tasks complete. Results: {out}.zip", flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "make-data":
        make_data(sys.argv[2])
    elif len(sys.argv) == 5 and sys.argv[1] == "run":
        main(sys.argv[2], os.path.abspath(sys.argv[3]), sys.argv[4].split(","))
    else:
        raise SystemExit(__doc__)
