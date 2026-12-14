"""
Compare two SkyAssist load-test runs.

Usage
    python compare_runs.py baseline optimized
"""
import json
import sys
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"
METRICS = [
    ("served", "Conversations served"),
    ("resolved", "Resolved"),
    ("quality_pass_pct", "Quality pass %"),
    ("tokens_per_conversation", "Tokens per conversation"),
    ("output_tokens_per_conversation", "Output tokens per conversation"),
    ("cache_hit_pct", "Cached input %"),
    ("avg_seconds", "Average seconds"),
    ("est_model_cost_usd", "Est. model cost (USD)"),
    ("est_cost_per_resolved_usd", "Est. cost per resolved (USD)"),
]


def load(label):
    p = RESULTS / f"{label}.summary.json"
    if not p.exists():
        sys.exit(f"Not found: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    a, b = load(sys.argv[1]), load(sys.argv[2])
    print(f"\n{'Metric':<34}{a['run']:>14}{b['run']:>14}{'Change':>10}")
    print("-" * 72)
    for key, name in METRICS:
        x, y = a.get(key), b.get(key)
        ch = f"{100 * (y - x) / x:+.0f}%" if isinstance(x, (int, float)) and isinstance(y, (int, float)) and x else ""
        print(f"{name:<34}{str(x):>14}{str(y):>14}{ch:>10}")
    for agent in sorted(set(a["per_agent"]) | set(b["per_agent"])):
        pa, pb = a["per_agent"].get(agent, {}), b["per_agent"].get(agent, {})
        print(f"\n{agent}: models {pa.get('models')} -> {pb.get('models')}")
        print(f"  est. cost per conversation: {pa.get('est_cost_per_conversation_usd')} -> {pb.get('est_cost_per_conversation_usd')}")
        print(f"  output tokens per conversation: {pa.get('output_tokens_per_conversation')} -> {pb.get('output_tokens_per_conversation')}")


if __name__ == "__main__":
    main()
