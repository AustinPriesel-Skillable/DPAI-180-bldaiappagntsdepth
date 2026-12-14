# SkyAssist FinOps scorecard

Fill this in as you go. You present it in Exercise 8.

## 1. Allocation (Exercise 3)

| Check | Result |
|---|---|
| Resources in the resource group | |
| Untagged resources found | |
| Untagged resources after tagging | |
| Tags used | app=skyassist, cost-center=CC-AIR-200, env=pilot, owner=<you> |

## 2. Baseline unit economics (Exercise 4)

| Metric | Baseline |
|---|---|
| Conversations served | |
| Quality pass % | |
| Tokens per conversation | |
| Output tokens per conversation | |
| Est. cost per resolved conversation (example rates) | |
| flight-advisor: est. cost per conversation | |
| baggage-policy: est. cost per conversation | |
| Log Analytics MB ingested for the run | |

## 3. Holiday peak estimate (Exercise 5)

| Item | Monthly estimate (example rates) |
|---|---|
| Model calls - flight-advisor | |
| Model calls - baggage-policy | |
| Container Apps compute | |
| Log Analytics ingestion | |
| Total | |

## 4. Guardrails (Exercises 6 and 8)

| Guardrail | Setting | Tested? |
|---|---|---|
| Foundry cost control | | |
| Alert events in the storage queue | | |
| Azure budget on the resource group | | |
| App fallback when blocked | | |

## 5. Optimization (Exercise 7)

| Metric | Baseline | Optimized | Change |
|---|---|---|---|
| Quality pass % | | | |
| Tokens per conversation | | | |
| Est. cost per resolved conversation | | | |
| Log Analytics MB per run | | | |
| Monthly estimate at peak | | | |

## 6. Recommendation

Three sentences for the Contoso Air FinOps review: what SkyAssist will cost at holiday peak, what you changed to lower it, and which guardrails protect the budget.

>
