# Lab 03: Create advanced Postgres-powered agentic apps with Azure HorizonDB

## Introduction

An AI agent is only as good as the data it can find. Many teams build agents on a stack of separate services: a relational database for records, a vector store for embeddings, a search engine for keywords, a graph database for relationships and a worker that keeps embeddings up to date. Each extra service adds cost, latency and another copy of the data that can drift.

**Azure HorizonDB** is a fully managed, PostgreSQL-compatible database service. Its extensions let one database do all of these jobs:
- **AI pipelines** (azure_ai) chunk and embed text inside the database, using models from **Microsoft Foundry**.
- **DiskANN** (pg_diskann) runs fast vector search and applies filters while it searches.
- **BM25** (pg_textsearch) ranks keyword searches.
- **Apache AGE** (age) stores and traverses a property graph with Cypher queries.
- **AI functions** such as azure_ai.extract and azure_ai.generate call a model directly from SQL.


In this lab, you build a complete agentic application on one HorizonDB database. You deploy the Azure resources, load a case-law dataset, build an AI pipeline, a citation graph and two search indexes, and then build an agent with **Microsoft Agent Framework** that combines five tools. Finally, you add long-term memory with **Mem0**, run the agent in a web app and prove that the app keeps working when HorizonDB fails over to its standby node.

## Scenario

**Contoso Legal** is a law firm in Seattle, Washington. Its property practice handles many flooding and drainage disputes: a city regrades a road, and a homeowner’s yard floods every time it rains.

For every new case, an associate spends hours on research: keyword searches for legal doctrines such as “surface water” and “common enemy”, searches for cases with similar facts, following citations from one opinion to the next, reading each opinion to find its holding, and looking up rainfall records. The tools are separate, and nothing remembers what the attorney said last week.

The firm’s engineering team wants to build **CaseCounsel**, an AI research assistant that does all of this in one conversation. The team has set these requirements:
- One managed database for the case data, embeddings, citation graph and agent memory.
- Answers grounded only in cases that the tools return.
- Weather evidence for flooding questions.
- Memory of each attorney’s client details across conversations.
- High availability: research must continue through a database failover.


You are the AI engineer on this team. You use a dataset of 377 Washington Supreme Court and Court of Appeals opinions to build and test CaseCounsel.

### Objectives

By the end of this lab, you’ll be able to:
- Deploy an Azure HorizonDB cluster with high availability and a Microsoft Foundry resource with chat and embedding models.
- Connect to HorizonDB with the PostgreSQL extension for Visual Studio Code and enable the AI extensions.
- Register Foundry models in the azure_ai model registry and call them from SQL.
- Build a HorizonDB AI pipeline that chunks and embeds every document.
- Build a citation graph with Apache AGE, a BM25 index and a DiskANN vector index.
- Build an agent with Microsoft Agent Framework that uses keyword, semantic, graph, extraction and weather tools.
- Add long-term memory with Mem0 and run the agent in a web app.
- Test the application’s resilience with a HorizonDB failover.


### Prerequisites

- A cloud slice subscription with the existing, empty resource group **ResourceGroup1**. The credentials (username and password or Temporary Access Pass) are on the lab’s **Resources** tab.
- Quota for **gpt-5.4** (Global Standard, 250K tokens per minute) and **text-embedding-3-small** (Global Standard, 1M tokens per minute) in the region of ResourceGroup1.
- A lab VM with Windows 11, **Visual Studio Code**, **Python 3.11 or later**, **Git**, **PowerShell 7** and **Azure CLI 2.86 or later**.
- Outbound access to port 5432 for *.horizondb.azure.com, and HTTPS to Azure, pypi.org and archive-api.open-meteo.com.


**Lab files** in **C:\Labfiles1\contoso-legal-horizondb-agent**:

