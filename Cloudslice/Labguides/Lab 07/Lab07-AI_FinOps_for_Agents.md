# Lab 07: AI FinOps for agents

## Introduction

An AI agent’s bill isn’t only model tokens. A cloud-native agent also pays for the compute that hosts it, the logs it writes, and the registry and storage around it. Teams that watch only tokens are surprised by the rest of the bill, and teams without guardrails find out about a runaway agent from the invoice.

In this lab you take a working travel assistant, built the way a pilot team usually builds one, and apply the FinOps loop to its **full cost**. You allocate every cost to an owner, measure the cost of one conversation, forecast the holiday peak, put budgets and blocks in place, and optimize the agents and the platform without losing answer quality.

The lab uses these Azure services:
- **Microsoft Foundry** hosts two prompt agents on **gpt-5.4** and **gpt-5.4-mini**, shows usage by agent, and enforces **cost controls** with a budget for each agent.
- **Azure Container Apps** runs the SkyAssist app, a containerized Python (FastAPI) service that calls the agents with a managed identity.
- **Log Analytics** and **Application Insights** collect the app’s logs and the agents’ usage.
- **Azure Event Grid** and a **storage queue** receive the budget alerts.
- **Azure Resource Graph**, **tags** and **Cost Management** allocate the costs and add a budget for the platform.


>[!Note] All companies, people, flights and prices in this lab are fictional. The cost figures that the lab scripts print use **example rates** from `scripts\prices.json`, not real Azure prices.

## Scenario

**Contoso Air** runs **SkyAssist**, a travel assistant for customers on the website and for agents in the call centre. SkyAssist is a containerized Python app on Azure Container Apps that sends each question to one of two Foundry agents:

| Agent | Handles |
|---|---|
| **flight-advisor** | Fares, schedules, changes, delays and upgrades |
| **baggage-policy** | Baggage allowance and fees |

The pilot team built both agents on the largest model, runs the app on two always-on replicas, and logs every prompt and answer. The holiday peak is coming, with up to **20,000 conversations a day**. Before the launch, the Contoso Air FinOps team asks you, the AI engineer, for four things:

1. **Allocate:** every cost must have an owner. Tag the resources and attribute model usage to each agent.

1. **Forecast:** estimate the monthly cost at holiday peak, including tokens, compute and logs, not only tokens.

1. **Control:** put budgets and alerts in place, and make sure customers still get an answer when a budget is reached.

1. **Optimize:** lower the cost per resolved conversation without losing answer quality.

    You record your results in a **FinOps scorecard** and present it at the end of the lab.

    | Cost | Where it comes from | Lever in this lab |
    |---|---|---|
    | Model tokens | Foundry agents (gpt-5.4, gpt-5.4-mini) | Right-size the model per agent, cap the answer length |
    | Compute | Azure Container Apps replicas | Fewer and smaller always-on replicas |
    | Logs | Log Analytics ingestion (billed per GB) | Stop logging full prompts in production |
    | Registry and storage | Container Registry, storage queue | Tag and allocate |


### Objectives

By the end of this lab, you’ll be able to:
- Allocate agent and platform costs with tags, Azure Resource Graph and Foundry’s usage-by-agent view
- Measure unit economics per agent and per resolved conversation
- Forecast the peak monthly cost from measured token use, compute and logs
- Set a Foundry cost control with a **budget per agent**, an **Event Grid alert** and a **block**, plus an Azure budget for the platform
- Explain how the app degrades gracefully when a budget blocks an agent
- Optimize model choice, answer length, logging and replicas, and prove that answer quality holds


### Prerequisites

| Area | Requirement |
|---|---|
| Azure | Cloud slice credentials with **Owner** on **ResourceGroup1**. You assign the **Foundry User** role to yourself and to the app’s managed identity, and you create budgets. |
| Region | A region that offers **gpt-5.4**, **gpt-5.4-mini** and Azure Container Apps, such as **East US** |
| Model quota | **gpt-5.4** and **gpt-5.4-mini**, Global Standard, about 50K tokens per minute each |
| Lab VM | Windows 11, Microsoft Edge, VS Code, Python 3.11 or later, Azure CLI and PowerShell 7. Docker isn’t needed, because Container Apps builds the image in the cloud. |
| Lab files | `C:\Lab files\ai-finops-cloud-native-agents` |
| Knowledge | Azure portal, Microsoft Foundry and Azure CLI basics; Azure Container Apps basics; basic Python |

The lab files contain:

