
from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter


# Project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# College PDF folder
PDF_FOLDER = BASE_DIR / "data" / "college_documents"


def load_college_documents():

    documents = []

    PDF_FOLDER.mkdir(parents=True, exist_ok=True)

    pdf_files = list(PDF_FOLDER.glob("*.pdf"))

    if not pdf_files:
        raise ValueError(
            "No PDF files found in data/college_documents"
        )

    for pdf_file in pdf_files:

        print(f"Reading: {pdf_file.name}")

        loader = PyPDFLoader(str(pdf_file))

        pages = loader.load()

        documents.extend(pages)

    return documents


def split_documents(documents):

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=150
    )

    chunks = splitter.split_documents(documents)

    return chunks


if __name__ == "__main__":

    print("Loading college documents...")

    docs = load_college_documents()

    print(f"Total pages loaded: {len(docs)}")

    chunks = split_documents(docs)

    print(f"Total text chunks created: {len(chunks)}")

    print("Document processing completed successfully!")