| Folder | Content |
|---|---|
| infra | deploy-horizondb-lab.bicep, deploy-lab.ps1, write-env.ps1 |
| data | cases.csv (377 Washington court opinions with their citations) |
| src | Python scripts 01–08, research_tools.py, counsel_agent.py, memory_store.py, app.py, requirements.txt |
| sql | explore-horizondb.sql (queries for the PostgreSQL extension) |

>[!Note] The lab files are adapted from the Microsoft Ignite 2026 lab [microsoft/ignite26-LAB692](https://github.com/microsoft/ignite26-LAB692) (MIT license), which is also the source of the dataset.

## Architecture

![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image1.png)

| Component | Role in the lab |
|---|---|
| **Azure HorizonDB** cluster | PostgreSQL 17 with a primary and a standby node. Holds the cases, embeddings, indexes, citation graph and agent memory. |
| Parameter group | Allows the lab extensions and preloads age, pg_textsearch and pg_durable. |
| Firewall rule | Lets only your lab VM reach the database on port 5432. |
| **Microsoft Foundry** | **gpt-5.4** for agent reasoning, Mem0 and in-database extraction; **text-embedding-3-small** for 1,536-dimension vectors. |
| Visual Studio Code | PostgreSQL extension (connection, dashboard, queries, pipeline monitor, graph view) and the terminal for the Python scripts. |
| **Microsoft Agent Framework** | Runs the CaseCounsel agent and its five tools. |
| Mem0 | Extracts facts from each conversation turn and stores them in HorizonDB. |
| Gradio | The CaseCounsel web app at http://localhost:7860. |
| Open-Meteo archive API | Public historical weather data for tool 5. |

### The five CaseCounsel tools

| # | Tool | Feature | What it gives the agent |
|---|---|---|---|
| 1 | keyword_case_search | BM25 index (pg_textsearch) | Cases that use the exact doctrine words |
| 2 | semantic_case_search | AI pipeline chunks + DiskANN | Cases with similar facts, filtered by court and year |
| 3 | precedent_graph_search | Apache AGE citation graph | Related precedents up to two citations away |
| 4 | case_analyst_extract | azure_ai.extract | Holding, issues, statutes and disposition as JSON |
| 5 | get_weather_evidence | Open-Meteo archive API | Rainfall for the location and dates in the question |

## Exercise 1: Deploy Azure HorizonDB and Microsoft Foundry

**Duration:** 30 minutes

In this exercise, you sign in to Azure and deploy the HorizonDB cluster and the Foundry models into **ResourceGroup1** with a script, and then review the resources in the Azure portal.

### Task 1: Sign in to Azure

1. On the lab VM, open Microsoft Edge, go to +++https://portal.azure.com+++ and sign in with the credentials from the lab’s **Resources** tab.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image2.png)

1. Open **Visual Studio Code**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image3.png)

1. Select **File** \> **Open Folder**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image4.png)

1. Browse to **C:\Labfiles1**, select the **contoso-legal-horizondb-agent** folder and select **Select folder**. If prompted, select **Yes, I trust the authors**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image5.png)

1. Select **…** \> **Terminal** \> **New Terminal**. Make sure the terminal is **PowerShell** (pwsh).

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image6.png)

1. In the terminal, run the following command to sign in to the Azure CLI:

    `az login`

1. In the **Let’s get you signed in** window, select **Work or school account** and then select **Continue**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image7.png)

1. Enter the **Username** from the Resources tab and select **Next**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image8.png)

1. Enter the **Temporary Access Pass** (or the **Password**) and select **Sign in**. If you’re asked to choose a subscription in the terminal, select the cloud slice subscription.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image9.png)

1. Confirm the subscription and the resource group:

    ```powershell
    az account show --query "{name:name, id:id}" -o table
    az group show --name ResourceGroup1 --query "{name:name, location:location}" -o table
    ```

1. Note the **Location** of ResourceGroup1 (for example **centralus**). The lab resources are deployed in that region.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image10.png)


### Task 2: Review the deployment template