| Folder or file | Contents |
|---|---|
| `app\` | The SkyAssist source (`main.py`), `requirements.txt` and the `Dockerfile` |
| `agents\` | The instructions for **flight-advisor** and **baggage-policy** |
| `data\traveler-questions.jsonl` | 30 traveler questions, each with the facts that a good answer must contain |
| `scripts\` | `loadtest.py`, `compare_runs.py`, `estimate_peak.py` and the example rates in `prices.json` |
| `queries\` | The Resource Graph query for untagged resources and the Log Analytics queries |
| `FINOPS-SCORECARD.md` | The scorecard that you fill in during the lab |

## Architecture

![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image1.png)

| Step | What happens |
|---|---|
| 1 | Travelers, or the load test on the lab VM, send questions to the **skyassist** container app. |
| 2 | The app picks an agent with simple keyword routing and calls it in Foundry with its managed identity. |
| 3 | Each agent answers with its model deployment: **gpt-5.4**, or **gpt-5.4-mini** after optimization. |
| 4 | The app writes its console logs to **Log Analytics**, which bills per GB ingested. |
| 5 | Foundry reports agent usage to **Application Insights**, where the cost control reads it. |
| 6 | At **80%** of an agent’s budget, the cost control sends an alert to an **Event Grid topic**, which forwards it to a **storage queue**. |
| 7 | At **100%**, the cost control blocks the agent with HTTP 429, and the app returns a polite fallback answer instead of an error. |
| 8 | An **Azure budget** on the resource group covers the platform costs: Container Apps, registry, logs and storage. |

## Exercise 1: Set up the Foundry project and the two agents

In this exercise you prepare the lab VM, create the Foundry resource and project, deploy two models, check Application Insights, and create the two agents exactly as the pilot team built them: both on the large model.

### Task 1: Prepare the lab VM

1. Open **VS Code**, select **File** \> **Open Folder**, browse to `C:\Lab files`, select the **ai-finops-cloud-native-agents** folder, and select **Select Folder**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image2.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image3.png)

1. Select **Terminal** \> **New Terminal**, and check that the terminal is **PowerShell 7**. The version must start with **7**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image4.png)

    `$PSVersionTable.PSVersion`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image5.png)

    >[!Note] If the version starts with 5, select the drop-down arrow next to **+** in the terminal and choose **PowerShell 7 (pwsh)**.

1. Check the Python and Azure CLI versions:

    ```powershell
    python --version
    (az version | ConvertFrom-Json).'azure-cli'
    ```

    - Python must be **3.11** or later. The lab scripts use only the Python standard library, so a newer version such as 3.15 also works. If `az` isn’t recognized, close and reopen VS Code.


1. Install or update the Azure Container Apps extension for the Azure CLI:

    `az extension add --name containerapp --upgrade`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image6.png)

    >[!Note] If an `az` command fails with **Permission denied** or **Access is denied** on a folder under `.azure\cliextensions` (for example **azure-devops** or **horizondb**), an extension from an earlier lab is locked. Give the Azure CLI a new, clean extension folder, and then add the extension again:

    ```powershell
    New-Item -ItemType Directory -Path "$env:USERPROFILE\.azure\cliextensions2" -Force | Out-Null
    [Environment]::SetEnvironmentVariable("AZURE_EXTENSION_DIR", "$env:USERPROFILE\.azure\cliextensions2", "User")
    $env:AZURE_EXTENSION_DIR = "$env:USERPROFILE\.azure\cliextensions2"
    az extension add --name containerapp --upgrade
    ```


### Task 2: Create the Foundry resource and project

1. Open Microsoft Edge and go to +++https://portal.azure.com+++. Enter the **Username** from the **Resources** tab and select **Next**. Enter the **Temporary Access Pass** and select **Sign in**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image7.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image8.png)

1. On the Azure portal home page, under **Azure services**, select **Foundry**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image9.png)

1. In the left menu, expand **All models, agents & tools** and select **Microsoft Foundry**. Then select **+ Create**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image10.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image11.png)

1. On the **Basics** tab, enter these values, and then select **Next**:

    - **Subscription:** @lab.CloudSubscription.Name
    - **Resource group: @lab.CloudResourceGroup(ResourceGroup1).Name
    - **Name:** a unique name, for example `FinOps<your lab ID>`
    - **Region: East US**, or the region on the **Resources** tab that offers gpt-5.4

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image12.png)


1. Keep the new **Application insights** resource that the wizard suggests, and enter `skyassist` as the **Default project name**. Select **Review + create**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image13.png)

    >[!Note] The wizard creates Application Insights together with the Foundry resource. Foundry cost controls read the agents’ usage from it.

1. Review the settings and select **Create**. When the deployment is complete, select **Go to resource**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image14.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image15.png)

1. On the Foundry resource page, select **Go to Foundry portal**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image16.png)

1. On the project overview in the Foundry portal, copy the **Project endpoint** into Notepad. It looks like `https://<resource>.services.ai.azure.com/api/projects/skyassist`.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image17.png)

1. Also note the **Foundry resource name**, the part of the endpoint before `.services.ai.azure.com`. You need both values in Exercise 2.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image18.png)

1. Give your own account the **Foundry User** role so that you can create agents. In the Azure portal, open the Foundry resource, select **Access control (IAM)** \> **+ Add** \> **Add role assignment**, select **Foundry User**, and select **Next**. Select **+ Select members**, select your lab user, and then select **Review + assign** twice.

    >[!Note] If **Foundry User** isn’t listed, select **Azure AI User**. The role can take up to 5 minutes to apply. If the Foundry portal shows **You don’t have permission to create agents in this project**, wait and refresh the page.


### Task 3: Deploy the models

1. In the Foundry portal, select **Build** in the upper-right navigation, and then select **Models** \> **Deploy model** \> **Deploy a base model**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image19.png)

1. Search for `gpt-5.4`, select it, and select **Deploy** \> **Default settings**. Keep the deployment name `gpt-5.4`.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image20.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image21.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image22.png)

1. Repeat the steps for **gpt-5.4-mini**, and keep the deployment name `gpt-5.4-mini`.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image23.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image24.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image25.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image26.png)

    | Model | Role in the lab |
    |---|---|
    | `gpt-5.4` | Larger, higher-cost model. The pilot uses it for both agents. |
    | `gpt-5.4-mini` | Smaller, lower-cost model. You test it for the simpler agent in Exercise 7. |


### Task 4: Check Application Insights

Foundry cost controls read usage from Application Insights, so the project needs one. The Foundry wizard already connected it in Task 2.

1. In the Foundry portal, in the left pane under **Observe**, select **Traces**. The page shows **No project traces yet** with filters such as **Tokens (In)** and **Estimated Cost**, which means that Application Insights is connected. Traces appear after you test the agents.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image27.png)

    >[!Note] If the page shows a **Connect** button instead, select **Connect** \> **Create new**, keep the suggested name, and finish the wizard.


### Task 5: Create the flight-advisor agent

1. In the Foundry portal, select **Agents** \> **New agent** (or **Create agent**). Enter the name `flight-advisor` and select **Create**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image28.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image29.png)

1. In **Model**, select **gpt-5.4**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image30.png)

1. In VS Code, open `labfiles\agents\flight-advisor-instructions.txt`, copy all the text, paste it into **Instructions**, and select **Save**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image31.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image32.png)

1. Test the agent in the playground with this question:

    `What flights do you have from Seattle to San Francisco in the evening?`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image33.png)

    - The answer mentions **CA105** at **99 USD** and ends with a **Resolution:** line.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image34.png)


### Task 6: Create the baggage-policy agent

1. Select **Agents** \> **New agent**. Enter the name `baggage-policy` and select **Create**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image35.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image36.png)

1. In **Model**, select **gpt-5.4**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image37.png)

1. Copy all the text from `labfiles\agents\baggage-policy-instructions.txt` into **Instructions**, and select **Save**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image38.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image39.png)

1. Test the agent with this question:

    `How much is the first checked bag on a domestic flight?`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image40.png)

    - The answer is **35 USD**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image41.png)


1. Select **Agents** and confirm that both agents are listed. The names must be exactly `flight-advisor` and `baggage-policy`, because the app calls the agents by these names.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image42.png)

    **Discussion:** Baggage questions are short lookups in a fee table. Does this agent need the same large model as the flight advisor? Keep this question in mind for Exercise 7.


## Summary

