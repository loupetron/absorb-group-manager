"""
Factory for creating an AbsorbClient with credentials loaded from 1Password.

Supports both authentication methods:

  Option A — 1Password desktop app (local use, may prompt for biometrics):
      client = await make_client(account_name="your-account-name")

  Option B — Service account (automated/CI, token in OP_SERVICE_ACCOUNT_TOKEN env var):
      client = await make_client()

Secret references use the op://vault/item/field URI syntax.
Example item layout in 1Password (Login or API Credential item named "Absorb LMS"):

    Vault:       Infrastructure          (or wherever you store it)
    username:    admin@example.com
    password:    ••••••••
    private_key: xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx

The default references below assume a Login item named "Absorb LMS" in a vault
named "Infrastructure". Override them by passing keyword arguments to make_client().
"""

import asyncio
import os
from onepassword.client import Client, DesktopAuth

from absorb_client import AbsorbClient


DEFAULT_REFS = {
    "username":    "op://Infrastructure/Absorb LMS/username",
    "password":    "op://Infrastructure/Absorb LMS/password",
    "private_key": "op://Infrastructure/Absorb LMS/private_key",
}


async def make_client(
    *,
    account_name: str | None = None,
    username_ref: str = DEFAULT_REFS["username"],
    password_ref: str = DEFAULT_REFS["password"],
    private_key_ref: str = DEFAULT_REFS["private_key"],
    region: str = "us",
) -> AbsorbClient:
    """
    Resolve Absorb credentials from 1Password and return a connected AbsorbClient.

    Args:
        account_name:   1Password account name for desktop app auth (e.g. "mycompany").
                        If None, uses service account auth via OP_SERVICE_ACCOUNT_TOKEN.
        username_ref:   Secret reference for the Absorb admin username.
        password_ref:   Secret reference for the Absorb admin password.
        private_key_ref: Secret reference for the Absorb REST API private key.
        region:         Absorb region: "us" | "ca" | "eu" | "au".
    """
    if account_name is not None:
        auth = DesktopAuth(account_name=account_name)
    else:
        token = os.getenv("OP_SERVICE_ACCOUNT_TOKEN")
        if not token:
            raise EnvironmentError(
                "OP_SERVICE_ACCOUNT_TOKEN is not set. "
                "Either set it or pass account_name= for desktop app auth."
            )
        auth = token

    op = await Client.authenticate(
        auth=auth,
        integration_name="Absorb LMS Integration",
        integration_version="v1.0.0",
    )

    username, password, private_key = await asyncio.gather(
        op.secrets.resolve(username_ref),
        op.secrets.resolve(password_ref),
        op.secrets.resolve(private_key_ref),
    )

    return AbsorbClient(
        username=username,
        password=password,
        private_key=private_key,
        region=region,
    )
