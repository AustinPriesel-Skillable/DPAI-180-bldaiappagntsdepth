# Trainer notes

## Where this lab fits

**Course:** Build cloud-native AI apps and agents · **Day 3, Module 7** (FinOps for AI) · Hands-on lab "AI FinOps for agents".

It is deliberately different from the "AI FinOps for agents" lab in the Accelerate Agentic AI course:

| Accelerate Agentic AI lab | This lab |
|---|---|
| One agent, tokens only | Two agents **plus** the platform: Container Apps compute, Log Analytics, registry |
| Token budget, one total | **Spending** budget **per agent**, Event Grid alert + block, plus an **Azure budget** |
| Model router + shorter answers | Right-size the model **per agent**, answer cap, logging level, replica sizing |
| Evaluation with Foundry evaluators | Fact-check in the load test (expected facts per question) |
| — | **Allocation** with tags and Resource Graph; **forecast** at peak volume |
| — | App-level **fallback** when a budget blocks an agent |

## Timing

- Container Apps build in Exercise 2 takes 5–8 minutes. Use the time to explain the app code.
- The cost control (Exercise 6) needs up to 15 minutes before it blocks. Exercise 7 fills that time.
- Log Analytics needs 5–10 minutes; run the log queries at the end of an exercise if needed.

## What to expect

Numbers vary from run to run. Typical shape with the example rates:

| Metric | Baseline | Optimized |
|---|---|---|
| baggage-policy model | gpt-5.4 | gpt-5.4-mini |
| baggage-policy est. cost per conversation | Higher | Much lower |
| Output tokens per conversation | Higher | Lower (capped) |
| Log Analytics per run | DEBUG lines with full prompts | INFO only, much smaller |
| Peak forecast | Highest | Large reduction, mostly from the model change |
| Quality pass % | Most questions | About the same; check any drop |

The cost numbers use **example rates** from `scripts/prices.json`, not real prices. Say this clearly.

## Answers to check

- CA105 evening SEA–SFO at 99 USD; CA332 JFK–LHR at 499 USD; upgrade on CA330 399 USD
- Flex on CA103: 119 × 1.4 = 166.60 USD; Business on CA520: 129 × 3 = 387 USD
- 500 USD Business ticket: 6,000 miles
- 27 kg suitcase: 100 USD overweight fee; pet in cabin 125 USD; surfboard 150 USD

The quality check is a simple keyword check (`expected_facts` in the dataset). Use it as a smoke test, not a full evaluation. For a deeper check, point learners to Foundry evaluations.

## Talking points

- The full cost of an agent = tokens + compute + logs + storage. Logs are the cost people forget.
- Allocation first: you can't optimize what you can't attribute.
- Budget **per agent** keeps one busy agent from starving the others.
- A cost-control block is HTTP 429 with `x-ms-budget-cause: budget_exceeded`. Don't retry it; degrade gracefully.
- Foundry cost controls act as requests run; Azure budgets alert from billing data later. Use both.

## Before class

- [ ] Confirm gpt-5.4 and gpt-5.4-mini quota in the lab region.
- [ ] Confirm `az containerapp up --source` works from the lab VM (cloud build needs Docker Hub access).
- [ ] Run the lab once the day before, so you can show real cost data in Cost analysis and Foundry.
- [ ] Confirm the lab cleanup deletes cost controls before the resource group.
