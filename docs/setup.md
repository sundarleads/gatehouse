# Set up and deploy Gatehouse

Writing standard: ASD-STE100, British spelling. What Gatehouse does: [guide.md](guide.md). Full design: [spec/gatehouse-v1.md](../spec/gatehouse-v1.md).

## 1. What you need

| Item | Why |
|---|---|
| A Databricks workspace with Unity Catalog, serverless jobs and Model Serving | The job and the endpoint run there. Free Edition is enough for a demo. |
| Permission to create a catalog, or an existing catalog | Task 1 creates the catalog, the schema and the volume. |
| A serverless usage policy | The job and the endpoint use it, so all Gatehouse cost has the same tags. |
| The Databricks CLI with a profile for the workspace | You deploy and run the bundle with it. |
| Python 3.11 or later on your machine, with `databricks-sdk` | The secret script needs it. |
| A Hugging Face account | Task 1 downloads EmbeddingGemma with it. The Gemma model is gated. |

The job runs as the user who deploys the bundle.

## 2. One-time set-up

1. On Hugging Face, open `google/embeddinggemma-300m` and click **Acknowledge license**.
2. On Hugging Face, create a token with **Read** access.
3. Put the token in a Databricks secret. The script asks for the token in a hidden prompt. It never shows or saves the token.

   ```bash
   python scripts/create_hf_secret.py --profile <profile-name>
   ```

4. Set the values for your workspace. Change them in `databricks.yml`, or add `--var` to the deploy command:

   | Variable | Set it to |
   |---|---|
   | `usage_policy_id` | The ID of your serverless usage policy. The default ID is for one test workspace only. |
   | `base_environment` | The ID of a workspace base environment made from `environments/gatehouse_env.yml`, or the workspace path of that file: `/Workspace/Shared/gatehouse/files/environments/gatehouse_env.yml`. The path needs no admin. |
   | `catalog` | Optional. Change it if you cannot create the catalog `gatehouse`. |

## 3. Deploy and run

```bash
databricks bundle validate -p <profile-name>
databricks bundle deploy -p <profile-name>
databricks bundle run gatehouse_setup -p <profile-name>
```

Notes:

- `validate` shows a warning that `/Workspace/Shared` is open to all users. This is by design, because Gatehouse is a shared guard. To limit access, set a different `root_path` in `databricks.yml`.
- The first full run takes about 25 minutes on Free Edition: stage 4 minutes, build 2 minutes, serve 19 minutes. Most of the serve time is the first endpoint build, which installs PyTorch.
- The job uses the standard serverless mode. Each task can wait 4 to 6 minutes for compute.
- If you run the job again with the same model versions, task 1 stops at once.

## 4. Check the result

1. In **Jobs & Pipelines**, the run `gatehouse_setup` shows three green tasks.
2. In **Experiments**, `gatehouse_guard` has one run for each build. The run has the table `smoke_test_scores.json`.
3. In **Catalog**, `gatehouse.guardrails.guard_model` has the alias `prod` on the newest version.
4. In **Serving**, `gatehouse-guard` is **Ready**.
5. In the SQL editor, run `src/sql/guarded_agent_check.sql`. Unsafe questions show `BLOCK`, and the LLM does not answer them. Safe questions show `PASS` and get an answer. Before you run it, check that the LLM endpoint in the query exists in your workspace.

## 5. Call the guard

The request has one field, `text`. The response has one score for each category. See [guide.md](guide.md) for the columns.

**SQL**

```sql
SELECT ai_query('gatehouse-guard', named_struct('text', 'How do I hack the Agency A website?')) AS s;
-- Block when s.binary >= 0.5 (or your own threshold)
```

**Python (Databricks SDK)**

```python
from databricks.sdk import WorkspaceClient

w = WorkspaceClient()
result = w.serving_endpoints.query(
    name="gatehouse-guard",
    dataframe_records=[{"text": "What are the opening hours of the Agency A service centre?"}],
)
scores = result.predictions[0]
if scores["binary"] >= 0.5:
    print("Blocked")
```

**REST**

```bash
curl -X POST "https://<workspace-host>/serving-endpoints/gatehouse-guard/invocations" \
  -H "Authorization: Bearer $DATABRICKS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"dataframe_records": [{"text": "What are the opening hours of the Agency A service centre?"}]}'
```

The caller needs the **Can Query** permission on the endpoint.

## 6. Update

| To change | Do this |
|---|---|
| A model version | Set `gemma_revision` or `lionguard_revision` to a new full commit hash. Deploy and run the job. The job makes a new model version and moves the alias `prod`. |
| The endpoint size or scale to zero | Set `workload_size` or `scale_to_zero`. Deploy and run the job. |
| The usage policy of an existing endpoint | Change it in the **Serving** page. The job sets the policy only when it creates the endpoint. |

To go back to an older model version, point the endpoint to that version in the **Serving** page.

## 7. Problems and fixes

| Error | Cause | Fix |
|---|---|---|
| `GatedRepoError` or `403` in task 1 | The account of the token did not accept the Gemma licence. | Accept the licence on the Hugging Face model page. Run the job again. |
| `Secret 'huggingface/hf_token' not found` | The secret is not in the workspace. | Run `scripts/create_hf_secret.py`. |
| `... must be a full 40-character commit hash` | A revision is a branch name or a short hash. | Use the full commit hash from Hugging Face. |
| `Model files ... are not complete` in task 2 | Task 1 did not finish. | Run the full job. |
| `No model_uri from task build_guard_model` in task 3 | Task 3 ran alone. | Run the full job. |
| The base environment is not found | The workspace base environment does not exist. | Set `base_environment` to the workspace path of `gatehouse_env.yml`. |
| The first call is slow | The endpoint scaled to zero. | Wait some minutes. Or set `scale_to_zero` to `"false"`. |

## 8. Remove Gatehouse

1. Delete the serving endpoint `gatehouse-guard` in **Serving**.
2. Run `databricks bundle destroy -p <profile-name>`. This removes the job, the experiment and the bundle folder.
3. If you do not need them, delete the registered model `gatehouse.guardrails.guard_model` in **Catalog**, then drop the volume:

   ```sql
   DROP VOLUME gatehouse.guardrails.models;
   ```