You prepared the lab VM, created the Foundry resource and project, deployed gpt-5.4 and gpt-5.4-mini, checked Application Insights, and created both agents on gpt-5.4, as the pilot team did.

## Exercise 2: Deploy SkyAssist to Azure Container Apps

SkyAssist is the customer-facing app. It receives a traveler’s question, picks the right agent with simple keyword routing (no extra model call), calls the agent in Foundry, and returns the answer with its token usage. In this exercise you deploy it with the pilot’s settings.

### Task 1: Review the app

1. In VS Code, open `labfiles\app\main.py` and find these parts:

    - `route()` sends questions with words such as *bag*, *suitcase* or *stroller* to **baggage-policy**, and everything else to **flight-advisor**.
    - `get_client()` creates the Foundry client with **automatic retries turned off** (`max_retries=0`), because a budget block must not be retried.
    - `call_agent()` raises `BudgetBlocked` when Foundry returns HTTP 429 with the header `x-ms-budget-cause: budget_exceeded`. The `/chat` endpoint then returns a polite **fallback** answer instead of an error.
    - `MAX_OUTPUT_TOKENS` caps the answer length (0 means no cap), and `LOG_LEVEL=DEBUG` logs every prompt and answer in full.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image43.png)


1. Open `labfiles\app\Dockerfile`. Container Apps builds the container image from this file in the cloud.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image44.png)


### Task 2: Deploy the app

1. In the VS Code terminal, sign in to Azure:

    `az login`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image45.png)

1. In the **Sign in** window, select **Work or school account** and **Continue**. Enter the **Username** from the **Resources** tab and select **Next**, enter the **Temporary Access Pass** and select **Sign in**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image46.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image47.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image48.png)

1. If you’re asked to sign in to all apps on the device, select **Yes**, and then select **Done**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image49.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image50.png)

1. Back in the terminal, press **Enter** to keep the lab subscription.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image51.png)

1. Set the variables. Replace the values in angle brackets with your region and the values that you saved in Notepad:

    ```powershell
    $rg       = "ResourceGroup1"
    $location = "<region of your Foundry resource, for example eastus>"
    $endpoint = "<your project endpoint>"
    $foundry  = "<your Foundry resource name>"
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image52.png)

1. Go to the lab files folder and deploy the app with the pilot’s settings:

    ```powershell
    Set-Location "C:\Lab files\ai-finops-cloud-native-agents\ai-finops-cloud-native-agents\labfiles"
    az containerapp up --name skyassist --resource-group $rg --location $location `
      --source ./app --ingress external --target-port 8000 `
      --env-vars PROJECT_ENDPOINT=$endpoint LOG_LEVEL=DEBUG MAX_OUTPUT_TOKENS=0
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image53.png)

    - The command creates a **Container Registry**, a **Container Apps environment**, a **Log Analytics workspace** and the **skyassist** container app, and builds the image in the cloud. Wait until it reports that the container app was created and deployed.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image54.png)

    >[!Note] Keep the quotation marks around the folder path, because it contains a space.


1. Apply the pilot’s scaling and size: two always-on replicas of 1 vCPU and 2 GiB each.

    ```powershell
    az containerapp update --name skyassist --resource-group $rg `
      --min-replicas 2 --max-replicas 5 --cpu 1.0 --memory 2.0Gi
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image55.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image56.png)


### Task 3: Give the app access to Foundry

The app signs in to Foundry with a **managed identity**, so no keys are stored.

1. Turn on the system-assigned identity and save its ID:

    ```powershell
    $principal = az containerapp identity assign --name skyassist --resource-group $rg `
      --system-assigned --query principalId -o tsv
    $principal
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image57.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image58.png)

1. Give the identity the **Foundry User** role on the Foundry resource, and restart the app so that it gets a new token:

    ```powershell
    $foundryId = az cognitiveservices account show --name $foundry --resource-group $rg --query id -o tsv
    az role assignment create --assignee-object-id $principal --assignee-principal-type ServicePrincipal `
      --role "Foundry User" --scope $foundryId
    $rev = az containerapp revision list --name skyassist --resource-group $rg --query "[0].name" -o tsv
    az containerapp revision restart --name skyassist --resource-group $rg --revision $rev
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image59.png)

    >[!Note] If the command says that the role doesn’t exist, use `--role "Azure AI User"` instead. Role assignments can take up to 5 minutes to apply.


### Task 4: Test SkyAssist

1. Get the app URL and copy it into Notepad:

    ```powershell
    $url = "https://" + (az containerapp show --name skyassist --resource-group $rg `
      --query properties.configuration.ingress.fqdn -o tsv)
    $url
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image60.png)

    >[!Note] If you open the URL on its own in the browser, it shows `{"detail":"Not Found"}`. That’s expected, because SkyAssist has no home page. Always add `/docs` to the URL.

1. In Edge, open the app URL followed by `/docs`. The Swagger UI page opens. Expand **POST /chat** and select **Try it out**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image61.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image62.png)

1. Replace the request body with this question and select **Execute**:

    `{ "message": "My suitcase weighs 27 kg. What happens?", "channel": "web" }`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image63.png)

1. Under **Response body**, confirm that the response shows `"agent": "baggage-policy"`, the `model`, the `usage` tokens, and an answer that mentions **100 USD**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image64.png)

1. Send a flight question in the same way, and confirm that it goes to **flight-advisor**:

    `{ "message": "Can I upgrade my Basic fare to Business?", "channel": "callcenter" }`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image65.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image66.png)

    >[!Note] If `/chat` returns **500 Internal Server Error**, read the app log with `az containerapp logs show --name skyassist --resource-group $rg --type console --tail 40`. A **403** error that mentions **agents/write** means that the managed identity doesn’t have the Foundry User role yet. Repeat Task 3, step 2, wait 5 minutes, and try again.


## Summary

You deployed SkyAssist to Azure Container Apps with the pilot’s settings, connected it to Foundry with a managed identity, and tested both agents through the app.

## Exercise 3: Allocate: tag and find untagged resources

Cost that nobody owns can’t be managed. Contoso Air’s FinOps policy says that every resource needs four tags, and that model usage must be visible for each agent. In this exercise you find the gaps and fix them.

| Tag | Value |
|---|---|
| `app` | `skyassist` |
| `cost-center` | `CC-AIR-200` |
| `env` | `pilot` |
| `owner` | your lab user name |

### Task 1: Find untagged resources

1. In the Azure portal, search for `Resource Graph Explorer` and open it.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image67.png)

