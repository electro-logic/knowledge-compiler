"""
Blind two-judge review of the qualitative (unscored) answers.

For each of the 46 questions without an automatic score, the three answers
(graph, rag, hybrid) are shuffled under the labels A/B/C with a fixed seed.
The judges never see which mode wrote which answer. Two judges from different
model families rate every answer:
  - DeepSeek-V4.1-Flash-1214 (API id deepseek-flash), direct API calls;
  - Claude Fable 5.2, through the Message Batches API (half price).

Usage (from the repository root):
  python logs/hybrid-eval-2026-12/scripts/judge.py build
  KC_LLM_API_KEY_FILE=<deepseek key file> python .../judge.py deepseek
  python .../judge.py fable-submit [--dry-run]     # needs ANTHROPIC_API_KEY
  python .../judge.py fable-collect
  python .../judge.py analyse
"""
import argparse, glob, json, os, random, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent          # logs/hybrid-eval-2026-12
OUT = HERE / "judge"
MODES = ["graph", "rag", "hybrid"]
SEED = 20261218
FABLE = "claude-fable-5-2"
FABLE_PRICE = {"in": 4.00, "out": 20.00, "cache_write": 5.00}   # batch, $/M tokens
FABLE_MAX_TOKENS = 3000
DEEPSEEK_PRICE_NOTE = "see the provider's usage page"

RUBRIC = """You are an expert reviewer in mathematics, physics and digital/FPGA hardware engineering.
Below is one technical question and three anonymous answers, labelled A, B and C. They were
written by different systems; the order is random.

Rate each answer on technical correctness and completeness for THIS question, using your own
expertise:
  3 = correct and complete: a competent engineer could rely on it
  2 = mostly correct; minor errors or a notable omission
  1 = major errors, or mostly off-topic, or so incomplete it barely answers
  0 = wrong, or no substantive answer (for example it only says the information is missing)

Also set "declines": true if the answer says, wholly or partly, that the information is not
available to it. Ignore style, length and formatting; judge content only. Then name the best
answer ("A", "B", "C", or "tie" if the best are equally good).

Reply with JSON only, no other text:
{"A": {"score": 0-3, "declines": true/false, "note": "<15 words>"},
 "B": {...}, "C": {...}, "best": "A|B|C|tie"}
"""


def build():
    items, key = [], {}
    for f in sorted(glob.glob(str(HERE / "rag" / "*.json"))):
        folder = Path(f).stem
        per_mode = {m: {q["id"]: q for q in json.load(open(HERE / m / f"{folder}.json"))["questions"]}
                    for m in MODES}
        for q in json.load(open(f))["questions"]:
            if q.get("scoring_method", "none") != "none":
                continue
            qid = f"{folder}/{q['id']}"
            order = MODES[:]
            random.Random(f"{SEED}:{qid}").shuffle(order)
            labels = dict(zip("ABC", order))
            parts = [RUBRIC, f"\n### QUESTION\n{q['question_text']}\n"]
            for lab, mode in labels.items():
                ans = (per_mode[mode][q["id"]].get("answer_text") or "").strip() or "(empty answer)"
                parts.append(f"\n### ANSWER {lab}\n{ans}\n")
            items.append({"key": qid.replace("/", "__"), "qid": qid, "prompt": "".join(parts)})
            key[qid] = labels
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "items.jsonl", "w") as fh:
        for it in items:
            fh.write(json.dumps(it, ensure_ascii=False) + "\n")
    (OUT / "key.json").write_text(json.dumps(key, indent=1))
    print(f"[build] {len(items)} items -> {OUT}")


def _items():
    return [json.loads(l) for l in (OUT / "items.jsonl").read_text().splitlines() if l]


