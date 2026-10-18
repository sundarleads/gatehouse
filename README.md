# Gatehouse

Gatehouse is one shared safety guard for AI agents on Databricks.

It checks each prompt before the prompt goes to the LLM. Many agents can use the same guard.

Gatehouse serves GovTech's LionGuard 2 Lite, with Google EmbeddingGemma, as one MLflow model on a Databricks CPU Model Serving endpoint. The endpoint is in your workspace. No user text goes to Hugging Face, GovTech or Google.

Gatehouse is a Kyndryl accelerator. It is a part of the AI Agent Assurance Kit, and you can deploy it alone.

## What it gives you

- **One shared guard.** Any agent, job or SQL query calls one endpoint.
- **Tuned for Singapore.** LionGuard reads English, Singlish, Malay, Chinese and Tamil.
- **Scores, not only yes or no.** The guard gives a score from 0 to 1 for each category: hate, insults, sexual content, physical violence, self-harm and other misconduct.
- **Fully Databricks native.** One Declarative Automation Bundle, one serverless job, MLflow, Unity Catalog and Model Serving.
- **Fast set-up.** Our full set-up took 25 minutes on Databricks Free Edition.

More checks (for example, prompt injection) can be added later. For broader checks, an agency can also add GovTech Sentinel.

## Quick start

1. Accept the Gemma licence on Hugging Face, and put your Hugging Face token in a Databricks secret:

   ```bash
   python scripts/create_hf_secret.py --profile <profile-name>
   ```

2. Deploy the bundle and run the job:

   ```bash
   databricks bundle deploy -p <profile-name>
   databricks bundle run gatehouse_setup -p <profile-name>
   ```

3. Call the guard from SQL:

   ```sql
   SELECT ai_query('gatehouse-guard', named_struct('text', 'Your counter staff damn useless lah')) AS scores;
   ```

For all the steps, read [docs/deploy-and-run.md](docs/deploy-and-run.md).

## Documents

| Document | Content |
|---|---|
| [docs/how-it-works.md](docs/how-it-works.md) | The design, the flow, the scores and the limits |
| [docs/deploy-and-run.md](docs/deploy-and-run.md) | Prerequisites, deployment, how to call the guard, updates and problems |
| [docs/security-check.md](docs/security-check.md) | Bandit and Ruff results, and the security decisions |

## Folders

| Folder or file | Content |
|---|---|
| `databricks.yml` | The bundle: variables and the `prod` target |
| `resources/` | The job and the MLflow experiment |
| `environments/` | The serverless environment (Python libraries) for the job |
| `src/notebooks/` | The three job tasks: stage the models, build the model, serve the model |
| `src/gatehouse/` | The MLflow model code |
| `src/sql/` | A SQL example: the guard checks questions before the LLM answers |
| `scripts/` | The secret set-up script and the code check script |
| `docs/` | The documents |

## Credits and licences

- LionGuard 2 Lite is made by GovTech Singapore. It is used under its MIT licence, which follows Singapore law. Gatehouse does not use GovTech logos.
- EmbeddingGemma is made by Google. It is used under the Gemma Terms of Use (ai.google.dev/gemma/terms). The job writes a NOTICE file next to the Gemma files.
- Gatehouse is not endorsed by GovTech or Google.

## Author

Yougasundar Panneer Selvam, Kyndryl Singapore.