1. In VS Code, open `labfiles\queries\untagged-resources.kql`, copy the query, and replace `<resource-group>` with **ResourceGroup1**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image68.png)

1. Paste the query into Resource Graph Explorer and select **Run**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image69.png)

1. Every resource is listed, because nothing is tagged yet: the Foundry resource and project, Application Insights, the Container Registry, the Container Apps environment, the container app and the Log Analytics workspaces. Note the number of results at the bottom of the list.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image70.png)

1. In VS Code, open `labfiles\FINOPS-SCORECARD.md`. In section **1. Allocation**, type the number of resources between the last two `|` symbols of the rows **Resources in the resource group** and **Untagged resources found**, for example `| Untagged resources found | 10 |`. Replace `<you>` with your lab user name, and press **Ctrl+S** to save.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image71.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image72.png)


### Task 2: Tag every resource

1. In the VS Code terminal, tag every resource in the resource group in one step:

    ```powershell
    $me = (az account show --query user.name -o tsv)
    az resource list --resource-group $rg --query "[].id" -o tsv | ForEach-Object {
      az tag update --resource-id $_ --operation Merge `
        --tags app=skyassist cost-center=CC-AIR-200 env=pilot owner=$me | Out-Null
    }
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image73.png)

1. Tag the resource group too:

    `az group update --name $rg --tags app=skyassist cost-center=CC-AIR-200 env=pilot owner=$me`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image74.png)

1. Go back to Resource Graph Explorer and select **Run** again for the same query. It should return no results. Resource Graph can take a minute or two to update, so run it again if a resource is still listed. If a resource stays in the list, open it in the portal and add the four tags under **Tags**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image75.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image76.png)

1. In `FINOPS-SCORECARD.md`, enter `0` in the row **Untagged resources after tagging**, and save the file.

    >[!Note] The `Merge` operation adds tags without removing the tags that a resource already has, such as tags that Container Apps or Foundry set themselves.


### Task 3: See allocation in Foundry

Tags allocate Azure resources. Inside one Foundry resource, Foundry goes one level deeper and attributes model usage to each **agent**.

1. In the Foundry portal, select **Monitor** \> **Cost**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image77.png)

1. In **Cost by agent**, select **Token usage**. You see **flight-advisor** and **baggage-policy** from your tests, and **Non-agent requests**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image78.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image79.png)

1. Notice that both agents use the **gpt-5.4** deployment. When several agents share a deployment, the agent view is how you split the model bill between them.

    >[!Note] The cost values in Foundry appear 8 to 24 hours after usage, so they can be empty in this lab. The **Token usage** view updates within minutes.


### Task 4: Check the allocation by tag

1. In Resource Graph Explorer, select **+** to open a new query tab.

