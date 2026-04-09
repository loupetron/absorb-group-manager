"""
Absorb LMS — Group User Manager
Streamlit GUI for searching groups and bulk-assigning users from a CSV.

Run with:
    uv run streamlit run app.py
"""

import asyncio
import io
import threading

import pandas as pd
import streamlit as st

from absorb_client import AbsorbClient
from absorb_from_1password import make_client

# ── Page config ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Absorb LMS — Group Manager",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────

st.markdown(
    """
    <style>
    /* Tighten top padding */
    .block-container { padding-top: 2rem; }

    /* Step header pills */
    .step-pill {
        display: inline-flex;
        align-items: center;
        gap: .5rem;
        background: #1e293b;
        border: 1px solid #334155;
        border-radius: 9999px;
        padding: .3rem .9rem;
        font-size: .85rem;
        font-weight: 600;
        color: #94a3b8;
        margin-bottom: .75rem;
    }
    .step-pill.active { background: #0f172a; border-color: #6366f1; color: #a5b4fc; }
    .step-pill.done   { border-color: #22c55e; color: #86efac; }

    /* Selected group badge */
    .group-badge {
        background: #0f172a;
        border: 1px solid #6366f1;
        border-radius: .5rem;
        padding: .5rem 1rem;
        font-size: .9rem;
        color: #a5b4fc;
        margin-bottom: 1rem;
    }
    .group-badge span { color: #e2e8f0; font-weight: 600; }

    /* Metric cards */
    [data-testid="stMetric"] {
        background: #1e293b;
        border: 1px solid #334155;
        border-radius: .75rem;
        padding: .75rem 1rem;
    }

    /* Dataframe header */
    [data-testid="stDataFrame"] { border-radius: .5rem; overflow: hidden; }

    /* Divider spacing */
    hr { margin: 1.5rem 0; border-color: #1e293b; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Helpers ───────────────────────────────────────────────────────────────────

def run_async(coro):
    """Run an async coroutine from sync Streamlit context."""
    result = None
    exc = None

    def _run():
        nonlocal result, exc
        try:
            result = asyncio.run(coro)
        except Exception as e:
            exc = e

    t = threading.Thread(target=_run)
    t.start()
    t.join()
    if exc:
        raise exc
    return result


def init_session():
    defaults = {
        "client": None,
        "connected": False,
        "connect_error": None,
        "search_results": None,
        "selected_group": None,
        "csv_emails": None,
        "resolved_users": None,
        "assign_result": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def step_pill(number: int, label: str, state: str = "pending"):
    """Render a step indicator pill. state: 'active' | 'done' | 'pending'"""
    icons = {"active": "●", "done": "✓", "pending": "○"}
    css_class = {"active": "active", "done": "done", "pending": ""}
    st.markdown(
        f'<div class="step-pill {css_class[state]}">'
        f'{icons[state]} Step {number} — {label}</div>',
        unsafe_allow_html=True,
    )


# ── Sidebar — Auth ────────────────────────────────────────────────────────────

def sidebar():
    with st.sidebar:
        st.markdown("## 🎓 Absorb LMS")
        st.caption("Group User Manager")
        st.divider()

        st.markdown("### 🔐 1Password Auth")
        auth_method = st.radio(
            "Auth method",
            ["Desktop App", "Service Account"],
            horizontal=True,
            label_visibility="collapsed",
        )

        account_name = None
        if auth_method == "Desktop App":
            account_name = st.text_input(
                "Account name",
                placeholder="mycompany",
                help="The account name shown in the top-left of the 1Password desktop app.",
            )
        else:
            st.info(
                "Set **OP_SERVICE_ACCOUNT_TOKEN** in your environment before launching.",
                icon="ℹ️",
            )

        region = st.selectbox(
            "Absorb region",
            options=["us", "ca", "eu", "au"],
            format_func=lambda r: {"us": "🇺🇸 US", "ca": "🇨🇦 CA", "eu": "🇪🇺 EU", "au": "🇦🇺 AU"}[r],
        )

        with st.expander("Advanced — secret references"):
            username_ref = st.text_input(
                "Username ref", value="op://Infrastructure/Absorb LMS/username"
            )
            password_ref = st.text_input(
                "Password ref", value="op://Infrastructure/Absorb LMS/password"
            )
            private_key_ref = st.text_input(
                "Private key ref", value="op://Infrastructure/Absorb LMS/private_key"
            )

        st.divider()

        if st.button("Connect", type="primary", use_container_width=True):
            st.session_state.connected = False
            st.session_state.client = None
            st.session_state.connect_error = None
            # Reset downstream state on reconnect
            for k in ("search_results", "selected_group", "csv_emails",
                      "resolved_users", "assign_result"):
                st.session_state[k] = None

            with st.spinner("Connecting…"):
                try:
                    client = run_async(
                        make_client(
                            account_name=account_name or None,
                            username_ref=username_ref,
                            password_ref=password_ref,
                            private_key_ref=private_key_ref,
                            region=region,
                        )
                    )
                    st.session_state.client = client
                    st.session_state.connected = True
                except Exception as e:
                    st.session_state.connect_error = str(e)

        if st.session_state.connected:
            st.success("Connected ✓", icon="✅")
        elif st.session_state.connect_error:
            st.error(st.session_state.connect_error, icon="🚨")


# ── Step 1 — Search groups ────────────────────────────────────────────────────

def step_search_groups(client: AbsorbClient):
    done = st.session_state.selected_group is not None
    step_pill(1, "Find a group", "done" if done else "active")

    col1, col2 = st.columns([4, 1])
    with col1:
        query = st.text_input(
            "Search group name",
            placeholder="e.g. Onboarding",
            label_visibility="collapsed",
        )
    with col2:
        search_clicked = st.button("Search", type="primary", use_container_width=True)

    if search_clicked and query.strip():
        with st.spinner("Searching groups…"):
            try:
                groups = client.get_groups(
                    filter=f"substringof('{query.strip()}',name)",
                    sort="name",
                    limit=200,
                )
                st.session_state.search_results = groups
                st.session_state.selected_group = None
                st.session_state.csv_emails = None
                st.session_state.resolved_users = None
                st.session_state.assign_result = None
            except Exception as e:
                st.error(f"Search failed: {e}", icon="🚨")

    results = st.session_state.search_results
    if results is not None:
        if not results:
            st.warning("No groups found. Try a different search term.", icon="⚠️")
        else:
            df = pd.DataFrame(
                [
                    {
                        "Name": g["name"],
                        "UUID": g["id"],
                        "Members": len([u for u in g.get("userIds", [])
                                        if u != "00000000-0000-0000-0000-000000000000"]),
                        "Auto": "Yes" if g.get("isAutomatic") else "No",
                    }
                    for g in results
                ]
            )

            st.caption(f"{len(results)} group(s) found")
            st.dataframe(df, use_container_width=True, hide_index=True)

            names = [g["name"] for g in results]
            selected_name = st.selectbox(
                "Select a group to use",
                options=["— choose —"] + names,
            )
            if selected_name != "— choose —":
                group = next(g for g in results if g["name"] == selected_name)
                if st.button(f"Use **{selected_name}**", type="primary"):
                    st.session_state.selected_group = group
                    st.session_state.csv_emails = None
                    st.session_state.resolved_users = None
                    st.session_state.assign_result = None
                    st.rerun()


# ── Step 2 — Upload CSV ───────────────────────────────────────────────────────

def step_upload_csv():
    if st.session_state.selected_group is None:
        step_pill(2, "Upload CSV", "pending")
        st.caption("Complete Step 1 first.")
        return

    done = st.session_state.resolved_users is not None
    step_pill(2, "Upload CSV", "done" if done else "active")

    g = st.session_state.selected_group
    st.markdown(
        f'<div class="group-badge">Selected group: '
        f'<span>{g["name"]}</span> &nbsp;·&nbsp; <code>{g["id"]}</code></div>',
        unsafe_allow_html=True,
    )

    uploaded = st.file_uploader(
        "Choose a CSV file with email addresses",
        type=["csv"],
        help="The file must contain an **email** column (or emails in the first column).",
    )

    if uploaded is not None:
        try:
            df_csv = pd.read_csv(io.StringIO(uploaded.read().decode("utf-8")))
        except Exception as e:
            st.error(f"Could not parse CSV: {e}", icon="🚨")
            return

        # Accept a column named "email" (case-insensitive) or fall back to first column
        email_col = next(
            (c for c in df_csv.columns if c.strip().lower() == "email"),
            df_csv.columns[0],
        )
        emails = df_csv[email_col].dropna().str.strip().str.lower().unique().tolist()

        st.caption(f"{len(emails)} unique email address(es) found in **{email_col}** column")
        st.session_state.csv_emails = emails

        if st.button("Look up users in Absorb →", type="primary"):
            st.session_state.resolved_users = None
            st.session_state.assign_result = None
            st.rerun()


# ── Step 3 — Review & assign ──────────────────────────────────────────────────

def step_review_assign(client: AbsorbClient):
    emails = st.session_state.csv_emails
    group = st.session_state.selected_group

    if emails is None or group is None:
        step_pill(3, "Review & Assign", "pending")
        st.caption("Complete Steps 1 and 2 first.")
        return

    step_pill(3, "Review & Assign", "active")

    # Resolve users if not already done
    if st.session_state.resolved_users is None:
        rows = []
        progress = st.progress(0, text="Looking up users…")
        for i, email in enumerate(emails):
            try:
                user = client.get_user_by_email(email)
            except Exception:
                user = None
            rows.append({
                "email": email,
                "found": user is not None,
                "name": f"{user.get('firstName', '')} {user.get('lastName', '')}".strip()
                        if user else "—",
                "userId": user["id"] if user else None,
            })
            progress.progress((i + 1) / len(emails), text=f"Looking up {email}…")
        progress.empty()
        st.session_state.resolved_users = rows
        st.rerun()

    rows = st.session_state.resolved_users
    found = [r for r in rows if r["found"]]
    not_found = [r for r in rows if not r["found"]]

    # Metrics
    m1, m2, m3 = st.columns(3)
    m1.metric("Total in CSV", len(rows))
    m2.metric("Found in Absorb", len(found), delta=None)
    m3.metric("Not found", len(not_found), delta=None)

    # Results table
    df_result = pd.DataFrame(rows).rename(columns={
        "email": "Email", "found": "Found", "name": "Name", "userId": "User ID"
    })
    df_result["Found"] = df_result["Found"].map({True: "✅ Yes", False: "❌ No"})

    st.dataframe(
        df_result[["Email", "Found", "Name", "User ID"]],
        use_container_width=True,
        hide_index=True,
    )

    if not_found:
        with st.expander(f"⚠️ {len(not_found)} email(s) not found in Absorb"):
            st.write([r["email"] for r in not_found])

    st.divider()

    if not found:
        st.warning("No matching users found — nothing to assign.", icon="⚠️")
        return

    g = st.session_state.selected_group
    st.markdown(
        f'<div class="group-badge">Assigning <span>{len(found)} user(s)</span>'
        f' → <span>{g["name"]}</span></div>',
        unsafe_allow_html=True,
    )

    if st.button(
        f"Assign {len(found)} user(s) to '{g['name']}'",
        type="primary",
        disabled=st.session_state.assign_result is not None,
    ):
        with st.spinner("Assigning users…"):
            try:
                client.assign_users_to_group(
                    g["id"], [r["userId"] for r in found]
                )
                st.session_state.assign_result = {"success": True, "count": len(found)}
            except Exception as e:
                st.session_state.assign_result = {"success": False, "error": str(e)}
        st.rerun()

    result = st.session_state.assign_result
    if result:
        if result["success"]:
            st.success(
                f"✅ Successfully assigned {result['count']} user(s) to **{g['name']}**.",
                icon="🎉",
            )
            if st.button("Start over", use_container_width=True):
                for k in ("search_results", "selected_group", "csv_emails",
                          "resolved_users", "assign_result"):
                    st.session_state[k] = None
                st.rerun()
        else:
            st.error(f"Assignment failed: {result['error']}", icon="🚨")


# ── Main layout ───────────────────────────────────────────────────────────────

def main():
    init_session()
    sidebar()

    st.markdown("## 🎓 Absorb LMS — Group Manager")
    st.caption("Search for a group · upload a CSV · bulk-assign users in one click.")
    st.divider()

    if not st.session_state.connected:
        st.info(
            "Configure your 1Password credentials in the sidebar and click **Connect** to get started.",
            icon="👈",
        )
        return

    client: AbsorbClient = st.session_state.client

    left, right = st.columns([1, 1], gap="large")

    with left:
        step_search_groups(client)
        st.divider()
        step_upload_csv()

    with right:
        step_review_assign(client)


if __name__ == "__main__":
    main()
