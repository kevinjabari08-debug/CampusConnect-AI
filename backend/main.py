
from pathlib import Path
import os
import sys
from typing import Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, field_validator
import requests

# Project directory
BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
DOCUMENTS_DIR = BASE_DIR / "documents"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")

# Ensure project root and rag_engine are importable regardless of working directory
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
if str(BASE_DIR / "rag_engine") not in sys.path:
    sys.path.append(str(BASE_DIR / "rag_engine"))

from rag_engine.answer import ask_campus_ai
from rag_engine.ingest import ingest_documents, list_source_documents
from rag_engine.search import get_collection_stats
from backend.ticket_manager import (
    create_ticket,
    get_all_tickets,
    get_ticket,
    update_ticket_status,
)

# Create FastAPI application
app = FastAPI(
    title="CampusConnect AI API",
    description="Intelligent Campus Helpdesk with RAG and Ticket Automation",
    version="1.0.0",
)

# CORS configuration for standalone frontend usage
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _require_non_empty(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Field cannot be empty or whitespace only.")
    return cleaned


# Request models
class ChatRequest(BaseModel):
    message: str

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        return _require_non_empty(value)


class TicketRequest(BaseModel):
    message: str

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        return _require_non_empty(value)


class StatusRequest(BaseModel):
    status: str
    admin_note: Optional[str] = None

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str) -> str:
        return _require_non_empty(value)


# API Welcome Endpoint
@app.get("/api")
def api_home():
    return {
        "message": "Welcome to CampusConnect AI",
        "status": "API is running",
    }


# Health API
@app.get("/api/health")
def health_check():
    tickets_ok = True
    ticket_count = 0
    try:
        ticket_count = len(get_all_tickets())
    except Exception:
        tickets_ok = False

    chroma_stats = get_collection_stats()

    ollama_ok = False
    try:
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=0.8)
        ollama_ok = resp.ok
    except requests.exceptions.RequestException:
        ollama_ok = False

    overall = "healthy" if (tickets_ok and chroma_stats["available"] and ollama_ok) else "degraded"

    return {
        "status": overall,
        "database": {"available": tickets_ok, "tickets": ticket_count},
        "rag": chroma_stats,
        "ollama": {"available": ollama_ok, "base_url": OLLAMA_BASE_URL},
    }


# AI Chat API
@app.post("/api/ai/chat")
def chat(request: ChatRequest):
    try:
        return ask_campus_ai(request.message)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except (ConnectionError, RuntimeError) as error:
        raise HTTPException(status_code=503, detail=str(error))
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))


# Create Support Ticket
@app.post("/api/tickets")
def submit_ticket(request: TicketRequest):
    try:
        return create_ticket(request.message)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))


# Get All Tickets
@app.get("/api/tickets")
def list_tickets():
    try:
        return get_all_tickets()
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))


# Track a Ticket
@app.get("/api/tickets/{ticket_id}")
def track_ticket(ticket_id: str):
    ticket = get_ticket(ticket_id)

    if ticket is None:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found",
        )

    return ticket


# Update Ticket Status
@app.put("/api/tickets/{ticket_id}/status")
def change_ticket_status(
    ticket_id: str,
    request: StatusRequest,
):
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


# List Knowledge Base Documents & Index Stats
@app.get("/api/rag/documents")
def list_rag_documents():
    return {
        "documents": list_source_documents(),
        "index": get_collection_stats(),
    }


# Trigger Knowledge Base Re-Ingestion
@app.post("/api/rag/ingest")
def reindex_rag_documents():
    try:
        return ingest_documents()
    except ConnectionError as error:
        raise HTTPException(status_code=503, detail=str(error))
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))


# Upload a Document and Re-Index
@app.post("/api/rag/upload")
async def upload_rag_document(file: UploadFile = File(...)):
    safe_name = Path(file.filename or "").name
    if not safe_name or Path(safe_name).suffix.lower() not in {".txt", ".pdf"}:
        raise HTTPException(
            status_code=400,
            detail="Only .txt and .pdf files are supported.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="File exceeds 10 MB size limit.")

    DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
    destination = DOCUMENTS_DIR / safe_name
    destination.write_bytes(content)

    try:
        ingest_result = ingest_documents()
        return {
            "filename": safe_name,
            "saved_to": str(destination.relative_to(BASE_DIR)),
            **ingest_result,
        }
    except ConnectionError as error:
        raise HTTPException(
            status_code=503,
            detail=f"File '{safe_name}' saved, but Ollama re-indexing failed: {error}",
        )
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))


# Serve Student Frontend directly at "/" after all /api routes
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