1. Paste this query and select **Run**:

    ```kusto
    resources
    | where resourceGroup =~ 'ResourceGroup1'
    | extend app = tostring(tags['app']), costCenter = tostring(tags['cost-center'])
    | summarize resourceCount = count() by app, costCenter, type
    | order by type asc
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image80.png)

1. Confirm that every row shows **app** = **skyassist** and **costCenter** = **CC-AIR-200**. Each row is one resource type, such as the container app, the Container Apps environment, the Container Registry, Log Analytics, Application Insights and Foundry. Every cost in the resource group now has an owner.

1. In the Azure portal search box, type `Tags` and open it. Select **app : skyassist**. The page lists every resource that carries this tag, which is the group that a FinOps team filters on in Cost Management.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image81.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image82.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image83.png)

    >[!Note] Cost Management shows costs 8 to 24 hours after usage, and a tag appears under **Group by** \> **Tag** in Cost analysis only after costs with that tag have been billed. Because this lab environment is available for only a few hours, the Cost analysis view stays empty. In a production subscription, you open **Cost Management** \> **Cost analysis** for the resource group, select **Group by** \> **Tag** \> **app**, and see the Container Apps, Container Registry, Log Analytics and Foundry costs together under `app = skyassist`.


### Task 5 (optional): Make tagging automatic

Tagging by hand doesn’t last. In production, assign the built-in Azure Policy **Inherit a tag from the resource group if missing** for each tag, so that new resources get the tags automatically. This lab only discusses it, because policy assignments take a while to apply.

## Summary

You found untagged resources with Resource Graph, tagged everything for cost allocation, checked the allocation by tag, and saw model usage split by agent in Foundry.

## Exercise 4: Measure the baseline unit economics

In this exercise you send 30 realistic traveler questions through SkyAssist, and measure what one conversation costs for each agent, together with the hidden costs of compute and logs.

### Task 1: Run the baseline load test

1. In the VS Code terminal, go to the scripts folder and run the load test. Type `python` first, followed by the script name:

    ```powershell
    Set-Location "C:\Lab files\ai-finops-cloud-native-agents\ai-finops-cloud-native-agents\labfiles\scripts"
    python loadtest.py --url $url --label baseline
    ```

    >[!Note] If `$url` is empty because you opened a new terminal, set it again with the app URL from Notepad, for example `$url = "https://skyassist.<your-environment>.eastus.azurecontainerapps.io"`.

1. Watch the output. Each line shows the question, the channel (web or call centre), the agent, the model, the tokens, the time, and whether the answer contained the expected facts (`ok` or `missing facts`).

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image84.png)

1. At the end of the output, read the **Unit economics** summary and the **Per agent** lines. If you can’t see them, drag the top edge of the terminal panel upward, or scroll up.

    | Metric | Meaning |
    |---|---|
    | `quality_pass_pct` | Share of answers that contain the expected facts from `data\traveler-questions.jsonl` |
    | `tokens_per_conversation` | Average input and output tokens |
    | `est_cost_per_resolved_usd` | Estimated model cost divided by the resolved conversations |
    | Per agent `est cost/conv` | What one conversation costs for each agent |

    >[!Important] The costs use the **example rates** in `scripts\prices.json`, not real prices. They let you compare runs.


### Task 2: Compare the two agents

1. Compare the two **Per agent** lines. The baggage-policy agent gives answers that are about half as long as the flight advisor’s, because it answers short fee questions, but it runs on the same large model, **gpt-5.4**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image85.png)

1. In VS Code, open `labfiles\scripts\results\baseline.csv` and look at a few rows where the agent is **baggage-policy**. The answers are short lookups from the fee table, such as **35 USD** or **100 USD**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image86.png)

1. Record the results in section **2. Baseline unit economics** of `FINOPS-SCORECARD.md`: conversations served, quality pass %, tokens per conversation, output tokens per conversation, estimated cost per resolved conversation, and the estimated cost per conversation of each agent. Save the file.

    - The same numbers are saved in `scripts\results\baseline.summary.json`.


### Task 3: Find the hidden cost in the logs

The app runs with `LOG_LEVEL=DEBUG`, so it writes every prompt and every answer to the console. Container Apps sends the console output to **Log Analytics**, which bills per GB ingested.

1. In the Azure portal, open **ResourceGroup1** and select the **skyassist** container app.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image87.png)

1. In the left menu, under **Monitoring**, select **Logs**. Opening Logs from the container app makes sure that you query the right workspace.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image88.png)

1. If the **Observability agent** chat opens, turn off the toggle at the top right to switch to the query editor. Close the **Queries** gallery if it opens, and make sure that **KQL mode** is selected.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image89.png)

1. In VS Code, open `labfiles\queries\log-analytics.kql`. Copy **query 2** (console logs per log level), paste it into the query editor, and select **Run**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image90.png)

    >[!Note] The environment that `az containerapp up` creates writes to the classic table **ContainerAppConsoleLogs_CL**. If the query returns no results, change `ContainerAppConsoleLogs` to `ContainerAppConsoleLogs_CL`, `ContainerAppName` to `ContainerAppName_s`, and `Log` to `Log_s`, and change `ago(2h)` to `ago(6h)`:

    ```kusto
    ContainerAppConsoleLogs_CL
    | where TimeGenerated > ago(6h)
    | where ContainerAppName_s == "skyassist"
    | extend Level = extract(@"\s(DEBUG|INFO|WARNING|ERROR)\s", 1, Log_s)
    | summarize Lines = count(), KB = round(sum(strlen(Log_s)) / 1024.0, 1) by Level
    ```

1. Compare the **KB** of the **DEBUG** lines with the **INFO** lines. The debug logs are much larger, and that’s the hidden cost. Add up the **KB** values and note the total in Notepad. You use it in Exercise 5.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image91.png)

1. Run **query 3** (unit economics from the app’s own chat events), with the same table changes. It shows the conversations per agent, model and channel, the same data that the load test printed, but taken from the logs, so that operations teams can track it without the script.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image92.png)

1. Record the total MB (total KB divided by 1,024) in the row **Log Analytics MB ingested for the run** of the scorecard.

    >[!Note] Log Analytics data can take 5 to 10 minutes to arrive. If a query returns no results, wait and run it again.


### Task 4: Look at compute

1. In the Azure portal, open the **skyassist** container app and select **Metrics**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image93.png)

1. Add the metric **Replica Count** and look at the last hour. It stays at **2**, even when nobody is using the app, because the minimum is 2.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image94.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image95.png)

1. Select **Containers** (or **Revisions and replicas**) and note the size of each replica: **1 vCPU and 2 GiB**.

    **Discussion:** Two always-on replicas of 1 vCPU run all day, even at night when traffic is low. What would one smaller always-on replica, plus autoscaling for peaks, mean for cost and for the first customer in the morning?


### Task 5: Check Foundry

1. In the Foundry portal, select **Monitor** \> **Cost**, and look at **Total token usage** and **Cost by agent** \> **Token usage**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image96.png)

1. Compare the invocations and tokens of each agent with your load test.


## Summary

You measured the tokens and the estimated cost per conversation of each agent, found the log ingestion created by debug logging, and reviewed the always-on compute.

## Exercise 5: Forecast the holiday peak

Contoso Air expects up to **20,000 conversations a day** during the holiday peak. Finance needs a monthly estimate before approving the launch. In this exercise you turn your measured unit economics into a forecast that covers tokens, compute and logs.

### Task 1: Estimate the monthly cost at peak

1. Work out how many MB of logs 1,000 conversations create. Use the total **KB** of query 2 from Exercise 4, Task 3.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image97.png)

1. In the VS Code terminal, let PowerShell do the calculation. Replace `295` with your total KB:

    ```powershell
    $kb = 295
    $mbPer1000 = [math]::Round(($kb / 1024) / 30 * 1000, 1)
    $mbPer1000
    ```

    - The calculation converts KB to MB, divides by the 30 conversations of the baseline run, and multiplies by 1,000. The result, for example **29**, is your **MB per 1,000 conversations**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image98.png)


1. Make sure that the terminal is in the `scripts` folder, and run the estimate with the pilot’s settings: 2 replicas of 1 vCPU and 2 GiB.

    ```powershell
    python estimate_peak.py --run baseline --conversations-per-day 20000 `
      --replicas 2 --vcpu 1.0 --memory-gib 2.0 --log-mb-per-1000 $mbPer1000
    ```

    | Part | Meaning |
    |---|---|
    | `--run baseline` | Uses your measured tokens per agent, from `results\baseline.summary.json` |
    | `--conversations-per-day 20000` | The holiday peak |
    | `--replicas 2 --vcpu 1.0 --memory-gib 2.0` | The pilot’s Container Apps settings: 2 always-on replicas of 1 vCPU and 2 GiB |
    | `--log-mb-per-1000` | Your log MB per 1,000 conversations from step 2 |

1. Read the table. It shows the monthly estimate for each agent’s model calls, the Container Apps compute and the Log Analytics ingestion, and the estimated cost per resolved conversation. To see the whole table, maximize the terminal panel or scroll up.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image99.png)

1. Record the five amounts in section **3. Holiday peak estimate** of `FINOPS-SCORECARD.md`, and save the file.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image100.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image101.png)


### Task 2 (optional): Discuss the forecast

1. Which line is the largest? Which agent drives most of the model cost, and is that because of its share of traffic or its cost per conversation?

1. Which items scale with **conversations** (tokens, logs), and which scale with **time** (always-on replicas)?

1. Run the estimate again with `--conversations-per-day 30000`. Model calls and logs grow by about 50%, while the Container Apps compute stays the same, because always-on replicas cost the same whatever the traffic.


### Task 3: Compare with Foundry’s forecast

1. In the Foundry portal, select **Monitor** \> **Cost**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image102.png)

1. Look at the **Month-end forecast** card. It projects the project’s cost from billed history, so it’s empty or very small for a new project. Your script forecasts a **future traffic level** instead, which billing history can’t know.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image103.png)

