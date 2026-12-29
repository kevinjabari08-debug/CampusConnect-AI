
import os
from pathlib import Path

import chromadb
import requests
from pypdf import PdfReader

BASE_DIR = Path(__file__).resolve().parent.parent
DOCUMENT_DIRS = [
    BASE_DIR / "documents",
    BASE_DIR / "data" / "college_documents",
]
DB_DIR = BASE_DIR / "database" / "chroma_db"
COLLECTION_NAME = "college_documents"
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")


def get_embedding(text: str):
    response = requests.post(
        f"{OLLAMA_BASE_URL}/api/embed",
        json={
            "model": OLLAMA_EMBED_MODEL,
            "input": text,
        },
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["embeddings"][0]


def read_document(file_path: Path) -> str:
    if file_path.suffix.lower() == ".txt":
        return file_path.read_text(encoding="utf-8")

    if file_path.suffix.lower() == ".pdf":
        reader = PdfReader(str(file_path))
        return "\n".join(
            page.extract_text() or "" for page in reader.pages
        )

    return ""


def split_text(text: str, chunk_size: int = 500, overlap: int = 80):
    chunks = []
    start = 0
    text = text.strip()

    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            # Prefer splitting on a newline or space so words aren't cut in half.
            split_at = max(text.rfind("\n", start, end), text.rfind(" ", start, end))
            if split_at > start + chunk_size // 2:
                end = split_at

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break
        start = max(end - overlap, start + 1)

    return chunks


def list_source_documents():
    """Return metadata for all supported source files across document directories."""
    sources = []
    seen_files = set()

    for folder in DOCUMENT_DIRS:
        if not folder.exists():
            continue

        for file_path in sorted(folder.iterdir()):
            if not file_path.is_file() or file_path.suffix.lower() not in [".txt", ".pdf"]:
                continue

            resolved = file_path.resolve()
            if resolved in seen_files:
                continue
            seen_files.add(resolved)

            sources.append({
                "filename": file_path.name,
                "folder": str(folder.relative_to(BASE_DIR)),
                "size_bytes": file_path.stat().st_size,
            })

    return sources


def collect_documents():
    documents = []
    metadatas = []
    ids = []
    seen_files = set()
    file_names = []

    for folder in DOCUMENT_DIRS:
        if not folder.exists():
            continue

        for file_path in sorted(folder.iterdir()):
            if not file_path.is_file() or file_path.suffix.lower() not in [".txt", ".pdf"]:
                continue

            resolved = file_path.resolve()
            if resolved in seen_files:
                continue
            seen_files.add(resolved)

            print(f"Reading: {file_path.name}")
            content = read_document(file_path)
            file_names.append(file_path.name)

            for index, chunk in enumerate(split_text(content)):
                documents.append(chunk)
                metadatas.append({"source": file_path.name})
                ids.append(f"{file_path.stem}_{index}")

    return documents, metadatas, ids, file_names


def ingest_documents():
    documents, metadatas, ids, file_names = collect_documents()
    if not documents:
        print("No documents found.")
        return {"chunks_stored": 0, "files": []}

    # Generate all embeddings BEFORE replacing the existing ChromaDB collection
    # so a transient Ollama failure never wipes existing indexed chunks.
    embeddings = []
    for index, document in enumerate(documents):
        print(f"Creating embedding {index + 1}/{len(documents)}")
        try:
            embeddings.append(get_embedding(document))
        except requests.exceptions.RequestException as exc:
            raise ConnectionError(
                f"Could not connect to Ollama embeddings at {OLLAMA_BASE_URL} "
                f"using model '{OLLAMA_EMBED_MODEL}': {exc}"
            ) from exc

    DB_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(DB_DIR))

    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass

    collection = client.create_collection(COLLECTION_NAME)
    collection.add(
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
        ids=ids,
    )

    print(f"Success! Stored {len(documents)} chunks.")
    return {"chunks_stored": len(documents), "files": file_names}


if __name__ == "__main__":
    ingest_documents()
    print("Document processing completed.")
