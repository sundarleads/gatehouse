# Gatehouse security

Writing standard: ASD-STE100, British spelling. What Gatehouse does: [guide.md](guide.md).

## 1. Code checks

Run the checks before each commit:

```bash
bash scripts/check_code.sh
```

The script needs uv. It runs these tools with `uvx`:

| Tool | Scope | Pass rule |
|---|---|---|
| Bandit | `src/`, `scripts/` | No open issue. One finding has `# nosec` with a reason (see below). |
| Ruff | `src/`, `scripts/` | All checks pass. Rules E, F, W, I and B, with a line length of 120. |

### The one Bandit finding

| Item | Detail |
|---|---|
| Rule | B615: Hugging Face download without revision pinning in `from_pretrained()` |
| Severity | Medium |
| File | `src/gatehouse/guard_model.py` |
| Decision | False positive. The line has `# nosec B615`. |
| Why | The path is a local folder inside the MLflow model, not a Hugging Face repo name. Task 1 downloads the files at a pinned commit hash. `local_files_only=True` stops any download at run time. |

### Ruff rules that are off

| Rule | Why it is off |
|---|---|
| E402 (import not at the top of the file) | In a Databricks notebook, each cell has its own imports. |
| F821 (undefined name) | Databricks defines `spark` and `dbutils` in each notebook. |

## 2. Security decisions

| Topic | Decision |
|---|---|
| User text | The guard runs in the workspace. No user text goes to Hugging Face, GovTech or Google. |
| Hugging Face token | You type it into a hidden prompt (`scripts/create_hf_secret.py`). Only the Databricks secret scope keeps it. The script does not print, log or save it to a file. |
| Model versions | Both models are pinned to a full 40-character commit hash. Task 1 refuses a branch name. |
| Remote code | LionGuard needs `trust_remote_code=True`. The code comes from the same pinned commit, so it cannot change without a new commit hash. Review the code before you change the hash. |
| Libraries | The model libraries are pinned to the versions in the LionGuard 2 Lite `requirements.txt`. |
| Model files in Git | `.gitignore` excludes `*.safetensors` and `*.bin`. The files stay in the Unity Catalog volume. |
| Test data | Synthetic text only. "Agency A" is a fictional agency. |
| Licences | The job writes the Gemma NOTICE file next to the Gemma files. The MLflow model keeps all the files of both model folders, with the NOTICE file. |

## 3. Points for production

| Point | Action |
|---|---|
| The bundle folder is `/Workspace/Shared/gatehouse`, which all workspace users can read and write. | For production, set a folder with limited access, or set permissions on the folder. |
| The job runs as the user who deploys. | For production, run the job as a service principal. |
| Endpoint access | Give **Can Query** only to the agents and groups that need the guard. |
| Threshold | Each agency must test and set its own block threshold. |
| Coverage | Gatehouse does not check prompt injection or personal data. Add these checks, or add GovTech Sentinel, before you rely on Gatehouse for them. |
