
from pathlib import Path
import os
import sys
import secrets
from typing import Optional

import requests
from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, field_validator

# --------------------------------------------------
# PROJECT PATHS AND CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
DOCUMENTS_DIR = BASE_DIR / "documents"

MAX_UPLOAD_BYTES = 10 * 1024 * 1024

# Make project modules importable
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

if str(BASE_DIR / "rag_engine") not in sys.path:
    sys.path.append(str(BASE_DIR / "rag_engine"))

# --------------------------------------------------
# PROJECT IMPORTS
# --------------------------------------------------

from rag_engine.answer import ask_campus_ai
from rag_engine.ingest import ingest_documents, list_source_documents
from rag_engine.search import get_collection_stats
from rag_engine.ollama_client import ollama_get, OLLAMA_BASE_URL

from backend.ticket_manager import (
    create_ticket,
    get_all_tickets,
    get_ticket,
    update_ticket_status,
)

# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="CampusConnect AI API",
    description="Intelligent Campus Helpdesk with RAG and Ticket Automation",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------------------------------------------------
# ADMIN AUTHENTICATION
# --------------------------------------------------

ADMIN_API_TOKEN = os.getenv("ADMIN_API_TOKEN")


def require_admin(x_admin_token: Optional[str]):
    """
    Protect administrative endpoints.
    The token must be configured in Render environment variables.
    """

    if not ADMIN_API_TOKEN:
        raise HTTPException(
            status_code=503,
            detail="Admin authentication is not configured.",
        )

    if not x_admin_token or not secrets.compare_digest(
        x_admin_token,
        ADMIN_API_TOKEN,
    ):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized. Valid admin token required.",
        )


# --------------------------------------------------
# VALIDATION HELPERS
# --------------------------------------------------

def require_non_empty(value: str) -> str:
    cleaned = value.strip()

    if not cleaned:
        raise ValueError("Field cannot be empty or whitespace only.")

    return cleaned


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class ChatRequest(BaseModel):
    message: str

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        return require_non_empty(value)


class TicketRequest(BaseModel):
    message: str

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        return require_non_empty(value)


class StatusRequest(BaseModel):
    status: str
    admin_note: Optional[str] = None

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str) -> str:
        return require_non_empty(value)


# --------------------------------------------------
# API HOME
# --------------------------------------------------

@app.get("/api")
def api_home():
    return {
        "message": "Welcome to CampusConnect AI",
        "status": "API is running",
    }


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/api/health")
def health_check():

    tickets_ok = True
    ticket_count = 0

    try:
        ticket_count = len(get_all_tickets())
    except Exception:
        tickets_ok = False

    try:
        chroma_stats = get_collection_stats()
    except Exception:
        chroma_stats = {"available": False}

    ollama_ok = False

    try:
        response = ollama_get("/api/tags", timeout=3)
        ollama_ok = response.ok
    except requests.exceptions.RequestException:
        ollama_ok = False
    except Exception:
        ollama_ok = False

    overall = (
        "healthy"
        if tickets_ok and chroma_stats.get("available") and ollama_ok
        else "degraded"
    )

    return {
        "status": overall,
        "database": {
            "available": tickets_ok,
            "tickets": ticket_count,
        },
        "rag": chroma_stats,
        "ollama": {
            "available": ollama_ok,
            "base_url": OLLAMA_BASE_URL,
        },
    }


# --------------------------------------------------
# AI CHAT
# --------------------------------------------------

@app.post("/api/ai/chat")
def chat(request: ChatRequest):

    try:
        return ask_campus_ai(request.message)

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except (ConnectionError, RuntimeError) as error:
        raise HTTPException(status_code=503, detail=str(error))

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred while processing your request.",
        )


# --------------------------------------------------
# CREATE SUPPORT TICKET - PUBLIC
# --------------------------------------------------

@app.post("/api/tickets")
def submit_ticket(request: TicketRequest):

    try:
        return create_ticket(request.message)

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to create support ticket.",
        )


