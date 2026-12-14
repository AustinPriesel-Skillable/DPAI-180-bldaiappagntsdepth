# Troubleshooting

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
