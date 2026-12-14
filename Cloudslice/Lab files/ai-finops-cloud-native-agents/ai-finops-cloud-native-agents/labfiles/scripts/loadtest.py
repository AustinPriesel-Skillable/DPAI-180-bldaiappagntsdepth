"""
SkyAssist load test - AI FinOps for agents (cloud-native) lab

Sends the traveler questions in data/traveler-questions.jsonl to the SkyAssist app
on Azure Container Apps, and reports the unit economics of the run:

  * tokens and estimated model cost per conversation, per agent
  * cost per resolved conversation ("Resolution:" line in the answer)
  * quality: share of answers that contain the expected facts
  * how many requests were blocked by a Foundry cost control

Usage
    python loadtest.py --url https://<app>.azurecontainerapps.io --label baseline
    python loadtest.py --url https://<app>.azurecontainerapps.io --label optimized --rounds 2
    python loadtest.py --url http://127.0.0.1:8000 --label local-test --rounds 1

The cost figures use the EXAMPLE rates in prices.json. They are estimates for
comparing runs, not your bill.
"""
import argparse
import csv
import json
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data" / "traveler-questions.jsonl"
RESULTS = HERE / "results"


def load_prices() -> dict:
    p = json.loads((HERE / "prices.json").read_text(encoding="utf-8"))
    return p["models"]


def model_price(model: str, prices: dict) -> dict:
    keys = sorted((k for k in prices if k != "default" and (model or "").startswith(k)), key=len, reverse=True)
    return prices[keys[0]] if keys else prices["default"]


def est_cost(model: str, u: dict, prices: dict) -> float:
    if not model:
        return 0.0
    p = model_price(model, prices)
    return (max(u["input"] - u["cached"], 0) * p["input"] + u["cached"] * p["cached_input"]
            + u["output"] * p["output"]) / 1_000_000