1. In the Explorer, open **infra/deploy-horizondb-lab.bicep** and review the resources that it creates:

    | Resource | Settings |
    |---|---|
    | Parameter group | Allows azure_ai, vector, age, pg_diskann, pg_durable and pg_textsearch; preloads age, pg_durable and pg_textsearch |
    | HorizonDB cluster | PostgreSQL 17, public access, admin login **labadmin** |
    | Pool **defaultpool** | 2 nodes × 2 vCores, high availability **Any zone** |
    | Firewall rule **AllowMyClient** | Your lab VM’s public IP address only |
    | Foundry resource and project | AIServices |
    | Model deployments | **gpt-5.4** and **text-embedding-3-small**, Global Standard |

1. Open **infra/deploy-lab.ps1**. The script checks that ResourceGroup1 exists, deploys the template into it, applies the parameter group to the pool and waits until the pool is **InSync**.

    >[!Note] A pool can use only the default parameter group when it’s created. That’s why the script applies the lab’s parameter group after the deployment.


### Task 3: Deploy the resources

1. In the terminal, run the deployment script:

    ```powershell
    cd infra
    ./deploy-lab.ps1 -ResourceGroup ResourceGroup1
    ```

1. At the **Security warning**, type `R` (Run once) and press **Enter**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image11.png)

1. When prompted, enter a **HorizonDB admin password** of at least 12 characters with upper case, lower case, a number and a symbol.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image12.png)

    >[!Important] Write down the HorizonDB admin password. You need it in Task 4, in Exercise 2 and whenever VS Code asks you to reconnect.

1. Wait for the deployment to run. The **BCP081** warnings are expected and don’t block the deployment.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image13.png)

1. While the script runs, follow the deployment in the Azure portal. Select **Resource groups**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image14.png)

1. Select **ResourceGroup1**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image15.png)

1. Select **Settings** \> **Deployments**. The deployment shows **Deploying**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image16.png)

1. In the terminal, the script then applies the parameter group to the pool.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image17.png)

1. Wait until the script shows **Parameter group status: InSync** and **Done.** (15–25 minutes in total). Note the names of the **HorizonDB cluster**, **Foundry resource** and **Foundry project**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image18.png)

1. In the portal, select **Refresh** and confirm that the deployment status is **Succeeded**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image19.png)

    >[!Note] If the deployment fails, open **ResourceGroup1** \> **Settings** \> **Deployments**, select the failed deployment and share the error with your instructor.


### Task 4: Write the connection settings

1. Run the script that writes the settings for the Python scripts and the VS Code PostgreSQL extension. At the security warning, type `R` and press **Enter**.

    `./write-env.ps1 -ResourceGroup ResourceGroup1`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image20.png)

1. Enter the HorizonDB admin password that you chose in Task 3.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image21.png)

1. Confirm that the script wrote **src/.env** and **.vscode/settings.json**, and shows the HorizonDB **read-write endpoint** and the **Foundry endpoint**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image22.png)

    >[!Important] src/.env contains a key and a password. Never commit it to source control. In production, use Microsoft Entra ID authentication and managed identities instead of keys.


### Task 5: Review the resources in the Azure portal

1. In the Azure portal, open **ResourceGroup1** and select **Refresh**. Confirm that it contains four resources: the **Foundry** resource, the **Foundry project**, the **Azure HorizonDB** cluster and its **parameter group**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image23.png)

1. Select the **Azure HorizonDB** cluster.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image24.png)

1. Select **Settings** \> **Parameters**. Confirm that the parameter group is the lab’s group (**…-parameters**).

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image25.png)

1. Select **Settings** \> **High availability**. Confirm that high availability uses **Any zone** and that the pool has **2 nodes (1 read/write, 1 read)**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image26.png)

1. Scroll down to **Allocated nodes**. Note the two nodes and their roles (**Read** and **Read/write**). You fail over between them in Exercise 7.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image27.png)

1. Select **Settings** \> **Networking** and then the **Public access** tab. Confirm the firewall rule **AllowMyClient** with your IP address. Select **Allow public access from any Azure service within Azure to this cluster** and then select **Save**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image28.png)

    >[!Note] The **AllowMyClient** rule is what lets your lab VM connect. Allowing Azure services is optional for this lab; it lets other Azure services, such as a container app, reach the cluster.

