import streamlit as st
import requests
import pandas as pd

# ==========================================
# 1. PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Campus Helpdesk Admin",
    page_icon="🎓",
    layout="wide"
)

# ==========================================
# 2. FASTAPI CONNECTION
# ==========================================

API_URL = "http://127.0.0.1:8000"

# ==========================================
# 3. FETCH SYSTEM HEALTH & ALL TICKETS
# ==========================================

def get_health():
    try:
        response = requests.get(f"{API_URL}/api/health", timeout=5)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException:
        return None


def get_tickets():
    try:
        response = requests.get(
            f"{API_URL}/api/tickets",
            timeout=10
        )

        response.raise_for_status()

        data = response.json()

        if isinstance(data, dict):
            data = data.get("tickets", [])

        return data if isinstance(data, list) else []

    except requests.exceptions.RequestException as e:
        st.error(f"API connection error: {e}")
        return []

    except (ValueError, TypeError):
        st.error("Invalid ticket data received.")
        return []


# ==========================================
# 4. UPDATE TICKET STATUS & KNOWLEDGE BASE
# ==========================================

def update_ticket_status(ticket_id, new_status, admin_note=None):
    try:
        payload = {"status": new_status}
        if admin_note is not None:
            payload["admin_note"] = admin_note

        response = requests.put(
            f"{API_URL}/api/tickets/{ticket_id}/status",
            json=payload,
            timeout=10
        )

        response.raise_for_status()
        return True

    except requests.exceptions.RequestException as e:
        st.error(f"Could not update ticket: {e}")
        return False


def get_rag_documents():
    try:
        response = requests.get(f"{API_URL}/api/rag/documents", timeout=5)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException:
        return None


def trigger_rag_ingest():
    try:
        response = requests.post(f"{API_URL}/api/rag/ingest", timeout=180)
        response.raise_for_status()
        return response.json(), None
    except requests.exceptions.RequestException as e:
        return None, str(e)


def upload_rag_document(uploaded_file):
    try:
        response = requests.post(
            f"{API_URL}/api/rag/upload",
            files={"file": (uploaded_file.name, uploaded_file.getvalue())},
            timeout=180
        )
        response.raise_for_status()
        return response.json(), None
    except requests.exceptions.RequestException as e:
        return None, str(e)


# ==========================================
# 5. DASHBOARD HEADER
# ==========================================

st.title("🎓 Campus Helpdesk Admin Dashboard")

st.write(
    "Manage student complaints and support tickets."
)

st.divider()


# ==========================================
# 6. SIDEBAR
# ==========================================

st.sidebar.title("Admin Panel")

if st.sidebar.button("🔄 Refresh Tickets"):
    st.rerun()

st.sidebar.write("Campus Helpdesk Management")

health = get_health()
st.sidebar.divider()
st.sidebar.subheader("System Status")
if health:
    st.sidebar.write(f"**API:** {health.get('status', 'unknown').title()}")
    rag_info = health.get("rag", {})
    st.sidebar.write(f"**RAG Chunks:** {rag_info.get('chunks', 0)}")
    ollama_info = health.get("ollama", {})
    st.sidebar.write(
        "**Ollama:** " + ("Online" if ollama_info.get("available") else "Offline")
    )
else:
    st.sidebar.warning("FastAPI backend is unreachable.")


# ==========================================
# 7. LOAD TICKETS
# ==========================================

tickets = get_tickets()
df = pd.DataFrame(tickets) if tickets else pd.DataFrame()

