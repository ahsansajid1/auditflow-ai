import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings

load_dotenv()

POLICIES_PATH = Path(__file__).parent / "policies.txt"

_store: Chroma | None = None
_policies: list[str] | None = None


def load_policies() -> list[str]:
    """Read non-empty policy rules from policies.txt."""
    global _policies
    if _policies is None:
        lines = POLICIES_PATH.read_text(encoding="utf-8").splitlines()
        _policies = [line.strip() for line in lines if line.strip()]
    return _policies


def init_store() -> Chroma:
    """Build and cache the in-memory Chroma policy store."""
    global _store
    if _store is None:
        rules = load_policies()
        embed_model = os.getenv("GEMINI_EMBED_MODEL", "models/gemini-embedding-001")
        embeddings = GoogleGenerativeAIEmbeddings(model=embed_model)
        _store = Chroma.from_texts(
            texts=rules,
            embedding=embeddings,
            collection_name="policies",
        )
    return _store


def retrieve(query: str, k: int = 4) -> list[str]:
    """Retrieve the top-k relevant policy rule strings for a query."""
    rules = load_policies()
    if not rules:
        return []
    store = init_store()
    docs = store.similarity_search(query, k=min(k, len(rules)))
    return [doc.page_content for doc in docs]
