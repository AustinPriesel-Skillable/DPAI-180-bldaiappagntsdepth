# Exercise 8: Operate: hit the budget, review and clean up

**Duration:** 20 minutes

In this exercise you push traffic past the daily budget, check that customers still get a polite answer, read the alert events, and present your scorecard.

## Task 1: Push traffic past the budget

1. Confirm at least **15 minutes** have passed since you created the cost control in Exercise 6.
2. In the Foundry portal, select **Monitor** > **Cost Control** and look at **skyassist-per-agent-daily**. **Closest to limit (estimated)** shows the agent that's closest to its 1 USD budget.
3. In the VS Code terminal, send more traffic:

   ```powershell
   python loadtest.py --url $url --label peak-test --rounds 4 --parallel 4
   ```

4. Watch the output. After a while, lines change to **BLOCKED (fallback)**. If nothing is blocked after the run, run it again with a new label, for example `--label peak-test-2`.

   > [Screenshot: BLOCKED (fallback) lines]

5. In the summary, check `budget_blocked` and `errors`. **Errors should be 0**: blocked conversations got the fallback answer, not an error page.
6. Look at the **Per agent** lines. Because the budget is **per agent**, the flight advisor (higher cost per conversation) usually reaches its budget first, while baggage-policy keeps answering.

## Task 2: See the block from three places

1. **The app:** In Edge, open `$url/docs` and send a flight question to **POST /chat**. The response has `"budget_blocked": true` and the fallback answer that points to the self-service site.
2. **Foundry:** On the **Cost Control** tab, the state changes to **Limit reached** (it can take a few minutes to update).
3. **Log Analytics:** Run **query 4** from `queries/log-analytics.kql`. It lists the `BUDGET_BLOCKED` events that the app logged.

## Task 3: Read the alert events

1. In the Azure portal, open your **skyassistalerts…** storage account and select **Queues** > **budget-alerts**.
2. Select a message to view it. It's a CloudEvent from Foundry with the budget `limit`, the `threshold`, and the agent name.
3. Notice that there are **many messages**. While usage is at or above a threshold, Foundry sends an event for every request that counts toward the cost control. Automation that emails people should keep only the first event per threshold, agent and period.

   > [Screenshot: alert message in the queue]

## Task 4: Restore service

1. On the **Cost Control** tab, select **skyassist-per-agent-daily** > **Edit**.
2. Change the **Amount (USD)** to `20.00` and save. The change takes effect within 15 minutes.

> Other ways to restore access: wait for the daily reset, change what the cost control applies to, or delete it.

## Task 5: Present the scorecard

1. Complete section 4 (guardrails) and section 6 (recommendation) of `FINOPS-SCORECARD.md`.
2. Present it to your table or instructor in three sentences:
   - What SkyAssist will cost per month at holiday peak, and per resolved conversation
   - What you changed to lower it, and what it did to quality
   - Which guardrails protect the budget, and what customers see when one is reached

### The FinOps loop you followed

| FinOps capability | Exercise | What you used |
|---|---|---|
| **Allocation** | 3 | Tags, Resource Graph, Foundry cost by agent |
| **Unit economics** | 4 | Load test: cost per resolved conversation, per agent |
| **Forecasting** | 5 | Measured unit cost × peak volume; Foundry month-end forecast |
| **Budgeting** | 6, 8 | Foundry cost control per agent, Event Grid alerts, Azure budget |
| **Optimization** | 7 | Model per agent, answer cap, logging, replicas |

## Task 6: Clean up

> **Important:** In this preview, a Foundry project that has cost controls **can't be deleted**. The request fails with HTTP **409** `CostControlInUse`, and deleting the resource group doesn't finish until the cost controls are gone.

1. In the Foundry portal, select **Monitor** > **Cost Control**, select **skyassist-per-agent-daily**, and select **Delete**.
2. In the Azure portal, open the resource group > **Cost Management** > **Budgets**, and delete **skyassist-platform-monthly**.
3. Follow your instructor's direction for the remaining resources. The lab environment may delete the resource group for you.

## Summary

You saw a per-agent budget block the more expensive agent while the app kept answering customers, read the alert events, restored service, and presented a forecast, optimizations and guardrails to the FinOps team.