def _parse(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
        assert all(k in d for k in "ABC")
        return d
    except Exception:
        return None


def deepseek():
    import requests
    keyfile = os.environ["KC_LLM_API_KEY_FILE"]
    k = next(l.strip() for l in open(keyfile) if l.strip().startswith("sk-"))
    out = OUT / "deepseek.jsonl"
    done = {json.loads(l)["key"] for l in out.read_text().splitlines()} if out.exists() else set()
    todo = [it for it in _items() if it["key"] not in done]

    def one(it):
        for attempt in range(3):
            r = requests.post("https://api.deepseek.com/chat/completions", timeout=300,
                              headers={"Authorization": f"Bearer {k}"},
                              json={"model": "deepseek-flash", "max_tokens": 8000, "temperature": 0,
                                    "response_format": {"type": "json_object"},
                                    "messages": [{"role": "user", "content": it["prompt"]}]})
            if r.status_code == 200:
                d = r.json()
                text = d["choices"][0]["message"]["content"]
                if _parse(text):
                    return {"key": it["key"], "text": text, "usage": d.get("usage")}
            time.sleep(3)
        return {"key": it["key"], "text": "", "error": f"HTTP {r.status_code}: {r.text[:200]}"}

    with ThreadPoolExecutor(4) as ex, open(out, "a") as fh:
        for res in ex.map(one, todo):
            fh.write(json.dumps(res, ensure_ascii=False) + "\n")
            fh.flush()
    rows = [json.loads(l) for l in out.read_text().splitlines()]
    tok = sum((r.get("usage") or {}).get("total_tokens", 0) for r in rows)
    print(f"[deepseek] {len(rows)} results, {sum(1 for r in rows if _parse(r['text']))} parsed, {tok:,} tokens")


def fable_submit(dry_run, budget):
    import anthropic
    batch_file = OUT / "fable_batch.json"
    if batch_file.exists():
        sys.exit("[fable] a batch was already submitted; refusing to bill twice.")
    items = _items()
    client = anthropic.Anthropic()
    in_tok = 0
    for it in items:
        in_tok += client.messages.count_tokens(
            model=FABLE, messages=[{"role": "user", "content": it["prompt"]}]).input_tokens
    worst = in_tok * FABLE_PRICE["in"] / 1e6 + len(items) * FABLE_MAX_TOKENS * FABLE_PRICE["out"] / 1e6
    print(f"[fable] {len(items)} requests, {in_tok:,} input tokens (counted); worst case ${worst:.2f}, budget ${budget:.2f}")
    if worst > budget or dry_run:
        print("[fable] nothing sent" + (" (over budget)" if worst > budget else " (dry run)"))
        return
    b = client.messages.batches.create(requests=[
        {"custom_id": it["key"], "params": {
            "model": FABLE, "max_tokens": FABLE_MAX_TOKENS,
            "output_config": {"effort": "medium"},
            "messages": [{"role": "user", "content": it["prompt"]}]}} for it in items])
    batch_file.write_text(json.dumps({"id": b.id, "n": len(items), "worst_case_usd": round(worst, 3),
                                      "submitted": time.time()}))
    print(f"[fable] batch {b.id} submitted")


def fable_collect():
    import anthropic
    meta = json.loads((OUT / "fable_batch.json").read_text())
    client = anthropic.Anthropic()
    while True:
        b = client.messages.batches.retrieve(meta["id"])
        print(f"[fable] {b.processing_status}: {b.request_counts}", flush=True)
        if b.processing_status == "ended":
            break
        time.sleep(30)
    cost, rows = 0.0, []
    for e in client.messages.batches.results(meta["id"]):
        if e.result.type != "succeeded":
            rows.append({"key": e.custom_id, "text": "", "error": e.result.type})
            continue
        msg = e.result.message
        u = msg.usage
        cost += (u.input_tokens * FABLE_PRICE["in"] + u.output_tokens * FABLE_PRICE["out"]) / 1e6
        text = "".join(bl.text for bl in msg.content if bl.type == "text")
        rows.append({"key": e.custom_id, "stop": msg.stop_reason, "text": text,
                     "usage": {"input": u.input_tokens, "output": u.output_tokens}})
    with open(OUT / "fable.jsonl", "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"[fable] {len(rows)} results, {sum(1 for r in rows if _parse(r['text']))} parsed; ACTUAL cost ${cost:.4f}")


def analyse():
    key = json.loads((OUT / "key.json").read_text())
    judges = {}
    for name in ["deepseek", "fable"] + sorted(f.stem for f in OUT.glob("or_*.jsonl")):
        p = OUT / f"{name}.jsonl"
        if p.exists():
            judges[name] = {json.loads(l)["key"]: _parse(json.loads(l)["text"]) for l in p.read_text().splitlines()}
    per = {}   # judge -> mode -> list of scores
    best = {}
    agree = [0, 0]
    folders = {}
    for qid, labels in key.items():
        k = qid.replace("/", "__")
        scores = {}
        for j, res in judges.items():
            r = res.get(k)
            if not r:
                continue
            for lab, mode in labels.items():
                s = int(r[lab]["score"])
                per.setdefault(j, {}).setdefault(mode, []).append(s)
                per.setdefault(j, {}).setdefault(mode + "_declines", []).append(bool(r[lab].get("declines")))
                folders.setdefault((j, qid.split("/")[0], mode), []).append(s)
                scores.setdefault(mode, []).append(s)
            b = r.get("best")
            best.setdefault(j, {}).setdefault(labels.get(b, "tie"), 0)
            best[j][labels.get(b, "tie")] += 1
        if len(judges) >= 2 and scores and all(len(v) >= 2 for v in scores.values()):
            for v in scores.values():
                agree[1] += 1
                agree[0] += (max(v) - min(v)) <= 1
    lines = []
    for j in judges:
        n = len(per[j]["rag"])
        lines.append(f"## judge: {j}  ({n} questions rated)")
        for m in MODES:
            s = per[j][m]
            d = per[j][m + "_declines"]
            lines.append(f"  {m:7} mean {sum(s)/len(s):.2f}/3   score 3: {s.count(3):2}  score 0: {s.count(0):2}   declines: {sum(d)}")
        lines.append(f"  best answer: {best[j]}")
        for fo in sorted({k[1] for k in folders if k[0] == j}):
            row = "   ".join(f"{m} {sum(folders[(j,fo,m)])/len(folders[(j,fo,m)]):.2f}" for m in MODES)
            lines.append(f"    {fo:24} {row}")
    if agree[1]:
        lines.append(f"\nall judges within 1 point of each other on {agree[0]}/{agree[1]} answer ratings")
    txt = "\n".join(lines)
    (OUT / "summary.txt").write_text(txt + "\n")
    print(txt)


def openrouter(model, name, limit, cap):
    """Judge through OpenRouter. Cost is read from each response (usage.cost) and
    the run stops before the summed cost of ALL OpenRouter judges passes `cap`."""
    import requests
    keyfile = os.environ["OPENROUTER_KEY_FILE"]
    k = next(l.strip() for l in open(keyfile) if l.strip().startswith("sk-or-"))
    out = OUT / f"{name}.jsonl"
    rows = [json.loads(l) for l in out.read_text().splitlines()] if out.exists() else []
    done = {r["key"] for r in rows if _parse(r["text"])}
    spent = sum((json.loads(l).get("usage") or {}).get("cost", 0) or 0
                for f in OUT.glob("or_*.jsonl") for l in f.read_text().splitlines())
    todo = [it for it in _items() if it["key"] not in done][: limit or None]
    new = [r for r in rows if _parse(r["text"])]
    per = []
    for it in todo:
        est = (sum(per) / len(per)) if per else 0.0
        if spent + est > cap:
            print(f"[{name}] stopping: spent ${spent:.3f}, next ~${est:.3f} would pass the ${cap:.2f} cap")
            break
        res = {"key": it["key"], "text": ""}
        for attempt in range(3):
            r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=600,
                              headers={"Authorization": f"Bearer {k}"},
                              json={"model": model, "max_tokens": 8000,
                                    "reasoning": {"effort": "medium"},
                                    "usage": {"include": True},
                                    "response_format": {"type": "json_object"},
                                    "messages": [{"role": "user", "content": it["prompt"]}]})
            if r.status_code == 200:
                d = r.json()
                u = d.get("usage") or {}
                spent += u.get("cost", 0) or 0
                per.append(u.get("cost", 0) or 0)
                text = d["choices"][0]["message"].get("content") or ""
                res = {"key": it["key"], "text": text, "model": d.get("model"), "usage": u}
                if _parse(text):
                    break
            else:
                res = {"key": it["key"], "text": "", "error": f"HTTP {r.status_code}: {r.text[:200]}"}
                time.sleep(5)
        new.append(res)
        out.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in new))
    ok = sum(1 for r in new if _parse(r["text"]))
    avg = sum(per) / len(per) if per else 0
    print(f"[{name}] {ok}/{len(_items())} parsed; this run ${sum(per):.4f} (avg ${avg:.4f}/question); all OpenRouter judges ${spent:.4f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "deepseek", "fable-submit", "fable-collect", "openrouter", "analyse"])
    ap.add_argument("--model")
    ap.add_argument("--name")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--cap", type=float, default=1.0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--budget", type=float, default=4.0)
    a = ap.parse_args()
    {"build": build, "deepseek": deepseek, "fable-collect": fable_collect, "analyse": analyse,
     "fable-submit": lambda: fable_submit(a.dry_run, a.budget),
     "openrouter": lambda: openrouter(a.model, a.name, a.limit, a.cap)}[a.cmd]()
