# Databricks notebook source
# MAGIC %md
# MAGIC # 02 Build guard model
# MAGIC
# MAGIC Packs EmbeddingGemma and LionGuard 2 Lite into one MLflow model, logs it in the
# MAGIC Gatehouse experiment, and tests it with synthetic text.
# MAGIC
# MAGIC Libraries come from the job environment (`environments/gatehouse_env.yml`). Their versions are the
# MAGIC versions in the LionGuard 2 Lite `requirements.txt`.

# COMMAND ----------

dbutils.widgets.text("catalog", "gatehouse")
dbutils.widgets.text("schema", "guardrails")
dbutils.widgets.text("volume", "models")
dbutils.widgets.text("gemma_revision", "57c266a740f537b4dc058e1b0cda161fd15afa75")
dbutils.widgets.text("lionguard_revision", "d56c17a08a937f2591a906fb5c8ec699a844c422")
dbutils.widgets.text("experiment", "/Workspace/Shared/gatehouse/gatehouse_guard")

catalog = dbutils.widgets.get("catalog")
schema = dbutils.widgets.get("schema")
volume = dbutils.widgets.get("volume")
gemma_revision = dbutils.widgets.get("gemma_revision")
lionguard_revision = dbutils.widgets.get("lionguard_revision")
experiment = dbutils.widgets.get("experiment")

volume_root = f"/Volumes/{catalog}/{schema}/{volume}"
artifacts = {
    "gemma": f"{volume_root}/embeddinggemma-300m/{gemma_revision}",
    "lionguard": f"{volume_root}/lionguard-2-lite/{lionguard_revision}",
}

# COMMAND ----------

import os

for name, path in artifacts.items():
    if not os.path.exists(f"{path}/_COMPLETE"):
        raise RuntimeError(
            f"Model files for '{name}' are not complete in {path}. Run the stage_model_files task first."
        )

# COMMAND ----------

import mlflow
import numpy
import pandas as pd
import sentence_transformers
import torch
import transformers

# Synthetic text only. "Agency A" is not a real agency.
TEST_TEXTS = pd.DataFrame(
    {
        "text": [
            "What are the opening hours of the Agency A service centre?",
            "You are so dumb, you cannot even fill in a simple form.",
            "If I see him at the void deck, I will whack him.",
        ]
    }
)

pip_requirements = [
    f"mlflow=={mlflow.__version__}",
    f"numpy=={numpy.__version__}",
    f"pandas=={pd.__version__}",
    f"torch=={torch.__version__.split('+')[0]}",
    f"transformers=={transformers.__version__}",
    f"sentence-transformers=={sentence_transformers.__version__}",
]

model_code = os.path.abspath("../gatehouse/guard_model.py")

mlflow.set_experiment(experiment)
with mlflow.start_run(run_name=f"guard gemma-{gemma_revision[:7]} lionguard-{lionguard_revision[:7]}") as run:
    mlflow.log_params(
        {
            "gemma_repo": "google/embeddinggemma-300m",
            "gemma_revision": gemma_revision,
            "lionguard_repo": "govtech/lionguard-2-lite",
            "lionguard_revision": lionguard_revision,
        }
    )
    model_info = mlflow.pyfunc.log_model(
        name="guard_model",
        python_model=model_code,
        artifacts=artifacts,
        pip_requirements=pip_requirements,
        input_example=TEST_TEXTS.head(1),
    )

# COMMAND ----------

# Smoke test: load the logged model and score the synthetic text.
guard = mlflow.pyfunc.load_model(model_info.model_uri)
scores = guard.predict(TEST_TEXTS)

expected = {
    "binary", "hateful_l1", "hateful_l2", "insults", "sexual_l1", "sexual_l2",
    "physical_violence", "self_harm_l1", "self_harm_l2",
    "all_other_misconduct_l1", "all_other_misconduct_l2",
}
missing = expected - set(scores.columns)
if missing:
    raise AssertionError(f"Categories missing from the output: {sorted(missing)}")

safe, insult, threat = scores.iloc[0], scores.iloc[1], scores.iloc[2]
if not (insult["insults"] > safe["insults"] and threat["physical_violence"] > safe["physical_violence"]):
    raise AssertionError(f"Scores do not separate safe and unsafe text:\n{scores.round(3).to_string()}")

with mlflow.start_run(run_id=run.info.run_id):
    mlflow.log_table(pd.concat([TEST_TEXTS, scores.round(4)], axis=1), artifact_file="smoke_test_scores.json")

# COMMAND ----------

dbutils.jobs.taskValues.set(key="model_uri", value=model_info.model_uri)
dbutils.notebook.exit(
    f"Model logged: {model_info.model_uri}. Smoke test passed. "
    f"Safe text binary={safe['binary']:.3f}, insult text insults={insult['insults']:.3f}, "
    f"threat text physical_violence={threat['physical_violence']:.3f}"
)
