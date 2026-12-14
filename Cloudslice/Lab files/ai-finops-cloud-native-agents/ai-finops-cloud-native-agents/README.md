# AI FinOps for Agents: Allocate, Forecast, and Control the Full Cost of a Cloud-Native Travel Agent

**Course:** Build cloud-native AI apps and agents (Day 3, Module 7) · **Duration:** about 2 hours 30 minutes · **Level:** Advanced

## Scenario

Contoso Air runs **SkyAssist**, a travel assistant for customers on the website and for agents in the call center. SkyAssist is a containerized Python app on **Azure Container Apps** that calls two **Microsoft Foundry** agents:

| Agent | Handles |
|---|---|
| **flight-advisor** | Fares, schedules, changes, delays and upgrades |
| **baggage-policy** | Baggage allowance and fees |

The pilot team built both agents on the largest model, runs the app on two always-on replicas, and logs every prompt and answer. The holiday peak is coming, with up to 20,000 conversations a day. Before the launch, the Contoso Air FinOps team asks you, the AI engineer, for four things:

1. **Allocate** – every cost must have an owner: tag the resources and attribute model cost to each agent.
2. **Forecast** – estimate the monthly cost at holiday peak, including tokens, compute and logs, not only tokens.
3. **Control** – put budgets and alerts in place, and make sure customers still get an answer when a budget is reached.
4. **Optimize** – lower the cost per resolved conversation without losing answer quality.

## How this lab differs from a tokens-only view

An agent's bill isn't only model tokens. This lab follows the **full cost of a cloud-native agent**:

| Cost | Where it comes from | Lever in this lab |
|---|---|---|
| Model tokens | Foundry agents (gpt-5.4, gpt-5.4-mini) | Right-size the model per agent, cap answer length |
| Compute | Azure Container Apps replicas | Fewer always-on replicas, smaller replicas |
| Logs | Log Analytics ingestion (billed per GB) | Stop logging full prompts in production |
| Registry and storage | Container Registry, storage queue | Tag and allocate |

## What you'll learn

- Allocate agent and platform costs with tags, Azure Resource Graph and Foundry's cost-by-agent view
- Measure unit economics per agent and per resolved conversation
- Forecast peak cost from measured token use
- Set a Foundry cost control with a **budget per agent**, an **Event Grid alert** and a **block**, plus an Azure budget for the platform
- Build a graceful fallback in the app when a budget blocks an agent
- Optimize model choice, answer length, replicas and logging, and prove quality holds

## Exercises

| # | Exercise | Time |
|---|---|---|
| 1 | Set up the Foundry project and the two agents | 20 min |
| 2 | Deploy SkyAssist to Azure Container Apps | 20 min |
| 3 | Allocate: tag and find untagged resources | 15 min |
| 4 | Measure the baseline unit economics | 20 min |
| 5 | Forecast the holiday peak | 10 min |
| 6 | Control: budgets, alerts and blocks | 20 min |
| 7 | Optimize the agents and the platform | 25 min |
| 8 | Operate: hit the budget, review and clean up | 20 min |

## Repository layout

```
instructions/                 lab guide (one file per exercise) and LabGuide-Full.md
labfiles/
  app/                        SkyAssist (FastAPI) source and Dockerfile
  agents/                     instructions for flight-advisor and baggage-policy
  data/traveler-questions.jsonl  30 traveler questions with expected facts
  scripts/                    loadtest.py, estimate_peak.py, compare_runs.py, prices.json
  queries/                    Log Analytics and Resource Graph queries
  FINOPS-SCORECARD.md         the scorecard you fill in
trainer/                      trainer notes
```

All companies, people, flights and prices in this lab are fictional.
