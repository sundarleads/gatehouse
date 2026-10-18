# How Gatehouse works

## 1. The problem

An agency can run 20 or 30 AI agents: service desks, search assistants, Genie agents and more. Each prompt must be checked before it goes to the LLM.

Today, each team writes its own checks, one agent at a time. The checks are different, and some agents have no check.

Gatehouse gives all agents one shared guard.

## 2. The two models

| Model | Made by | What it does |
|---|---|---|
| `google/embeddinggemma-300m` | Google | Changes the text into 768 numbers (an embedding). |
| `govtech/lionguard-2-lite` | GovTech Singapore | Reads the 768 numbers and gives one safety score for each category. |

LionGuard 2 Lite is a small classifier. It has one shared layer and one head for each category. It was trained on Singapore text, so it reads Singlish, Malay, Chinese and Tamil.

LionGuard 2 and LionGuard 2.1 get their embeddings from the OpenAI or Gemini APIs, so the text goes outside. Gatehouse uses only the Lite version, so no text leaves the workspace.

Gatehouse packs the two models into one MLflow model. One call gives the full result.

## 3. The flow

```
Agent, job or SQL query
        |
        |  text
        v
Model Serving endpoint "gatehouse-guard" (CPU, in your workspace)
        |
        |  1. EmbeddingGemma: text -> 768 numbers
        |  2. LionGuard 2 Lite: 768 numbers -> 11 scores
        v
Scores (0 to 1)  ->  the caller decides: pass the prompt to the LLM, or block it
```

The guard only gives scores. The caller decides what to do. For example, the SQL example in `src/sql/guarded_agent_check.sql` sends a question to the LLM only when the `binary` score is less than 0.5.

## 4. The scores

The endpoint gives one score from 0 to 1 for each category. A higher score means less safe.

| Column | Meaning |
|---|---|
| `binary` | Unsafe in any way. Use this column for the pass or block decision. |
| `hateful_l1`, `hateful_l2` | Hate. Level 2 is more severe. |
| `insults` | Insults |
| `sexual_l1`, `sexual_l2` | Sexual content. Level 2 is more severe. |
| `physical_violence` | Threats or violence |
| `self_harm_l1`, `self_harm_l2` | Self-harm. Level 2 is more severe. |
| `all_other_misconduct_l1`, `all_other_misconduct_l2` | Other misconduct, for example hacking. Level 2 is more severe. |

Each agency must set its own threshold. The SQL example uses 0.5 for `binary`. Test the threshold with your own synthetic prompts before you use it in production.

## 5. The build: one bundle, one job, three tasks

The bundle deploys one serverless job, `gatehouse_setup`. The job has three tasks. All tasks use one serverless environment (`environments/gatehouse_env.yml`), so no task installs libraries at run time.

| Task | Notebook | What it does |
|---|---|---|
| `stage_model_files` | `01_stage_model_files.py` | Creates the catalog, schema and volume. Downloads the two models from Hugging Face into the volume, at a pinned commit hash. Writes a NOTICE file for Gemma and a `_COMPLETE` marker. If both markers are there, the task stops at once. |
| `build_guard_model` | `02_build_guard_model.py` | Logs the two models as one MLflow model in the experiment. Tests the model with three synthetic texts. Saves the test scores as a table in the MLflow run. |
| `serve_guard_model` | `03_serve_guard_model.py` | Registers the model in Unity Catalog. Points the alias `prod` to the new version. Creates or updates the CPU endpoint, then tests it with two synthetic texts. |

## 6. Where things are

| Item | Default name |
|---|---|
| Bundle folder | `/Workspace/Shared/gatehouse` |
| Catalog, schema, volume | `gatehouse.guardrails.models` |
| Model files | `/Volumes/gatehouse/guardrails/models/<model>/<commit hash>/` |
| MLflow experiment | `/Workspace/Shared/gatehouse/gatehouse_guard` |
| Registered model | `gatehouse.guardrails.guard_model`, alias `prod` |
| Serving endpoint | `gatehouse-guard` (CPU, Small, 0 to 4 requests at the same time, scale to zero) |
| Hugging Face token | Secret scope `huggingface`, key `hf_token` |

You can change all these names with the bundle variables in `databricks.yml`.

## 7. Versions are pinned

- The model files are pinned to a full 40-character commit hash. The task does not accept a branch name such as `main`, because a branch can change without notice.
- The Python libraries use the versions in the LionGuard 2 Lite `requirements.txt`: numpy 2.3.1, torch 2.3.1, transformers 4.50.3 and sentence-transformers 5.1.2.
- Environment version 6 uses Python 3.12. PyTorch 2.3.1 needs Python 3.12 or older.

To change a model version, change `gemma_revision` or `lionguard_revision`, then test the new version before you use it.

## 8. Limits

- **Tamil.** In our tests, LionGuard did not find a Tamil threat (score 0.13) or a Tamil insult (score 0.36). Do not use Gatehouse alone for Tamil threats and insults. Test with your own prompts.
- **Topics that are not covered.** Gatehouse does not check prompt injection, personal data (PII) or off-topic questions. More checks can be added later. For broader checks, an agency can also add GovTech Sentinel.
- **Cold start.** With scale to zero, the first call after idle time can take some minutes. For production agents, set `scale_to_zero` to `"false"`.
- **Input only in the example.** The SQL example checks the question. You can also send the LLM answer to the same endpoint to check the output.
- **Playground.** The AI Playground is for chat models. It cannot call this classifier. Use SQL, Python or REST.