if not df.empty:

    # Find status column
    status_column = (
        "status" if "status" in df.columns else None
    )

    # Find ticket ID column
    if "ticket_id" in df.columns:
        id_column = "ticket_id"
    elif "id" in df.columns:
        id_column = "id"
    else:
        id_column = None


    # ==========================================
    # 8. TICKET STATISTICS
    # ==========================================

    st.subheader("📊 Ticket Statistics")

    if status_column:
        statuses = (
            df[status_column]
            .fillna("")
            .astype(str)
            .str.strip()
            .str.lower()
        )

        total_tickets = len(df)

        pending = statuses.isin(
            ["pending", "open"]
        ).sum()

        in_progress = statuses.isin(
            ["in progress", "in_progress"]
        ).sum()

        resolved = statuses.isin(
            ["resolved", "closed"]
        ).sum()

    else:
        total_tickets = len(df)
        pending = 0
        in_progress = 0
        resolved = 0

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Tickets", total_tickets)
    col2.metric("Pending", int(pending))
    col3.metric("In Progress", int(in_progress))
    col4.metric("Resolved", int(resolved))

    st.divider()


    # ==========================================
    # 9. SEARCH TICKETS
    # ==========================================

    st.subheader("🔍 Search Student Tickets")

    search = st.text_input(
        "Search by ticket ID, student message or department"
    )

    filtered_df = df.copy()

    if search:
        matches = filtered_df.astype(str).apply(
            lambda row: row.str.contains(
                search,
                case=False,
                na=False,
                regex=False
            ).any(),
            axis=1
        )

        filtered_df = filtered_df[matches]


    # ==========================================
    # 10. FILTER BY STATUS
    # ==========================================

    if status_column:

        status_values = (
            filtered_df[status_column]
            .dropna()
            .astype(str)
            .unique()
            .tolist()
        )

        status_options = ["All"] + sorted(status_values)

        selected_status = st.selectbox(
            "Filter by Status",
            status_options
        )

        if selected_status != "All":
            filtered_df = filtered_df[
                filtered_df[status_column].astype(str)
                == selected_status
            ]


    # ==========================================
    # 11. DISPLAY ALL TICKETS
    # ==========================================

    st.subheader("📋 All Support Tickets")

    st.dataframe(
        filtered_df,
        width="stretch",
        hide_index=True
    )

    st.write(
        f"Showing {len(filtered_df)} of {total_tickets} tickets"
    )

    st.divider()


    # ==========================================
    # 12. TICKET DETAILS
    # ==========================================

    st.subheader("🎫 Ticket Details")

    if id_column and not filtered_df.empty:

        ticket_ids = filtered_df[id_column].tolist()

        selected_ticket = st.selectbox(
            "Select Ticket",
            ticket_ids
        )

        ticket = df[
            df[id_column] == selected_ticket
        ].iloc[0]

        st.write(f"**Ticket ID:** {selected_ticket}")

        for column, value in ticket.items():
            st.write(
                f"**{column.replace('_', ' ').title()}:** {value}"
            )


        # ==========================================
        # 13. UPDATE TICKET STATUS
        # ==========================================

        st.divider()

        st.subheader("✏️ Update Ticket Status")

        if status_column:

            current_status = str(ticket[status_column])

            status_options = [
                "Open",
                "Pending",
                "In Progress",
                "Resolved"
            ]

            selected_new_status = st.selectbox(
                "Choose New Status",
                status_options,
                index=(
                    status_options.index(current_status)
                    if current_status in status_options
                    else 0
                ),
                key=f"status_{selected_ticket}"
            )

            existing_note = ""
            if "admin_note" in ticket.index and pd.notna(ticket["admin_note"]):
                existing_note = str(ticket["admin_note"])

            admin_note = st.text_area(
                "Admin Note / Resolution Reply (optional)",
                value=existing_note,
                key=f"note_{selected_ticket}"
            )

            if st.button("Update Status"):

                if (
                    selected_new_status == current_status
                    and admin_note.strip() == existing_note.strip()
                ):
                    st.info("No changes to save.")

                else:
                    success = update_ticket_status(
                        selected_ticket,
                        selected_new_status,
                        admin_note
                    )

                    if success:
                        st.success(
                            "Ticket updated successfully!"
                        )

                        st.rerun()

        else:
            st.warning("Ticket status column not found.")

    else:
        st.info("No ticket ID found in the filtered results.")

else:
    st.info(
        "No tickets available. Check whether FastAPI is running."
    )


# ==========================================
# 14. FOOTER
# ==========================================

st.divider()

# ==========================================
# 15. ADMIN ANALYTICS
# ==========================================

st.divider()

st.title("📊 Admin Analytics & Reports")

if not df.empty:

    # Ticket status chart
    if "status" in df.columns:

        st.subheader("Ticket Status Distribution")

        status_counts = (
            df["status"]
            .fillna("Unknown")
            .value_counts()
        )

        st.bar_chart(status_counts)

        st.subheader("Ticket Status Summary")

        st.dataframe(
            status_counts.rename("Number of Tickets"),
            width="stretch"
        )

    # Department-wise chart
    department_column = next(
        (
            col for col in [
                "department",
                "assigned_department",
                "category"
            ]
            if col in df.columns
        ),
        None
    )

    if department_column:

        st.subheader("Department-wise Tickets")

        department_counts = (
            df[department_column]
            .fillna("Unassigned")
            .value_counts()
        )

        st.bar_chart(department_counts)

    else:
        st.info(
            "Department information is not available in ticket data."
        )

else:
    st.info("No ticket data available for analytics.")


# ==========================================
# 16. KNOWLEDGE BASE MANAGEMENT
# ==========================================

st.divider()
st.title("📚 Knowledge Base (RAG Documents)")

rag_data = get_rag_documents()
if rag_data:
    docs_list = rag_data.get("documents", [])
    index_info = rag_data.get("index", {})
    st.write(
        f"**Indexed Chunks:** {index_info.get('chunks', 0)} "
        f"(Collection: `{index_info.get('collection', 'college_documents')}`)"
    )

    if docs_list:
        st.dataframe(pd.DataFrame(docs_list), width="stretch", hide_index=True)

    col_upload, col_reindex = st.columns([2, 1])
    with col_upload:
        uploaded = st.file_uploader(
            "Upload College Document (.txt or .pdf)",
            type=["txt", "pdf"]
        )
        if uploaded is not None and st.button("Upload & Index Document"):
            with st.spinner("Uploading and indexing with Ollama nomic-embed-text..."):
                result, err = upload_rag_document(uploaded)
            if err:
                st.error(f"Upload failed: {err}")
            else:
                st.success(
                    f"Uploaded {result.get('filename')} and stored "
                    f"{result.get('chunks_stored')} chunks."
                )
                st.rerun()

    with col_reindex:
        st.write("Rebuild embeddings from all document folders:")
        if st.button("🔄 Re-index Knowledge Base"):
            with st.spinner("Generating embeddings with Ollama nomic-embed-text..."):
                result, err = trigger_rag_ingest()
            if err:
                st.error(f"Re-index failed: {err}")
            else:
                st.success(
                    f"Re-indexed {result.get('chunks_stored')} chunks from "
                    f"{len(result.get('files', []))} files."
                )
                st.rerun()
else:
    st.info("Connect FastAPI backend to manage RAG knowledge base documents.")