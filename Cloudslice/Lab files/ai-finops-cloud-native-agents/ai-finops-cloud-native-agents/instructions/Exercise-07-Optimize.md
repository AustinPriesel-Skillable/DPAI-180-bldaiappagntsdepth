# Exercise 7: Optimize the agents and the platform

**Duration:** 25 minutes

You now change four levers, one in Foundry and three in Container Apps, and measure the effect with the same 30 questions.

| Lever | Baseline (pilot) | Optimized |
|---|---|---|
| Model for **baggage-policy** | gpt-5.4 | **gpt-5.4-mini**: short fee lookups don't need the large model |
| Answer length | No cap | `MAX_OUTPUT_TOKENS=350` |
| Logging | `LOG_LEVEL=DEBUG`: full prompts and answers | `LOG_LEVEL=INFO`: one compact event per chat |
| Replicas | 2 always-on, 1 vCPU / 2 GiB | 1 always-on, 0.5 vCPU / 1 GiB, scales out to 5 |

The flight advisor stays on gpt-5.4, because it reasons over fares, schedules and rules. Right-sizing means choosing a model **per agent**, not one model for everything.

## Task 1: Move baggage-policy to the smaller model

1. In the Foundry portal, select **Agents** > **baggage-policy**.
2. In **Model**, select **gpt-5.4-mini**, and select **Save**. Foundry saves a new version of the agent. The name stays the same, so the app and the cost control keep working.
3. Test it: `My suitcase weighs 27 kg. What happens?` The answer is still **100 USD**.

## Task 2: Optimize the container app

1. In the VS Code terminal, update the configuration and the scaling in one command:

   ```powershell
   az containerapp update --name skyassist --resource-group $rg `
     --set-env-vars LOG_LEVEL=INFO MAX_OUTPUT_TOKENS=350 `
     --min-replicas 1 --max-replicas 5 --cpu 0.5 --memory 1.0Gi
   ```

2. Container Apps creates a new **revision**. Check that it's running:

   ```powershell
   az containerapp revision list --name skyassist --resource-group $rg `
     --query "[].{name:name, active:properties.active, replicas:properties.replicas, created:properties.createdTime}" -o table
   ```

3. Open `$url/health` in Edge. It shows `"log_level": "INFO"` and `"max_output_tokens": 350`.

## Task 3: Run the optimized load test

1. Run:

   ```powershell
   python loadtest.py --url $url --label optimized
   ```

2. Compare the runs:

   ```powershell
   python compare_runs.py baseline optimized
   ```

   > [Screenshot: compare_runs output]

3. Check the most important line first: **Quality pass %**. If quality dropped, open `results/optimized.csv` and find which answers are missing facts. Is it a baggage answer (model change) or a long flight answer that the 350-token cap cut short?
4. Record the results in section 5 of `FINOPS-SCORECARD.md`.

> **If quality dropped:** change one lever at a time. For example, raise `MAX_OUTPUT_TOKENS` to 500 and run the test again with a new label. Never keep a saving that breaks answers.

## Task 4: Check the logs

1. Wait 5–10 minutes, and then run **query 2** from `queries/log-analytics.kql` again in Log Analytics.
2. New lines are **INFO** only, and much smaller. Record the new MB per run in the scorecard.

## Task 5: Update the forecast

1. Run the peak estimate with the optimized settings. Use your new log MB per 1,000 conversations:

   ```powershell
   python estimate_peak.py --run optimized --conversations-per-day 20000 `
     --replicas 1.5 --vcpu 0.5 --memory-gib 1.0 --log-mb-per-1000 3
   ```

   `--replicas 1.5` assumes one always-on replica plus extra replicas during busy hours.

2. Compare the total with your baseline forecast and record it in section 5.

## Discussion

- Which lever saved the most at peak: the model, the answer cap, the logs or the replicas?
- What's the trade-off of fewer always-on replicas? (Cold starts, and less headroom for a sudden spike.)
- Other levers for later: model router for the flight advisor, prompt caching (keep the long, stable instructions unchanged), Batch for nightly summaries, and Azure savings plans for steady compute.

## Summary

You right-sized the model per agent, capped answer length, reduced log ingestion and right-sized the replicas, and checked that answer quality held.