# --------------------------------------------------
# GET ALL TICKETS - ADMIN ONLY
# --------------------------------------------------

@app.get("/api/tickets")
def list_tickets(
    x_admin_token: Optional[str] = Header(default=None, alias="X-Admin-Token"),
):

    require_admin(x_admin_token)

    try:
        return get_all_tickets()

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve tickets.",
        )


# --------------------------------------------------
# TRACK INDIVIDUAL TICKET - PUBLIC
# --------------------------------------------------

@app.get("/api/tickets/{ticket_id}")
def track_ticket(ticket_id: str):

    ticket = get_ticket(ticket_id)

    if ticket is None:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found",
        )

    return ticket


# --------------------------------------------------
# UPDATE TICKET STATUS - ADMIN ONLY
# --------------------------------------------------

@app.put("/api/tickets/{ticket_id}/status")
def change_ticket_status(
    ticket_id: str,
    request: StatusRequest,
    x_admin_token: Optional[str] = Header(default=None, alias="X-Admin-Token"),
):

    require_admin(x_admin_token)

    try:
        ticket = update_ticket_status(
            ticket_id,
            request.status,
            request.admin_note,
        )

        if ticket is None:
            raise HTTPException(
                status_code=400,
                detail="Invalid ticket ID or status",
            )

        return ticket

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to update ticket status.",
        )


# --------------------------------------------------
# LIST KNOWLEDGE BASE DOCUMENTS - ADMIN ONLY
# --------------------------------------------------

@app.get("/api/rag/documents")
def list_rag_documents(
    x_admin_token: Optional[str] = Header(default=None, alias="X-Admin-Token"),
):

    require_admin(x_admin_token)

    try:
        return {
            "documents": list_source_documents(),
            "index": get_collection_stats(),
        }

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve knowledge base information.",
        )


# --------------------------------------------------
# RE-INGEST KNOWLEDGE BASE - ADMIN ONLY
# --------------------------------------------------

@app.post("/api/rag/ingest")
def reindex_rag_documents(
    x_admin_token: Optional[str] = Header(default=None, alias="X-Admin-Token"),
):

    require_admin(x_admin_token)

    try:
        return ingest_documents()

    except (ConnectionError, RuntimeError) as error:
        raise HTTPException(status_code=503, detail=str(error))

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Knowledge base ingestion failed.",
        )


# --------------------------------------------------
# UPLOAD DOCUMENT AND RE-INDEX - ADMIN ONLY
# --------------------------------------------------

@app.post("/api/rag/upload")
async def upload_rag_document(
    file: UploadFile = File(...),
    x_admin_token: Optional[str] = Header(default=None, alias="X-Admin-Token"),
):

    require_admin(x_admin_token)

    safe_name = Path(file.filename or "").name

    if not safe_name or Path(safe_name).suffix.lower() not in {".txt", ".pdf"}:
        raise HTTPException(
            status_code=400,
            detail="Only .txt and .pdf files are supported.",
        )

    # Read at most 10 MB + 1 byte to enforce the limit
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    await file.close()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty.",
        )

    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=400,
            detail="File exceeds 10 MB size limit.",
        )

    DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)

    destination = DOCUMENTS_DIR / safe_name

    try:
        destination.write_bytes(content)

        ingest_result = ingest_documents()

        return {
            "message": "Document uploaded and indexed successfully.",
            "filename": safe_name,
            "saved_to": str(destination.relative_to(BASE_DIR)),
            **ingest_result,
        }

    except (ConnectionError, RuntimeError) as error:
        raise HTTPException(
            status_code=503,
            detail=f"Document saved, but Ollama re-indexing failed: {error}",
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Document upload or indexing failed.",
        )


# --------------------------------------------------
# SERVE FRONTEND
# --------------------------------------------------

if FRONTEND_DIR.exists():
    app.mount(
        "/",
        StaticFiles(directory=str(FRONTEND_DIR), html=True),
        name="frontend",
    )
