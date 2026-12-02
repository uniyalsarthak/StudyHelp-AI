"""Shared RAG engine for StudyHelp.

Both the Streamlit UI (``app.py``) and the HTTP API (``api.py``) import this
module, so answers, prompts and source metadata stay identical no matter which
front-end you use.
"""

from __future__ import annotations

import os
import threading
from typing import Any

from dotenv import load_dotenv

from langchain.chains import ConversationalRetrievalChain
from langchain.prompts import PromptTemplate
from langchain_chroma import Chroma
from langchain_groq import ChatGroq
from langchain_huggingface import HuggingFaceEmbeddings

load_dotenv()

DEVICE = os.getenv("DEVICE", "cpu")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
# Groq retires models from time to time - override with GROQ_MODEL in .env
MODEL_NAME = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
VECTOR_DB_DIR = os.path.join(PROJECT_ROOT, "vector_db")

PROMPT_TEMPLATE = """
You are StudyHelp, a patient and expert Class 12 NCERT tutor.

Answer the student's question using ONLY the retrieved textbook context below.

Guidelines:
- Be clear, accurate and encouraging.
- Use Markdown with short paragraphs, headings and bullet points where they help.
- Explain numericals and derivations step by step, and include formulas where required.
- If the context only partially answers the question, use the relevant part and say
  what is missing instead of inventing facts.
- If asked for important questions or a set of question-answers, write each
  question followed by a detailed answer.
- Match the length of the answer to what the student asked for - do not pad it
  and do not over-shorten it.
- Finish with 2-3 short follow-up questions the student could ask next.

Context:
{context}

Question:
{question}

Answer:
"""

PROMPT = PromptTemplate(
    template=PROMPT_TEMPLATE,
    input_variables=["context", "question"],
)

_embeddings: HuggingFaceEmbeddings | None = None
_embeddings_lock = threading.Lock()

_chains: dict[str, ConversationalRetrievalChain] = {}
_chains_lock = threading.Lock()


def get_embeddings() -> HuggingFaceEmbeddings:
    """Load the embedding model once per process."""
    global _embeddings
    if _embeddings is None:
        with _embeddings_lock:
            if _embeddings is None:
                _embeddings = HuggingFaceEmbeddings(
                    model_name="BAAI/bge-base-en-v1.5",
                    model_kwargs={"device": DEVICE},
                )
    return _embeddings


def vector_ready(subject: str) -> bool:
    """True when a subject has a persisted Chroma index."""
    path = os.path.join(VECTOR_DB_DIR, subject)
    return os.path.isdir(path) and bool(os.listdir(path))


def get_chain(subject: str) -> ConversationalRetrievalChain:
    """Return a cached, stateless chain for one subject."""
    chain = _chains.get(subject)
    if chain is not None:
        return chain

    with _chains_lock:
        if subject not in _chains:
            vectorstore = Chroma(
                persist_directory=os.path.join(VECTOR_DB_DIR, subject),
                embedding_function=get_embeddings(),
            )
            retriever = vectorstore.as_retriever(
                search_type="mmr",
                search_kwargs={"k": 6, "fetch_k": 14},
            )
            llm = ChatGroq(model=MODEL_NAME, temperature=0)
            _chains[subject] = ConversationalRetrievalChain.from_llm(
                llm=llm,
                retriever=retriever,
                return_source_documents=True,
                combine_docs_chain_kwargs={"prompt": PROMPT},
            )
    return _chains[subject]


def history_pairs(
    messages: list[dict[str, Any]], max_turns: int = 8
) -> list[tuple[str, str]]:
    """Convert stored messages into the (question, answer) pairs LangChain wants."""
    pairs: list[tuple[str, str]] = []
    question: str | None = None
    for message in messages:
        if message["role"] == "user":
            question = message["content"]
        elif message["role"] == "assistant" and question is not None:
            pairs.append((question, message["content"]))
            question = None
    return pairs[-max_turns:]


def pretty_chapter(chapter: str) -> str:
    chapter = chapter.replace("_", " ").replace("-", " - ").strip()
    return chapter.title() if chapter else "Textbook"


def serialize_sources(documents, limit: int = 4) -> list[dict[str, Any]]:
    """Reduce retrieved documents to small, JSON-safe citation records."""
    sources: list[dict[str, Any]] = []
    for document in documents[:limit]:
        metadata = getattr(document, "metadata", {}) or {}
        page = metadata.get("page")
        try:
            page = int(page) + 1
        except (TypeError, ValueError):
            page = None

        chapter = metadata.get("chapter") or os.path.basename(
            str(metadata.get("source", ""))
        )
        snippet = " ".join((getattr(document, "page_content", "") or "").split())

        sources.append(
            {
                "chapter": pretty_chapter(str(chapter or "Textbook")),
                "page": page,
                "snippet": snippet[:260] + ("…" if len(snippet) > 260 else ""),
            }
        )
    return sources


def answer_question(
    subject: str, question: str, chat_history: list[tuple[str, str]]
) -> tuple[str, list[dict[str, Any]]]:
    """Run the RAG chain and return ``(answer, sources)``."""
    result = get_chain(subject).invoke(
        {"question": question, "chat_history": chat_history}
    )
    answer = result.get("answer") or (
        "I could not find an answer to that in the textbook. "
        "Try rephrasing the question."
    )
    sources = serialize_sources(result.get("source_documents") or [])
    return answer, sources
