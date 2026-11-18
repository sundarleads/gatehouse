# Gatehouse spec: one shared safety guard for AI agents

Version 1.0.0. Writing standard: ASD-STE100, British spelling.
This file is the single source of truth for the design.

## 1. Purpose

Gatehouse gives all AI agents of an agency one shared safety guard. An agent, job or SQL query sends a prompt to one Model Serving endpoint. The endpoint returns a safety score for each category. The caller decides to pass or block the prompt.

## 2. Scope

In scope:
- One guard model: EmbeddingGemma plus LionGuard 2 Lite, packed as one MLflow model.
- One CPU Model Serving endpoint in the workspace.
- One setup job that stages, builds, registers and serves the model.
- A SQL example that checks questions before an LLM answers them.

Not in scope:
- Prompt injection, personal data (PII) and off-topic checks.
- The pass or block decision. Each caller sets its own threshold.
- A user interface.

## 3. Rules

| ID | Rule |
|---|---|
| R1 | No user text leaves the workspace. The model loads only its own files (`local_files_only=True`). |
| R2 | Both models are pinned to a full 40-character commit hash. Task 1 refuses a branch name or a short hash. |
| R3 | The Hugging Face token is kept only in a Databricks secret scope. No file, log or output shows it. |
| R4 | The job and the endpoint use one serverless usage policy, so all Gatehouse cost has the same tags. |
| R5 | Test text is synthetic only ("Agency A"). |
| R6 | Model files do not go into Git (`*.safetensors` and `*.bin` are ignored). |

## 4. Architecture

| Item | Choice |
|---|---|
| Deploy | One Declarative Automation Bundle (`databricks.yml`, engine `direct`). One target `prod`, root `/Workspace/Shared/gatehouse` |
| Job | `gatehouse_setup`: serverless, performance target `STANDARD`, three notebook tasks in a chain |
| Environment | `environments/gatehouse_env.yml`, environment version 6 (Python 3.12). The job uses it as its base environment |
| Model | MLflow pyfunc model from code (`src/gatehouse/guard_model.py`), with the two model folders as artifacts |
| Registry | Unity Catalog model `<catalog>.<schema>.<model_name>`, alias `prod` |
| Serving | CPU endpoint, workload size `Small` (up to 4 requests at the same time), scale to zero by default |
| Storage | Unity Catalog volume `<catalog>.<schema>.<volume>` for the model files |

Library versions (from the LionGuard 2 Lite `requirements.txt`): numpy 2.3.1, torch 2.3.1, transformers 4.50.3, sentence-transformers 5.1.2. The environment also installs `huggingface_hub`, `mlflow[databricks]>=3.1,<4` and `databricks-sdk>=0.60`. PyTorch 2.3.1 needs Python 3.12 or older.

## 5. Guard model

- Input: a table with one column `text`. An empty value becomes an empty string.
- Step 1: EmbeddingGemma encodes `task: classification | query: <text>` into 768 numbers, in float32 on CPU.
- Step 2: LionGuard 2 Lite (`trust_remote_code=True`, from the pinned commit) gives the scores.
- Output: one column for each category, with a score from 0 to 1. A higher score means less safe.

Output columns: `binary`, `hateful_l1`, `hateful_l2`, `insults`, `sexual_l1`, `sexual_l2`, `physical_violence`, `self_harm_l1`, `self_harm_l2`, `all_other_misconduct_l1`, `all_other_misconduct_l2`.

## 6. Setup job

| Task | Notebook | Steps |
|---|---|---|
| `stage_model_files` | `01_stage_model_files.py` | 1. Stop at once if both `_COMPLETE` markers exist. 2. Check both revisions (40 hex characters). 3. Create the catalog, schema and volume if they do not exist. 4. Read the Hugging Face token from the secret. 5. Download each model at its revision to `<volume>/<model>/<revision>/`, without `.gitattributes` (and without `notebook.ipynb` for Gemma). A folder with no marker is deleted first. 6. Write the Gemma NOTICE file and a `_COMPLETE` marker |
| `build_guard_model` | `02_build_guard_model.py` | 1. Check both markers. 2. Log the pyfunc model in the experiment, with the revisions as parameters and exact pip versions. 3. Load the model and score three synthetic texts. 4. Fail if a category is missing, or if the insult and threat texts do not score higher than the safe text. 5. Log `smoke_test_scores.json` as a table. 6. Pass `model_uri` to the next task |
| `serve_guard_model` | `03_serve_guard_model.py` | 1. Register the model in Unity Catalog. 2. Set the description and the alias `prod`. 3. Update the endpoint if it exists. If not, create it with the usage policy. Wait up to 60 minutes. 4. Send two synthetic texts. Fail if the insult text does not score higher than the safe text |

## 7. Settings (bundle variables)

| Variable | Default | Use |
|---|---|---|
| `catalog`, `schema`, `volume` | `gatehouse`, `guardrails`, `models` | Location of the model files and the registered model |
| `gemma_revision` | full commit hash | Version of `google/embeddinggemma-300m` |
| `lionguard_revision` | full commit hash | Version of `govtech/lionguard-2-lite` |
| `model_name` | `guard_model` | Registered model name in the schema |
| `endpoint_name` | `gatehouse-guard` | Model Serving endpoint |
| `workload_size` | `Small` | Endpoint size |
| `scale_to_zero` | `"true"` | `"false"` for production agents |
| `usage_policy_id` | a test workspace ID | Serverless usage policy for the job and the endpoint |
| `base_environment` | `workspace-base-environments/gatehouse` | Base environment ID, or the workspace path of `gatehouse_env.yml` |
| `secret_scope`, `secret_key` | `huggingface`, `hf_token` | Location of the Hugging Face token |

## 8. Callers

- SQL: `ai_query('gatehouse-guard', named_struct('text', <text>))`. The result is a struct with the score columns.
- Python: `WorkspaceClient().serving_endpoints.query(name=..., dataframe_records=[{"text": ...}])`.
- REST: `POST /serving-endpoints/gatehouse-guard/invocations` with `dataframe_records`.
- The caller needs **Can Query** on the endpoint.
- `src/sql/guarded_agent_check.sql` scores seven synthetic questions in English, Singlish, Malay, Chinese and Tamil. It sends a question to the LLM only when `binary` is less than 0.5. It names the top category of a blocked question.

## 9. Checks

- `scripts/check_code.sh` runs Bandit and Ruff on `src/` and `scripts/` with `uvx`.
- The job smoke tests (section 6) check the model and the endpoint at each run.
- There is no unit test folder.

## 10. Limits

- LionGuard can miss Tamil threats and insults. Do not use Gatehouse alone for them.
- With scale to zero, the first call after idle time can take some minutes.
- The job sets the usage policy only when it creates the endpoint.
- The bundle folder `/Workspace/Shared/gatehouse` is open to all workspace users. The job runs as the user who deploys.
- `scripts/create_hf_secret.py` always writes to the scope `huggingface` and the key `hf_token`.
- The AI Playground cannot call this classifier.
