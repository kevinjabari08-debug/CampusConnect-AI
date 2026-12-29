
from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings

from backend.document_processor import (
    load_college_documents,
    split_documents
)

# Project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Load API key from .env
load_dotenv(BASE_DIR / ".env")

# ChromaDB storage
VECTOR_FOLDER = BASE_DIR / "vector_db"

# OpenAI embedding model
embeddings = OpenAIEmbeddings(
    model="text-embedding-3-small"
)

COLLECTION_NAME = "college_documents_openai"


def create_vector_database():
    print("Loading college documents...")

    documents = load_college_documents()

    print("Splitting documents...")

    chunks = split_documents(documents)

    if not chunks:
        raise ValueError("No document chunks found.")

    print("Creating OpenAI embeddings...")

    VECTOR_FOLDER.mkdir(parents=True, exist_ok=True)

    db = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=str(VECTOR_FOLDER),
        collection_name=COLLECTION_NAME
    )

    print(f"Stored {len(chunks)} chunks successfully!")

    return db


def load_vector_database():
    if not VECTOR_FOLDER.exists():
        raise ValueError("Vector database does not exist.")

    return Chroma(
        persist_directory=str(VECTOR_FOLDER),
        embedding_function=embeddings,
        collection_name=COLLECTION_NAME
    )


def search_college_documents(question):
    db = load_vector_database()

    results = db.similarity_search(
        question,
        k=4
    )

    return results


if __name__ == "__main__":
    create_vector_database()

    print("OpenAI vector database created successfully!")

