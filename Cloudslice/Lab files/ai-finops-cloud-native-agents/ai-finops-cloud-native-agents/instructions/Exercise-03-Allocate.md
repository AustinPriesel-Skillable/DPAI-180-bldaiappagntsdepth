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
