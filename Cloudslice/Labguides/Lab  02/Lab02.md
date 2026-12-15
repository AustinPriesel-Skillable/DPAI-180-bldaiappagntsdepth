# Lab 02: Deploy and manage a secure, scalable container app with Azure Container Apps

## Introduction

AI agents increasingly write and run their own code: they query data, call tools and generate scripts on the fly. That code is untrusted. It must run somewhere it can’t reach other customers’ data, steal credentials or call arbitrary websites, and the compute must exist only as long as the work needs it.

In this lab you deploy and operate a complete multi-agent research application built for exactly that problem. It combines four Azure capabilities:
- **Azure Container Apps Express** hosts the web frontend and the execution API with no environment to tune, fast startup and scale from zero.
- **Microsoft Foundry** hosts the research orchestrator (built with Microsoft Agent Framework), the gpt-5.2 model and a managed **Toolbox** that exposes the specialist operations over MCP.
- **Azure Container Apps Sandboxes** run each specialist agent in its own hardware-isolated microVM, created on demand for one request, with an egress policy, and deleted when the work ends.
- **Managed identities and Microsoft Entra ID** authenticate every service call, while the application binds each run to its customer.


You deploy everything from scratch into the cloud slice resource group **ResourceGroup1** with the Azure Developer CLI, then explore each tier, create and lock down a Sandbox yourself, run a real research question, and prove that one customer can’t read another customer’s results.

## Scenario

**Caldova** is a fictional pharmaceutical research company. Its research platform serves several partner organizations, and each partner is a separate customer whose questions, runs and evidence must stay private.

Caldova’s analysts ask questions such as *“For semaglutide, show the obesity trials by phase and summarize the safety-report mentions.”* Answering well takes several kinds of expertise: a **clinical-trials specialist** that analyzes trial records, a **drug specialist** that analyzes adverse-event reports, and a **quality-assurance (QA) reviewer** that checks both before anything reaches the customer.

The platform team has set these requirements:
- **Isolation:** agent loops and the code they generate must run in isolated compute, never on the application servers, with outbound network access denied unless explicitly allowed.
- **On demand:** compute is created for one request and deleted afterward; idle work costs nothing.
- **Governed tools:** the orchestrator can only reach the specialists through a governed tool layer, never by calling compute directly.
- **Multi-tenancy:** every run is bound to its customer. Two demo customers prove it: **Alice** (customer-alice) and **Bob** (customer-bob). Bob must never see Alice’s results, even if he knows her run ID.
- **Verifiable quality:** an answer is accepted only when independent checks against the source data pass, not because an agent says it succeeded.


You are the platform engineer at Caldova. Your job is to deploy the research platform into a new environment, verify each security boundary, and demonstrate the end-to-end flow to the team.

### Objectives

By the end of this lab, you’ll be able to:
- Deploy a multi-tier agentic application into an existing resource group with the Azure Developer CLI (azd).
- Explain the request path across Azure Container Apps Express, a Foundry hosted agent, a Foundry Toolbox (MCP) and on-demand Container Apps Sandboxes.
- Inspect the managed identities, the dedicated execution API audience and the project-managed-identity connection that secure each service call.
- Create a Sandbox from a custom image, apply an egress policy and verify it with real HTTP requests.
- Run a research question and watch specialist and QA Sandboxes being created, used and deleted.
- Verify an accepted result through its independent evidence, not the agent’s own claim.
- Demonstrate customer isolation: allowed access to your own runs and denied cross-customer access.


## Architecture

![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image1.png)

## Request path (numbers match the diagram)

| Step | What happens |
|---|---|
| 1 | Alice signs in to the Caldova **frontend**, an Azure Container Apps Express app. |
| 2 | The frontend creates an owner-bound run through the **execution manager** API (frontend managed identity, dedicated API audience). |
| 3 | The frontend sends the question to the Foundry hosted agent **reactor-research-orchestrator**. |
| 4 | The orchestrator selects specialist tools from the **runtime-research** Toolbox over MCP. |
| 5 | The Toolbox calls the execution manager through the connection **reactor-swarm-execution**, authenticated with the **Foundry project’s managed identity**, carrying a per-run grant. |
| 6 | The execution manager creates request-owned **task Sandboxes** from the baseline snapshot: the clinical-trials and drug specialists run at the same time. |
| 7 | Agent loops run inside the Sandboxes; their model calls are relayed by the execution manager to **gpt-5.2** in Foundry. No Azure token enters a Sandbox. |
| 8 | When both specialists finish, a **QA** Sandbox reviews their work. Deterministic checks compare the results with the frozen data, the evidence returns to Alice, and the task Sandboxes are deleted. |

>[!Important] Don’t run **azd down** in this lab. It deletes the whole resource group, and ResourceGroup1 belongs to the cloud slice.

## Exercise 1: Prepare the lab VM

In this exercise, you prepare the lab VM: PowerShell 7, the Azure Developer CLI and the Sandbox CLI. You then download the lab source, sign in to Azure and check that your cloud slice account has the rights the deployment needs.

### Task 1: Install and open PowerShell 7

The lab scripts require **PowerShell 7.3 or later**. Windows PowerShell 5.1, the version built into Windows, can’t run them.

1. On the lab VM, right-click **Start** and select **Terminal (Admin)** or **Windows PowerShell (Admin)**.

1. Install PowerShell 7:

    `winget install --id Microsoft.PowerShell --source winget --accept-package-agreements --accept-source-agreements`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image2.png)

1. Close the window. Select **Start**, search for `PowerShell 7` and open **PowerShell 7 (x64)**.

