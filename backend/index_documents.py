
from backend.rag_engine import create_vector_database

if __name__ == "__main__":
    print("Starting CampusConnect AI indexing...")

    create_vector_database()

    print("--------------------------------")
    print("College documents indexed!")
    print("OpenAI embeddings generated!")
    print("ChromaDB is ready!")
    print("--------------------------------")