1. Return to **ResourceGroup1** and select the **Foundry** resource.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image29.png)

1. Select **Go to Foundry portal**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image30.png)

1. In the Foundry portal, select **Models** \> **Deployments**. Confirm the **gpt-5.4** and **text-embedding-3-small** deployments with status **Succeeded**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image31.png)


## Exercise 2: Connect to HorizonDB and enable the AI extensions

**Duration:** 15 minutes

In this exercise, you connect to HorizonDB from Visual Studio Code, install the Python packages, enable the extensions and register the Foundry models inside the database.

### Task 1: Connect with the PostgreSQL extension

1. In Visual Studio Code, select **Extensions** (Ctrl+Shift+X), search for `PostgreSQL` and select **Install** on the **PostgreSQL** extension published by **Microsoft**. Skip this step if it’s already installed.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image32.png)

1. Select the **PostgreSQL** icon in the activity bar.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image33.png)

1. Under **Connections** \> **Servers**, the connection **Contoso Legal HorizonDB** is already listed. write-env.ps1 created it.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image34.png)

1. Select the connection. At the top of the window, enter the HorizonDB admin password and press **Enter**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image35.png)

1. Confirm that the connection expands and shows **Databases**, **System Databases**, **Roles** and **Tablespaces**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image36.png)

    >[!Note] If the connection isn’t listed or you removed it, select **Add Connection** and enter: the server name (`AZURE_PG_HOST` in src/.env, ending with **.horizondb.azure.com**), authentication **Password**, user name `labadmin`, your admin password, database **postgres** and connection name **Contoso Legal HorizonDB**. Under **Advanced**, set **SSL mode** to **require**.

1. Right-click **Contoso Legal HorizonDB** and select **Dashboard**. Review the wait events, disk I/O, transactions and storage.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image37.png)

1. In the Explorer, open **sql/explore-horizondb.sql**. Select the lines of query **Q1**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image38.png)

1. Select **Run** (▷) at the top right, or press **Ctrl+Shift+E**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image39.png)

1. When asked to choose a connection profile, select **Contoso Legal HorizonDB**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image40.png)

1. Enter the HorizonDB admin password and press **Enter**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image41.png)

1. In **PostgreSQL Query Results**, confirm the database **postgres**, the user **labadmin** and the PostgreSQL version (**PostgreSQL 17**, Azure HorizonDB).

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image42.png)

    >[!Tip] To run only one query, select its lines first. If no lines are selected, the extension runs every query in the file.


### Task 2: Install the Python packages

1. In the terminal, create a virtual environment in the **src** folder and activate it:

    ```powershell
    cd ..\src
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    ```

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image43.png)

1. Install the packages. This takes 3–5 minutes.

    `pip install -r requirements.txt`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image44.png)

1. Confirm that the installation ends with **Successfully installed**. The packages include **psycopg**, **agent-framework-core**, **agent-framework-openai**, **mem0ai** and **gradio**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image45.png)

1. Press **Ctrl+Shift+P** and select **Python: Select Interpreter**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image46.png)

1. Select the **.venv** interpreter in the lab folder.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image47.png)

    >[!Note] Keep the **(.venv)** prefix in the terminal for the rest of the lab. If you open a new terminal, go to the **src** folder and run `.\.venv\Scripts\Activate.ps1` again.


### Task 3: Review the shared settings

1. Open **src/lab_config.py**. Every script imports this file. It reads **src/.env** and defines:

    - **DB_CONFIG**: the connection settings, with **sslmode=require** because HorizonDB accepts encrypted connections only.
    - The names shared by all scripts: `public.cases`, **public.case_opinion_chunks**, **case_graph** and the model aliases **lab-chat** and **lab-embedding**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image48.png)


### Task 4: Enable the extensions and register the models

