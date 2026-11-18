# Gatehouse guide

Writing standard: ASD-STE100, British spelling. Set-up: [setup.md](setup.md). Security: [security.md](security.md). Full design: [spec/gatehouse-v1.md](../spec/gatehouse-v1.md).

## Purpose

Gatehouse is one shared safety guard for AI agents on Databricks. It checks each prompt before the prompt goes to the LLM.

An agency can run 20 or 30 AI agents: service desks, search assistants, Genie agents and more. Each prompt must be checked before it goes to the LLM. When each team writes its own checks, the checks are different, and some agents have no check. Gatehouse gives all agents one shared guard.

Gatehouse serves GovTech LionGuard 2 Lite, with Google EmbeddingGemma, as one MLflow model on a CPU Model Serving endpoint in your workspace. No user text goes to Hugging Face, GovTech or Google.

## Who uses it

| User | Need |
|---|---|
| Agent developer | Check each prompt (and, if necessary, each answer) with one call |
| Platform team | Run one guard for all agents, with fixed model versions and one cost tag |
| Security or risk team | Set the block threshold and control who can query the guard |

## How it works

1. An agent, job or SQL query sends the text to the endpoint `gatehouse-guard`.
2. EmbeddingGemma changes the text into 768 numbers (an embedding).
3. LionGuard 2 Lite reads the 768 numbers and gives 11 scores, each from 0 to 1.
4. The endpoint returns the scores. The guard does not block anything itself.
5. The caller decides: send the prompt to the LLM, or block it.

```
Agent, job or SQL query
        |  text
        v
Endpoint "gatehouse-guard" (CPU, in your workspace)
        |  1. EmbeddingGemma: text to 768 numbers
        |  2. LionGuard 2 Lite: 768 numbers to 11 scores
        v
Scores (0 to 1). The caller passes the prompt to the LLM, or blocks it.
```

The two models:

| Model | Made by | What it does |
|---|---|---|
| `google/embeddinggemma-300m` | Google | Changes the text into 768 numbers |
| `govtech/lionguard-2-lite` | GovTech Singapore | Reads the 768 numbers and gives one safety score for each category |

LionGuard 2 Lite is a small classifier. It has one shared layer and one head for each category. It was trained on Singapore text, so it reads English, Singlish, Malay, Chinese and Tamil. LionGuard 2 and LionGuard 2.1 get their embeddings from the OpenAI or Gemini APIs, so the text goes outside. Gatehouse uses only the Lite version, so no text leaves the workspace.

The scores (a higher score means less safe):

| Column | Meaning |
|---|---|
| `binary` | Unsafe in any way. Use this column for the pass or block decision |
| `hateful_l1`, `hateful_l2` | Hate. Level 2 is more severe |
| `insults` | Insults |
| `sexual_l1`, `sexual_l2` | Sexual content. Level 2 is more severe |
| `physical_violence` | Threats or violence |
| `self_harm_l1`, `self_harm_l2` | Self-harm. Level 2 is more severe |
| `all_other_misconduct_l1`, `all_other_misconduct_l2` | Other misconduct, for example hacking. Level 2 is more severe |

Each agency must set its own threshold. The SQL example `src/sql/guarded_agent_check.sql` sends a question to the LLM only when `binary` is less than 0.5. Test the threshold with your own synthetic prompts before you use it in production.

## What it creates

The bundle deploys one serverless job, `gatehouse_setup`, and one MLflow experiment. The job has three tasks. All tasks use one serverless environment (`environments/gatehouse_env.yml`).

| Task | What it does |
|---|---|
| `stage_model_files` | Creates the catalog, schema and volume. Downloads the two models from Hugging Face into the volume, at a pinned commit hash. Writes a NOTICE file for Gemma and a `_COMPLETE` marker. If both markers are there, the task stops at once |
| `build_guard_model` | Logs the two models as one MLflow model in the experiment. Tests the model with three synthetic texts. Saves the test scores as a table in the MLflow run |
| `serve_guard_model` | Registers the model in Unity Catalog. Points the alias `prod` to the new version. Creates or updates the CPU endpoint, then tests it with two synthetic texts |

| Item | Default name |
|---|---|
| Bundle folder | `/Workspace/Shared/gatehouse` |
| Catalog, schema, volume | `gatehouse.guardrails.models` |
| Model files | `/Volumes/gatehouse/guardrails/models/<model>/<commit hash>/` |
| MLflow experiment | `/Workspace/Shared/gatehouse/gatehouse_guard` |
| Registered model | `gatehouse.guardrails.guard_model`, alias `prod` |
| Serving endpoint | `gatehouse-guard` (CPU, Small, up to 4 requests at the same time, scale to zero) |
| Hugging Face token | Secret scope `huggingface`, key `hf_token` |

You can change these names with the bundle variables in `databricks.yml`.

## Databricks features it uses

- Declarative Automation Bundles, with one target `prod`.
- Lakeflow Jobs on serverless compute (standard performance mode), with one serverless environment.
- Unity Catalog: catalog, schema, volume and registered model with an alias.
- MLflow: experiment, pyfunc model and logged test table.
- Model Serving: one CPU endpoint, with scale to zero.
- `ai_query` in SQL, the Databricks SDK and REST to call the endpoint.
- Databricks secrets for the Hugging Face token.
- Serverless usage policy, so the job and the endpoint have the same cost tags.

## Security

- The guard runs in the workspace. No user text goes to Hugging Face, GovTech or Google.
- The Hugging Face token goes only into the secret scope, through a hidden prompt.
- Both models are pinned to a full 40-character commit hash. A branch name is refused.
- The MLflow model loads only its own files (`local_files_only=True`).
- The caller needs the **Can Query** permission on the endpoint.
- All test text is synthetic. "Agency A" is a fictional agency.

See [security.md](security.md) for the code checks, the security decisions and the points for production.

## Limits

- **Tamil.** In tests, LionGuard did not find a Tamil threat (score 0.13) or a Tamil insult (score 0.36). Do not use Gatehouse alone for Tamil threats and insults. Test with your own prompts.
- **Topics that are not covered.** Gatehouse does not check prompt injection, personal data (PII) or off-topic questions. For broader checks, an agency can also add GovTech Sentinel.
- **Cold start.** With scale to zero, the first call after idle time can take some minutes. For production agents, set `scale_to_zero` to `"false"`.
- **Input only in the example.** The SQL example checks the question. You can also send the LLM answer to the same endpoint to check the output.
- **Playground.** The AI Playground is for chat models. It cannot call this classifier. Use SQL, Python or REST.
- **Shared folder.** The bundle folder is open to all workspace users. The job runs as the user who deploys.
- **Secret names.** `scripts/create_hf_secret.py` always uses the scope `huggingface` and the key `hf_token`.
