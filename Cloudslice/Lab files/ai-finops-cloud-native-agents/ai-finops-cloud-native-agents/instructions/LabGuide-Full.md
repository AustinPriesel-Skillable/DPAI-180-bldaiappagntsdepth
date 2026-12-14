# Lab guide: AI FinOps for Agents: Allocate, Forecast, and Control the Full Cost of a Cloud-Native Travel Agent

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

# Prerequisites

## Environment requirements

**Lab:** AI FinOps for Agents: Allocate, Forecast, and Control the Full Cost of a Cloud-Native Travel Agent · **Course:** Build cloud-native AI apps and agents · **Duration:** 2.5 hours

| Area | Requirement |
|---|---|
| Azure subscription | Cloud slice with one resource group per learner and **Owner** on it (the learner assigns the **Foundry User** role to the app's managed identity, and creates budgets) |
| Resource providers | Microsoft.CognitiveServices, Microsoft.App, Microsoft.ContainerRegistry, Microsoft.OperationalInsights, Microsoft.Insights, Microsoft.EventGrid, Microsoft.Storage, Microsoft.CostManagement |
| Allowed resources | Foundry resource and project, Container Apps environment and container app, Container Registry (Basic), Log Analytics workspace, Application Insights, Event Grid topic, Storage account |
| Region | One region with **gpt-5.4**, **gpt-5.4-mini** and Azure Container Apps (for example **East US 2**, please confirm) |
| Model quota per learner (Global Standard) | **gpt-5.4** 50K TPM; **gpt-5.4-mini** 50K TPM |
| Cost views (recommended) | **Cost Management Reader on the subscription**, so Foundry shows cost by agent and learners can open Cost analysis |
| Storage | **Shared key access allowed** on new storage accounts (the Event Grid alert is delivered to a storage queue) |
| VM | Windows 11, Microsoft Edge, **VS Code**, **Python 3.12**, **Azure CLI** with the **containerapp** extension, **PowerShell 7**. No Docker needed: Container Apps builds the image in the cloud. |
| Lab files | `C:\LabFiles\ai-finops-cloud-native-agents` |
| Internet access | `ai.azure.com`, `portal.azure.com`, `*.services.ai.azure.com`, `management.azure.com`, `login.microsoftonline.com`, `*.azurecontainerapps.io`, `*.azurecr.io`, `pypi.org`, `files.pythonhosted.org`, `mcr.microsoft.com`, Docker Hub (`registry-1.docker.io`, used by the cloud build for the `python:3.12-slim` base image) |
| Lifecycle | Delete the project's **cost controls** before deleting the resource group (`CostControlInUse`). Delete the resource group budget. |

## Learner knowledge

- Azure portal, Microsoft Foundry and Azure CLI basics
- Containers and Azure Container Apps basics (Day 1 of the course)
- Basic Python

# Exercise 1: Set up the Foundry project and the two agents

**Duration:** 20 minutes

In this exercise you create the Foundry project, deploy two models, connect Application Insights, and create the two agents exactly as the pilot team built them: both on the large model.

## Task 1: Create the Foundry project

1. Open Microsoft Edge, go to `https://ai.azure.com`, and sign in with your lab credentials:
   - **Username:** `@lab.CloudPortalCredential(User1).Username`
   - **Password:** `@lab.CloudPortalCredential(User1).Password`
2. Make sure the **New Foundry** toggle is **on**.
3. Select **Create a new project** (or select the project name in the upper-left corner, and then **Create new project**).
4. Enter the project name `skyassist-@lab.LabInstance.Id`.
5. Select **Advanced options** and set:
   - **Resource group:** `@lab.CloudResourceGroup(ResourceGroup1).Name`
   - **Location:** the region on the **Resources** tab
6. Select **Create project** and wait for the project overview to open.
7. Copy the **Project endpoint** into Notepad. It looks like `https://<resource>.services.ai.azure.com/api/projects/skyassist-<id>`.
8. Also note the **Foundry resource name** (the part before `.services.ai.azure.com`). You need it in Exercise 2.

## Task 2: Deploy the models

1. Select **Build** in the upper-right navigation, and then **Models** > **Deploy model** > **Deploy a base model**.
2. Search for **gpt-5.4**, select it, and select **Deploy** > **Default settings**. Keep the deployment name `gpt-5.4`.
3. Repeat for **gpt-5.4-mini**. Keep the deployment name `gpt-5.4-mini`.

| Model | Role in the lab |
|---|---|
| `gpt-5.4` | Larger, higher-cost model. The pilot uses it for both agents. |
| `gpt-5.4-mini` | Smaller, lower-cost model. You test it for the simpler agent in Exercise 7. |

## Task 3: Connect Application Insights

Foundry cost controls read usage from Application Insights.

1. Select **Agents** in the left pane, and then the **Traces** tab.
2. Select **Connect** > **Create new**, keep the suggested name and finish the wizard.

## Task 4: Create the flight-advisor agent

1. In VS Code, open `C:\LabFiles\ai-finops-cloud-native-agents\labfiles`.
2. In the Foundry portal, select **Agents** > **Create agent**. Enter the name `flight-advisor` and select **Create**.
3. In **Model**, select **gpt-5.4**.
4. Copy all the text from `agents/flight-advisor-instructions.txt` into **Instructions**, and select **Save**.
5. Test it: `What flights do you have from Seattle to San Francisco in the evening?` The answer mentions **CA105** at **99 USD** and ends with a **Resolution:** line.

## Task 5: Create the baggage-policy agent

1. Select **Agents** > **Create agent**. Enter the name `baggage-policy` and select **Create**.
2. In **Model**, select **gpt-5.4**.
3. Copy all the text from `agents/baggage-policy-instructions.txt` into **Instructions**, and select **Save**.
4. Test it: `How much is the first checked bag on a domestic flight?` The answer is **35 USD**.

   > [Screenshot: the two agents in the Agents list]

> **Discussion:** Baggage questions are short lookups in a fee table. Does this agent need the same large model as the flight advisor? Keep this question in mind for Exercise 7.

## Summary

You created the project, deployed gpt-5.4 and gpt-5.4-mini, connected Application Insights, and created both agents on gpt-5.4, as the pilot team did.

# Exercise 2: Deploy SkyAssist to Azure Container Apps

**Duration:** 20 minutes

SkyAssist is the customer-facing app. It receives a traveler's question, picks the right agent with simple keyword routing (no extra model call), calls the agent in Foundry, and returns the answer with the token usage. In this exercise you deploy it with the pilot's settings.

## Task 1: Review the app

1. In VS Code, open `app/main.py` and find these parts:
   - `route()` sends questions with words like *bag*, *suitcase* or *stroller* to **baggage-policy** and everything else to **flight-advisor**.
   - `call_agent()` calls the agent with **automatic retries turned off** (`max_retries=0`).
   - If Foundry returns HTTP 429 with the header `x-ms-budget-cause: budget_exceeded`, the app raises `BudgetBlocked` and returns a polite **fallback** answer instead of an error.
   - `MAX_OUTPUT_TOKENS` caps answer length, and `LOG_LEVEL=DEBUG` logs every prompt and answer in full.

## Task 2: Deploy the app

1. In VS Code, select **Terminal** > **New Terminal** (PowerShell) and sign in:

   ```powershell
   az login
   az extension add --name containerapp --upgrade
   ```

2. Set variables. Replace the values in angle brackets with your values from the **Resources** tab and Notepad:

   ```powershell
   $rg       = "@lab.CloudResourceGroup(ResourceGroup1).Name"
   $location = "<region from the Resources tab>"
   $endpoint = "<your project endpoint>"
   $foundry  = "<your Foundry resource name>"
   ```

3. Deploy the app with the pilot's settings. Container Apps builds the image in the cloud from the Dockerfile, so Docker isn't needed on your machine:

   ```powershell
   cd C:\LabFiles\ai-finops-cloud-native-agents\labfiles
   az containerapp up --name skyassist --resource-group $rg --location $location `
     --source ./app --ingress external --target-port 8000 `
     --env-vars PROJECT_ENDPOINT=$endpoint LOG_LEVEL=DEBUG MAX_OUTPUT_TOKENS=0
   ```

   This takes 5–8 minutes. It creates a **Container Registry**, a **Container Apps environment**, a **Log Analytics workspace** and the **skyassist** container app.

4. Apply the pilot's scaling and size: two always-on replicas of 1 vCPU and 2 GiB each.

   ```powershell
   az containerapp update --name skyassist --resource-group $rg `
     --min-replicas 2 --max-replicas 5 --cpu 1.0 --memory 2.0Gi
   ```

## Task 3: Give the app access to Foundry

The app signs in to Foundry with a **managed identity**, so no keys are stored.

1. Turn on the system-assigned identity and save its ID:

   ```powershell
   $principal = az containerapp identity assign --name skyassist --resource-group $rg `
     --system-assigned --query principalId -o tsv
   ```

2. Give it the **Foundry User** role on the Foundry resource:

   ```powershell
   $foundryId = az cognitiveservices account show --name $foundry --resource-group $rg --query id -o tsv
   az role assignment create --assignee-object-id $principal --assignee-principal-type ServicePrincipal `
     --role "Foundry User" --scope $foundryId
   ```

3. Role assignments can take a few minutes to apply.

## Task 4: Test SkyAssist

1. Get the app URL:

   ```powershell
   $url = "https://" + (az containerapp show --name skyassist --resource-group $rg --query properties.configuration.ingress.fqdn -o tsv)
   $url
   ```

2. Open `$url/docs` in Edge. Expand **POST /chat**, select **Try it out**, and send:

   ```json
   { "message": "My suitcase weighs 27 kg. What happens?", "channel": "web" }
   ```

3. Confirm the response shows `"agent": "baggage-policy"`, the `model`, the `usage` tokens, and an answer that mentions **100 USD**.

   > [Screenshot: /chat response in Swagger UI]

4. Send a flight question, such as `Can I upgrade my Basic fare to Business?`, and confirm it goes to **flight-advisor**.

> If you get an error that mentions permissions or 401/403, wait 2–3 minutes for the role assignment and try again.

## Summary

You deployed SkyAssist to Azure Container Apps with the pilot's settings, connected it to Foundry with a managed identity, and tested both agents through the app.

# Exercise 3: Allocate: tag and find untagged resources

**Duration:** 15 minutes

Cost that nobody owns can't be managed. Contoso Air's FinOps policy says every resource needs four tags, and model cost must be visible per agent. In this exercise you find the gaps and fix them.

| Tag | Value |
|---|---|
| `app` | `skyassist` |
| `cost-center` | `CC-AIR-200` |
| `env` | `pilot` |
| `owner` | your lab user name |

## Task 1: Find untagged resources

1. In the Azure portal, search for and open **Resource Graph Explorer**.
2. Open `queries/untagged-resources.kql` in VS Code, copy the query, and replace `<resource-group>` with your resource group name.
3. Paste it into Resource Graph Explorer and select **Run query**.
4. Every resource is listed, because nothing is tagged yet: the Foundry resource and project, Application Insights, the Container Registry, the Container Apps environment, the container app and the Log Analytics workspace.
5. Record the count in section 1 of `FINOPS-SCORECARD.md`.

   > [Screenshot: untagged resources]

## Task 2: Tag every resource

1. In the VS Code terminal, tag every resource in the resource group in one step:

   ```powershell
   $me = (az account show --query user.name -o tsv)
   az resource list --resource-group $rg --query "[].id" -o tsv | ForEach-Object {
     az tag update --resource-id $_ --operation Merge `
       --tags app=skyassist cost-center=CC-AIR-200 env=pilot owner=$me | Out-Null
   }
   ```

2. Tag the resource group too:

   ```powershell
   az group update --name $rg --tags app=skyassist cost-center=CC-AIR-200 env=pilot owner=$me
   ```

3. Run the Resource Graph query again. It should return no rows. If a resource is still listed, tag it in the portal (**Tags** on the resource page).

> **Why the merge operation?** `Merge` adds tags without removing the ones that a resource already has, such as tags that Container Apps or Foundry set themselves.

## Task 3: See allocation in Foundry

Tags allocate Azure resources. Inside one Foundry resource, Foundry goes one level deeper and attributes model cost to each **agent**.

1. In the Foundry portal, select **Monitor** > **Cost**.
2. In **Cost by agent**, select **Token usage**. You see **flight-advisor** and **baggage-policy** (from your tests) and **Non-agent requests**.
3. Note that both agents use the **gpt-5.4** deployment. When several agents share a deployment, the agent view is how you split the model bill between them.

## Task 4: See allocation in Cost Management

> Cost appears in Cost Management 8 to 24 hours after usage, and new tags apply to usage from the time they're added. Your instructor may show a resource group that ran yesterday.

1. In the Azure portal, open **Cost Management** > **Cost analysis** for your resource group.
2. Select **Group by** > **Tag** > **app**, and then **Group by** > **Resource type**.
3. Discuss: the Container Apps, Container Registry and Log Analytics costs are now under `app = skyassist`, next to the Foundry cost.

## Task 5 (optional): Make tagging automatic

Tagging by hand doesn't last. In production, assign the built-in Azure Policy **Inherit a tag from the resource group if missing** for each tag, so new resources get the tags automatically. Policy assignments can take up to 30 minutes to apply, so this lab only discusses it.

## Summary

You found untagged resources with Resource Graph, tagged everything for cost allocation, and saw model cost split by agent in Foundry.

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

# Exercise 6: Control: budgets, alerts and blocks

**Duration:** 20 minutes

Finance approves the launch with guardrails at two layers:

| Layer | Guardrail | What it protects |
|---|---|---|
| **Agents** | Foundry cost control with a **budget per agent**: alert at 80%, block at 100% | Model spend of each agent, enforced as requests run |
| **Platform** | Azure budget on the resource group, with email alerts | Everything in the resource group, including Container Apps and logs |

A Foundry cost control takes up to **15 minutes** to take effect. You create it now and test it in Exercise 8.

## Task 1: Create the alert destination

A cost control **Send alert** action sends events to an **Azure Event Grid topic** that uses the **CloudEvents v1.0** schema. To see the events without writing code, you send them on to a **storage queue**.

1. In the VS Code terminal, create the topic, a storage account and a queue:

   ```powershell
   $suffix  = Get-Random -Maximum 99999
   $topic   = "skyassist-cost-alerts-$suffix"
   $storage = "skyassistalerts$suffix"

   az eventgrid topic create --name $topic --resource-group $rg --location $location `
     --input-schema cloudeventschemav1_0
   az storage account create --name $storage --resource-group $rg --location $location --sku Standard_LRS
   az storage queue create --name budget-alerts --account-name $storage --auth-mode login
   ```

   If the queue command reports a permissions error, create the queue in the Azure portal: open the storage account > **Queues** > **+ Queue**, and name it `budget-alerts`.

2. Send the topic's events to the queue:

   ```powershell
   $topicId   = az eventgrid topic show --name $topic --resource-group $rg --query id -o tsv
   $storageId = az storage account show --name $storage --resource-group $rg --query id -o tsv
   az eventgrid event-subscription create --name to-queue --source-resource-id $topicId `
     --endpoint-type storagequeue --endpoint "$storageId/queueServices/default/queues/budget-alerts" `
     --event-delivery-schema cloudeventschemav1_0
   ```

3. Tag the new resources, as in Exercise 3:

   ```powershell
   foreach ($id in @($topicId, $storageId)) {
     az tag update --resource-id $id --operation Merge --tags app=skyassist cost-center=CC-AIR-200 env=pilot owner=$me | Out-Null
   }
   ```

## Task 2: Create the Foundry cost control

1. In the Foundry portal, select **Monitor** > **Cost Control** > **Create**.
2. **Cost control name:** `skyassist-per-agent-daily`
3. **What does it apply to?** Select **Add filter** > **Agent**, and select **flight-advisor** and **baggage-policy**.
4. **How should the budget be shared?** Select **Budget per** > **Agent**. Each agent gets the full amount, so one busy agent can't use up the other's budget.
5. **Set the budget:**
   - **Budget type:** **Spending**
   - **Amount (USD):** `1.00`
   - **Resets:** **Daily**
   - **Start date:** today; **End date:** the day after tomorrow
6. **Threshold actions:**
   - **Add threshold** > **Send alert** at **80%** > **Azure Event Grid topic:** select your `skyassist-cost-alerts-…` topic
   - **Add threshold** > **Block usage** at **100%**
7. **Usage data:** confirm your Application Insights resource is selected.
8. Select **Create**. Note the time: ______

   > [Screenshot: cost control with budget per agent, alert and block]

> **Why 1 USD a day?** It's small so that you can reach it in the lab. In production you'd set a monthly budget per agent from your forecast in Exercise 5, for example the forecast plus 20%.

## Task 3: Create an Azure budget for the platform

The Foundry cost control covers model calls. Container Apps, the registry and Log Analytics need an **Azure budget**.

1. In the Azure portal, open your resource group and select **Cost Management** > **Budgets** > **+ Add**.
2. Set:
   - **Name:** `skyassist-platform-monthly`
   - **Reset period:** **Monthly**
   - **Amount:** `50`
3. Select **Next**. Add two alert conditions:
   - **Actual**, **80%**
   - **Forecasted**, **100%**
4. Enter your email in **Alert recipients**, and select **Create**.

| | Foundry cost control | Azure budget |
|---|---|---|
| Covers | Model calls of Foundry agents and deployments | Any Azure resource in the scope |
| Counts | As requests run (estimated) | From Cost Management billing data (8–24 hours) |
| Can block | **Yes** | No, it alerts (it can trigger an action group) |

## Summary

You created an Event Grid topic that forwards cost alerts to a storage queue, a Foundry cost control with a daily budget for each agent (alert at 80%, block at 100%), and an Azure budget for the platform resources.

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

# Appendix: Troubleshooting

| Problem | Cause | Fix |
|---|---|---|
| `az containerapp up` fails while building | The cloud build can't pull the base image, or the region doesn't allow the registry | Check internet access to Docker Hub and `mcr.microsoft.com`. Run the command again; it reuses what it already created. |
| `az containerapp` isn't recognized | The extension isn't installed | `az extension add --name containerapp --upgrade` |
| /chat returns 500 and the log mentions 401 / 403 or `PermissionDenied` | The managed identity has no role on Foundry yet | Wait 2–5 minutes after the role assignment. Check it with `az role assignment list --scope $foundryId -o table`. |
| `az role assignment create` says the role doesn't exist | Older environments use the earlier role name | Use `--role "Azure AI User"` instead of "Foundry User". |
| /chat returns 500 with "agent not found" | Agent name differs from `flight-advisor` / `baggage-policy` | Rename the agents, or set `FLIGHT_AGENT` and `BAGGAGE_AGENT` with `az containerapp update --set-env-vars`. |
| `loadtest.py` shows `HTTP 502` or timeouts | The app is starting a new revision, or the replica is too busy | Wait one minute and run again. Use `--parallel 2`. |
| Every answer shows `missing facts` | The agent didn't get its instructions, or answers are cut short by `MAX_OUTPUT_TOKENS` | Check the agent instructions in Foundry. Raise `MAX_OUTPUT_TOKENS`. |
| Log Analytics queries return nothing | Logs take 5–10 minutes to arrive, or the workspace uses the classic table | Wait and run again. Use `ContainerAppConsoleLogs_CL` and `Log_s` instead. |
| Cost cards in Foundry are empty | Cost appears 8–24 hours after usage | Use **Token usage** views in the lab. |
| Event subscription creation fails | Microsoft.EventGrid isn't registered, or the queue doesn't exist | Register the provider; create the `budget-alerts` queue in the portal. |
| The Event Grid topic shows "Unsupported Azure Event Grid input schema" in Foundry | The topic wasn't created with CloudEvents v1.0 | Create the topic again with `--input-schema cloudeventschemav1_0`. |
| No messages in the queue | Usage hasn't reached 80%, or the alert can take a few minutes | Check **Closest to limit** on the Cost Control tab. |
| Nothing is blocked in Exercise 8 | The cost control isn't active yet (up to 15 minutes), or usage is below 1 USD | Wait, and run the load test again with a new label. |
| Blocked too early in Exercise 7 | Earlier traffic today already counted toward the daily budget | Edit the cost control and raise the amount, then lower it again before Exercise 8 (each change takes up to 15 minutes). |
| Can't delete the project (`CostControlInUse`) | The project still has cost controls | Delete the cost controls first. |

# Appendix: Reference

- [View project, agent, and model costs (preview)](https://learn.microsoft.com/azure/foundry/how-to/view-project-costs)
- [Cost controls overview (preview)](https://learn.microsoft.com/azure/foundry/concepts/cost-controls)
- [Create and manage cost controls (preview)](https://learn.microsoft.com/azure/foundry/how-to/create-cost-controls)
- [Cost optimization overview for Microsoft Foundry](https://learn.microsoft.com/azure/foundry/concepts/optimize-costs)
- [Azure Container Apps: deploy from source with az containerapp up](https://learn.microsoft.com/azure/container-apps/containerapp-up)
- [Azure Container Apps billing](https://learn.microsoft.com/azure/container-apps/billing)
- [Azure Monitor Logs cost calculations](https://learn.microsoft.com/azure/azure-monitor/logs/cost-logs)
- [Tutorial: Create and manage budgets](https://learn.microsoft.com/azure/cost-management-billing/costs/tutorial-acm-create-budgets)
- [FinOps Framework](https://learn.microsoft.com/cloud-computing/finops/framework/finops-framework)
