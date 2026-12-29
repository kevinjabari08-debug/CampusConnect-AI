# CampusConnect AI — Intelligent Campus Helpdesk

CampusConnect AI is a local-first campus helpdesk system combining **Retrieval-Augmented Generation (RAG)** via **Ollama + ChromaDB** with **automated support ticket routing** in **SQLite**, a **FastAPI** backend serving the student web UI directly, and a **Streamlit** admin dashboard. No paid external LLM API is required.

## Architecture

- **Backend & Student UI (`backend/main.py`, `frontend/`):** FastAPI serves the student web portal at `/` and exposes REST endpoints under `/api/*`.
- **Local RAG Engine (`rag_engine/`):**
  - `ingest.py` reads `.txt` and `.pdf` files from `documents/` and `data/college_documents/`, generates 768-dim embeddings using Ollama `nomic-embed-text`, and stores them in `database/chroma_db`.
  - `search.py` retrieves the top matching chunks from ChromaDB.
  - `answer.py` grounds `llama3.2:3b` strictly on the retrieved college context and returns the answer with source citations.
- **Ticket Automation (`backend/ticket_manager.py`, `database/tickets.db`):** Automatically classifies student complaints into campus departments, generates `CC-XXXXXXXX` ticket IDs, and tracks status (`Open`, `Pending`, `In Progress`, `Resolved`) plus optional admin resolution notes.
- **Admin Dashboard (`backend/admin_dashboard.py`):** Streamlit dashboard for searching/filtering tickets, updating status and resolution notes, viewing analytics, and uploading/re-indexing RAG knowledge base documents.

## Quick Start

1. Ensure Ollama is running with the required models:
   ```powershell
   ollama list
   # If missing:
   ollama pull nomic-embed-text
   ollama pull llama3.2:3b
   ```
2. Index all college documents into ChromaDB:
   ```powershell
   .\.venv\Scripts\python.exe rag_engine\ingest.py
   ```
3. Launch both FastAPI and Streamlit:
   ```powershell
   .\start_app.ps1
   ```
   Or launch manually in two terminals:
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
   .\.venv\Scripts\python.exe -m streamlit run backend\admin_dashboard.py
   ```

## Key Endpoints

- `GET /` — Student Helpdesk web interface
- `GET /api/health` — System health (SQLite, ChromaDB, Ollama)
- `POST /api/ai/chat` — RAG chatbot endpoint
- `POST /api/tickets` — Create and auto-classify a support ticket
- `GET /api/tickets` — List all support tickets
- `GET /api/tickets/{ticket_id}` — Track a ticket by ID
- `PUT /api/tickets/{ticket_id}/status` — Update ticket status and optional `admin_note`
- `GET /api/rag/documents` — List knowledge base files and ChromaDB chunk count
- `POST /api/rag/ingest` — Rebuild ChromaDB embeddings from all documents
- `POST /api/rag/upload` — Upload a `.txt` or `.pdf` document and re-index

## Running Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
