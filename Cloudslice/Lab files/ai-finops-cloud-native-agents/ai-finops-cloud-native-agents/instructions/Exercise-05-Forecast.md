# Exercise 5: Forecast the holiday peak

**Duration:** 10 minutes

Contoso Air expects up to **20,000 conversations a day** during the holiday peak. Finance needs a monthly estimate before approving the launch. In this exercise you turn your measured unit economics into a forecast that covers tokens, compute and logs.

## Task 1: Estimate the monthly cost at peak

1. Estimate how many MB of logs 1,000 conversations create. Divide the MB you recorded in Exercise 4 by 30 (the number of conversations), and multiply by 1,000. For example, 0.9 MB for 30 conversations is about **30 MB per 1,000**.
2. Run the estimate with the pilot's settings (2 replicas of 1 vCPU and 2 GiB). Replace `30` with your own MB per 1,000:

   ```powershell
   python estimate_peak.py --run baseline --conversations-per-day 20000 `
     --replicas 2 --vcpu 1.0 --memory-gib 2.0 --log-mb-per-1000 30
   ```

3. Read the table. It shows the monthly estimate for each agent's model calls, Container Apps compute and Log Analytics ingestion, and the estimated cost per resolved conversation.

   > [Screenshot: peak estimate]

4. Record the numbers in section 3 of `FINOPS-SCORECARD.md`.

## Task 2: Discuss the forecast

1. Which line is the largest? Which agent drives most of the model cost, and is that because of its traffic share or its cost per conversation?
2. Which items scale with **conversations** (tokens, logs) and which scale with **time** (always-on replicas)?
3. What happens to the forecast if traffic is 30,000 a day instead of 20,000? Run it again with `--conversations-per-day 30000`.

## Task 3: Compare with Foundry's forecast

1. In the Foundry portal, select **Monitor** > **Cost**.
2. Look at the **Month-end forecast** card. It projects this project's cost from billed history, so it's empty or very small for a new project. Your script forecasts a **future traffic level** instead, which billing history can't know.
3. For a real estimate, enter your token volumes and replica sizes in the **Azure pricing calculator** (`https://azure.microsoft.com/pricing/calculator/`), using current prices for your region.

| Forecast type | Good for |
|---|---|
| Foundry **Month-end forecast** | "Where will this month land at today's usage?" |
| Measured unit economics × volume (this exercise) | "What will a new traffic level or a new design cost?" |
| Azure pricing calculator | A priced estimate with real rates for a budget request |

## Summary

You forecast SkyAssist's monthly cost at holiday peak from measured unit economics, including compute and logs, and compared it with Foundry's month-end forecast.