1. For a real estimate, enter your token volumes and replica sizes in the **Azure pricing calculator** (+++https://azure.microsoft.com/pricing/calculator/+++), with the current prices for your region.

    | Forecast type | Good for |
    |---|---|
    | Foundry **Month-end forecast** | “Where will this month land at today’s usage?” |
    | Measured unit economics × volume (this exercise) | “What will a new traffic level or a new design cost?” |
    | Azure pricing calculator | A priced estimate with real rates for a budget request |


## Summary

You forecast SkyAssist’s monthly cost at holiday peak from measured unit economics, including compute and logs, and compared it with Foundry’s month-end forecast.

## Exercise 6: Control: budgets, alerts and blocks

Finance approves the launch with guardrails at two layers:

| Layer | Guardrail | What it protects |
|---|---|---|
| **Agents** | Foundry cost control with a **budget per agent**: alert at 80%, block at 100% | The model spend of each agent, enforced as requests run |
| **Platform** | Azure budget on the resource group, with email alerts | Everything in the resource group, including Container Apps and logs |

>[!Important] A Foundry cost control takes up to **15 minutes** to take effect. You create it now and test it in Exercise 8, after Exercise 7.

### Task 1: Create the alert destination

A cost control’s **Send alert** action sends events to an **Azure Event Grid topic** that uses the **CloudEvents v1.0** schema. To see the events without writing code, you forward them to a **storage queue**.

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

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image104.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image105.png)

    >[!Note] If the queue command reports a permissions error, create the queue in the Azure portal: open the storage account, select **Queues** \> **+ Queue**, and name it `budget-alerts`.

1. Send the topic’s events to the queue:

    ```powershell
    $topicId   = az eventgrid topic show --name $topic --resource-group $rg --query id -o tsv
    $storageId = az storage account show --name $storage --resource-group $rg --query id -o tsv
    az eventgrid event-subscription create --name to-queue --source-resource-id $topicId `
      --endpoint-type storagequeue --endpoint "$storageId/queueServices/default/queues/budget-alerts" `
      --event-delivery-schema cloudeventschemav1_0
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image106.png)

1. The topic and the storage account are new, so they don’t have the cost allocation tags yet. Tag them in the same way as in Exercise 3. If `$me` is empty, set it again with `$me = (az account show --query user.name -o tsv)`.

    ```powershell
    foreach ($id in @($topicId, $storageId)) {
      az tag update --resource-id $id --operation Merge `
        --tags app=skyassist cost-center=CC-AIR-200 env=pilot owner=$me | Out-Null
    }
    az tag list --resource-id $topicId --query properties.tags -o json
    ```

    - The last command shows the four tags on the topic.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image107.png)


### Task 2: Create the Foundry cost control

1. In the Foundry portal, select **Monitor** \> **Cost Control** \> **Create**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image108.png)

1. **Cost control name:** `skyassist-per-agent-daily`

1. **What does it apply to?** Select **Add filter** \> **Agent**, and select **flight-advisor** and **baggage-policy**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image109.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image110.png)

1. **How should the budget be shared?** Select **Budget per** \> **Agent**. Each agent gets the full amount, so one busy agent can’t use up the other agent’s budget.

1. **Set the budget:**

    - **Budget type: Spending**
    - **Amount (USD):** `1.00`
    - **Resets: Daily**
    - **Start date:** today; **End date:** the day after tomorrow

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image111.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image112.png)


1. **Threshold actions:**

    - Select **Add threshold** \> **Send alert** at **80%**, and select your `skyassist-cost-alerts-…` topic under **Azure Event Grid topic**.
    - Select **Add threshold** \> **Block usage** at **100%**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image113.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image114.png)


1. **Usage data:** confirm that your Application Insights resource is selected.

1. Select **Create**, and write down the time in Notepad.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image115.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image116.png)

    >[!Note] The budget is 1 USD a day for now, so that the optimized load test in Exercise 7 isn’t blocked. In Exercise 8 you lower it so that you can reach it. In production you’d set a monthly budget for each agent from your Exercise 5 forecast, for example the forecast plus 20%.


### Task 3: Create an Azure budget for the platform

The Foundry cost control covers model calls. Container Apps, the registry and Log Analytics need an **Azure budget**.

1. In the Azure portal, open **ResourceGroup1** and select **Cost Management** \> **Budgets** \> **+ Add**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image117.png)

1. Enter these values, and select **Next**:

    - **Name:** `skyassist-platform-monthly`
    - **Reset period: Monthly**
    - **Amount:** `50`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image118.png)


1. Add two alert conditions. Type only the number in **% of budget**, without the % sign:

    - **Actual cost**, `80`
    - **Forecasted cost**, `100`
    - The **Amount** column shows **40** and **50**. If a red message stays under a row after you correct it, press **Tab** to leave the box, or delete the row and add it again.


1. Enter your email address in **Alert recipients (email)** if the page shows it, and select **Create**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image119.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image120.png)

    |   | Foundry cost control | Azure budget |
    |---|---|---|
    | Covers | Model calls of Foundry agents and deployments | Any Azure resource in the scope |
    | Counts | As requests run (estimated) | From Cost Management billing data, 8 to 24 hours later |
    | Can block | **Yes** | No, it alerts (it can trigger an action group) |

    >[!Note] Azure budget alerts are based on billed cost, which arrives 8 to 24 hours after usage, so this budget won’t send alerts during the lab.


## Summary

You created an Event Grid topic that forwards cost alerts to a storage queue, a Foundry cost control with a daily budget for each agent (alert at 80%, block at 100%), and an Azure budget for the platform resources.

## Exercise 7: Optimize the agents and the platform

You now change four levers, one in Foundry and three in Container Apps, and measure the effect with the same 30 questions.

| Lever | Baseline (pilot) | Optimized |
|---|---|---|
| Model for **baggage-policy** | gpt-5.4 | **gpt-5.4-mini**: short fee lookups don’t need the large model |
| Answer length | No cap | `MAX_OUTPUT_TOKENS=350` |
| Logging | `LOG_LEVEL=DEBUG`: full prompts and answers | `LOG_LEVEL=INFO`: one compact event per chat |
| Replicas | 2 always-on, 1 vCPU / 2 GiB | 1 always-on, 0.5 vCPU / 1 GiB, scales out to 5 |

The flight advisor stays on gpt-5.4, because it reasons over fares, schedules and rules. Right-sizing means choosing a model **for each agent**, not one model for everything.

### Task 1: Move baggage-policy to the smaller model

