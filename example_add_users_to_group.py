"""
Example: add users to an Absorb group by email address and group name.
Credentials are loaded from 1Password.
"""

import asyncio
from absorb_from_1password import make_client

# --- Configuration -----------------------------------------------------------
# Option A: desktop app auth — set to your 1Password account name.
# Option B: service account auth — remove this line and set OP_SERVICE_ACCOUNT_TOKEN.
ACCOUNT_NAME = "your-account-name"

GROUP_NAME  = "Onboarding 2024"
USER_EMAILS = [
    "alice@example.com",
    "bob@example.com",
]
# -----------------------------------------------------------------------------


async def main():
    client = await make_client(account_name=ACCOUNT_NAME)

    # Look up the group by name
    group = client.get_group_by_name(GROUP_NAME)
    if group is None:
        print(f"Group '{GROUP_NAME}' not found.")
        return
    group_id = group["id"]
    print(f"Found group '{GROUP_NAME}' → {group_id}")

    # Resolve each email to a user ID
    user_ids = []
    for email in USER_EMAILS:
        user = client.get_user_by_email(email)
        if user is None:
            print(f"  WARNING: no user found for {email!r}, skipping")
            continue
        user_ids.append(user["id"])
        print(f"  Found user {email!r} → {user['id']}")

    if not user_ids:
        print("No valid users to add.")
        return

    # Add them to the group
    client.assign_users_to_group(group_id, user_ids)
    print(f"\nAssigned {len(user_ids)} user(s) to '{GROUP_NAME}'.")


if __name__ == "__main__":
    asyncio.run(main())
