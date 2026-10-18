"""Store a Hugging Face token in a Databricks secret scope.

The token is typed into a hidden prompt. It is never written to a file,
printed, or kept in shell history.

Usage:
    python create_hf_secret.py --profile <profile-name>
"""
import argparse
from getpass import getpass

from databricks.sdk import WorkspaceClient

SCOPE = "huggingface"
KEY = "hf_token"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Store a Hugging Face token in Databricks secrets."
    )
    parser.add_argument(
        "--profile", required=True, help="Databricks CLI profile name"
    )
    args = parser.parse_args()

    w = WorkspaceClient(profile=args.profile)
    print(f"Workspace: {w.config.host}")

    # Create the scope only if it does not exist
    scopes = [s.name for s in w.secrets.list_scopes()]
    if SCOPE in scopes:
        print(f"Scope '{SCOPE}' already exists.")
    else:
        w.secrets.create_scope(scope=SCOPE)
        print(f"Scope '{SCOPE}' created.")

    # Ask for the token in a hidden prompt
    token = getpass("Paste the Hugging Face token (hidden): ").strip()
    if not token.startswith("hf_"):
        raise SystemExit(
            "Stopped: a Hugging Face token starts with 'hf_'. Nothing was saved."
        )
    w.secrets.put_secret(scope=SCOPE, key=KEY, string_value=token)
    del token
    print(f"Secret '{KEY}' saved.")

    # Show key names only, never the value
    keys = [s.key for s in w.secrets.list_secrets(scope=SCOPE)]
    print(f"Keys in '{SCOPE}': {keys}")


if __name__ == "__main__":
    main()
