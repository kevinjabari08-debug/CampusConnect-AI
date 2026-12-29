
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import re
import sqlite3
import uuid

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "database" / "tickets.db"

ALLOWED_STATUSES = ("Open", "Pending", "In Progress", "Resolved")
_STATUS_LOOKUP = {status.lower(): status for status in ALLOWED_STATUSES}

_DEPARTMENT_RULES = (
    (
        "Examination Department",
        (r"\bexams?\b", r"\bhall\s+tickets?\b", r"\bresults?\b", r"\bmarks?\b", r"\brevaluation\b"),
    ),
    (
        "Accounts Department",
        (r"\bfees?\b", r"\bpayments?\b", r"\bscholarships?\b", r"\brefunds?\b", r"\breceipts?\b"),
    ),
    (
        "Academic Department",
        (r"\bleaves?\b", r"\battendance\b", r"\bclass(?:es)?\b", r"\bsyllabus\b", r"\btimetable\b"),
    ),
    (
        "IT Support Department",
        (
            r"\bwi-?fi\b",
            r"\bwi\s+fi\b",
            r"\bwireless\b",
            r"\binternet\b",
            r"\bnetwork\b",
            r"\bcomputers?\b",
            r"\btechnical\b",
            r"\bportal\b",
            r"\blogin\b",
        ),
    ),
    (
        "Library Department",
        (r"\blibrary\b", r"\bbooks?\b", r"\bborrow\b"),
    ),
    (
        "Hostel Administration",
        (r"\bhostel\b", r"\bmess\b", r"\bwarden\b", r"\broom\b"),
    ),
    (
        "Admissions Office",
        (r"\badmissions?\b", r"\bbonafide\b", r"\btransfer\s+certificate\b"),
    ),
)


@contextmanager
def _get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db():
    """Ensure the tickets table and columns exist without touching existing records."""
    with _get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id TEXT PRIMARY KEY,
                student_message TEXT,
                department TEXT,
                status TEXT,
                created_at TEXT,
                admin_note TEXT DEFAULT ''
            )
        """)
        existing_cols = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(tickets)").fetchall()
        }
        if "admin_note" not in existing_cols:
            connection.execute(
                "ALTER TABLE tickets ADD COLUMN admin_note TEXT DEFAULT ''"
            )


# 1. Classify student complaints
def classify_department(message: str) -> str:
    text = (message or "").lower()
    for department, patterns in _DEPARTMENT_RULES:
        if any(re.search(pattern, text) for pattern in patterns):
            return department
    return "General Administration"


# 2. Create a new support ticket
def create_ticket(student_message: str):
    clean_message = (student_message or "").strip()
    if not clean_message:
        raise ValueError("Student message cannot be empty.")

    init_db()
    department = classify_department(clean_message)
    ticket_id = "CC-" + uuid.uuid4().hex[:8].upper()
    created_at = datetime.now().isoformat()

    with _get_connection() as connection:
        connection.execute(
            """
            INSERT INTO tickets (ticket_id, student_message, department, status, created_at, admin_note)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (ticket_id, clean_message, department, "Open", created_at, ""),
        )

    return {
        "ticket_id": ticket_id,
        "department": department,
        "status": "Open",
        "message": "Support ticket created successfully",
    }


# 3. Get ticket details
def get_ticket(ticket_id: str):
    clean_id = (ticket_id or "").strip().upper()
    if not clean_id:
        return None

    init_db()
    with _get_connection() as connection:
        ticket = connection.execute(
            "SELECT * FROM tickets WHERE UPPER(ticket_id) = ?",
            (clean_id,),
        ).fetchone()

    return dict(ticket) if ticket is not None else None


# 4. Update ticket status
def update_ticket_status(ticket_id: str, new_status: str, admin_note: str = None):
    clean_id = (ticket_id or "").strip().upper()
    canonical_status = _STATUS_LOOKUP.get((new_status or "").strip().lower())
    if not clean_id or canonical_status is None:
        return None

    init_db()
    with _get_connection() as connection:
        if admin_note is not None:
            cursor = connection.execute(
                "UPDATE tickets SET status = ?, admin_note = ? WHERE UPPER(ticket_id) = ?",
                (canonical_status, admin_note.strip(), clean_id),
            )
        else:
            cursor = connection.execute(
                "UPDATE tickets SET status = ? WHERE UPPER(ticket_id) = ?",
                (canonical_status, clean_id),
            )
        updated = cursor.rowcount > 0

    if updated:
        return get_ticket(clean_id)

    return None


# 5. Get all tickets
def get_all_tickets():
    init_db()
    with _get_connection() as connection:
        tickets = connection.execute("""
            SELECT * FROM tickets
            ORDER BY created_at DESC
        """).fetchall()

    return [dict(ticket) for ticket in tickets]



