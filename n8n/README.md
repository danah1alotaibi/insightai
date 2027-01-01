# Automation with n8n

| File | What it does |
|---|---|
| `daily-anomaly-alert.json` | Every day at 7:00: checks for high-severity anomalies in the last 30 days of data |
| `weekly-report.json` | Every Sunday at 8:00: creates the PDF report |
| `process-new-dataset.json` | Receives a file, uploads it and replies with a summary |

**Nothing is sent to anyone by default.** The email steps are switched off until you add your
addresses and mail server and enable them.

## Set up

1. Start n8n: `docker compose --profile automation up -d`, then open http://localhost:5678 and
   create the local owner account.
2. In InsightAI: **Settings → Automation keys → Create key**. Copy the key.
3. In n8n: **Workflows → Import from file**, and choose a file from this folder.
4. Open an **InsightAI API key** step and create a **Header Auth** credential. Name:
   `Authorization`. Value: `Bearer ` followed by your key. Select it in every step that asks.
5. In the **Settings** step, paste your dataset ID. Find it with:

   ```bash
   curl -s localhost:8000/api/v1/datasets -H "Authorization: Bearer YOUR_KEY"
   ```

6. Press **Execute workflow** to try it. Activate the workflow when you are happy with it.

Send a file to the third workflow after activating it:

```bash
curl -H "Authorization: Bearer YOUR_KEY" -F "data=@sales.csv;type=text/csv" \
  localhost:5678/webhook/insightai-dataset
```

Tested with n8n 2.50.23. The email steps were not tested, because they need a real mail server.
