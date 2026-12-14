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