1. Confirm the version is **7.3 or later**:

    `pwsh`

    `$PSVersionTable.PSVersion`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image3.png)

    >[!Important] Run every command in this lab in **PowerShell 7**. The title bar says **PowerShell 7 (x64)**, and $PSVersionTable.PSVersion shows Major **7**. The deployment hooks in Exercise 2 fail in Windows PowerShell 5.1.


### Task 2: Check and update the tools

1. In PowerShell 7, check the tool versions:

    ```powershell
    git --version
    python --version
    az version --query '\"azure-cli\"' -o tsv
    azd version
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image4.png)

1. Confirm Python **3.13** (not 3.14 or later), Azure CLI **2.86 or later** and azd **1.35.1 or later**.

1. List the Python versions installed on the VM. If **3.13** isn’t listed, install it, then close and reopen PowerShell 7:

    ```powershell
    py -0p
    winget install --id Python.Python.3.13 --accept-source-agreements --accept-package-agreements
    ```

    >[!Important] Use Python **3.13** for this lab. Newer versions such as 3.14 or 3.15 have no ready-made DuckDB and pydantic-core packages yet, so pip tries to build them from source and seems to hang at **Building wheel for duckdb**.

1. If azd shows a warning that it’s out of date, or is older than 1.35.1, update it:

    `winget upgrade Microsoft.Azd`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image5.png)

1. Close and reopen **PowerShell 7**, then run `azd version` again to confirm the new version.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image6.png)


### Task 3: Install the Azure Container Apps Sandbox CLI

1. Install the **aca** CLI. It manages sandbox groups, disk images, Sandboxes and snapshots, and it signs in through the Azure CLI:

    `irm https://aka.ms/aca-cli-install-ps | iex`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image7.png)

1. Close and reopen **PowerShell 7**, then confirm the installation:

    `aca --version`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image8.png)


### Task 4: Download the lab source

