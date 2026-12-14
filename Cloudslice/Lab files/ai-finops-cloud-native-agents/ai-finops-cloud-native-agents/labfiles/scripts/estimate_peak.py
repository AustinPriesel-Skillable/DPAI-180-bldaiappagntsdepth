"""
Estimate the monthly cost of SkyAssist at holiday peak - AI FinOps for agents lab

Uses the token use you MEASURED in a load-test run, plus your volume forecast,
to estimate the monthly cost of each agent's model calls, the Container Apps
compute and the Log Analytics ingestion.

Usage
    python estimate_peak.py --run baseline --conversations-per-day 20000
    python estimate_peak.py --run optimized --conversations-per-day 20000 --log-mb-per-1000 0.5

Options
    --run                     Load-test run to base the estimate on (results/<run>.summary.json)
    --conversations-per-day   Forecast conversations per day at peak
    --days                    Days in the period (default 31)
    --replicas                Average active Container Apps replicas (default 2)
    --vcpu / --memory-gib     Size of one replica (default 0.5 vCPU, 1 GiB)
    --active-hours            Hours per day the replicas are active (default 24)
    --log-mb-per-1000         Log Analytics MB per 1,000 conversations (measure it in Exercise 3)

All rates come from prices.json, which holds EXAMPLE rates, not real prices.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--conversations-per-day", type=int, required=True)
    ap.add_argument("--days", type=int, default=31)
    ap.add_argument("--replicas", type=float, default=2)
    ap.add_argument("--vcpu", type=float, default=0.5)
    ap.add_argument("--memory-gib", type=float, default=1.0)
    ap.add_argument("--active-hours", type=float, default=24)
    ap.add_argument("--log-mb-per-1000", type=float, default=2.0)
    a = ap.parse_args()

    s = json.loads((HERE / "results" / f"{a.run}.summary.json").read_text(encoding="utf-8"))
    prices = json.loads((HERE / "prices.json").read_text(encoding="utf-8"))
    served = s["served"] or 1
    convs = a.conversations_per_day * a.days

    print(f"\nHoliday peak estimate based on run '{a.run}' ({a.conversations_per_day:,} conversations/day x {a.days} days = {convs:,})\n")
    total = 0.0
    print(f"{'Item':<34}{'Share of traffic':>18}{'Est. cost/conv (USD)':>22}{'Monthly (USD)':>16}")
    print("-" * 90)
    for agent, v in s["per_agent"].items():
        share = v["conversations"] / served
        monthly = convs * share * v["est_cost_per_conversation_usd"]
        total += monthly
        print(f"{'Model calls - ' + agent:<34}{share:>17.0%}{v['est_cost_per_conversation_usd']:>22.6f}{monthly:>16,.2f}")

    ca = prices["container_apps"]
    secs = a.days * a.active_hours * 3600 * a.replicas
    compute = secs * (a.vcpu * ca["vcpu_second"] + a.memory_gib * ca["gib_second"])
    total += compute
    print(f"{'Container Apps compute':<34}{'':>18}{'':>22}{compute:>16,.2f}")

    logs_gb = convs / 1000 * a.log_mb_per_1000 / 1024
    logs = logs_gb * prices["log_analytics"]["per_gb_ingested"]
    total += logs
    print(f"{'Log Analytics ingestion':<34}{'':>18}{f'{logs_gb:,.1f} GB':>22}{logs:>16,.2f}")
    print("-" * 90)
    print(f"{'TOTAL (estimate)':<74}{total:>16,.2f}")
    if s.get("resolved"):
        rate = s["resolved"] / served
        print(f"\nEstimated cost per resolved conversation: ${total / (convs * rate):.4f}  (resolution rate {rate:.0%})")
    print("\nThese numbers use EXAMPLE rates from prices.json. Use the Azure pricing calculator for a real estimate.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
