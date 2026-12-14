# Exercise 4: Measure the baseline unit economics

**Duration:** 20 minutes

In this exercise you send 30 realistic traveler questions through SkyAssist, and measure what one conversation costs, per agent, together with the hidden costs of compute and logs.

## Task 1: Run the baseline load test

1. In the VS Code terminal, go to the scripts folder and run the load test. The scripts use only the Python standard library, so nothing needs to be installed:

   ```powershell
   cd C:\LabFiles\ai-finops-cloud-native-agents\labfiles\scripts
   python loadtest.py --url $url --label baseline
   ```

2. Watch the output. Each line shows the question, the channel (web or call center), the agent, the model, tokens, time, and whether the answer contained the expected facts (`ok` or `missing facts`).

   > [Screenshot: baseline load test]

3. Read the **Unit economics** summary and the **Per agent** lines. Record them in section 2 of `FINOPS-SCORECARD.md`.

| Metric | Meaning |
|---|---|
| `quality_pass_pct` | Share of answers that contain the expected facts from `data/traveler-questions.jsonl` |
| `tokens_per_conversation` | Average input + output tokens |
| `est_cost_per_resolved_usd` | Estimated model cost divided by resolved conversations |
| Per agent `est cost/conv` | What one conversation costs for each agent |

> **Important:** Costs use the **example rates** in `scripts/prices.json`, not real prices. They let you compare runs. Real cost appears in Foundry and Cost Management 8 to 24 hours after usage.

## Task 2: Compare the two agents

1. Compare the **Per agent** lines. The baggage-policy agent answers short fee questions, but it runs on the same large model as the flight advisor.
2. Open `results/baseline.csv` in VS Code and look at a few baggage answers. Are they simple lookups?

## Task 3: Find the hidden cost in the logs

The app runs with `LOG_LEVEL=DEBUG`, so it writes every prompt and every answer to the console. Container Apps sends the console to **Log Analytics**, which bills per GB ingested.

1. In the Azure portal, open the **Log Analytics workspace** in your resource group, and select **Logs**. Close the queries gallery if it opens.
2. Open `queries/log-analytics.kql` in VS Code. Run **query 2** (console logs per log level). Note how many KB the **DEBUG** lines are compared with **INFO**.
3. Run **query 1** (ingestion per table today). Find the console logs table and note its MB.
4. Run **query 3** (unit economics from the app's own chat events). This is the same data the load test printed, but from the logs, so operations teams can track it without the script.

   > [Screenshot: Log Analytics query results]

5. Record the MB for the baseline run in section 2 of the scorecard.

> Log Analytics data can take 5–10 minutes to arrive. If a query returns no rows, wait and run it again.

## Task 4: Look at compute

1. In the Azure portal, open the **skyassist** container app and select **Metrics**.
2. Add the metric **Replica Count** and look at the last hour. It stays at **2**, even when nobody is using the app, because the minimum is 2.
3. Select **Containers** (or **Revisions and replicas**) and note the size: **1 vCPU and 2 GiB** per replica.

> **Discussion:** Two always-on replicas of 1 vCPU run 24 hours a day, even at night when traffic is low. What would one smaller always-on replica, plus autoscaling for peaks, mean for cost and for the first customer in the morning?

## Task 5: Check Foundry

1. In the Foundry portal, select **Monitor** > **Cost** > **Cost by agent** > **Token usage**.
2. Compare the **Invocations** and tokens per agent with your load test.

## Summary

You measured tokens and estimated cost per conversation for each agent, found the log ingestion created by debug logging, and reviewed the always-on compute.