1. Open **src/01_prepare_database.py**. The script:

    - Checks the parameter group settings.
    - Creates the extensions **azure_ai**, **vector**, **age**, **pg_diskann**, **pg_textsearch** and **pg_durable**.
    - Registers the Foundry deployments in the **azure_ai model registry** with the aliases **lab-chat** and **lab-embedding**, which SQL functions use.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image49.png)


1. Run the script:

    `python 01_prepare_database.py`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image50.png)

1. Confirm the output:

    - **[OK]** for every extension.
    - **Registered lab-chat -\> gpt-5.4** and **Registered lab-embedding -\> text-embedding-3-small**.
    - A one-sentence answer from **azure_ai.generate** and **1536 dimensions** from **azure_openai.create_embeddings**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image51.png)


1. In **explore-horizondb.sql**, select the lines of **Q2** and select **Run**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image52.png)

1. Confirm that the six extensions are installed: **age**, **azure_ai**, **pg_diskann**, **pg_durable**, **pg_textsearch** and **vector**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image53.png)

    >[!Tip] You can also run **Q3** to call the chat model from SQL. Calling models from SQL is what makes AI pipelines possible: the data never leaves the database to be embedded.


## Exercise 3: Load the case law and build an AI pipeline

**Duration:** 20 minutes

In this exercise, you load the 377 court opinions into HorizonDB and build an AI pipeline that splits each opinion into chunks and embeds them inside the database.

### Task 1: Load the cases

1. Open **data/cases.csv**. Each row is one JSON document: the case name, court, decision date, full opinion text and a **cites_to** list of the cases it cites.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image54.png)

1. Open **src/02_load_cases.py**. The script loads the CSV into a staging table with **COPY**, and then fills the typed table **public.cases** with SQL.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image55.png)

    >[!Note] If VS Code offers to install the **Rainbow CSV** extension, you can ignore it.

1. Run the script:

    `python 02_load_cases.py`

1. Confirm **Rows in public.cases: 377**: **246** Washington Supreme Court cases and **131** Washington Court of Appeals cases.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image56.png)


### Task 2: Build and run the AI pipeline

1. Open **src/03_build_ai_pipeline.py** and review the pipeline:

    - **Source:** public.cases.
    - **Step 1:** split each opinion into chunks of 512 tokens with a 64-token overlap.
    - **Step 2:** embed each chunk with the **lab-embedding** model.
    - **Sink:** public.case_opinion_chunks.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image57.png)


1. Run the script:

    `python 03_build_ai_pipeline.py`

1. Review the compiled pipeline: **[SOURCE] public.cases → [STEP 1] CHUNK → [STEP 2] EMBED → [SINK] public.case_opinion_chunks**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image58.png)

1. Wait 2–10 minutes while the script polls the status. Confirm **last_run_status=completed** and that every check shows **[PASS]**: **4,803 chunks across 377 cases**, all embedded with **1536** dimensions.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image59.png)

    >[!Note] The script also adds the real case ID, court and decision date to every chunk. The search filters in Exercise 4 use these columns.


### Task 3: Monitor the pipeline in Visual Studio Code

1. In the **PostgreSQL** pane, expand **Contoso Legal HorizonDB** \> **Databases**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image60.png)

1. Right-click **postgres** and select **Pipelines & Workflows**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image61.png)

1. On the **AI Pipelines** tab, select **case_opinion_embedding_pipeline**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image62.png)

1. Under **Runs**, select the latest run.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image63.png)

1. If the message **Could not load pipeline runs** appears, select **Retry runs**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image64.png)

1. Review the run: status **completed**, **4803** rows processed, and the execution graph from the source table through the chunk and embed steps to the sink.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image65.png)

    >[!Note] The run details can time out after 15 seconds while the view loads. Selecting **Retry runs** loads them again.

1. In **explore-horizondb.sql**, select the lines of **Q5** and select **Run**. Confirm that **ai.status()** shows **last_run_status** = **completed**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image66.png)

    >[!Important] A completed run proves that the pipeline finished, and the [PASS] checks prove that the data is right. Always verify an AI pipeline’s output before you build indexes on it.


