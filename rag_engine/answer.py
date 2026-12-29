
import os
import requests

try:
    from rag_engine.search import search_documents
except ImportError:
    from search import search_documents

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_CHAT_MODEL = os.getenv("OLLAMA_CHAT_MODEL", "llama3.2:3b")
FALLBACK_ANSWER = "Sorry, this information is not available in the college documents."


def ask_campus_ai(question: str):
    clean_question = (question or "").strip()
    if not clean_question:
        raise ValueError("Question cannot be empty.")

    # Search college documents
    results = search_documents(clean_question)

    documents = (results.get("documents") or [[]])[0]
    metadatas = (results.get("metadatas") or [[]])[0]

    if not documents:
        return {
            "answer": FALLBACK_ANSWER,
            "sources": [],
        }

    context = ""
    for document, metadata in zip(documents, metadatas):
        source = (metadata or {}).get("source", "Unknown")
        context += (
            f"\nSource: {source}\n"
            f"Information: {document}\n"
        )

    # Ask Llama using retrieved information
    prompt = f"""
You are CampusConnect AI, a college helpdesk assistant.

Answer the student's question using only the
college information provided below.

If the answer is not available in the documents,
say: "{FALLBACK_ANSWER}"

College information:
{context}

Student question:
{clean_question}

Give a simple and clear answer.
"""

    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json={
                "model": OLLAMA_CHAT_MODEL,
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "stream": False,
            },
            timeout=180,
        )
        response.raise_for_status()
    except requests.exceptions.RequestException as exc:
        raise ConnectionError(
            f"Could not connect to Ollama chat at {OLLAMA_BASE_URL} "
            f"using model '{OLLAMA_CHAT_MODEL}': {exc}"
        ) from exc

    answer = response.json()["message"]["content"]

    sources = list(dict.fromkeys(
        (metadata or {}).get("source", "Unknown")
        for metadata in metadatas
    ))

    return {
        "answer": answer,
        "sources": sources,
    }


if __name__ == "__main__":
    question = input("Ask CampusConnect AI: ")
    result = ask_campus_ai(question)

    print("\nCampusConnect AI Answer:")
    print(result["answer"])

    print("\nSources:")
    for source in result["sources"]:
        print("-", source)


