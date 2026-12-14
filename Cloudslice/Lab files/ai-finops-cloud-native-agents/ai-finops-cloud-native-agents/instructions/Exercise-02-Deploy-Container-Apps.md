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
