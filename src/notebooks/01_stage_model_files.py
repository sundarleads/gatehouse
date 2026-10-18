# Databricks notebook source
# MAGIC %md
# MAGIC # 01 Stage model files
# MAGIC
# MAGIC Downloads two models from Hugging Face into a Unity Catalog volume:
# MAGIC
# MAGIC | Model | Owner | Job |
# MAGIC |---|---|---|
# MAGIC | `google/embeddinggemma-300m` | Google | Changes text into 768 numbers |
# MAGIC | `govtech/lionguard-2-lite` | GovTech Singapore | Reads the 768 numbers and gives safety scores |
# MAGIC
# MAGIC Each model version goes into its own folder, named by its commit hash.
# MAGIC If that folder is complete, the download is skipped.
# MAGIC
# MAGIC Prerequisite: the Hugging Face token is in the secret scope (see `scripts/create_hf_secret.py`).
# MAGIC Libraries come from the job environment (`environments/gatehouse_env.yml`).

# COMMAND ----------

dbutils.widgets.text("catalog", "gatehouse")
dbutils.widgets.text("schema", "guardrails")
dbutils.widgets.text("volume", "models")
dbutils.widgets.text("gemma_revision", "57c266a740f537b4dc058e1b0cda161fd15afa75")
dbutils.widgets.text("lionguard_revision", "d56c17a08a937f2591a906fb5c8ec699a844c422")
dbutils.widgets.text("secret_scope", "huggingface")
dbutils.widgets.text("secret_key", "hf_token")

# COMMAND ----------

catalog = dbutils.widgets.get("catalog")
schema = dbutils.widgets.get("schema")
volume = dbutils.widgets.get("volume")
gemma_revision = dbutils.widgets.get("gemma_revision")
lionguard_revision = dbutils.widgets.get("lionguard_revision")
secret_scope = dbutils.widgets.get("secret_scope")
secret_key = dbutils.widgets.get("secret_key")

volume_root = f"/Volumes/{catalog}/{schema}/{volume}"

# COMMAND ----------

# Fast exit: if both model versions are already complete, there is nothing to do.
import os

markers = [
    f"{volume_root}/embeddinggemma-300m/{gemma_revision}/_COMPLETE",
    f"{volume_root}/lionguard-2-lite/{lionguard_revision}/_COMPLETE",
]
if all(os.path.exists(marker) for marker in markers):
    dbutils.notebook.exit(f"Models in {volume_root}: embeddinggemma-300m skipped, lionguard-2-lite skipped")

# COMMAND ----------

# Only a full 40-character commit hash is accepted. A branch name such as
# "main" can change without notice, so it is not allowed.
import re

for name, revision in [("gemma_revision", gemma_revision), ("lionguard_revision", lionguard_revision)]:
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError(f"{name} must be a full 40-character commit hash, not '{revision}'.")

# COMMAND ----------

spark.sql(f"CREATE CATALOG IF NOT EXISTS `{catalog}`")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS `{catalog}`.`{schema}`")
spark.sql(f"CREATE VOLUME IF NOT EXISTS `{catalog}`.`{schema}`.`{volume}`")

# COMMAND ----------

try:
    hf_token = dbutils.secrets.get(scope=secret_scope, key=secret_key)
except Exception as error:
    raise RuntimeError(
        f"Secret '{secret_scope}/{secret_key}' not found. "
        "Run on your machine: python scripts/create_hf_secret.py --profile <profile-name>"
    ) from error

# COMMAND ----------

import shutil
import tempfile

from huggingface_hub import snapshot_download

MARKER = "_COMPLETE"
GEMMA_NOTICE = (
    "Gemma is provided under and subject to the Gemma Terms of Use "
    "found at ai.google.dev/gemma/terms\n"
)

MODELS = [
    {
        "repo_id": "google/embeddinggemma-300m",
        "folder": "embeddinggemma-300m",
        "revision": gemma_revision,
        "notice": GEMMA_NOTICE,
        "skip": ["notebook.ipynb", ".gitattributes"],
    },
    {
        "repo_id": "govtech/lionguard-2-lite",
        "folder": "lionguard-2-lite",
        "revision": lionguard_revision,
        "notice": None,
        "skip": [".gitattributes"],
    },
]


def copy_folder(source: str, target: str) -> None:
    """Copy file contents only. Volumes do not accept file permission changes."""
    for root, dirs, files in os.walk(source):
        dirs[:] = [d for d in dirs if d != ".cache"]
        relative = os.path.relpath(root, source)
        target_dir = os.path.normpath(os.path.join(target, relative))
        os.makedirs(target_dir, exist_ok=True)
        for file_name in files:
            shutil.copyfile(os.path.join(root, file_name), os.path.join(target_dir, file_name))


def download(model: dict) -> str:
    target = f"{volume_root}/{model['folder']}/{model['revision']}"
    if os.path.exists(f"{target}/{MARKER}"):
        return f"{model['folder']} skipped"

    # A folder without the marker is from a run that did not finish
    if os.path.exists(target):
        shutil.rmtree(target)

    with tempfile.TemporaryDirectory() as local_dir:
        snapshot_download(
            repo_id=model["repo_id"],
            revision=model["revision"],
            local_dir=local_dir,
            token=hf_token,
            ignore_patterns=model["skip"],
        )
        if model["notice"]:
            with open(os.path.join(local_dir, "NOTICE"), "w") as notice_file:
                notice_file.write(model["notice"])
        copy_folder(local_dir, target)

    with open(f"{target}/{MARKER}", "w") as marker_file:
        marker_file.write(f"{model['repo_id']}@{model['revision']}\n")
    return f"{model['folder']} downloaded"

# COMMAND ----------

results = [download(model) for model in MODELS]
dbutils.notebook.exit(f"Models in {volume_root}: " + ", ".join(results))