1. In the Foundry portal, select **Agents** \> **baggage-policy**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image121.png)

1. In **Model**, select **gpt-5.4-mini**, and select **Save**. Foundry saves a new version of the agent. The name stays the same, so the app and the cost control keep working.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image122.png)

1. Test the agent in the playground with this question:

    `My suitcase weighs 27 kg. What happens?`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image123.png)

    - The answer still mentions **100 USD**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image124.png)


### Task 2: Optimize the container app

1. In the VS Code terminal, update the configuration and the scaling in one command:

    ```powershell
    az containerapp update --name skyassist --resource-group $rg `
      --set-env-vars LOG_LEVEL=INFO MAX_OUTPUT_TOKENS=350 `
      --min-replicas 1 --max-replicas 5 --cpu 0.5 --memory 1.0Gi
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image125.png)

1. Container Apps creates a new **revision**. Check that it’s running:

    ```powershell
    az containerapp revision list --name skyassist --resource-group $rg `
      --query "[].{name:name, active:properties.active, replicas:properties.replicas, created:properties.createdTime}" -o table
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image126.png)

1. In Edge, open your app URL followed by `/health`. It shows `"log_level": "INFO"` and `"max_output_tokens": 350`.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image127.png)


### Task 3: Run the optimized load test

1. In the `scripts` folder, run the same 30 questions again:

    `python loadtest.py --url $url --label optimized`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image128.png)

1. Compare the two runs:

    `python compare_runs.py baseline optimized`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image129.png)

1. Check the most important line first: **Quality pass %**. If quality dropped, open `scripts\results\optimized.csv` and find the answers that are missing facts. Check whether it’s a baggage answer (model change) or a long flight answer that the 350-token cap cut short.

1. Record the results in section 5 of `FINOPS-SCORECARD.md`, and save the file.

    >[!Important] If quality dropped, change one lever at a time. For example, raise `MAX_OUTPUT_TOKENS` to 500 and run the test again with a new label. Never keep a saving that breaks answers.

    >[!Note] If some lines show **BLOCKED (fallback)** already, earlier traffic today has counted toward the 1 USD daily budget. That’s expected, and Exercise 8 explains it.


### Task 4: Check the logs

1. Wait 5 to 10 minutes, and then run **query 2** again in the **Logs** page of the **skyassist** container app.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image130.png)

1. The new lines are **INFO** only, and they’re much smaller. Record the new MB for the run in the scorecard.


### Task 5: Update the forecast

1. Run the peak estimate with the optimized settings. Use your new log MB per 1,000 conversations, worked out in the same way as in Exercise 5:

    ```powershell
    python estimate_peak.py --run optimized --conversations-per-day 20000 `
      --replicas 1.5 --vcpu 0.5 --memory-gib 1.0 --log-mb-per-1000 3
    ```

    - `--replicas 1.5` assumes one always-on replica, plus extra replicas during busy hours.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image131.png)


1. Compare the total with your baseline forecast, and record it in section 5 of the scorecard.

    **Discussion:**

    - Which lever saved the most at peak: the model, the answer cap, the logs or the replicas?
    - What’s the trade-off of fewer always-on replicas? (Cold starts, and less headroom for a sudden spike.)
    - Other levers for later: a model router for the flight advisor, prompt caching (keep the long, stable instructions unchanged), Batch for nightly summaries, and Azure savings plans for steady compute.


## Summary

You right-sized the model for each agent, capped the answer length, reduced log ingestion and right-sized the replicas, and checked that answer quality held.

## Exercise 8: Operate: hit the budget, review and clean up

In this exercise you push traffic past the daily budget, check that customers still get a polite answer, read the alert events, and present your scorecard.

>[!Important] The cost control reacts with delays, so plan the waiting time:
>
> - A new or edited cost control takes up to **15 minutes** to take effect.
>
> - The usage, the **State** and **Closest to limit (estimated)** on the **Cost Control** tab update **5 to 10 minutes** after the traffic.
>
> - Messages appear in the **budget-alerts** queue only after an agent passes **80%** of its budget.

Use the waiting time to complete section 4 of `FINOPS-SCORECARD.md`.

### Task 1: Push traffic past the budget

1. In the Foundry portal, select **Monitor** \> **Cost Control** and look at **skyassist-per-agent-daily**. The state is **On track**, because your traffic so far is far below 1 USD for each agent.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image132.png)

1. Lower the budget so that the lab traffic can reach it. Select **skyassist-per-agent-daily** \> **Edit**, change **Amount (USD)** to `0.10`, and save. Wait **15 minutes** for the change to take effect.

1. In the VS Code terminal, send more traffic:

    `python loadtest.py --url $url --label peak-test --rounds 4 --parallel 4`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image133.png)

1. Watch the output. When an agent reaches its budget, its lines change to **BLOCKED (fallback)**. If nothing is blocked, wait 5 minutes and run the test again with a new label, for example `--label peak-test-2`.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image134.png)

1. In the summary, check `budget_blocked` and `errors`. **Errors should be 0**: blocked conversations get the fallback answer, not an error page.

1. Look at the **Per agent** lines. Because the budget is **per agent**, the flight advisor, with the higher cost per conversation, usually reaches its budget first, while baggage-policy keeps answering.


### Task 2: See the block from three places

1. **The app:** In Edge, open your app URL followed by `/docs`, expand **POST /chat**, select **Try it out**, and send a flight question. When the flight advisor is blocked, the response has `"budget_blocked": true` and the fallback answer that points to the self-service site.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image135.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image136.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image137.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image138.png)

1. **Foundry:** On the **Cost Control** tab, the state changes to **Limit reached**, and **Closest to limit (estimated)** shows the blocked agent. Refresh the page after 5 to 10 minutes if it hasn’t changed yet.