## Exercise 4: Build the graph and search indexes

**Duration:** 15 minutes

In this exercise, you add a citation graph and two search indexes. After this exercise, one database serves relational, keyword, vector and graph queries.

### Task 1: Build the citation graph with Apache AGE

1. Open **src/04_build_citation_graph.py**. Each case becomes a **(:case)** node, and each citation becomes a **[:REF]** edge, meaning “this case cites that case”. The graph is loaded with an AI pipeline that has a graph sink.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image67.png)

1. Run the script (2–7 minutes):

    `python 04_build_citation_graph.py`

1. Confirm **case_graph is ready: 377 case nodes, 989 unique REF edges**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image68.png)

1. In **explore-horizondb.sql**, select the lines of **Q8** and select **Run**. The results list the 10 most-cited cases.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image69.png)

1. Select the lines of **Q9** and select **Run**. In the results, switch to the **graph** view and explore the citation network.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image70.png)


### Task 2: Build the BM25 and DiskANN indexes

1. Open **src/05_build_search_indexes.py**. It creates:

    - **idx_cases_bm25**: a BM25 keyword index on the opinions. A **lower** score means a more relevant case.
    - **idx_case_opinion_chunks_diskann**: a DiskANN vector index on the chunk embeddings.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image71.png)


1. Run the script:

    `python 05_build_search_indexes.py`

1. Review the output: the top 5 BM25 matches for **surface water drainage**, the DiskANN index (**valid=True**) and a semantic search limited to Washington Supreme Court cases since 1950.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image72.png)


### Task 3: Compare the retrieval modes in SQL

1. In **explore-horizondb.sql**, run **Q6**: a BM25 search for `common enemy doctrine`. It finds opinions that use the exact legal term.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image73.png)

1. Run **Q7**: a semantic search for `a neighbor diverted rainwater onto my land`, filtered to the Court of Appeals since 1970. It finds cases with similar facts, even when they use other words.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image74.png)

1. Run **Q10**: **azure_ai.extract** pulls the holding, issues and disposition of the top BM25 match as JSON, inside the database.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image75.png)

    >[!Tip] Keyword search is precise but misses cases that describe the same facts with other words. Vector search finds similar facts but can miss the doctrine name. The graph finds related authorities that neither search returns. CaseCounsel uses all three.


## Exercise 5: Build the CaseCounsel agent with Microsoft Agent Framework

**Duration:** 25 minutes

In this exercise, you test the five research tools on their own, and then give them to an agent step by step and compare its answers.

### Task 1: Review and test the tools

1. Open **src/research_tools.py**. Each tool is a Python function with the **@tool** decorator from Microsoft Agent Framework. The tool description and parameter descriptions tell the model when and how to call the tool. Each tool prints a **“… was called”** line, so you can see which tools the agent used.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image76.png)

1. Run the test script, which calls each tool directly:

    `python 06_test_tools.py`

1. Review **Tool 1** (keyword search) and **Tool 2** (semantic search) results.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image77.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image78.png)

1. Review the **union** of case IDs from tools 1 and 2, and the related precedents that **Tool 3** finds in the citation graph.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image79.png)

1. Review the case briefs that **Tool 4** extracts: issues, holding, disposition and statutes.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image80.png)

1. Review **Tool 5**: the rainfall in Seattle in February 2024 (**106.3 mm on 22 of 29 days**). Confirm **Done. All five tools answered.**

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image81.png)


### Task 2: Run the agent with two search tools

1. Open **src/counsel_agent.py**. **OpenAIChatClient** connects to the gpt-5.4 deployment in Foundry, and **as_agent()** creates an agent that calls the tools, reads the results and writes the answer.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image82.png)

1. Run the agent with tools 1 and 2:

    `python 07_run_agent.py --tools 2`

1. Confirm that **keyword_case_search** and **semantic_case_search** were called. The agent chose the search words itself.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image83.png)

