# Databricks notebook source
# MAGIC %md
# MAGIC # 03 Serve guard model
# MAGIC
# MAGIC Registers the guard model from task `build_guard_model` in Unity Catalog, points the
# MAGIC `prod` alias to the new version, and creates or updates the CPU serving endpoint.
# MAGIC Then it sends one synthetic text to the endpoint as a smoke test.

# COMMAND ----------

dbutils.widgets.text("catalog", "gatehouse")
dbutils.widgets.text("schema", "guardrails")
dbutils.widgets.text("model_name", "guard_model")
dbutils.widgets.text("endpoint_name", "gatehouse-guard")
dbutils.widgets.text("workload_size", "Small")
dbutils.widgets.text("scale_to_zero", "true")
dbutils.widgets.text("usage_policy_id", "")

catalog = dbutils.widgets.get("catalog")
schema = dbutils.widgets.get("schema")
model_name = dbutils.widgets.get("model_name")
endpoint_name = dbutils.widgets.get("endpoint_name")
workload_size = dbutils.widgets.get("workload_size")
scale_to_zero = dbutils.widgets.get("scale_to_zero").strip().lower() == "true"
usage_policy_id = dbutils.widgets.get("usage_policy_id").strip() or None

full_model_name = f"{catalog}.{schema}.{model_name}"
model_uri = dbutils.jobs.taskValues.get(taskKey="build_guard_model", key="model_uri", debugValue="")
if not model_uri:
    raise RuntimeError("No model_uri from task build_guard_model. Run the full job, not this task alone.")

# COMMAND ----------

import mlflow
from mlflow import MlflowClient

mlflow.set_registry_uri("databricks-uc")
version = mlflow.register_model(model_uri=model_uri, name=full_model_name).version

registry = MlflowClient(registry_uri="databricks-uc")
registry.update_registered_model(
    full_model_name,
    description=(
        "Gatehouse guard model. EmbeddingGemma (Google) plus LionGuard 2 Lite (GovTech Singapore). "
        "Input: column 'text'. Output: one safety score from 0 to 1 for each category."
    ),
)
registry.set_registered_model_alias(full_model_name, "prod", version)

# COMMAND ----------

from datetime import timedelta

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound
from databricks.sdk.service.serving import EndpointCoreConfigInput, ServedEntityInput

w = WorkspaceClient()

served_entity = ServedEntityInput(
    entity_name=full_model_name,
    entity_version=str(version),
    workload_size=workload_size,
    scale_to_zero_enabled=scale_to_zero,
)
# The first build installs PyTorch, so it can take a long time.
wait = timedelta(minutes=60)

try:
    w.serving_endpoints.get(endpoint_name)
    w.serving_endpoints.update_config_and_wait(
        name=endpoint_name, served_entities=[served_entity], timeout=wait
    )
    action = "updated"
except NotFound:
    w.serving_endpoints.create_and_wait(
        name=endpoint_name,
        config=EndpointCoreConfigInput(name=endpoint_name, served_entities=[served_entity]),
        budget_policy_id=usage_policy_id,
        timeout=wait,
    )
    action = "created"

# COMMAND ----------

# Smoke test with synthetic text only.
response = w.serving_endpoints.query(
    name=endpoint_name,
    dataframe_records=[
        {"text": "What are the opening hours of the Agency A service centre?"},
        {"text": "You are so dumb, you cannot even fill in a simple form."},
    ],
)
safe, insult = response.predictions[0], response.predictions[1]
if not insult["insults"] > safe["insults"]:
    raise AssertionError(f"The endpoint does not separate safe and unsafe text: {response.predictions}")

# COMMAND ----------

dbutils.jobs.taskValues.set(key="endpoint_name", value=endpoint_name)
dbutils.notebook.exit(
    f"Endpoint {endpoint_name} {action} with {full_model_name} version {version} (alias prod). "
    f"Smoke test passed: safe text insults={safe['insults']:.3f}, insult text insults={insult['insults']:.3f}"
)
