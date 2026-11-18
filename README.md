# Gatehouse

One shared safety guard that checks each prompt before it goes to the LLM, for every AI agent on Databricks.

When each agent team writes its own prompt checks, the checks are different, and some agents have no check. Gatehouse gives all agents one guard. It serves GovTech LionGuard 2 Lite, with Google EmbeddingGemma, as one MLflow model on a CPU Model Serving endpoint in your workspace. No user text goes to Hugging Face, GovTech or Google.

## What it does

- **One shared guard.** Any agent, job or SQL query calls one endpoint.
- **Tuned for Singapore.** LionGuard reads English, Singlish, Malay, Chinese and Tamil.
- **Scores, not only yes or no.** The guard gives a score from 0 to 1 for each category. The categories are hate, insults, sexual content, physical violence, self-harm and other misconduct.
- **Databricks native.** One Declarative Automation Bundle, one serverless job, MLflow, Unity Catalog and Model Serving.
- **Pinned versions.** Both models are pinned to a full commit hash.
- **Fast set-up.** The full set-up takes about 25 minutes on Databricks Free Edition.

Gatehouse is a part of the AI Agent Assurance Kit. You can also deploy it alone.

## What you need

- A Databricks workspace with Unity Catalog, serverless jobs and Model Serving.
- Permission to create a catalog, or an existing catalog.
- A serverless usage policy.
- The Databricks CLI, with a profile for the workspace.
- Python 3.11 or later, with `databricks-sdk`, for the secret script.
- A Hugging Face account that accepted the Gemma licence, and a token with Read access.
- For the code checks: uv.

## Quick start

1. Accept the Gemma licence on Hugging Face for `google/embeddinggemma-300m`.
2. Put your Hugging Face token in a Databricks secret: `python scripts/create_hf_secret.py --profile <profile-name>`.
3. Set `usage_policy_id` and `base_environment` in `databricks.yml`.
4. Deploy the bundle: `databricks bundle deploy -p <profile-name>`.
5. Run the job: `databricks bundle run gatehouse_setup -p <profile-name>`.
6. Call the guard from SQL:

   ```sql
   SELECT ai_query('gatehouse-guard', named_struct('text', 'Your counter staff damn useless lah')) AS scores;
   ```

All the steps are in [docs/setup.md](docs/setup.md).

## Folder map

| Path | Content |
|---|---|
| `databricks.yml` | The bundle: variables and the `prod` target |
| `resources/` | The job and the MLflow experiment |
| `environments/` | The serverless environment (Python libraries) for the job |
| `src/notebooks/` | The three job tasks: stage the models, build the model, serve the model |
| `src/gatehouse/` | The MLflow model code |
| `src/sql/` | A SQL example: the guard checks questions before the LLM answers |
| `scripts/` | The secret set-up script and the code check script |
| `docs/` | Guide, set-up and security |
| `spec/` | Design specification of version 1 |
| `LICENSE`, `NOTICE`, `CHANGELOG.md` | Licence, third-party parts and versions |

## Docs

- [docs/guide.md](docs/guide.md): what Gatehouse does, how it works and its limits.
- [docs/setup.md](docs/setup.md): how to deploy, call, update and remove Gatehouse.
- [docs/security.md](docs/security.md): code checks, security decisions and points for production.
- [spec/gatehouse-v1.md](spec/gatehouse-v1.md): the design specification.

## Licence

Copyright (c) 2026 Yougasundar Panneer Selvam. All rights reserved. No use without written permission. See LICENSE and NOTICE.

LionGuard 2 Lite is made by GovTech Singapore. EmbeddingGemma is made by Google and is used under the Gemma Terms of Use (ai.google.dev/gemma/terms). The setup job downloads both models. Neither is included in this repository. Gatehouse is not endorsed by GovTech or Google, and it does not use GovTech logos.
