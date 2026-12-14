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
