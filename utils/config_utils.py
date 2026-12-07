import os
import json
import boto3
import logging
from typing import Dict, Optional, Tuple


def get_secrets(secret_name: str) -> Optional[dict]:
    """Retrieves secrets based on the environment."""
    try:
        if "RENDER" in os.environ:  # Check if running on Render
            logging.info("Running on Render, using secret files")
            secrets_path = f"/etc/secrets/{secret_name}.json"
            try:
                with open(secrets_path, "r") as f:
                    secrets = json.load(f)
                    return secrets
            except (FileNotFoundError, json.JSONDecodeError) as e:
                logging.error(f"Error reading Render secrets: {e}")
                return None
        else:  # Running locally
            logging.info("Running locally, using AWS Secrets Manager")
            region_name = os.environ.get(
                "AWS_REGION",
                "us-east-1",
            )
            try:
                session = boto3.session.Session()
                client = session.client(
                    service_name='secretsmanager',
                    region_name=region_name
                )
                get_secret_value_response = client.get_secret_value(SecretId=secret_name)
                secret = get_secret_value_response['SecretString']
                return json.loads(secret)
            except Exception as e:
                logging.error(f"Error retrieving AWS secret: {e}")
                return None
    except Exception:
        logging.exception("A top level exception occurred")
        return None


def get_required_secret(secret_name: str, key: str) -> str:
    """Retrieve a required key from a secret, raising a clear RuntimeError if missing."""
    secret = get_secrets(secret_name)
    if not isinstance(secret, dict):
        raise RuntimeError(
            f"Missing or unreadable required secret '{secret_name}'. "
            f"Check Render secret file '/etc/secrets/{secret_name}.json' or AWS Secrets Manager."
        )
    value = secret.get(key)
    if not value:
        raise RuntimeError(
            f"Required key '{key}' is missing or empty in secret '{secret_name}'."
        )
    return value


def load_required_secrets(required_secrets: Dict[str, Tuple[str, str]]) -> Dict[str, str]:
    """Load and validate all required secrets, reporting every missing entry at once."""
    resolved: Dict[str, str] = {}
    errors = []
    for config_name, (secret_name, key) in required_secrets.items():
        try:
            resolved[config_name] = get_required_secret(secret_name, key)
        except RuntimeError as exc:
            errors.append(f"- {config_name}: {exc}")

    if errors:
        raise RuntimeError(
            "Application startup failed due to missing required configuration:\n"
            + "\n".join(errors)
        )
    return resolved
