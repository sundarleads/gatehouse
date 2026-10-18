#!/usr/bin/env bash
# Code checks for Gatehouse. Run from the project folder: bash scripts/check_code.sh
# Needs uv (https://docs.astral.sh/uv/). uvx runs each tool without an install.
set -euo pipefail

echo "== Bandit (security) =="
uvx bandit -r src scripts

echo "== Ruff (lint) =="
# E402 and F821 are normal in Databricks notebooks: each cell has its own imports,
# and spark and dbutils are defined by Databricks.
uvx ruff check --select E,F,W,I,B --ignore E402,F821 --line-length 120 src scripts

echo "All checks passed."
