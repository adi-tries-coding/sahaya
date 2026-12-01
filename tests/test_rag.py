from app.services.rag import HashEmbeddingProvider, Retriever
from app.services.rag.retriever import NumpyStore
from app.services.rag.seed import load_seed_into


def test_retrieval_stress():
    retriever = Retriever(embedder=HashEmbeddingProvider(), store=NumpyStore())
    load_seed_into(retriever)
    hits = retriever.search("I am feeling a lot of academic stress about exams")
    assert hits
    blob = " ".join(h.title.lower() + h.text.lower() for h in hits)
    assert "stress" in blob or "pressure" in blob or "exam" in blob or "tele-manas" in blob


def test_citations_have_source():
    retriever = Retriever(embedder=HashEmbeddingProvider(), store=NumpyStore())
    load_seed_into(retriever)
    hits = retriever.search("how to find professional mental health help in India")
    assert hits
    assert hits[0].source