1. Review the answer: the most relevant Washington cases, the legal theories to evaluate and the time taken.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image84.png)

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image85.png)


### Task 3: Add the citation graph and extraction tools

1. Run the agent with three tools. It now also follows the citation graph to related precedents.

    `python 07_run_agent.py --tools 3`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image86.png)

1. Run the agent with four tools. It now also extracts real holdings and statutes from the cases.

    `python 07_run_agent.py --tools 4`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image87.png)


### Task 4: Run the full agent

1. Run the agent with all five tools:

    `python 07_run_agent.py --tools 5`

    - The question asks for a legal analysis for a Seattle client whose property floods after the city changed the road drainage in **February 2024**.


1. Confirm that the answer includes **Weather Evidence** for February 2024.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image88.png)

1. Review the **Conclusion** and the **Practical Next-Step Proof Checklist**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image89.png)

1. Ask your own question, for example:

    `python 07_run_agent.py --tools 5 --question "A neighbor raised his lot in Tacoma and now rainwater runs into my client's basement. What doctrine applies?"`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image90.png)

    >[!Note] CaseCounsel is a research aid, not legal advice. It cites only cases that its tools returned, but an attorney must always check the sources.


## Exercise 6: Add long-term memory and a web app

**Duration:** 20 minutes

In this exercise, you give CaseCounsel memory across conversations with Mem0, stored in HorizonDB, and then run it as a web app.

### Task 1: Add long-term memory with Mem0

1. Open **src/memory_store.py**. Mem0 uses gpt-5.4 to extract facts from each conversation turn and stores them in the **contoso_counsel_memory** table in HorizonDB.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image91.png)

1. Open **src/08_agent_memory.py**. For each turn, the script retrieves the memories, gives them to the agent, runs the agent and saves the new facts.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image92.png)

1. Run turn 1:

    `python 08_agent_memory.py --turn 1`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image93.png)

    >[!Note] On the first run, Mem0 downloads a small language model (**en-core-web-sm**) and may show a **PostHog** message. Both are expected.

1. Confirm that turn 1 has **no memories yet**, calls no tools, and saves two new memories: Priya is an attorney at Contoso Legal, and her client owns a house in **Queen Anne**, Seattle.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image94.png)

1. Run turn 2. The agent uses the stored location for the case-law and weather research.

    `python 08_agent_memory.py --turn 2`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image95.png)

1. Run turn 3. The agent builds on its earlier findings and lists the evidence to collect.

    `python 08_agent_memory.py --turn 3`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image96.png)

1. Run turn 4. The agent answers **Queen Anne, Seattle** and **February 2024** from memory.

    `python 08_agent_memory.py --turn 4`

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image97.png)

    >[!Note] Each turn runs as a new Python process, so everything the agent remembers comes from HorizonDB, not from the program.

1. In **explore-horizondb.sql**, run **Q11** to see the memories stored for **attorney-priya**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image98.png)


### Task 2: Run the CaseCounsel web app

1. Open **src/app.py**. The app wraps the same agent and memory in a Gradio web page with a **Tool trace** panel and a **Mem0 long-term memory** panel.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image99.png)

1. Start the app:

    `python app.py`

1. Wait until the terminal shows **Running on local URL: http://127.0.0.1:7860**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image100.png)

    >[!Note] The **DeprecationWarning** lines from Gradio and websockets are expected and can be ignored.

1. Open **http://127.0.0.1:7860** in Microsoft Edge. The **CaseCounsel – Contoso Legal research assistant** page opens.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image101.png)

1. Select **Sample 1** and then **Send**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image102.png)

1. Watch the **Tool trace** panel while the agent runs.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image103.png)

1. Confirm the answer and the new memories under **Saved from this turn**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image104.png)

1. Select **Sample 2** and **Send**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image105.png)

1. Review the answer. The **Tool trace** shows all five tools with their run times.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image106.png)

1. Select **Sample 3** and **Send**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image107.png)

