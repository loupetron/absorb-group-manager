# Absorb LMS — Group Manager

A Streamlit GUI for bulk-assigning users to groups in [Absorb LMS](https://www.absorblms.com/) via the Integration API v2. Credentials are loaded securely from [1Password](https://1password.com/).

## Features

- **Search groups** by name and view their UUID and member count
- **Upload a CSV** of email addresses
- **Preview** which emails resolve to Absorb users before committing
- **Bulk-assign** matched users to the selected group in one click
- Credentials stored in 1Password — never hardcoded

## Requirements

- Python 3.9+
- [uv](https://docs.astral.sh/uv/)
- 1Password desktop app or a 1Password service account token
- An Absorb LMS portal with REST API access

## Setup

```bash
# Install dependencies
uv sync

# Run the app
uv run streamlit run app.py
```

## 1Password configuration

Create a Login item in 1Password named **Absorb LMS** with these fields:

| Field | Value |
|---|---|
| `username` | Your Absorb admin username |
| `password` | Your Absorb admin password |
| `private_key` | Your REST API private key GUID (Portal Settings → Rest API Private Key) |

The default vault name is `Infrastructure`. You can override the secret references in the app's sidebar under **Advanced**.

### Desktop app auth

In the sidebar, select **Desktop App** and enter your 1Password account name (shown in the top-left of the 1Password app).

### Service account auth

```bash
export OP_SERVICE_ACCOUNT_TOKEN=<your-token>
uv run streamlit run app.py
```

## CSV format

The CSV must contain an `email` column (case-insensitive). If no column is named `email`, the first column is used.

```csv
email
alice@example.com
bob@example.com
```

## Project structure

```
absorb_client.py          # Absorb API v2 client
absorb_from_1password.py  # 1Password credential loader
app.py                    # Streamlit GUI
example_add_users_to_group.py  # Standalone script example
OpenAPI Definitions/      # Absorb API v2 OpenAPI specs
```