1. **Log Analytics:** In the **Logs** page of the **skyassist** container app, run **query 4** from `queries\log-analytics.kql`, with the classic table names. It lists the `BUDGET_BLOCKED` events that the app logged.

    ```kusto
    ContainerAppConsoleLogs_CL
    | where TimeGenerated > ago(6h)
    | where ContainerAppName_s == "skyassist" and Log_s has "BUDGET_BLOCKED"
    | project TimeGenerated, Log_s
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image139.png)


### Task 3: Read the alert events

1. In the Azure portal, open **ResourceGroup1**, select your **skyassistalerts…** storage account, and then select **Data storage** \> **Queues** \> **budget-alerts**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image140.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image141.png)

1. Select **Refresh**, and then select a message to view it. It’s a CloudEvent from Foundry with the budget `limit`, the `threshold`, and the agent name.

1. Notice that there are **many messages**. While usage is at or above a threshold, Foundry sends an event for every request that counts toward the cost control. Automation that emails people should keep only the first event for each threshold, agent and period.

    >[!Note] If the queue shows **No results**, no agent has passed 80% of its budget yet, or the events haven’t arrived. Wait 5 to 10 minutes and select **Refresh**.


### Task 4: Restore service

1. On the **Cost Control** tab, select **skyassist-per-agent-daily** \> **Edit**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image142.png)

1. Change **Amount (USD)** to `20.00` and save. The change takes effect within 15 minutes.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image143.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2007/media/image144.png)

    >[!Note] Other ways to restore access are to wait for the daily reset, to change what the cost control applies to, or to delete it.


### Task 5: Present the scorecard

1. Complete section 4 (guardrails) and section 6 (recommendation) of `FINOPS-SCORECARD.md`.

1. Present it to your table or instructor in three sentences:

    - What SkyAssist will cost per month at holiday peak, and per resolved conversation
    - What you changed to lower it, and what it did to quality
    - Which guardrails protect the budget, and what customers see when one is reached

    | FinOps capability | Exercise | What you used |
    |---|---|---|
    | **Allocation** | 3 | Tags, Resource Graph, Foundry usage by agent |
    | **Unit economics** | 4 | Load test: cost per resolved conversation, per agent |
    | **Forecasting** | 5 | Measured unit cost × peak volume; Foundry month-end forecast |
    | **Budgeting** | 6, 8 | Foundry cost control per agent, Event Grid alerts, Azure budget |
    | **Optimization** | 7 | Model per agent, answer cap, logging, replicas |


### Task 6: Clean up

>[!Important] A Foundry project that has cost controls **can’t be deleted**. The request fails with HTTP **409** `CostControlInUse`, so delete the cost controls first.

1. In the Foundry portal, select **Monitor** \> **Cost Control**, select **skyassist-per-agent-daily**, and select **Delete**.

1. In the Azure portal, open **ResourceGroup1** \> **Cost Management** \> **Budgets**, and delete **skyassist-platform-monthly**.

1. Don’t delete **ResourceGroup1** itself. Follow your instructor’s direction for the remaining resources.


## Troubleshooting

| Problem | Fix |
|---|---|
| The terminal shows PowerShell 5.1 | Open a **PowerShell 7 (pwsh)** terminal in VS Code. |
| `az version --query` fails with **invalid jmespath_type** | Use `(az version \| ConvertFrom-Json).'azure-cli'`. |
| `az` fails with **Permission denied** under `.azure\cliextensions` | An extension from an earlier lab is locked. Set `AZURE_EXTENSION_DIR` to a new folder and add the containerapp extension again (Exercise 1, Task 1, step 4). |
| Foundry shows **You don’t have permission to create agents in this project** | Assign yourself the **Foundry User** role on the Foundry resource (Exercise 1, Task 2, step 10), wait 5 minutes and refresh the portal. |
| The app URL shows `{"detail":"Not Found"}` | That’s expected. Add `/docs` to the URL. |
| `/chat` returns **500**, and the log shows **403** with **agents/write** | The app’s managed identity has no role on Foundry. Assign **Foundry User** (Exercise 2, Task 3, step 2), wait 5 minutes and restart the revision. |
| `az role assignment create` says that the role doesn’t exist | Use `--role "Azure AI User"` instead of “Foundry User”. |
| `/chat` returns 500 with “agent not found” | The agent names differ from `flight-advisor` and `baggage-policy`. Rename the agents, or set `FLIGHT_AGENT` and `BAGGAGE_AGENT` with `az containerapp update --set-env-vars`. |
| `loadtest.py` isn’t recognized | Type `python` before the script name: `python loadtest.py …`. |
| `loadtest.py` shows HTTP 502 or timeouts | The app is starting a new revision, or the replica is busy. Wait one minute and run again with `--parallel 2`. |
| Every answer shows `missing facts` | Check the agent instructions in Foundry, or raise `MAX_OUTPUT_TOKENS`. |
| Logs opens a chat with the **Observability agent** | Turn off the toggle at the top right to switch to the query editor. |
| Log Analytics queries return no results | Open **Logs** from the **skyassist** container app, use the classic table names (`ContainerAppConsoleLogs_CL`, `ContainerAppName_s`, `Log_s`), and wait 5 to 10 minutes for new logs. |
| The Resource Graph query shows **InvalidQuery** | Don’t name a column `resources`, because that’s the table name. Use `resourceCount`, and retype the query if hidden characters were copied. |
| Cost analysis shows **No cost reported**, and the tag **app** isn’t found | Cost data and tags appear 8 to 24 hours after usage. Use the Resource Graph query in Exercise 3, Task 4. |
| The budget shows **Alert % must be between 0.01 and 1000** | Type only the number (`80`, `100`), without the % sign, and press **Tab**. |
| Event subscription creation fails | Register the provider with `az provider register --namespace Microsoft.EventGrid --wait`, and make sure that the `budget-alerts` queue exists. |
| Foundry shows “Unsupported Azure Event Grid input schema” | Create the topic again with `--input-schema cloudeventschemav1_0`. |
| The cost control stays **On track** and the queue is empty | Usage hasn’t reached 80% of the budget, or the data hasn’t arrived. Lower the budget to 0.10 USD, wait 15 minutes, run the load test, and check again after 5 to 10 minutes. |
| Nothing is blocked in Exercise 8 | The cost control isn’t active yet (up to 15 minutes after an edit), or usage is below the budget. Wait, and run the load test again with a new label. |
| Blocked too early in Exercise 7 | Earlier traffic today already counted toward the daily budget. Edit the cost control and raise the amount, and then lower it again in Exercise 8. |
| You can’t delete the project (`CostControlInUse`) | Delete the cost controls first. |
| `az login` reports that the Temporary Access Pass has expired | Get a new TAP from the **Resources** tab or your instructor, and then run `az logout` and `az login` again. |

## Summary

In this lab you applied the full FinOps loop to a cloud-native agent. You allocated every cost with tags and the usage-by-agent view, measured unit economics for each agent, forecast the holiday peak including compute and logs, put a per-agent cost control and a platform budget in place, saw the budget block the more expensive agent while the app kept answering customers, and optimized the model, answer length, logging and replicas while keeping answer quality.