def post(url: str, body: dict, timeout: int = 120) -> dict:
    req = urllib.request.Request(url.rstrip("/") + "/chat", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def has_facts(answer: str, facts: list[str]) -> bool:
    a = answer.lower().replace(",", "")
    return all(f.lower().replace(",", "") in a for f in facts)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="SkyAssist base URL")
    ap.add_argument("--label", required=True, help="Name of this run, for example baseline")
    ap.add_argument("--rounds", type=int, default=1, help="How many times to send the full question set")
    ap.add_argument("--parallel", type=int, default=3, help="Concurrent conversations")
    a = ap.parse_args()

    questions = [json.loads(l) for l in DATA.read_text(encoding="utf-8").splitlines() if l.strip()]
    work = [q for _ in range(a.rounds) for q in questions]
    prices = load_prices()
    print(f"Sending {len(work)} conversations to {a.url} (run: {a.label}, parallel: {a.parallel})\n")

    def one(q):
        t0 = time.time()
        try:
            r = post(a.url, {"message": q["question"], "channel": q["channel"]})
            r["error"] = ""
        except urllib.error.HTTPError as e:
            r = {"error": f"HTTP {e.code}", "usage": {"input": 0, "cached": 0, "output": 0}, "agent": "", "model": None,
                 "answer": "", "resolved": False, "budget_blocked": False}
        except Exception as e:  # network errors, timeouts
            r = {"error": type(e).__name__, "usage": {"input": 0, "cached": 0, "output": 0}, "agent": "", "model": None,
                 "answer": "", "resolved": False, "budget_blocked": False}
        r["client_seconds"] = round(time.time() - t0, 2)
        return q, r

    rows = []
    with ThreadPoolExecutor(max_workers=a.parallel) as pool:
        for q, r in pool.map(one, work):
            u = r["usage"]
            cost = est_cost(r.get("model"), u, prices)
            quality = has_facts(r.get("answer", ""), q["expected_facts"]) if not r["budget_blocked"] and not r["error"] else False
            rows.append({"run": a.label, "id": q["id"], "channel": q["channel"], "agent": r.get("agent", ""),
                         "model": r.get("model") or "", "input_tokens": u["input"], "cached_tokens": u["cached"],
                         "output_tokens": u["output"], "seconds": r["client_seconds"], "resolved": r["resolved"],
                         "quality_ok": quality, "budget_blocked": r["budget_blocked"], "error": r["error"],
                         "est_cost_usd": round(cost, 6), "answer": r.get("answer", "")[:500]})
            status = "BLOCKED (fallback)" if r["budget_blocked"] else (r["error"] or ("ok" if quality else "missing facts"))
            print(f"  {q['id']}  {q['channel']:<10} agent={r.get('agent',''):<15} model={(r.get('model') or '-'):<16} "
                  f"in={u['input']:>5} out={u['output']:>4}  {r['client_seconds']:5.1f}s  {status}", flush=True)

    RESULTS.mkdir(exist_ok=True)
    with open(RESULTS / f"{a.label}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    served = [r for r in rows if not r["budget_blocked"] and not r["error"]]
    n = len(rows)
    resolved = sum(r["resolved"] for r in served)
    cost = sum(r["est_cost_usd"] for r in rows)
    per_agent = defaultdict(lambda: {"conversations": 0, "input": 0, "cached": 0, "output": 0, "cost": 0.0, "models": Counter()})
    for r in served:
        s = per_agent[r["agent"]]
        s["conversations"] += 1
        s["input"] += r["input_tokens"]; s["cached"] += r["cached_tokens"]; s["output"] += r["output_tokens"]
        s["cost"] += r["est_cost_usd"]; s["models"][r["model"]] += 1
    summary = {
        "run": a.label, "conversations": n, "served": len(served),
        "budget_blocked": sum(r["budget_blocked"] for r in rows), "errors": sum(bool(r["error"]) for r in rows),
        "resolved": resolved, "quality_pass_pct": round(100 * sum(r["quality_ok"] for r in served) / len(served), 1) if served else 0,
        "tokens_per_conversation": round(sum(r["input_tokens"] + r["output_tokens"] for r in served) / len(served)) if served else 0,
        "output_tokens_per_conversation": round(sum(r["output_tokens"] for r in served) / len(served)) if served else 0,
        "cache_hit_pct": round(100 * sum(r["cached_tokens"] for r in served) / max(sum(r["input_tokens"] for r in served), 1), 1),
        "avg_seconds": round(sum(r["seconds"] for r in served) / len(served), 2) if served else 0,
        "est_model_cost_usd": round(cost, 4),
        "est_cost_per_resolved_usd": round(cost / resolved, 5) if resolved else None,
        "per_agent": {k: {"conversations": v["conversations"],
                          "tokens_per_conversation": round((v["input"] + v["output"]) / v["conversations"]),
                          "output_tokens_per_conversation": round(v["output"] / v["conversations"]),
                          "est_cost_per_conversation_usd": round(v["cost"] / v["conversations"], 6),
                          "models": dict(v["models"])} for k, v in per_agent.items()},
    }
    (RESULTS / f"{a.label}.summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("\n=== Unit economics ===")
    for k in ["conversations", "served", "budget_blocked", "errors", "resolved", "quality_pass_pct",
              "tokens_per_conversation", "output_tokens_per_conversation", "cache_hit_pct", "avg_seconds",
              "est_model_cost_usd", "est_cost_per_resolved_usd"]:
        print(f"  {k:<32} {summary[k]}")
    print("\n  Per agent:")
    for k, v in summary["per_agent"].items():
        print(f"    {k:<16} conversations={v['conversations']:<4} tokens/conv={v['tokens_per_conversation']:<6} "
              f"out/conv={v['output_tokens_per_conversation']:<5} est cost/conv=${v['est_cost_per_conversation_usd']}  models={v['models']}")
    print(f"\nSaved results/{a.label}.csv and results/{a.label}.summary.json")
    print("Cost figures use the EXAMPLE rates in prices.json - estimates for comparison, not your bill.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