1. Create a working folder and clone the lab repository:

    ```powershell
    cd 'Lab files'
    git clone https://github.com/technofocus-pte/agenticappsonazurecontainerapps.git
    Set-Location .\agenticappsonazurecontainerapps
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image9.png)

    >[!Important] Use a folder path without spaces, such as **C:\Lab722**. The deployment passes paths between PowerShell, Python and azd, and a path with spaces (such as C:\Lab files) can break it.

1. Create a Python virtual environment and install the preparation packages (Microsoft Agent Framework, the Azure AI Projects SDK, Azure Identity, MCP and DuckDB):

    ```powershell
    py -3.13 -m venv .venv
    .\.venv\Scripts\python.exe --version
    .\.venv\Scripts\python.exe -m pip install --upgrade pip
    .\.venv\Scripts\python.exe -m pip install -r .\infra\local-reactor\requirements.txt
    ```

    The version command must print **Python 3.13.x**. If pip prints **Building wheel for duckdb** for more than a minute, press **Ctrl+C**, run `Remove-Item -Recurse -Force .venv` and create the environment again with Python 3.13.

1. Confirm that the installation ends with **Successfully installed**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image10.png)

1. Unblock the downloaded scripts so that PowerShell doesn’t prompt for each one:

    `Get-ChildItem -Recurse -Include *.ps1 | Unblock-File`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image11.png)

1. Make the second deployment use the lab region (**westus3**). The research deployment (**scripts\deploy-reactor.ps1**) otherwise places the container apps in ResourceGroup1’s own region. If that region isn’t West US 3, the deployment fails with **ManagedEnvironmentNotFound**. Run this once:

    ```powershell
    $f = ".\scripts\deploy-reactor.ps1"
    $fix = '$values.location = ((& az resource show -g $ResourceGroupName -n $ExpressEnvironmentName --resource-type Microsoft.App/managedEnvironments --query location -o tsv) -replace ''\s'', '''').ToLower()'
    $lines = Get-Content $f
    $i = ($lines | Select-String -Pattern '^\$values\.location').LineNumber
    if ($i) { $lines[$i - 1] = $fix } else { $p = ($lines | Select-String -SimpleMatch '$parameters = @{}').LineNumber - 1; $lines = $lines[0..($p - 1)] + $fix + $lines[$p..($lines.Count - 1)] }
    Set-Content $f $lines
    Select-String -Path $f -Pattern 'values.location'
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image12.png)

    The output must show one line that ends with **-replace '\s', '').ToLower()**. This sets the region as **westus3**, in lower case and without spaces. A value such as “West US 3” would make the execution app crash later with **invalid international domain name**.

1. Review the repository layout:

    | Folder | Content |
    |---|---|
    | infra/local-reactor | The Bicep template that azd deploys |
    | infra/modules | Core, Foundry, Express, Sandboxes and access modules |
    | scripts | Preparation scripts run by the azd hooks |
    | src/reactor | Frontend, execution manager, hosted orchestrator and Sandbox agent code |
    | data | The frozen Caldova dataset and the pinned image catalog |


### Task 5: Sign in to Azure

1. In the Skillable lab window, open the **Resources** tab and note the **Username**, **Password** and **Temporary Access Pass** (if one is listed).

1. Sign in to the Azure CLI:

    `az login`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image13.png)

1. In the **Let’s get you signed in** window, select **Work or school account** and then **Continue**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image14.png)

1. Enter the **Username** and select **Next**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image15.png)

1. Enter the **Temporary Access Pass** (or select **Use your password instead** and enter the password), and select **Sign in**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image16.png)

1. In the terminal, type the number of the cloud slice subscription (for example **1**) and press **Enter**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image17.png)

1. Sign in to the Azure Developer CLI with the same account. Complete the browser sign-in in the same way:

    `azd auth login`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image18.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image19.png)

1. Confirm the message **Logged in to Azure as** your cloud slice user.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image20.png)

1. Confirm the subscription and the resource group, and note the **Location** of ResourceGroup1:

    ```powershell
    az account show --query "{subscription:id, tenant:tenantId, state:state}" -o table
    az group show --name ResourceGroup1 --query "{name:name, location:location}" -o table
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image21.png)

1. Check that ResourceGroup1 is empty. The command must return **0**:

    `(az resource list --resource-group ResourceGroup1 | ConvertFrom-Json).Count`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image22.png)

    >[!Note] ResourceGroup1 can be in any region (for example **Canada East**). In Exercise 2, the lab resources are deployed in **West US 3** inside ResourceGroup1, because that region offers Container Apps Express, Sandboxes, Foundry hosted agents and gpt-5.2.


### Task 6: Check your cloud slice permissions

The deployment creates every resource from scratch in ResourceGroup1, but it also needs three rights that a plain cloud slice account may not have: creating **role assignments**, registering an **app in Microsoft Entra ID**, and enough **gpt-5.2 quota**. Check them before you deploy.

1. Check your roles. Look for **Owner**, **User Access Administrator** or **Role Based Access Control Administrator** on **ResourceGroup1** or on the subscription:

    ```powershell
    $me = az ad signed-in-user show --query id -o tsv
    az role assignment list --assignee $me --all --query "[].{Role:roleDefinitionName, Scope:scope}" -o table
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image23.png)

    - If you see only **Contributor** (or Reader), the deployment can’t create role assignments.


1. Check that you can register an application. The commands create a test app registration and delete it straight away:

    ```powershell
    $appId = az ad app create --display-name "LAB722 permission test" --query appId -o tsv
    $appId
    az ad app delete --id $appId
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image24.png)

    - If the first command prints an application ID, you can register applications. An **Insufficient privileges** error means you can’t.


1. Check that the six resource providers are registered:

    ```powershell
    "Microsoft.App","Microsoft.CognitiveServices","Microsoft.ContainerRegistry","Microsoft.ManagedIdentity","Microsoft.OperationalInsights","Microsoft.Insights" |
      ForEach-Object { "{0} : {1}" -f $_, (az provider show --namespace $_ --query registrationState -o tsv) }
    ```

    If a provider shows **NotRegistered**, register it (replace the name as needed) and run the check again:

    ```powershell
    az provider register --namespace Microsoft.CognitiveServices --wait
    az provider show --namespace Microsoft.CognitiveServices --query registrationState -o tsv
    ```

    - Every line must show **Registered**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image25.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image26.png)


1. Check the gpt-5.2 Global Standard quota in West US 3. **Limit** minus **CurrentValue** must be at least **40**:

    ```powershell
    az cognitiveservices usage list --location westus3 | ConvertFrom-Json |
      Where-Object { $_.name.value -like "*GlobalStandard*gpt-5.2*" } |
      Select-Object @{n="Quota";e={$_.name.value}}, currentValue, limit
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image27.png)

1. Compare your results with this table:

    | Check | Required result |
    |---|---|
    | Roles | Owner, User Access Administrator or Role Based Access Control Administrator on ResourceGroup1 or the subscription |
    | App registration | The test app ID is printed and then deleted |
    | Resource providers | All six show **Registered** |
    | gpt-5.2 quota | At least 40 free (thousand tokens per minute) in West US 3 |

    >[!Important] Continue to Exercise 2 only when every check passes. These rights are set in the Skillable cloud slice; the lab can’t work around them. If a check fails, send the output to your instructor or Skillable administrator.


## Exercise 2: Deploy the Caldova research platform into ResourceGroup1

In this exercise, you configure an azd environment that targets ResourceGroup1 and deploy the full platform with one command.

### Task 1: Review what azd deploys

1. Open **azure.yaml** in the repository root (in VS Code or Notepad). Note the three stages:

    - **preup** runs **scripts/prepare-local-reactor.ps1 -Mode Validate**: it checks the tools and Python packages, records your Entra object ID, and makes sure the resource group holds no unrelated resources.
    - **provision** deploys **infra/local-reactor/main.bicep** into the resource group in **AZURE_RESOURCE_GROUP**.
    - **postprovision** runs **prepare-local-reactor.ps1 -Mode Research**, which prepares the research swarm.


1. Open **infra/local-reactor/main.bicep**. It’s scoped to a resource group (targetScope = ‘resourceGroup’), so it deploys into ResourceGroup1 without creating a new group. It calls four modules:

    | Module | Creates |
    |---|---|
    | core.bicep | Log Analytics, Application Insights, Container Registry (Basic), a user-assigned identity |
    | foundry.bicep | Foundry AIServices account (keys disabled), project **reactor**, **gpt-5.2** deployment, Azure AI User role for you |
    | express.bicep | A Container Apps environment with **environmentMode: Express** |
    | sandboxes.bicep | A **sandbox group** (2 vCPU / 4 GiB / 20 GiB defaults, max 8 Sandboxes) and the **Container Apps SandboxGroup Data Owner** role for you |

1. Review what the **postprovision** step does after the infrastructure exists:

    - Grants the Foundry project identity **AcrPull** on the registry and **Azure AI User** on the account.
    - Imports the pinned hosted-orchestrator image into your registry and creates a managed-identity registry connection.
    - Creates the **execution API app registration** (audience api://…) in Microsoft Entra ID.
    - Creates the Sandbox **agent disk image**, a **teaching seed** Sandbox and a **baseline snapshot** with the aca CLI.
    - Deploys the **frontend** and **execution** Express apps with their own managed identities, and stores the Alice and Bob demo passwords as secrets.
    - Creates the **reactor-swarm-execution** connection, the **runtime-research** Toolbox and the hosted agent **reactor-research-orchestrator**, waits until it’s active, then connects the frontend to it.


### Task 2: Create the azd environment

1. In **PowerShell 7**, make sure you’re in the repository folder, get your subscription ID and create an azd environment named `caldova-research` in **West US 3** (use the region your instructor gives you if it differs):

    ```powershell
    $SubscriptionId = az account show --query id -o tsv
    azd env new caldova-research --subscription $SubscriptionId --location westus3
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image28.png)

1. Point the environment at the existing resource group and set the project name and Python interpreter:

    ```powershell
    azd env set AZURE_RESOURCE_GROUP ResourceGroup1
    azd env set FOUNDRY_PROJECT_NAME reactor
    azd env set REACTOR_PYTHON (Resolve-Path .\.venv\Scripts\python.exe).Path
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image29.png)

1. Review the values:

    `azd env get-values`

    - Confirm **AZURE_RESOURCE_GROUP=“ResourceGroup1”**, **AZURE_LOCATION=“westus3”** and **AZURE_ENV_NAME=“caldova-research”**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image30.png)

    >[!Note] ResourceGroup1 can be in a different region (for example **Canada East**). Each resource has its own region, so all lab resources go to **West US 3** inside ResourceGroup1. Keep AZURE_LOCATION as **westus3**; don’t change it to the resource group’s region.


### Task 3: Choose the demo passwords

During the deployment you’re prompted for three private values. Prepare them now in Notepad:

| Prompt | What to enter |
|---|---|
| Private serviceManagementReference | Press **Enter** (leave empty) unless your instructor gives you a value |
| Alice demo password | 12 or more characters, for example **Alice-Caldova-2026!** |
| Bob demo password | A **different** password with 12 or more characters, for example **Bob-Caldova-2026!** |

>[!Important] Alice and Bob are **application** accounts in the Caldova app, not Azure accounts. Keep both passwords: you sign in with them in Exercises 6 and 7.

>[!Note] If you run **azd up** more than once, it asks for the passwords again, and the app uses the ones from the **last** run. Note them each time. To read the current ones: `az containerapp secret show -g ResourceGroup1 -n lab722-research-execution --secret-name alice-password --query value -o tsv` (use **bob-password** for Bob).

### Task 4: Deploy with azd up

1. Run the deployment:

    `azd up`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image31.png)

1. Watch the stages:

    - **preup**: the validation prints **Local allocation: /ResourceGroup1**.
    - **provision**: azd deploys the core, Foundry, Express and Sandbox resources.
    - **postprovision**: answer the three prompts from Task 3. The swarm preparation then runs until the hosted agent is active.
    - Private serviceManagementReference: press Enter.
    - **Alice demo password**: 12 or more characters, for example Alicepassword321!
    - **Bob demo password**: a different password, for example Bobpassword321!

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image32.png)


1. Wait until the terminal shows:

    - **Research frontend: https://lab722-research-frontend.…azurecontainerapps.io**
    - **Learner values: …\.build-contexts\research-caldova-research\learner-values.json**
    - **Services and exact hosted version are ready.**


1. Copy the **Research frontend** URL into Notepad.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image33.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image34.png)

1. Check that the execution app started correctly. The first command must print **westus3**, and the log must show **Application startup complete**:

    ```powershell
    az containerapp show -g ResourceGroup1 -n lab722-research-execution --query "properties.template.containers[0].env[?name=='SANDBOX_REGION'].value" -o tsv
    az containerapp logs show -g ResourceGroup1 -n lab722-research-execution --type console --tail 15
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image35.png)

    If the first command prints **West US 3** or the log shows **invalid international domain name**, fix it and wait one minute:

    `az containerapp update -g ResourceGroup1 -n lab722-research-execution --set-env-vars SANDBOX_REGION=westus3 -o none`

    >[!Note] The log line **WARNING: New ephemeral authority** and a **GET / 404 Not Found** line are normal. The execution app has no home page.

    >[!Note] If a step fails, don’t delete anything and don’t start a second deployment. Read the error, fix the cause (see Troubleshooting), then resume the same environment with `.\scripts\prepare-local-reactor.ps1 -Mode Research`. The script reuses what was already prepared.


### Task 5: Load your learner values

1. Load the values that the preparation wrote, and keep this PowerShell window open for the rest of the lab:

    ```powershell
    $v = Get-Content ".\.build-contexts\research-caldova-research\learner-values.json" -Raw | ConvertFrom-Json
    $v | Format-List -Property ($v.PSObject.Properties.Name | Sort-Object)
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image36.png)

1. Copy the output into Notepad. You compare these values with the portals in the next exercises. The most important ones are:

    | Value | Meaning |
    |---|---|
    | FrontendUrl, ExecutionUrl | The two Express apps |
    | FrontendName, ExecutionName | lab722-research-frontend, lab722-research-execution |
    | FrontendObjectId, ExecutionObjectId, ProjectObjectId | Principal IDs of the frontend, execution and Foundry project identities |
    | ExecutionApiAudience | api://… audience of the dedicated execution API |
    | HostedName, HostedVersion, HostedEndpoint | The hosted orchestrator and its active version |
    | ToolboxEndpoint, ExecutionConnectionId | The runtime-research Toolbox and its connection |
    | SandboxGroupName, AgentDiskId, SeedId, SnapshotId | The sandbox group and its teaching assets |
    | Model | gpt-5.2 |

1. In the Azure portal, open **ResourceGroup1** and select **Refresh**. Confirm the new resources, all tagged **lab: LAB722**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image37.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image38.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image39.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image40.png)


## Exercise 3: Explore the Express application tier

**Goal:** see where the application runs before you send a request. **Predict:** should three specialist Sandboxes already be running?

### Task 1: Open the Express apps

1. In Microsoft Edge on the lab VM, go to +++https://containerapps.azure.com+++ (the Azure Container Apps portal) and sign in with the cloud slice account.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image41.png)

1. Review your subscription and **ResourceGroup1**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image42.png)

1. Find **lab722-research-frontend** and **lab722-research-execution**. Open each app’s **Live Overview**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image43.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image44.png)

1. Confirm that both apps are **Running / Ready for traffic** and that the **Environment mode** is **Express**. Open the **Log stream** of the execution app and keep it in mind for Exercise 6.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image45.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image46.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image47.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image48.png)


### Task 2: Review the configuration

1. Open the **Environment variables** of each app and compare them with this table:

    | App | Variable | Why it’s needed |
    |---|---|---|
    | Frontend | AZURE_CLIENT_ID | Selects the frontend managed identity |
    | Frontend | EXECUTION_API_AUDIENCE | Requests tokens only for the dedicated execution API (api://…) |
    | Frontend | EXECUTION_ENDPOINT | Where login, run, evidence and cancel requests go |
    | Frontend | HOSTED_RESPONSES_ENDPOINT | The exact hosted-orchestrator Responses endpoint |
    | Execution | AZURE_CLIENT_ID | Selects the execution identity (different from the frontend’s) |
    | Execution | FRONTEND_OBJECT_ID, PROJECT_OBJECT_ID | The only service callers the API accepts |
    | Execution | SANDBOX_GROUP, SANDBOX_REGION, SANDBOX_SNAPSHOT_ID | Where and from what task Sandboxes are created |
    | Execution | REACTOR_MODEL_ENDPOINT, MODEL_DEPLOYMENT | The model relay to gpt-5.2 |
    | Execution | REACTOR_ALICE_PASSWORD, REACTOR_BOB_PASSWORD | Secret references for the demo accounts |

1. Open **Identity** on each app. Compare the principal (object) IDs with **FrontendObjectId** and **ExecutionObjectId** in your values.

1. Optionally, read the code: **src/reactor/frontend.py**, **src/reactor/execution.py** and **src/reactor/service_auth.py**, which checks the token audience and the allowed caller object IDs.

    **Explain:** why does a reachable HTTPS endpoint not mean that anyone can call the execution API?


## Exercise 4: Locate the Foundry orchestrator, Toolbox and connection

**Goal:** find the governed tool layer between the orchestrator and the agent compute.

### Task 1: Find the hosted agent

1. Go to +++https://ai.azure.com+++ in the same browser session.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image49.png)

1. Open your Foundry account (**lab722-…-ai**), then the project **reactor**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image50.png)

1. Under **Agents**, find the hosted agent **reactor-research-orchestrator**. Confirm that its current version is **active** and matches **HostedVersion** in your values.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image51.png)

1. Under **Models + endpoints** (or **Deployments**), confirm the **gpt-5.2** deployment.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image52.png)


### Task 2: Find the Toolbox and the connection

1. Find the Toolbox **runtime-research** (under **Tools** or **Toolboxes**). It exposes the execution API’s operations through one MCP endpoint (**ToolboxEndpoint** in your values).

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image53.png)

1. Find the project connection to the execution API. First print its exact name and the two values to compare:

    ```powershell
    ($v.ExecutionConnectionId -split '/')[-1]
    $v.ExecutionUrl
    $v.ExecutionApiAudience
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image54.png)

    In the Foundry portal, select **Manage** (top right, next to **Build**), then **Project details** in the left pane, then the **Connected resources** tab (or **Connections**). Select the connection with the printed name (for example `reactor-execution`). Confirm its authentication is **Project Managed Identity**, its target equals **ExecutionUrl** and its audience equals **ExecutionApiAudience**.

    If the portal doesn’t show the audience, confirm all three values from PowerShell:

    ```powershell
    $c = az rest --method get --url "https://management.azure.com$($v.ExecutionConnectionId)?api-version=2025-06-01" | ConvertFrom-Json
    [pscustomobject]@{ Name = $c.name; AuthType = $c.properties.authType
      TargetMatches = $c.properties.target -eq $v.ExecutionUrl
      AudienceMatches = $c.properties.audience -eq $v.ExecutionApiAudience } | Format-List
    ```

    Expect **AuthType : ProjectManagedIdentity**, **TargetMatches : True** and **AudienceMatches : True**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image55.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image56.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image57.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image58.png)

1. Review how the three objects relate:

    | Object | Role |
    |---|---|
    | runtime-research | Foundry-managed Toolbox: the MCP endpoint the orchestrator calls |
    | reactor-execution | The OpenAPI tool inside the Toolbox: the operations and their schemas |
    | reactor-swarm-execution | The project connection: execution URL, audience and project-managed-identity authentication |

1. The Toolbox advertises **reactor_clinical_trials**, **reactor_drug_specialist** and **reactor_quality_assurance**. Each needs a request body and an **X-Reactor-Run-Grant** header that the backend supplies.

1. Optionally, check the advertised operations from PowerShell: copy the values and save in notepad

    `..venv\Scripts\python.exe -B .\scripts\inspect-reactor-toolbox.py --endpoint $v.ToolboxEndpoint`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image59.png)

    **Explain:** when the orchestrator selects a specialist tool, which component creates the Sandbox, and where does the specialist’s agent loop run?


## Exercise 5: Create and inspect a Sandbox manually

**Goal:** create and lock down the same kind of compute that the application creates automatically. This Sandbox is only for exploration.

### Task 1: Record the baseline

1. Go to +++https://sandboxes.azure.com+++ in the same browser session.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image60.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image61.png)

1. Check the  your subscription, **ResourceGroup1** and the sandbox group (**SandboxGroupName** in your values).

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image62.png)

1. Compare the three teaching assets with your values. Print the saved IDs first:

    ```powershell
    "SeedId      : $($v.SeedId)"
    "AgentDiskId : $($v.AgentDiskId)"
    "SnapshotId  : $($v.SnapshotId)"
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image63.png)

    Then, in the left menu under **RESOURCES**: select **Sandboxes**: the one row (the teaching seed, state **Stopped**) has the ID **SeedId**. Select **Disk Images**: the one row has the ID **AgentDiskId**. Select **Snapshots**: the one row has the ID **SnapshotId** (also shown in the seed’s **SNAPSHOT** column). Don’t start the seed with the ▶ button.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image64.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image65.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image66.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image67.png)

1. Open **Sandboxes** and select **Refresh sandboxes**. Before any research, expect **one Sandbox** (the teaching seed), **one disk image** and **one snapshot**.

1. You can check the same inventory from PowerShell:

    ```powershell
    aca sandbox list --subscription $v.SubscriptionId --resource-group $v.ResourceGroupName `
      --region $v.Region --group $v.SandboxGroupName -o json
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image68.png)


### Task 2: Create your Sandbox with an egress policy

1. Return to **Overview** and select **Create from custom image**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image69.png)

1. Select the disk image whose ID matches **AgentDiskId** (the portal may show **LAB722**, the disk ID and a date rather than a friendly name).

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image70.png)

1. Select size **L: 2 cores / 4 GiB / 40 GiB** and set the name label to `reactor-manual-inspection`.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image71.png)

1. Expand **Advanced** \> **Network Egress Policy**:

    - Set **Traffic inspection** to **Full**.
    - Set the **Default action** to **Deny**.
    - Add an **Allow** rule for the host **open.fda.gov**.


1. Leave ports, volumes and connectors empty. Select **Create** once, then wait for **Running**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image72.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image73.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image74.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image75.png)


### Task 3: Inspect the agent code and data

1. Open the Sandbox **terminal** and run these Linux commands (in the Sandbox, not in PowerShell):

    ```bash
    head -45 /opt/lab722-agent/src/reactor/agent_runtime.py
    ls -l /opt/lab722-data
    sha256sum /opt/lab722-data/* /opt/lab722-agent/src/reactor/agent_runtime.py
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image76.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image77.png)

1. In the code, find the three **ROLE_INSTRUCTIONS**, the protocol **research-agent-v4**, the **12-turn** bound and the **180-second** specialist wall-time bound.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image78.png)

1. Confirm the data files are read-only (**-r–r–r–**). The agent code and the frozen dataset are preloaded in the image: a task Sandbox doesn’t download data or a model during a request. Generated Python runs separately with a cleared environment, user ID 65534, no-new-privileges and resource limits.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image79.png)


### Task 4: Test the egress rules

**Predict:** which requests should succeed: **open.fda.gov**, **example.com** or **www.bing.com**?

1. In the Sandbox terminal, run:

    ```bash
    python3 - <<'PY'
    from urllib.request import urlopen
    from urllib.error import HTTPError

    for url in ("https://www.bing.com/", "https://open.fda.gov/apis/", "https://example.com/"):
        try:
            with urlopen(url, timeout=15) as response:
                print(f"{url}: HTTP {response.status}")
        except HTTPError as error:
            print(f"{url}: HTTP {error.code}")
    PY
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image80.png)

1. Confirm **HTTP 200** for open.fda.gov and **HTTP 403** for example.com and www.bing.com: the egress proxy outside the Sandbox enforces the policy.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image81.png)


## Exercise 6: Ask a research question and watch the agent swarm

**Goal:** run the full application and watch on-demand agent compute appear and disappear.

### Task 1: Sign in as Alice

1. Open the **Research frontend** URL (**FrontendUrl**) in a new Microsoft Edge tab. Arrange it side by side with the Sandboxes portal.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image82.png)

1. Under **Demo application account**, enter username `alice` and the Alice password you chose, then select **Sign in**. If the sign-in doesn’t complete, try once more.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image83.png)

1. Confirm the account shows **user-alice / customer-alice (application-asserted)**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image84.png)

    >[!Note] If the sign-in doesn’t complete, scroll down to the status line to read the reason. For **sign-in failed**, read the current password with `az containerapp secret show -g ResourceGroup1 -n lab722-research-execution --secret-name alice-password --query value -o tsv` and type it in an InPrivate window (Ctrl+Shift+N). For **Too many login attempts**, wait one minute. If it always fails, run the check in Exercise 2, Task 4, step 5.


### Task 2: Submit the research question

1. Under **Research workspace**, select **Research candidate / drug**: **semaglutide**, and **Trial condition**: **Obesity**.

1. In **Research question**, enter:

    `For semaglutide, show obesity trials by phase and summarize report mentions in this frozen sample. Cite the selected source IDs and explain the coverage limitations.`

1. Select **Ask research** once.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image85.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image86.png)

1. Expand **Inspect execution** and note the **Run ID**, the conversation ID and the **Idempotency key**. These are correlation values, not permission to read another customer’s result.

    >[!Note] Selecting **Ask research** again with the same **Idempotency key** shows the same run and creates no new Sandboxes. To start a new run, select **New request key** first.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image87.png)


### Task 3: Watch the Sandboxes

**Predict:** three roles don’t mean three Sandboxes at once. Which run together, and which waits?

>[!Note] Each task Sandbox exists only for a few seconds to a minute, so it’s easy to miss in the list. Steps 1 and 2 are **optional**. Steps 3 to 5 use evidence that stays visible after the run.

![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image88.png)

1. (Optional) In the Caldova app, select **New request key**, then **Ask research**. Switch straight away to the Sandboxes portal, select **Sandboxes** and select the refresh icon **↻** (next to **Delete**) every few seconds. Two new rows labeled **purpose: reactor-task** appear briefly.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image89.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image90.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image91.png)

1. In the Caldova app, expand **Live role / Sandbox timeline** under **On-demand agent swarm**. Follow the **sandbox_created**, **model_requested**, **tool_selected**, **model_completed**, validation and deletion events.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image92.png)

1. Confirm that the **clinical-trials** and **drug** specialists run at the same time (at most two task Sandboxes), and that **QA** starts only after both finish.

1. In the Sandboxes portal, select **Overview** and look at **Runtime metrics** → **Running Cores** (1 hour). Each Sandbox uses 2 cores: the peak of **6 cores** (your manual Sandbox plus clinical-trials and drug) shows the two specialists running in parallel, the step down to **4 cores** shows QA running after them, and the return to **2 cores** shows the task Sandboxes were deleted.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image93.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image94.png)

1. Optionally, follow the same inventory from PowerShell:

    ```powershell
    aca sandbox list --subscription $v.SubscriptionId --resource-group $v.ResourceGroupName `
      --region $v.Region --group $v.SandboxGroupName --selector "lab=LAB722,purpose=reactor-task" -o json
    ```


### Task 4: Inspect the accepted evidence

1. Wait until the run is **completed**, its evidence is **accepted**, all three independent assessments pass, and QA reports no outstanding issues.

1. Compare the result with the expected values for this selection:

    | Evidence | Expected |
    |---|---|
    | Trial records | **30** |
    | Phase counts | PHASE1 **8**, PHASE2 **4**, PHASE3 **15**, PHASE4 **3** |
    | Safety-report records mentioning semaglutide | **21** |
    | QA | Passed, no issues; exact selected trial and report IDs |
    | Provenance | **caldova-public-lab-use-v2**, with the three frozen-file hashes |

1. Review the **Trial evidence** charts (by phase and status), the **Reported reaction terms** chart, the source IDs and links, and **Accepted result limitations**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image95.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image96.png)

1. In **Inspect execution**, enter the evidence **Artifact ID** listed by the run and select **Inspect evidence artifact**. Compare agent ownership, source hashes, model and tool counts and execution receipts with the timeline.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image97.png)

1. Select **Refresh sandboxes** again. The task Sandbox IDs from the timeline must be **gone**; the teaching seed, image, snapshot and your manual Sandbox remain.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image98.png)

    >[!Note] A JSON field such as **cleaned: true** isn’t proof of deletion. The independent proof is the Sandbox inventory itself.

    **Explain:** which observations show that compute was created on demand and deleted afterward, rather than just hidden by the application?


## Exercise 7: Test customer isolation

**Goal:** prove that the platform enforces ownership across customers.

### Task 1: Deny cross-customer access

1. Keep Alice signed in, and copy her accepted **Run ID**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image99.png)

1. Open a **new InPrivate window** in Microsoft Edge (Ctrl+Shift+N), not just a new tab, so Bob doesn’t share Alice’s cookies. Open the frontend URL.

1. Sign in as **bob** with the Bob password.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image100.png)

1. Confirm **user-bob / customer-bob**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image101.png)

1. In Bob’s **Inspect execution**, paste Alice’s run ID and select **Inspect owned run**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image102.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image103.png)

1. Confirm the response is **403 Forbidden**, shown as **Access denied**, and not Alice’s result. The app then clears the current account and results: sign in as Bob again before the next step.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image104.png)


### Task 2: Run Bob’s own research

1. As Bob, run the same semaglutide / Obesity question.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image105.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image106.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image107.png)

1. Confirm Bob gets an accepted result, and that the task Sandboxes in the portal carry **Bob-owned** labels (user-bob, customer-bob).

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image107.png)

1. Return to Alice’s window and try **Bob’s** run ID and evidence artifact ID. Confirm access is denied, while Alice’s own result stays accessible.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image108.png)

    **Explain:** which identity is asserted by the application, which identities authenticate the service calls, and which labels carry the customer context into the task compute?


## Exercise 8: Clean up

### Task 1: Delete your manual Sandbox

1. In the Sandboxes portal, open **reactor-manual-inspection** and select **Delete**. Don’t delete the teaching seed, the disk image or the snapshot.


### Task 2: Remove the app registration

The resources in ResourceGroup1 are removed by the cloud slice when the lab ends, but the app registration lives in Microsoft Entra ID, outside the resource group.

1. Find and delete the lab’s app registration:

    ```powershell
    $appId = az ad app list --display-name "LAB722 ResourceGroup1 reactor execution API" --query "[0].appId" -o tsv
    $appId
    az ad app delete --id $appId
    ```

    >[!Important] Don’t run **azd down** and don’t delete ResourceGroup1: it belongs to the cloud slice.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%20%2002/media/image109.png)


## Troubleshooting

| Problem | Fix |
|---|---|
| “Existing RG has resources outside this recorded local environment” | ResourceGroup1 isn’t empty. Ask your instructor for a clean allocation; don’t delete resources you didn’t create. |
| “Set AZURE_RESOURCE_GROUP …” or wrong subscription | Run `azd env get-values` and `az account show`, then set the values from Exercise 2, Task 2 again. |
| “The term ‘…’ is not recognized” for a script | Make sure you’re in **C:\Lab722\agenticappsonazurecontainerapps** and in **PowerShell 7**. The lab doesn’t use a separate pre-flight script; run the checks in Exercise 1, Task 6. |
| “#requires -Version 7.3” or the azd hook fails at once | You’re in Windows PowerShell 5.1. Open **PowerShell 7 (x64)** and run the command again. |
| az resource list –query “length(@)” returns an error | Use `(az resource list --resource-group ResourceGroup1 \| ConvertFrom-Json).Count` instead. |
| aca, azd or Python not found | Reopen PowerShell 7 after installing, and check REACTOR_PYTHON points to .venv\Scripts\python.exe. |
| Role assignment fails with AuthorizationFailed | The cloud slice account needs Owner (or RBAC Administrator) on ResourceGroup1. Contact your instructor. |
| App registration fails (Graph 403) | The account isn’t allowed to register applications. Contact your instructor. |
| Foundry connection write denied (MFA error) | The tenant needs MFA for this write. Ask your instructor for a TAP, sign out (`az logout`), sign in again with it, and resume with `.\scripts\prepare-local-reactor.ps1 -Mode Research`. |
| Model deployment or Sandbox group fails | Check West US 3 availability and the gpt-5.2 quota. Keep the failed resource and the error for your instructor. |
| Hosted version reports ImageError | Check the project identity’s AcrPull on the registry and the managed-identity registry connection, then resume the preparation. |
| Frontend opens but **Ask research** stays disabled | The hosted version must be active and the frontend connected. Resume with `.\scripts\prepare-local-reactor.ps1 -Mode Research`. |
| Sign-in to Caldova fails | Use **alice** or **bob** in lower case and the passwords from the **last** azd up. Read them with `az containerapp secret show -g ResourceGroup1 -n lab722-research-execution --secret-name alice-password --query value -o tsv`. Retry once in an InPrivate window. |
| Deployment **reactor-…** fails with **ManagedEnvironmentNotFound** | ResourceGroup1 is in another region. Apply the patch in Exercise 1, Task 4, step 5. Delete the identities the failed run created (**lab722-research-frontend-mi**, **lab722-research-execution-mi**) and their role assignments, then run **azd up** again. |
| Every sign-in fails; execution log shows **invalid international domain name** / **Application startup failed** | SANDBOX_REGION is “West US 3” instead of westus3. Run `az containerapp update -g ResourceGroup1 -n lab722-research-execution --set-env-vars SANDBOX_REGION=westus3 -o none`, wait one minute and sign in again. Correct the patch line (Exercise 1, Task 4, step 5) before any further azd up. |
| pip stays at **Building wheel for duckdb** | The environment uses Python 3.14 or later. Press Ctrl+C, run `Remove-Item -Recurse -Force .venv`, then `py -3.13 -m venv .venv` and install the packages again. |
| Provider shows **NotRegistered** | Run `az provider register --namespace <name> --wait`, for example Microsoft.CognitiveServices. |
| az shows **AADSTS130504: Your Temporary Access Pass has expired** | Only your CLI sign-in expired; the apps keep working. Get a new TAP from the Skillable Resources tab or your instructor, then run `az logout` and `az login` again. |
| **Ask research** again creates no new Sandboxes | The same Idempotency key reuses the earlier run. Select **New request key** first. Task Sandboxes also exist only for seconds: use the timeline and Running Cores chart (Exercise 6, Task 3). |
| Can’t find **Connected resources** in Foundry | In the Foundry portal, select **Manage** (top right), then **Project details** and the **Connected resources** tab. |
| The run fails or QA reports issues | Open the run’s evidence and failed checks. Don’t treat an unaccepted answer as a success. |
| Task Sandboxes remain after a run | Use **Cancel and reconcile owned run** in Inspect execution; don’t delete the teaching assets. |

## Summary

In this lab, you deployed and operated Caldova’s multi-agent research platform from scratch in the cloud slice resource group ResourceGroup1. You:
- Deployed Azure Container Apps Express, Microsoft Foundry (gpt-5.2, a hosted agent, a Toolbox and a connection), a Container Apps sandbox group and their identities with one **azd up**.
- Inspected the Express frontend and execution manager, their separate managed identities and the dedicated execution API audience.
- Located the hosted orchestrator, the **runtime-research** Toolbox and its project-managed-identity connection: the governed layer between the agent and the compute.
- Created a Sandbox from the preloaded agent image, inspected its read-only code and data, and proved that a deny-by-default egress policy allowed only open.fda.gov.
- Ran a research question and watched two specialist Sandboxes run in parallel, QA run after them, the evidence pass independent checks, and the task compute disappear.
- Proved customer isolation: Alice and Bob could each read their own runs and were denied each other’s.


The same pattern fits any agentic application that runs untrusted or generated code for many customers: host the app tier on Container Apps Express, govern tools through Foundry, run agent work in on-demand Sandboxes with egress policies and owner labels, keep model inference and Azure credentials outside the Sandbox, and accept results only on independent evidence.

### Next steps

- Try the other tasks under **Existing lab exercises** in the Caldova app, such as **Prohibited Sandbox egress** and **Wall-time limit breach**.
- Read **docs/architecture.md** in the repository for the full trust-boundary description.
- Explore snapshots and suspend/resume in the Sandboxes portal.
