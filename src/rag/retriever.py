import os
from dotenv import load_dotenv
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import MarkdownHeaderTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_community.vectorstores import Chroma

load_dotenv()

FAQ_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data",
    "faq_and_prices.md",
)

_vectorstore = None


def _get_vectorstore():
    """Build or reuse the in-memory Chroma vector store for FAQ & prices."""
    global _vectorstore
    if _vectorstore is not None:
        return _vectorstore

    loader = TextLoader(FAQ_PATH, encoding="utf-8")
    docs = loader.load()
    full_text = docs[0].page_content

    splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[("#", "Header1"), ("##", "Header2")]
    )
    chunks = splitter.split_text(full_text)

    embeddings = GoogleGenerativeAIEmbeddings(model="gemini-embedding-001")
    _vectorstore = Chroma.from_documents(documents=chunks, embedding=embeddings)
    return _vectorstore


def query_faq(question: str) -> dict:
    """
    Answer customer FAQ/price questions from data/faq_and_prices.md.
    Returns dict: {"answer": str, "found": bool}
    """
    q_lower = question.lower()

    # Explicitly catch full repair cost questions not covered in our inspection fee list
    unknown_cost_phrases = ["repair cost", "how much will the repair", "total cost", "kitna kharcha"]
    if any(phrase in q_lower for phrase in unknown_cost_phrases):
        return {
            "answer": (
                "I don't have the exact repair cost because it depends on the spare parts needed "
                "after inspection. Let me transfer you to a human specialist who can help you."
            ),
            "found": False,
        }

    vs = _get_vectorstore()
    results = vs.similarity_search_with_score(question, k=1)

    if not results:
        return {
            "answer": "I don't have that information right now. Let me pass your question to a human agent.",
            "found": False,
        }

    doc, score = results[0]
    if score > 1.2:
        return {
            "answer": "I don't have that information right now. Let me pass your question to a human agent.",
            "found": False,
        }

    return {
        "answer": doc.page_content.strip(),
        "found": True,
    }


if __name__ == "__main__":
    print("Testing RAG (known):", query_faq("What is the AC inspection fee?"))
    print("Testing RAG (unknown):", query_faq("How much will the repair cost?"))