1. Review the answer and the memories retrieved and saved for this turn.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image108.png)

    >[!Important] Leave the app running for Exercise 7.


## Exercise 7: Test a failover and clean up

**Duration:** 10 minutes

In this exercise, you trigger a HorizonDB failover while the app is running, confirm that the app keeps working, and then delete the lab resources.

### Task 1: Fail over the HorizonDB cluster

1. In the Azure portal, open the **HorizonDB cluster** and select **Settings** \> **High availability**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image109.png)

1. Select **Failover**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image110.png)

1. In **Fail over to standby node**, select **Fail over**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image111.png)

1. A notification shows **Failing over cluster**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image112.png)

1. Wait for the notification **Cluster failover completed**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image113.png)

1. Switch back to the app at once, select **Sample 4** (*What other defendants should I consider?*) and **Send**. Confirm that the answer comes back normally.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image114.png)

1. In the VS Code terminal, you may see **Mem0: search attempt 1/5 failed … Retrying**. This is the retry logic covering the failover.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image115.png)

    >[!Note] The research tools open a new connection for every call, so the next call reaches the new primary node through the same endpoint. Mem0 keeps long-lived connections, which drop during the failover, so its searches are retried. VS Code may also show a **Connection pool timeout** notification; you can ignore it.


### Task 2: Stop the app and clean up

1. In the terminal, press **Ctrl+C** to stop the app, and then run `deactivate`.

1. In the Azure portal, open **ResourceGroup1**. Select all four resources, and then select **…** \> **Delete**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image116.png)

1. Type `delete` to confirm, and select **Delete**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image117.png)

1. In **Delete confirmation**, select **Delete**.

    ![](https://raw.githubusercontent.com/technofocus-pte/bldaiappagntsdepth/refs/heads/main/Cloudslice/Labguides/Lab%2003/media/image118.png)

    >[!Important] Delete only the resources, not **ResourceGroup1**. The resource group belongs to the cloud slice.


## Troubleshooting

| Problem | Fix |
|---|---|
| ResourceGroup1 wasn’t found | You’re signed in with another account. Run `az login` again with the lab credentials. |
| Security warning when you run a script | Type **R** (Run once) and press **Enter**. |
| Connection times out | Your public IP changed. In **Networking**, select **Add current client IP address** and **Save**. |
| VS Code asks for a password again | Enter the HorizonDB admin password you chose in Exercise 1. |
| 01_prepare_database.py asks to update azure.extensions | The parameter group isn’t applied yet. Wait until the pool is in sync, then run the script again. |
| Could not load pipeline runs | Select **Retry runs** in Pipelines & Workflows. |
| The pipeline status is failed | Check the text-embedding-3-small quota, then run 03_build_ai_pipeline.py again. |
| ImportError for agent_framework or mem0 | Activate .venv and run `pip install -r requirements.txt` again. |
| Weather tool returns WEATHER_EVIDENCE_ERROR | The VM can’t reach archive-api.open-meteo.com. The agent continues without weather data. |
| Port 7860 is in use | Stop the other app with Ctrl+C. |

## Summary

In this lab, you built **CaseCounsel**, an agentic legal research app for Contoso Legal, on a single Azure HorizonDB database. You:
- Deployed a highly available HorizonDB cluster and Microsoft Foundry models into ResourceGroup1.
- Enabled the AI extensions and registered the Foundry models so SQL can call them.
- Built an AI pipeline that chunked and embedded 377 court opinions into 4,803 chunks inside the database.
- Added a citation graph with Apache AGE, a BM25 keyword index and a DiskANN vector index.
- Built an agent with Microsoft Agent Framework that combines keyword, semantic and graph search, in-database extraction and weather data.
- Added long-term memory with Mem0, ran the agent as a web app and kept it working through a failover.


The same pattern works beyond legal research: any agent that needs trusted context from business data can use one HorizonDB database for its records, embeddings, search indexes, graph and memory, with fewer services to run and no copies of data to keep in sync.
