
from pathlib import Path

import chromadb
import requests

from rag_engine.ollama_client import ollama_post, OLLAMA_BASE_URL

BASE_DIR = Path(__file__).resolve().parent.parent
DB_DIR = BASE_DIR / "database" / "chroma_db"
COLLECTION_NAME = "college_documents"
OLLAMA_EMBED_MODEL = "nomic-embed-text"


def get_collection():
    """Lazily open the ChromaDB collection so imports never crash if DB is missing."""
    client = chromadb.PersistentClient(path=str(DB_DIR))

    try:
        return client.get_collection(COLLECTION_NAME)
    except Exception as exc:
        raise RuntimeError(
            f"ChromaDB collection '{COLLECTION_NAME}' not found in {DB_DIR}. "
            "Run rag_engine/ingest.py first."
        ) from exc


def get_collection_stats():
    """Return non-failing stats about the ChromaDB collection for health checks."""
    try:
        collection = get_collection()
        return {
            "available": True,
            "collection": COLLECTION_NAME,
            "chunks": collection.count(),
        }
    except Exception as exc:
        return {
            "available": False,
            "collection": COLLECTION_NAME,
            "chunks": 0,
            "error": str(exc),
        }


def search_documents(question: str, n_results: int = 4):
    collection = get_collection()
    count = collection.count()

    if count == 0:
        return {
            "documents": [[]],
            "metadatas": [[]],
            "distances": [[]],
        }

    try:
        response = ollama_post(
            "/api/embed",
            json={
                "model": OLLAMA_EMBED_MODEL,
                "input": question,
            },
            timeout=120,
        )
        response.raise_for_status()

    except requests.exceptions.RequestException as exc:
        raise ConnectionError(
            f"Could not connect to Ollama embeddings at {OLLAMA_BASE_URL} "
            f"using model '{OLLAMA_EMBED_MODEL}': {exc}"
        ) from exc

    embeddings = response.json().get("embeddings") or []

    if not embeddings:
        raise RuntimeError("Ollama returned an empty embedding response.")

    results = collection.query(
        query_embeddings=[embeddings[0]],
        n_results=min(n_results, count),
    )

    return results


if __name__ == "__main__":
    question = input("Ask your college question: ")

    results = search_documents(question)

    for document, metadata in zip(
        results["documents"][0],
        results["metadatas"][0],
    ):
        print("\nRelevant information:")
        print(document)
        print("Source:", metadata["source"])
