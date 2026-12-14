# Prerequisites and environment requirements

## Environment requirements (for Skillable)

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
